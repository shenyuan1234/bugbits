# -*- coding: utf-8 -*-
"""字库重建：把游戏里所有中文字形重绘成「黑体（SimHei）」，并按需扩容。

字形风格复刻原图集：白色填充 + 深色描边 + 柔化边缘，与原生字形混排一致。

排版规则（关键，之前字难看的原因）：
  * 所有字共用一条**基线**，不再按各自墨迹居中 —— 这样 。，. - a c v 会自然
    坐在基线上，而不是浮在格子中间；
  * 汉字/全角字按「字身框」居中，而不是按墨迹居中，字与字之间的节奏才均匀；
  * 半角字母、数字单独放大一点，接近原字形的视觉大小；
  * 每个字都留出边距，避免相邻两字贴在一起；
  * 4 倍超采样后再 LANCZOS 缩到格子大小，边缘不再是硬锯齿。

网格规则（实测结论）：引擎把图集当作固定的 **32 列 x 32 行**，
格子边长 = 图集宽度/32，V 坐标按「行号/32」计算，与图集实际高度无关。
因此**不能靠加高图集扩容**（实测：加高后游戏内文字会放大一倍、上下颠倒、错位）。
容量固定为 32x32 = 1024 槽；要腾槽位只能回收未使用的字形（见 core/font.py 的 recycle）。
"""
import os
import struct
import time
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import vtx
from .lang import TextCodec

FONT_FAMILY = r'C:\Windows\Fonts\simhei.ttf'
GRID_COLS = 32
# (图集名, 格子像素)
ATLASES = [
    ('menufont_01_cn', 64),
    ('menufont_01_lowres_cn', 32),
    ('menufont_02_cn', 64),
    ('menufont_02_lowres_cn', 32),
]
# .vfm 每个 gid 4 个 u16，中文全宽字形都是 (48,48,48,48)
VFM_ENTRY = (48, 48, 48, 48)

# ---------------- 排版参数（长度都是相对格子边长的比例） ----------------
STYLE = dict(
    full=0.840,     # 汉字 / 全角字的目标字号
    half=0.885,     # 半角字母、数字、半角标点
    punct=1.060,    # 小标点（。，、；：·．）额外放大，原字形里它们更显眼
    baseline=0.805, # 基线位置（格子高度的比例）
    bold=0.020,     # 加粗量
    outline=0.032,  # 深色描边宽度
    mtop=0.020,     # 上边距
    mside=0.012,    # 左右边距
    over=0.012,     # 允许向下溢出的量（给 g j p q y 的小尾巴）
    blur=0.0,       # 边缘柔化（像素）
    ss=4,           # 超采样倍数
)

#: 只对这些"小个子"标点做额外放大（！？（）《》本来就是满高的，不放大）
PUNCT_SMALL = set('。，、；：·．……')

_REL_SIZE = 256
_REL = {}


def _rel(ch):
    """字形真实墨迹范围（单位：em），返回 (left, top, right, bottom, adv)。

    top 为负（基线以上），bottom 为正（基线以下，即下伸部分）。
    注意：PIL 的 getbbox 对全角字返回的是字身框而不是墨迹，所以这里直接
    栅格化一次再量墨迹，才能让 。，. - 这些字落在正确的高度。
    """
    r = _REL.get(ch)
    if r is not None:
        return r
    S = _REL_SIZE
    f = ImageFont.truetype(FONT_FAMILY, S)
    adv = f.getlength(ch) / float(S)
    img = Image.new('L', (S * 2, S * 2), 0)
    d = ImageDraw.Draw(img)
    bx, by = S // 2, S
    try:
        d.text((bx, by), ch, font=f, fill=255, anchor='ls')
    except Exception:
        pass
    a = np.asarray(img)
    ys, xs = np.where(a > 8)
    if len(xs) == 0:
        r = (0.0, 0.0, 0.0, 0.0, adv)
    else:
        r = ((xs.min() - bx) / float(S), (ys.min() - by) / float(S),
             (xs.max() + 1 - bx) / float(S), (ys.max() + 1 - by) / float(S), adv)
    _REL[ch] = r
    return r


def fit_size(ch, cell, style=None):
    """算出这个字在该格子里能用的最大字号（已考虑边距与不许出框）。"""
    st = dict(STYLE)
    if style:
        st.update(style)
    left, top, right, bot, adv = _rel(ch)
    if ch in PUNCT_SMALL:
        target = cell * st['punct']
    elif adv > 0.75:
        target = cell * st['full']
    else:
        target = cell * st['half']
    base = cell * st['baseline']
    # 描边是画在墨迹外面的，所以留白要加上描边宽度，否则整字会顶到格子边
    edge = cell * st['outline']
    mtop = cell * st['mtop'] + edge
    mside = cell * st['mside'] + edge
    floor = cell * (1.0 + st['over'])         # 允许略微超过格子底边
    caps = [target]
    if top < 0:
        caps.append((base - mtop) / (-top))
    if bot > 0:
        caps.append((floor - base) / bot)
    k = adv / 2.0 - left                      # 左侧：x0 + left*S >= mside
    if k > 0:
        caps.append((cell / 2.0 - mside) / k)
    k2 = right - adv / 2.0                    # 右侧：x0 + right*S <= cell-mside
    if k2 > 0:
        caps.append((cell / 2.0 - mside) / k2)
    return max(1.0, min(caps))


def render_glyph(ch, cell, style=None):
    """把一个字渲染成 (cell, cell, 4) 的 RGBA 数组：白字 + 深色描边，边缘平滑。"""
    st = dict(STYLE)
    if style:
        st.update(style)
    cell = int(cell)
    out = np.zeros((cell, cell, 4), dtype=np.uint8)
    if not ch or ch.strip() == '':
        return out

    size = fit_size(ch, cell, st)
    ss = int(st['ss'])
    W = cell * ss
    px = max(1, int(round(size * ss)))
    font = ImageFont.truetype(FONT_FAMILY, px)
    _, _, _, _, adv = _rel(ch)
    x = (W - adv * size * ss) / 2.0
    y = cell * st['baseline'] * ss
    bold = max(0, int(round(st['bold'] * cell * ss)))
    edge = max(1, int(round(st['outline'] * cell * ss)))

    def draw(stroke):
        img = Image.new('L', (W, W), 0)
        d = ImageDraw.Draw(img)
        d.text((x, y), ch, font=font, fill=255, anchor='ls',
               stroke_width=stroke, stroke_fill=255)
        return img

    ink = np.asarray(draw(bold).resize((cell, cell), Image.LANCZOS),
                     dtype=np.float32) / 255.0
    outer = np.asarray(draw(bold + edge).resize((cell, cell), Image.LANCZOS),
                       dtype=np.float32) / 255.0
    ink = np.clip(ink, 0.0, 1.0)
    outer = np.clip(outer, 0.0, 1.0)
    if outer.max() <= 0.0:
        return out

    # 颜色 = 白字覆盖率：字芯白、描边与边缘为深色（不做除法，避免出现灰白毛边）
    alpha = outer
    if st.get('blur'):
        alpha = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(
            ImageFilter.GaussianBlur(st['blur'])), dtype=np.float32) / 255.0
    core = np.clip((ink - 0.30) / 0.45, 0.0, 1.0)
    core = core * core * (3.0 - 2.0 * core)                   # 平滑过渡，避免二值硬边
    rgb = (core * 255.0).astype(np.uint8)
    out[:, :, 0] = rgb
    out[:, :, 1] = rgb
    out[:, :, 2] = rgb
    out[:, :, 3] = (np.clip(alpha, 0, 1) * 255.0).astype(np.uint8)
    return out


def atlas_capacity(path):
    """返回 (格子边长, 列数, 行数, 容量)。"""
    from . import vtx as _vtx
    v = _vtx.Vtx.load(path)
    cell = v.width // GRID_COLS
    rows = v.height // cell if cell else 0
    return cell, GRID_COLS, rows, rows * GRID_COLS


def backup_fonts(paths, tag='font_heiti'):
    bdir = os.path.join(paths.backup, '%s_%s' % (tag, time.strftime('%Y%m%d_%H%M%S')))
    os.makedirs(bdir, exist_ok=True)
    saved = []
    for name, _cell in ATLASES:
        src = os.path.join(paths.fonts, name + '.vtx')
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(bdir, name + '.vtx'))
            saved.append(src)
        fm = os.path.join(paths.fontmetric_dir, name + '.vfm') \
            if hasattr(paths, 'fontmetric_dir') else os.path.join(paths.fontmetrics, name + '.vfm')
        if os.path.isfile(fm):
            shutil.copy2(fm, os.path.join(bdir, name + '.vfm'))
            saved.append(fm)
    shutil.copy2(paths.lang_chars, os.path.join(bdir, 'lang4_chars.vsc'))
    return bdir


def rebuild(paths, rows=32, backup=True, logger=print):
    """把所有中文字形重绘成黑体，并把图集加高到 rows 行。"""
    codec = TextCodec(paths.lang_chars)
    g2u = codec.g2u
    bdir = backup_fonts(paths) if backup else None
    if bdir:
        logger('已备份原字库到 %s' % bdir)

    for name, cell in ATLASES:
        src = os.path.join(paths.fonts, name + '.vtx')
        v = vtx.Vtx.load(src)
        old = v.image
        old_cell, _cols, old_rows, _cap = atlas_capacity(src)
        new_rows = max(rows, old_rows)
        W, H = v.width, new_rows * cell
        canvas = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        canvas.alpha_composite(old, (0, 0))
        arr = np.array(canvas)
        n = 0
        for gid, cp in g2u.items():
            if not (0 <= gid < new_rows * GRID_COLS):
                continue
            ch = chr(cp)
            if ch.strip() == '' and cp < 0x80:
                pass
            g = render_glyph(ch, cell)
            c = gid % GRID_COLS
            r = gid // GRID_COLS
            arr[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell] = g
            n += 1
        # 引擎显示的是「图集上下翻转」后的结果：整幅上下翻转一次即可对上
        v.image = Image.fromarray(arr, 'RGBA')
        v.width, v.height = W, H
        v.header = struct.pack('<4I', W, H, W, H)
        v.save(src)
        logger('  %-24s %dx%d  %d 行  %d 个字形' % (name, W, H, new_rows, n))

        # .vfm 同步加长
        fpath = os.path.join(paths.fontmetrics, name + '.vfm')
        data = open(fpath, 'rb').read() if os.path.isfile(fpath) else b''
        need = new_rows * GRID_COLS * 8
        if len(data) < need:
            pad = struct.pack('<4H', *VFM_ENTRY) * ((need - len(data)) // 8)
            with open(fpath, 'wb') as f:
                f.write(data + pad)
            logger('  %-24s .vfm %d → %d 字节' % (name, len(data), need))
    return bdir


def restore(backup_dir, paths, logger=print):
    """从备份目录还原字库。"""
    n = 0
    for fn in os.listdir(backup_dir):
        src = os.path.join(backup_dir, fn)
        if fn.endswith('.vtx'):
            dst = os.path.join(paths.fonts, fn)
        elif fn.endswith('.vfm'):
            dst = os.path.join(paths.fontmetrics, fn)
        elif fn == 'lang4_chars.vsc':
            dst = paths.lang_chars
        else:
            continue
        shutil.copy2(src, dst)
        n += 1
    logger('已还原 %d 个文件' % n)
    return n

# -*- coding: utf-8 -*-
"""「资料与状况」昆虫图标翻页补丁（.bbmod2）的数据生成。

补丁思路：
  * 资料与状况界面的 20 个昆虫图标（ciBugButton）是【写死】的 20 个名字
    （ant, militant, … wasphero），创建在界面对象 +0x438 的数组里；
  * 界面的绑定代码把 20 个名字的 push 立即数（0x46BCFE 起 20 处）换成
    新段里的 20 个名字缓冲；
  * 新段里放：页号 / 两个翻页按钮（复用选虫翻页补丁创建的按钮机制）/
    名字表 / 名字缓冲；
  * 翻页回调重新执行「建 string → 查 buginfo（0x45F690）→ 绑到按钮
    （0x4833B0）」，并把新一页的名字写回 20 个缓冲。

这个模块只负责：读 buginfos 目录、整理名字表、把名字数据填进模板。
"""
import os
import re
import struct

VBASE = 0x8D7000
SECT_SIZE = 0x2400
MAX_PAGES = 8           # 名字表/缓冲区最大 8 页（160 个昆虫）
PAGE_SIZE = 20
NAME_LEN = 32           # 每个名字缓冲 32 字节（最多 31 字符）

# 数据布局（相对 VBASE 的偏移）
G_OBJ = 0x500
G_PAGE = 0x504
G_PAGES = 0x508
G_BTN1 = 0x50C
G_BTN2 = 0x510
G_FLAG = 0x514
LISTENER = 0x520
VTABLE = 0x528
EMPTY = 0x530
NAME_TABLE = 0x540      # MAX_PAGES * 20 * 4 = 0x280
NAME_BUF = 0x800        # 20 * 32 = 0x280
NAME_BLOB = 0x1000      # MAX_PAGES * 20 * 32 = 0x1400

# 地址（VA）
VA_TABLE = VBASE + NAME_TABLE
VA_BUF = VBASE + NAME_BUF
VA_BLOB = VBASE + NAME_BLOB
VA_EMPTY = VBASE + EMPTY

# 原版写死的 20 个名字（第 0 页保持原样）
ORIG_NAMES = [
    'ant', 'militant', 'bee', 'wildbee', 'littlebeetle', 'rhinobeetle',
    'stagbeetle', 'stinkbug', 'toxicbug', 'spider', 'caterpillar',
    'poisonpillar', 'bigbangbug', 'wasp', 'bomberbee', 'waterbeetle',
    'giantwaterbeetle', 'beetlehero', 'toxichero', 'wasphero',
]

# 20 处 push 立即数所在地址（与被替换的原始字符串）
PUSH_SITES = [
    (0x46BCFE, 0x4DB4B4), (0x46BD43, 0x4DB4B8), (0x46BD80, 0x4DB4C4),
    (0x46BDBD, 0x4DB4C8), (0x46BDFA, 0x4DB4D0), (0x46BE37, 0x4DB4E0),
    (0x46BE74, 0x4DB4EC), (0x46BEB1, 0x4DB4F8), (0x46BEEE, 0x4DB504),
    (0x46BF2B, 0x4DB510), (0x46BF68, 0x4DB518), (0x46BFA5, 0x4DB524),
    (0x46BFE2, 0x4DB534), (0x46C01F, 0x4DB540), (0x46C05C, 0x4DB548),
    (0x46C099, 0x4DB554), (0x46C0D6, 0x4DB560), (0x46C113, 0x4DB574),
    (0x46C150, 0x4DB580), (0x46C18D, 0x4DB58C),
]
HOOK_SITE = 0x46BD1C       # lea esi,[ebx+0x438]（6 字节）→ call INIT + nop
INIT_VA = VBASE            # 新段入口（INIT 代码）


def _buginfos_dir(game_dir):
    if not game_dir:
        return None
    d = os.path.join(game_dir, 'data', 'scripts', 'buginfos')
    return d if os.path.isdir(d) else None


def read_buginfo_names(game_dir):
    """返回 [(name, priority)]，按 (priority, name) 排序；读不到的返回 []。"""
    d = _buginfos_dir(game_dir)
    if not d:
        return []
    out = []
    try:
        files = os.listdir(d)
    except OSError:
        return []
    for fn in files:
        if not fn.lower().endswith('.vsc'):
            continue
        prio = 999
        try:
            with open(os.path.join(d, fn), 'rb') as f:
                raw = f.read(4096)
            m = re.search(rb'(?:^|\n)\s*sp\s+Priority\s+(-?\d+)', raw)
            if m:
                prio = int(m.group(1))
        except OSError:
            pass
        out.append((fn[:-4], prio))
    out.sort(key=lambda x: (x[1], x[0]))
    return out


def build_names(game_dir):
    """第 0 页 = 原版 20 个（原顺序），后面按 Priority 排其余昆虫。"""
    extra = []
    for name, prio in read_buginfo_names(game_dir):
        if name not in ORIG_NAMES:
            extra.append(name)
    names = list(ORIG_NAMES) + extra
    return names[:MAX_PAGES * PAGE_SIZE]


def fill_names(tpl, names):
    """把名字数据写进模板（tpl 是 bytearray）。"""
    blob = bytearray(MAX_PAGES * PAGE_SIZE * NAME_LEN)
    for idx, name in enumerate(names):
        raw = name.encode('latin1', 'replace')[:NAME_LEN - 1]
        blob[idx * NAME_LEN:idx * NAME_LEN + len(raw)] = raw
        blob[idx * NAME_LEN + len(raw)] = 0
    start = NAME_BLOB
    tpl[start:start + len(blob)] = blob

    pages = max(1, (len(names) + PAGE_SIZE - 1) // PAGE_SIZE)
    pages = min(pages, MAX_PAGES)
    struct.pack_into('<I', tpl, G_PAGES, pages)
    struct.pack_into('<I', tpl, G_PAGE, 0)

    for p in range(MAX_PAGES):
        for i in range(PAGE_SIZE):
            idx = p * PAGE_SIZE + i
            ptr = VA_BLOB + idx * NAME_LEN if idx < len(names) else VA_EMPTY
            struct.pack_into('<I', tpl, NAME_TABLE + (p * PAGE_SIZE + i) * 4,
                             ptr)

    for i in range(PAGE_SIZE):
        name = names[i] if i < len(names) else ''
        raw = name.encode('latin1', 'replace')[:NAME_LEN - 1]
        off = NAME_BUF + i * NAME_LEN
        tpl[off:off + NAME_LEN] = b'\x00' * NAME_LEN
        tpl[off:off + len(raw)] = raw


def build_section(template, game_dir):
    """编辑器应用补丁时调用：读 buginfos 重新填名字，返回新段字节。"""
    if not isinstance(template, (bytes, bytearray)):
        raise ValueError('补丁模板无效')
    if len(template) != SECT_SIZE:
        raise ValueError('补丁模板大小不对：%d' % len(template))
    names = build_names(game_dir)
    if len(names) <= PAGE_SIZE:
        raise ValueError('昆虫不超过 20 个，不需要这个补丁（当前 %d 个）'
                         % len(names))
    tpl = bytearray(template)
    fill_names(tpl, names)
    return bytes(tpl)

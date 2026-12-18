# -*- coding: utf-8 -*-
"""通用 exe 补丁框架（v2.00 起）。

每个补丁 = 追加一个新段（自带机器码 / 数据） + 原程序若干处字节替换。
框架负责：基底校验（文件大小 / 段数 / 对齐 / 关键字节）、
应用（追加段 + 改 PE 头 + 打补丁字节）、卸载（还原补丁字节 + 去掉新段），
以及把「新段数据」从 资源 文件夹读进来。

目前注册的补丁：
  * paging  —— 选虫界面翻页（来自外部改版 翻页版 v6）
"""
import os
import struct
import sys

BASE = {
    'file_size': 0x4D4000,   # 5,062,656 字节
    'nsec': 9,
    'image_base': 0x400000,
    'sect_align': 0x1000,
    'file_align': 0x1000,
}


# ------------------------------------------------------------------ 资源
def resource_dirs():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    meip = getattr(sys, '_MEIPASS', '')
    out = []
    if meip:
        out.append(os.path.join(meip, '资源'))
    out.append(os.path.join(exe_dir, '资源'))
    out.append(os.path.join(base, '资源'))
    out.append(os.path.join(base, '..', '资源'))
    return out


def read_resource(*parts):
    """读取 资源 文件夹里的文件；找不到返回 None。"""
    for d in resource_dirs():
        p = os.path.join(d, *parts)
        try:
            with open(p, 'rb') as f:
                return f.read()
        except OSError:
            continue
    return None


# ------------------------------------------------------------------ PE 解析
def _parse(data):
    if len(data) < 0x200:
        raise ValueError('文件太小，不是 exe')
    if data[:2] != b'MZ':
        raise ValueError('不是 PE 可执行文件')
    e = struct.unpack_from('<I', data, 0x3C)[0]
    if data[e:e + 4] != b'PE\x00\x00':
        raise ValueError('PE 头不对')
    nsec = struct.unpack_from('<H', data, e + 6)[0]
    optsz = struct.unpack_from('<H', data, e + 20)[0]
    opt = e + 24
    magic = struct.unpack_from('<H', data, opt)[0]
    if magic != 0x10B:
        raise ValueError('不是 32 位 PE（PE32）')
    image_base = struct.unpack_from('<I', data, opt + 28)[0]
    sect_align = struct.unpack_from('<I', data, opt + 32)[0]
    file_align = struct.unpack_from('<I', data, opt + 36)[0]
    size_of_image = struct.unpack_from('<I', data, opt + 56)[0]
    size_of_headers = struct.unpack_from('<I', data, opt + 60)[0]
    sect_table = opt + optsz
    secs = []
    for i in range(nsec):
        o = sect_table + i * 40
        if o + 40 > len(data):
            break
        name = data[o:o + 8].rstrip(b'\x00')
        vs, va, rs, rp = struct.unpack_from('<IIII', data, o + 8)
        ch = struct.unpack_from('<I', data, o + 36)[0]
        secs.append(dict(i=i, name=name, vs=vs, va=va, rs=rs, rp=rp, ch=ch,
                         hdr=o))
    return dict(e=e, nsec=nsec, opt=opt, optsz=optsz, image_base=image_base,
                sect_align=sect_align, file_align=file_align,
                size_of_image=size_of_image, size_of_headers=size_of_headers,
                sect_table=sect_table, secs=secs)


def _align(v, a):
    return (v + a - 1) // a * a


# ------------------------------------------------------------------ 补丁对象
class Patch(object):
    def __init__(self, pid, name, desc, sites, sect_name, sect_rva, sect_size,
                 data_parts, sect_chars=0xE0000020, base=None, howto='',
                 requires=(), data_builder=None, orig_len_offset=None,
                 assets=()):
        self.id = pid
        self.name = name
        self.desc = desc
        self.sites = tuple(sites)     # (off, old, new, note)
        self.sect_name = sect_name    # 8 字节以内（bytes）
        self.sect_rva = sect_rva
        self.sect_size = sect_size
        self.data_parts = data_parts  # 资源里的相对路径（如 ('paging','bbmod.bin')）
        self.sect_chars = sect_chars
        self.base = dict(BASE if base is None else base)
        self.howto = howto
        self.requires = tuple(requires)
        self.data_builder = data_builder
        # 在“文件大小不是 FileAlignment 倍数”的 exe 上追加段时，需要先补齐
        # 对齐空洞；卸载时要靠这个偏移里记下的原始长度截回去。
        self.orig_len_offset = orig_len_offset
        # 补丁附带的游戏数据文件：(资源内相对路径, 游戏目录内相对路径)
        self.assets = tuple(assets)

    # ---- 资源
    def sect_data(self, game_dir=None):
        d = read_resource(*self.data_parts)
        if d is None:
            raise ValueError('找不到补丁数据：资源\\%s'
                             % '\\'.join(self.data_parts))
        if self.data_builder is not None:
            d = self.data_builder(d, game_dir)
        if len(d) != self.sect_size:
            raise ValueError('补丁数据大小不对：%d（应为 %d）'
                             % (len(d), self.sect_size))
        return d

    # ---- 附带的游戏数据文件（贴图等）
    def install_assets(self, game_dir):
        """把补丁附带的游戏数据文件复制进游戏目录（原文件先备份到 _备份）。"""
        import os as _os
        import time as _time
        done = []
        if not game_dir:
            return done
        for src, dst in self.assets:
            data = read_resource(*src.split('/'))
            if data is None:
                raise ValueError('找不到补丁资源：资源\\%s' % src)
            fp = _os.path.join(game_dir, *_os.path.join(*dst.split('/')).split(_os.sep))
            _os.makedirs(_os.path.dirname(fp), exist_ok=True)
            old = None
            if _os.path.isfile(fp):
                with open(fp, 'rb') as f:
                    old = f.read()
                if old == data:
                    continue
                bdir = _os.path.join(game_dir, '_备份',
                                     'assets_' + _time.strftime('%Y%m%d_%H%M%S'))
                bp = _os.path.join(bdir, dst.replace('/', _os.sep))
                _os.makedirs(_os.path.dirname(bp), exist_ok=True)
                with open(bp, 'wb') as f:
                    f.write(old)
            with open(fp, 'wb') as f:
                f.write(data)
            done.append(fp)
        return done

    def remove_assets(self, game_dir):
        """卸载时删掉本补丁生成的游戏数据文件（原文件在 _备份\\assets_* 里可找回）。"""
        import os as _os
        done = []
        if not game_dir:
            return done
        for src, dst in self.assets:
            fp = _os.path.join(game_dir, *_os.path.join(*dst.split('/')).split(_os.sep))
            if _os.path.isfile(fp):
                try:
                    _os.remove(fp)
                    done.append(fp)
                except OSError:
                    pass
        return done

    # ---- 校验
    def _sites_match(self, data, patched):
        for off, old, new, _note in self.sites:
            want = new if patched else old
            if bytes(data[off:off + len(want)]) != want:
                return False
        return True

    def inspect_data(self, data):
        """返回 {'state': 'base'|'patched'|'unknown', 'why': ..., 详情}。"""
        try:
            pe = _parse(data)
        except ValueError as exc:
            return {'state': 'unknown', 'why': str(exc)}
        names = [s['name'] for s in pe['secs']]
        b = self.base
        if self.sect_name in names:
            sec = [s for s in pe['secs'] if s['name'] == self.sect_name][0]
            ok = (self._sites_match(data, True)
                  and pe['nsec'] >= b['nsec'] + 1
                  and sec['rs'] == self.sect_size
                  and sec['va'] == self.sect_rva)
            return {'state': 'patched' if ok else 'unknown',
                    'why': '' if ok else '已追加新段，但补丁字节 / 段信息不完整',
                    'nsec': pe['nsec'], 'file_size': len(data),
                    'size_of_image': pe['size_of_image']}
        why = []
        if self.requires:
            for pid in self.requires:
                rp = by_id(pid)
                if rp is None:
                    continue
                if rp.inspect_data(data).get('state') != 'patched':
                    return {'state': 'unknown',
                            'why': '需要先应用「%s」' % rp.name}
        if not self._sites_match(data, False):
            why.append('关键代码不是原版（可能已被别的补丁改过）')
        if pe['nsec'] != b['nsec']:
            why.append('段数量 %d（期望 %d）' % (pe['nsec'], b['nsec']))
        if len(data) != b['file_size']:
            why.append('文件大小 %d（期望 %d）' % (len(data), b['file_size']))
        if pe['image_base'] != b['image_base']:
            why.append('ImageBase 不是 0x%X' % b['image_base'])
        if pe['sect_align'] != b['sect_align'] or pe['file_align'] != b['file_align']:
            why.append('段对齐不是 0x%X / 0x%X'
                       % (b['sect_align'], b['file_align']))
        return {'state': 'base' if not why else 'unknown',
                'why': '；'.join(why), 'nsec': pe['nsec'],
                'file_size': len(data),
                'size_of_image': pe['size_of_image']}

    def state(self, path):
        try:
            with open(path, 'rb') as f:
                data = f.read()
        except OSError as exc:
            return {'state': 'unknown', 'why': '读不了文件：%s' % exc}
        return self.inspect_data(data)

    # ---- 应用
    def patch_bytes(self, data, sect_data=None, game_dir=None):
        info = self.inspect_data(data)
        if info['state'] == 'patched':
            raise ValueError('这个 exe 已经打过「%s」了' % self.name)
        if info['state'] != 'base':
            raise ValueError('不支持这个 exe：%s' % (info.get('why') or '版本不符'))
        pe = _parse(data)
        b = self.base
        rva_end = 0
        for s in pe['secs']:
            rva_end = max(rva_end, s['va'] + _align(s['vs'], pe['sect_align']))
        if rva_end != self.sect_rva:
            raise ValueError('exe 布局不同：新段应在 RVA 0x%X（实际 0x%X）'
                             % (self.sect_rva, rva_end))
        raw_off = _align(len(data), pe['file_align'])
        if raw_off < len(data):
            raise ValueError('exe 文件大小异常（%d）' % len(data))
        sd = sect_data if sect_data is not None else self.sect_data(game_dir)
        if len(sd) != self.sect_size:
            raise ValueError('补丁数据大小不对：%d' % len(sd))
        if self.orig_len_offset is not None:
            sd = bytearray(sd)
            struct.pack_into('<I', sd, self.orig_len_offset, len(data))
            sd = bytes(sd)
        out = bytearray(data)
        out += b'\x00' * (raw_off - len(out))
        out += sd
        hdr = pe['sect_table'] + pe['nsec'] * 40
        if hdr + 40 > pe['size_of_headers']:
            raise ValueError('PE 头里放不下新段头了')
        name = self.sect_name
        if len(name) > 8:
            raise ValueError('段名太长')
        struct.pack_into('<8sIIIIIIHHI', out, hdr, name.ljust(8, b'\x00'),
                         self.sect_size, self.sect_rva, self.sect_size,
                         raw_off, 0, 0, 0, 0, self.sect_chars)
        struct.pack_into('<H', out, pe['e'] + 6, pe['nsec'] + 1)
        new_soi = _align(self.sect_rva + self.sect_size, pe['sect_align'])
        struct.pack_into('<I', out, pe['opt'] + 56, new_soi)
        for off, old, new, _note in self.sites:
            if bytes(out[off:off + len(old)]) != old:
                raise ValueError('补丁位置 0x%06X 的原始字节不符' % off)
            out[off:off + len(new)] = new
        return bytes(out)

    # ---- 卸载
    def unpatch_bytes(self, data):
        info = self.inspect_data(data)
        if info['state'] != 'patched':
            raise ValueError('这个 exe 没有「%s」' % self.name)
        pe = _parse(data)
        sec = [s for s in pe['secs'] if s['name'] == self.sect_name][0]
        if sec['i'] != pe['nsec'] - 1:
            raise ValueError('新段不是最后一个段：请先卸载后面追加的补丁')
        out = bytearray(data)
        for off, old, new, _note in self.sites:
            if bytes(out[off:off + len(new)]) != new:
                raise ValueError('补丁位置 0x%06X 的字节不符' % off)
            out[off:off + len(old)] = old
        if self.orig_len_offset is not None:
            prior = struct.unpack_from('<I', data, sec['rp'] + self.orig_len_offset)[0]
            if not (0 < prior <= sec['rp']):
                raise ValueError('补丁段里记录的原始文件长度不对（%d）' % prior)
            out = out[:prior]
        else:
            out = out[:sec['rp']]
        out[sec['hdr']:sec['hdr'] + 40] = b'\x00' * 40
        struct.pack_into('<H', out, pe['e'] + 6, pe['nsec'] - 1)
        rva_end = 0
        for s in pe['secs']:
            if s['name'] == self.sect_name:
                continue
            rva_end = max(rva_end, s['va'] + _align(s['vs'], pe['sect_align']))
        struct.pack_into('<I', out, pe['opt'] + 56, rva_end)
        return bytes(out)


# ------------------------------------------------------------------ 注册表
PAGING = Patch(
    pid='paging',
    name='选虫界面翻页（外部改版 翻页版 v6）',
    desc='单位选择界面 19 格一页、最多 9 页（171 个单位），带上一页 / 下一页按钮。\n'
         '追加 .bbmod 段（分页实现），并改 3 处跳转 / 3 个占位字符串。\n'
         '原改版的图标 / manifest 改动不包含在内。\n'
         '应用后需要重新启动游戏生效；应用和卸载前编辑器都会自动备份 exe。',
    sites=(
        (0x084840, b'\x74\x2c', b'\x90\x90', '去掉选虫数量上限判断'),
        (0x08B520, b'\x8d\x0c\x52\xc1\xe1', b'\xe9\x97\x99\x44\x00',
         '取得单位 → 跳转到分页版实现'),
        (0x08DF7A, b'\x89\x95\x00\x04\x00\x00', b'\xe8\x81\x60\x44\x00\x90',
         '选虫界面初始化处埋点'),
        (0x0DED78, b'ant', b'zzz', '占位名 1'),
        (0x0DED7C, b'ant', b'zzz', '占位名 2'),
        (0x0DED80, b'ant', b'zzz', '占位名 3'),
    ),
    sect_name=b'.bbmod',
    sect_rva=0x4D4000,
    sect_size=0x3000,
    data_parts=('paging', 'bbmod.bin'),
    howto='只支持 5,062,656 字节 / 9 个段的 1.0 版 exe（鸾霄汉化版、机械狂潮 同一基底）。',
)

def _paging2_builder(tpl, game_dir):
    from core import paging2
    return paging2.build_section(tpl, game_dir)


def _paging2_sites():
    """20 处 push 名字立即数 + 1 处 hook（call INIT; nop）。"""
    from core import paging2
    out = []
    for i, (site, old_imm) in enumerate(paging2.PUSH_SITES):
        out.append((site - 0x400000,
                    b'\x68' + struct.pack('<I', old_imm),
                    b'\x68' + struct.pack('<I', paging2.VA_BUF + i * 32),
                    '第 %d 个昆虫名字缓冲' % (i + 1)))
    rel = paging2.INIT_VA - (paging2.HOOK_SITE + 5)
    out.append((paging2.HOOK_SITE - 0x400000,
                b'\x8d\xb3\x38\x04\x00\x00',
                b'\xe8' + struct.pack('<i', rel) + b'\x90',
                '资料与状况界面初始化时挂上翻页按钮'))
    return tuple(out)


PAGING2 = Patch(
    pid='paging2',
    name='资料与状况 · 昆虫图标翻页',
    desc='「资料与状况」界面原来只显示写死的 20 个昆虫图标；打上后每页 20 个、'
         '可翻页查看 buginfos 里的全部昆虫（按 Priority 排）。\n'
         '· 追加 .bbmod2 段：页号 + 上一页/下一页按钮 + 名字表\n'
         '· 把界面里 20 处写死的名字地址改成新段里的名字缓冲\n'
         '· 翻页时重新按名字查 buginfo 并绑到 20 个图标按钮上\n'
         '· 需要先应用「选虫界面翻页」（复用它创建的翻页按钮机制）\n'
         '· 应用后需要重新启动游戏；应用/卸载前都会自动备份 exe',
    sites=_paging2_sites(),
    sect_name=b'.bbmod2',
    sect_rva=0x4D7000,
    sect_size=0x2400,
    data_parts=('paging2', 'bbmod2.bin'),
    base=dict(BASE, file_size=0x4D7000, nsec=10),
    requires=('paging',),
    data_builder=_paging2_builder,
    howto='只支持已打「选虫界面翻页」的 1.0 版 exe（5,074,944 字节 / 10 段）；'
          '名字表在应用时按游戏 data\\scripts\\buginfos 里的昆虫重新生成，'
          '超过 160 个昆虫的部分不会显示。',
)

def _paging3_rel():
    return 0x8DA000 - (0x4661C1 + 5)


PAGING3 = Patch(
    pid='paging3',
    name='主菜单 · 说明 / 致谢 / 更新（三页窗口）',
    desc='在主菜单（标题界面）左上角新增一个「说明」按钮；点击弹出三页窗口：\n'
         '说明 / 致谢 / 更新，用「上一页」「下一页」翻页，「返回」关闭。\n'
         '· 追加 .bbmod3 段：挂钩主菜单按钮创建（0x4661C1），用 0x8D46C2 建按钮与面板\n'
         '· 弹窗（3 个面板 + 3 个按钮）在进主菜单时预先建好，点击只切换显隐（+0x128）\n'
         '· 文本用游戏字符表编码，全部字符都在 lang4_chars.vsc 里（不需要新增字形）\n'
         '· 需要先应用「选虫界面翻页」+「资料与状况 · 昆虫图标翻页」\n'
         '· 按钮：叶子+泡泡徽章（menu_button_story_b，247×151），从屏幕上方滑入（1 秒）\n'
         '· 窗口 760×420 在右上 (1080,100)，从上方滑入，返回向上滑出；翻页新页从上方滑入\n'
         '· 点「说明」时清屏：隐藏主菜单 5 个徽章（+0x218..0x228 气泡 与 +0x230..0x240 叶子），返回恢复\n'
         '· 三页文字为贴图 bbhelp_1/2/3.vtx（1024×512，应用时复制到 data/textures/gui/menu/）\n'
         '· 只在主菜单显示：挂钩 SetScreen（0x46BAD0），主菜单显示说明按钮，切到其它画面隐藏\n'
         '· 主菜单界面构建开始（0x465646）清空说明窗口元素指针，再由 0x4661C1 重建\n'
         '· 应用后需要重新启动游戏；应用/卸载前都会自动备份 exe',
    sites=((0x4661C1 - 0x400000,
            b'\xe8\x4a\x98\xff\xff',
            b'\xe8' + struct.pack('<i', _paging3_rel()),
            '主菜单按钮创建后挂钩（原 call 0x45FA10）'),
           (0x46BAD0 - 0x400000,
            b'\x55\x8b\xec\x83\xe4\xf8',
            b'\xe9' + struct.pack('<i', 0x8DAE00 - (0x46BAD0 + 5)) + b'\x90',
            '切屏函数 SetScreen 入口挂钩（只在主菜单显示说明按钮）'),
           (0x465646 - 0x400000,
            b'\xe8\xe5\x3c\xff\xff',
            b'\xe8' + struct.pack('<i', 0x8DAC00 - (0x465646 + 5)),
            '主菜单界面构建开始时挂钩（清空说明窗口元素指针后重建）')),
    sect_name=b'.bbmod3',
    sect_rva=0x4DA000,
    sect_size=0x2000,
    data_parts=('paging3', 'bbmod3.bin'),
    base=dict(BASE, file_size=0x4D9400, nsec=11),
    requires=('paging', 'paging2'),
    orig_len_offset=0x1FFC,
    howto='只支持已打「选虫界面翻页」+「资料与状况 · 昆虫图标翻页」的 exe'
          '（5,084,160 字节 / 11 段）。',
    assets=(('paging3/bbhelp_1.vtx', 'data/textures/gui/menu/bbhelp_1.vtx'),
            ('paging3/bbhelp_2.vtx', 'data/textures/gui/menu/bbhelp_2.vtx'),
            ('paging3/bbhelp_3.vtx', 'data/textures/gui/menu/bbhelp_3.vtx')),
)

PATCHES = [PAGING, PAGING2, PAGING3]


def by_id(pid):
    for p in PATCHES:
        if p.id == pid:
            return p
    return None


def all_patches():
    return list(PATCHES)

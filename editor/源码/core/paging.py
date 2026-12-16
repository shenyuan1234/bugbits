# -*- coding: utf-8 -*-
"""选虫界面「翻页」二进制补丁。

来源：外部改版《虫虫大作战_翻页版_v6.exe》里的 `.bbmod` 扩展段。编辑器只负责
把同一份二进制补丁应用到 / 卸载于 1.0 版 exe（5,062,656 字节、9 个段，
鸾霄汉化版与《机械狂潮》的 bubinst.exe 是同一基底，都可以用）。

补丁内容：
  * 追加一个可执行段 `.bbmod`（RVA 0x4D4000，共 0x3000 字节）；
  * 3 处跳转：
      - 0x484840  je -> nop                    去掉数量上限判断
      - 0x48B520  jmp 0x8D4EBC                 换成按页取得单位
      - 0x48DF7A  call 0x8D4000 (原指令移进新段)新增翻页按钮/记录选虫界面对象
  * 3 个占位字符串 ant -> zzz（原改版自带，保持一致）。

应用后：单位选择界面每页 19 格，最多 9 页（171 个单位），带上一页 / 下一页按钮。
"""
import os
import struct
import sys

SECT_NAME = b'.bbmod'
SECT_SIZE = 0x3000
EXPECT_NUM_SECTIONS = 9
EXPECT_FILE_SIZE = 0x4D4000
EXPECT_NEW_RVA = 0x4D4000
EXPECT_IMAGE_BASE = 0x400000
EXPECT_SECT_ALIGN = 0x1000
EXPECT_FILE_ALIGN = 0x1000

# (文件偏移, 原字节, 补丁字节, 说明)
SITES = (
    (0x084840, b'\x74\x2c', b'\x90\x90', '去掉选虫数量上限判断'),
    (0x08B520, b'\x8d\x0c\x52\xc1\xe1', b'\xe9\x97\x99\x44\x00',
     '取得单位 -> 跳转到分页版实现'),
    (0x08DF7A, b'\x89\x95\x00\x04\x00\x00', b'\xe8\x81\x60\x44\x00\x90',
     '选虫界面初始化处埋点'),
    (0x0DED78, b'ant', b'zzz', '占位名 1'),
    (0x0DED7C, b'ant', b'zzz', '占位名 2'),
    (0x0DED80, b'ant', b'zzz', '占位名 3'),
)


def _res_dirs():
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


def bbmod_bytes():
    """读取自带的新段数据（资源\\paging\\bbmod.bin）。"""
    for d in _res_dirs():
        p = os.path.join(d, 'paging', 'bbmod.bin')
        try:
            with open(p, 'rb') as f:
                data = f.read()
        except OSError:
            continue
        if len(data) == SECT_SIZE:
            return data
        raise ValueError('补丁数据大小不对：%s' % p)
    raise ValueError('找不到补丁数据：资源\\paging\\bbmod.bin')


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
    return dict(e=e, nsec=nsec, opt=opt, optsz=optsz,
                image_base=image_base, sect_align=sect_align,
                file_align=file_align, size_of_image=size_of_image,
                size_of_headers=size_of_headers, sect_table=sect_table,
                secs=secs)


def _align(v, a):
    return (v + a - 1) // a * a


def _site_match(data, patched):
    for off, old, new, _d in SITES:
        want = new if patched else old
        if bytes(data[off:off + len(want)]) != want:
            return False
    return True


def inspect_data(data):
    """返回 {'state': 'base'|'patched'|'unknown', 'why': 说明, ...}。"""
    try:
        pe = _parse(data)
    except ValueError as exc:
        return {'state': 'unknown', 'why': str(exc)}
    names = [s['name'] for s in pe['secs']]
    if SECT_NAME in names:
        ok = _site_match(data, True) and pe['nsec'] == EXPECT_NUM_SECTIONS + 1 \
            and any(s['name'] == SECT_NAME and s['rs'] == SECT_SIZE
                    for s in pe['secs'])
        return {'state': 'patched' if ok else 'unknown',
                'why': '' if ok else '.bbmod 段存在但补丁字节不完整',
                'nsec': pe['nsec'], 'size_of_image': pe['size_of_image'],
                'file_size': len(data)}
    why = []
    if not _site_match(data, False):
        why.append('关键代码不是原版（可能已被别的补丁改过）')
    if pe['nsec'] != EXPECT_NUM_SECTIONS:
        why.append('段数量 %d（期望 %d）' % (pe['nsec'], EXPECT_NUM_SECTIONS))
    if len(data) != EXPECT_FILE_SIZE:
        why.append('文件大小 %d（期望 %d）' % (len(data), EXPECT_FILE_SIZE))
    if pe['image_base'] != EXPECT_IMAGE_BASE:
        why.append('ImageBase 不是 0x400000')
    if pe['sect_align'] != EXPECT_SECT_ALIGN or pe['file_align'] != EXPECT_FILE_ALIGN:
        why.append('段对齐不是 0x1000 / 0x1000')
    return {'state': 'base' if not why else 'unknown',
            'why': '；'.join(why),
            'nsec': pe['nsec'], 'size_of_image': pe['size_of_image'],
            'file_size': len(data)}


def state(path):
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError as exc:
        return {'state': 'unknown', 'why': '读不了文件：%s' % exc}
    return inspect_data(data)


# ------------------------------------------------------------------ 应用 / 卸载
def patch_bytes(data, bbmod=None):
    info = inspect_data(data)
    if info['state'] == 'patched':
        raise ValueError('这个 exe 已经打过翻页补丁了')
    if info['state'] != 'base':
        raise ValueError('不支持这个 exe：%s' % (info.get('why') or '版本不符'))
    pe = _parse(data)
    rva_end = 0
    for s in pe['secs']:
        rva_end = max(rva_end, s['va'] + _align(s['vs'], pe['sect_align']))
    if rva_end != EXPECT_NEW_RVA:
        raise ValueError('exe 布局不同：新段应在 RVA 0x%X（实际 0x%X）'
                         % (EXPECT_NEW_RVA, rva_end))
    raw_off = _align(len(data), pe['file_align'])
    if raw_off != EXPECT_FILE_SIZE:
        raise ValueError('exe 文件大小不对（%d）' % len(data))
    bb = bbmod if bbmod is not None else bbmod_bytes()
    if len(bb) != SECT_SIZE:
        raise ValueError('补丁数据大小不对：%d' % len(bb))
    out = bytearray(data)
    out += b'\x00' * (raw_off - len(out))
    out += bb
    hdr = pe['sect_table'] + pe['nsec'] * 40
    if hdr + 40 > pe['size_of_headers']:
        raise ValueError('PE 头里放不下新段头了')
    struct.pack_into('<8sIIIIIIHHI', out, hdr, b'.bbmod\x00\x00', SECT_SIZE,
                     EXPECT_NEW_RVA, SECT_SIZE, raw_off, 0, 0, 0, 0, 0xE0000020)
    struct.pack_into('<H', out, pe['e'] + 6, pe['nsec'] + 1)
    new_soi = _align(EXPECT_NEW_RVA + SECT_SIZE, pe['sect_align'])
    struct.pack_into('<I', out, pe['opt'] + 56, new_soi)
    for off, old, new, _desc in SITES:
        if bytes(out[off:off + len(old)]) != old:
            raise ValueError('补丁位置 0x%06X 的原始字节不符' % off)
        out[off:off + len(new)] = new
    return bytes(out)


def unpatch_bytes(data):
    info = inspect_data(data)
    if info['state'] != 'patched':
        raise ValueError('这个 exe 没有翻页补丁')
    pe = _parse(data)
    sec = [s for s in pe['secs'] if s['name'] == SECT_NAME][0]
    if sec['i'] != pe['nsec'] - 1:
        raise ValueError('.bbmod 不是最后一个段，无法自动卸载')
    out = bytearray(data)
    for off, old, new, _desc in SITES:
        if bytes(out[off:off + len(new)]) != new:
            raise ValueError('补丁位置 0x%06X 的字节不符' % off)
        out[off:off + len(old)] = old
    out = out[:sec['rp']]
    out[sec['hdr']:sec['hdr'] + 40] = b'\x00' * 40
    struct.pack_into('<H', out, pe['e'] + 6, pe['nsec'] - 1)
    rva_end = 0
    for s in pe['secs']:
        if s['name'] == SECT_NAME:
            continue
        rva_end = max(rva_end, s['va'] + _align(s['vs'], pe['sect_align']))
    struct.pack_into('<I', out, pe['opt'] + 56, rva_end)
    return bytes(out)

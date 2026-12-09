# -*- coding: utf-8 -*-
"""出场光圈：原版 4 风格 + 4 个自定义风格（独立文本/颜色）+ 单位分配。"""
import os
import shutil
import struct
import time
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

import pefile

from app import Page
from core import inline
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, \
    FONT_UI_B, FONT_SM

# ---------------------------------------------------------------- 常量
SLOTS = [
    ('槽位 1（原「野生黄蜂」）', 0x4E0C20, 8, 'GUI_WILDBEE', 0x4A89BC),
    ('槽位 2（原「攻击机」）', 0x4E0C44, 5, 'GUI_WASP', 0x4A8A47),
    ('槽位 3（原「洲际弹道导弹」）', 0x4E0C68, 10, 'GUI_BOMBER', 0x4A8AFC),
    ('槽位 4（原「英雄登场」）', 0x4E0CC8, 11, 'GUI_POWERFUL', 0x4A8C01),
]
COLOR_IMM_OFF = 6

STUB_BASE = 0x5C7B00
STUB_STRIDE = 0x60
TABLE_BASE = 0x5C7E00
TABLE_STRIDE = 0x60
NAME_SIZE = 16
PER_STYLE = 6
STYLE_NAME = {1: '原版1 棕·野生黄蜂', 2: '原版2 黄·攻击机',
              3: '原版3 橙·洲际弹道导弹', 4: '原版4 紫·英雄登场'}
CALL_SITES = {1: [0x4A8971], 2: [0x4A89F8], 3: [0x4A8AAD],
              4: [0x4A8B62, 0x4A8B72, 0x4A8B82, 0x4A8B92, 0x4A8BA2, 0x4A8BB2]}
STUB_HEX = {
    1: '53565789c689cfe8749ce3ff84c075278b0685c07425bb007e5c00803b00741b89c289d98a023a01'
       '750884c074094241ebf283c310ebe4b001eb0231c05f5e5bc3',
    2: '53565789c689cfe8149ce3ff84c075278b0685c07425bb607e5c00803b00741b89c289d98a023a01'
       '750884c074094241ebf283c310ebe4b001eb0231c05f5e5bc3',
    3: '53565789c689cfe8b49be3ff84c075278b0685c07425bbc07e5c00803b00741b89c289d98a023a01'
       '750884c074094241ebf283c310ebe4b001eb0231c05f5e5bc3',
    4: '53565789c689cfe8549be3ff84c075278b0685c07425bb207f5c00803b00741b89c289d98a023a01'
       '750884c074094241ebf283c310ebe4b001eb0231c05f5e5bc3',
}

# ---- 自定义风格（乙）
HEAD_PATCH = 0x4A8964
STYLE_CODE = 0x5C9000
STYLE_KEYS = 0x5C8400
CUSTOM_LIST = 0x5C8000
LIST_ENTRY = 20
LIST_MAX = 24
TMP = 0x5C8F80
STYLE_STUB = 0x5C8800
NB = 8
CUSTOM_STYLE_NAME = {i + 1: '自定%d' % (i + 1) for i in range(NB)}
KEY_NAME = ['CUSTOM_AURA_%d' % (i + 1) for i in range(NB)]
STUB_HEX2 = ('608d87dc0300008b3085f6743ebb00805c00803b00743489f789d98a073a01750884c07409'
             '4741ebf283c314ebe40fb64b10c1e10881c100905c00890d808f5c006183c404ff25808f5c00'
             '618db7dc030000c3')
COPY_HEX = [
    'd9055ceb4c006800845c008d74244cd99fa4040000e8c680e3ff83ec088bde8bc489642424e886cbe7ff8b87b4050000e88bf1e8ff8bcee81481e3ff8b1d8c395400c787a804000000000000e86fd3ecff84c00f8519fcedff68340c4e008d742420e87980e3ffc784248004000000000000e9b6fbedffb9',
    'd9055ceb4c006820845c008d74244cd99fa4040000e8c67fe3ff83ec088bde8bc489642424e886cae7ff8b87b4050000e88bf0e8ff8bcee81480e3ff8b1d8c395400c787a804000000000000e86fd2ecff84c00f8519fbedff68340c4e008d742420e8797fe3ffc784248004000000000000e9b6faedffb9',
    'd9055ceb4c006840845c008d74244cd99fa4040000e8c67ee3ff83ec088bde8bc489642424e886c9e7ff8b87b4050000e88befe8ff8bcee8147fe3ff8b1d8c395400c787a804000000000000e86fd1ecff84c00f8519faedff68340c4e008d742420e8797ee3ffc784248004000000000000e9b6f9edffb9',
    'd9055ceb4c006860845c008d74244cd99fa4040000e8c67de3ff83ec088bde8bc489642424e886c8e7ff8b87b4050000e88beee8ff8bcee8147ee3ff8b1d8c395400c787a804000000000000e86fd0ecff84c00f8519f9edff68340c4e008d742420e8797de3ffc784248004000000000000e9b6f8edffb9',
    'd9055ceb4c006880845c008d74244cd99fa4040000e8c67ce3ff83ec088bde8bc489642424e886c7e7ff8b87b4050000e88bede8ff8bcee8147de3ff8b1d8c395400c787a804000000000000e86fcfecff84c00f8519f8edff68340c4e008d742420e8797ce3ffc784248004000000000000e9b6f7edffb9',
    'd9055ceb4c0068a0845c008d74244cd99fa4040000e8c67be3ff83ec088bde8bc489642424e886c6e7ff8b87b4050000e88bece8ff8bcee8147ce3ff8b1d8c395400c787a804000000000000e86fceecff84c00f8519f7edff68340c4e008d742420e8797be3ffc784248004000000000000e9b6f6edffb9',
    'd9055ceb4c0068c0845c008d74244cd99fa4040000e8c67ae3ff83ec088bde8bc489642424e886c5e7ff8b87b4050000e88bebe8ff8bcee8147be3ff8b1d8c395400c787a804000000000000e86fcdecff84c00f8519f6edff68340c4e008d742420e8797ae3ffc784248004000000000000e9b6f5edffb9',
    'd9055ceb4c0068e0845c008d74244cd99fa4040000e8c679e3ff83ec088bde8bc489642424e886c4e7ff8b87b4050000e88beae8ff8bcee8147ae3ff8b1d8c395400c787a804000000000000e86fccecff84c00f8519f5edff68340c4e008d742420e87979e3ffc784248004000000000000e9b6f4edffb9',
]
COPY_LEN = 120
COPY_COLOR_IMM = 0x4A89BC - 0x4A897A + 6


def _va2off(exe, va):
    try:
        pe = pefile.PE(exe, fast_load=True)
    except Exception:
        return None
    base = pe.OPTIONAL_HEADER.ImageBase
    for sec in pe.sections:
        sv = base + sec.VirtualAddress
        if sv <= va < sv + sec.SizeOfRawData:
            return sec.PointerToRawData + (va - sv)
    return None


def is_installed(exe):
    o = _va2off(exe, HEAD_PATCH)
    if o is None:
        return False
    with open(exe, 'rb') as f:
        f.seek(o)
        head = f.read(5)
    if not head or head[0] != 0xE8:
        return False
    rel = struct.unpack_from('<i', head, 1)[0]
    return (HEAD_PATCH + 5 + rel) & 0xFFFFFFFF == STYLE_STUB


def _read(exe):
    with open(exe, 'rb') as f:
        return bytearray(f.read())


def _write(exe, data):
    with open(exe, 'r+b') as f:
        f.seek(0)
        f.write(bytes(data))
        f.truncate(len(data))


def styles_missing(exe):
    """返回缺少/损坏代码块的自定义风格编号列表（1 基）。"""
    data = _read(exe)
    miss = []
    for i in range(NB):
        o = _va2off(exe, STYLE_CODE + i * 0x100)
        if o is None:
            miss.append(i + 1)
            continue
        blob = bytes.fromhex(COPY_HEX[i])
        cur = data[o:o + len(blob)]
        bad = False
        for j in range(len(blob)):
            if cur[j] != blob[j] and not (COPY_COLOR_IMM <= j < COPY_COLOR_IMM + 4):
                bad = True
                break
        if bad:
            miss.append(i + 1)
    return miss


def install_style_ext(exe, backup_dir=None):
    """幂等安装：缺哪块补哪块（旧版本只装了 4 个风格的，升级后也不会崩）。"""
    miss = styles_missing(exe)
    if is_installed(exe) and not miss:
        return False
    colors_before = read_styles(exe)      # 先记下用户颜色，补代码块后要写回
    data = _read(exe)
    if backup_dir:
        os.makedirs(backup_dir, exist_ok=True)
        shutil.copy2(exe, os.path.join(
            backup_dir, '%s.%s.bak' % (os.path.basename(exe),
                                       time.strftime('%Y%m%d_%H%M%S'))))
    o = _va2off(exe, STYLE_STUB)
    data[o:o + len(bytes.fromhex(STUB_HEX2))] = bytes.fromhex(STUB_HEX2)
    for i in range(NB):
        at = STYLE_CODE + i * 0x100
        blob = bytes.fromhex(COPY_HEX[i])
        o = _va2off(exe, at)
        data[o:o + COPY_LEN] = blob
    o = _va2off(exe, STYLE_KEYS)
    data[o:o + NB * 32] = b''.join(k.encode().ljust(32, b'\x00') for k in KEY_NAME)
    if not is_installed(exe):
        # 只有首次安装才清空「单位→风格」列表；修复时不能动用户数据
        o = _va2off(exe, CUSTOM_LIST)
        data[o:o + LIST_ENTRY * LIST_MAX] = b'\x00' * (LIST_ENTRY * LIST_MAX)
    o = _va2off(exe, TMP)
    data[o:o + 4] = b'\x00' * 4
    o = _va2off(exe, HEAD_PATCH)
    rel = STYLE_STUB - (HEAD_PATCH + 5)
    data[o:o + 6] = b'\xE8' + rel.to_bytes(4, 'little', signed=True) + b'\x90'
    # 把用户原来的颜色写回（补代码块会把颜色字节覆盖成 0）
    for i, color in enumerate(colors_before):
        at = STYLE_CODE + i * 0x100 + COPY_COLOR_IMM
        oc = _va2off(exe, at)
        if oc is not None:
            struct.pack_into('<I', data, oc, color & 0xFFFFFF)
    _write(exe, data)
    return True


def read_styles(exe):
    """返回 [(文本, 颜色)] * 4"""
    out = []
    for i in range(NB):
        at = STYLE_CODE + i * 0x100 + COPY_COLOR_IMM
        o = _va2off(exe, at)
        color = 0
        if o is not None:
            data = _read(exe)
            color = struct.unpack_from('<I', data, o)[0]
        out.append(color)
    return out


def write_styles(exe, colors, texts, backup=None):
    data = _read(exe)
    for i, color in enumerate(colors[:NB]):
        at = STYLE_CODE + i * 0x100 + COPY_COLOR_IMM
        o = _va2off(exe, at)
        struct.pack_into('<I', data, o, color & 0xFFFFFF)
    _write(exe, data)


def read_custom_units(exe):
    out = []
    data = _read(exe)
    for i in range(LIST_MAX):
        o = _va2off(exe, CUSTOM_LIST + i * LIST_ENTRY)
        if o is None:
            break
        name = data[o:o + NAME_SIZE].split(b'\x00')[0]
        if not name:
            break
        out.append((name.decode('latin-1', 'replace'), data[o + NAME_SIZE] + 1))
    return out


def write_custom_units(exe, entries, backup_dir=None):
    if not is_installed(exe):
        raise ValueError('主程序还没安装自定义风格扩展')
    if backup_dir:
        os.makedirs(backup_dir, exist_ok=True)
        shutil.copy2(exe, os.path.join(
            backup_dir, '%s.%s.bak' % (os.path.basename(exe),
                                       time.strftime('%Y%m%d_%H%M%S'))))
    data = _read(exe)
    blob = bytearray(LIST_ENTRY * LIST_MAX)
    for i, (name, style) in enumerate(entries[:LIST_MAX]):
        raw = name.encode('latin-1')[:NAME_SIZE - 1]
        raw = raw + b'\x00' * (NAME_SIZE - len(raw))
        off = i * LIST_ENTRY
        blob[off:off + NAME_SIZE] = raw
        blob[off + NAME_SIZE] = max(0, min(NB - 1, style - 1))
    o = _va2off(exe, CUSTOM_LIST)
    data[o:o + len(blob)] = bytes(blob)
    _write(exe, data)


def read_entries(exe):
    if not is_installed(exe):
        return []
    out = []
    data = _read(exe)
    for style in range(1, 5):
        base = TABLE_BASE + (style - 1) * TABLE_STRIDE
        for i in range(PER_STYLE):
            o = _va2off(exe, base + i * NAME_SIZE)
            if o is None:
                continue
            raw = data[o:o + NAME_SIZE].split(b'\x00')[0]
            if raw:
                out.append((raw.decode('latin-1', 'replace'), style))
    return out


def write_entries(exe, entries, backup_dir=None):
    """写原版 4 风格的单位表（每项 16 字节名字）。"""
    if backup_dir:
        os.makedirs(backup_dir, exist_ok=True)
        shutil.copy2(exe, os.path.join(
            backup_dir, '%s.%s.bak' % (os.path.basename(exe),
                                       time.strftime('%Y%m%d_%H%M%S'))))
    data = _read(exe)
    blob = bytearray(TABLE_STRIDE * 4)
    counters = {1: 0, 2: 0, 3: 0, 4: 0}
    for name, style in entries:
        i = counters.get(style, 0)
        if i >= PER_STYLE:
            continue
        raw = name.encode('latin-1')[:NAME_SIZE - 1]
        raw = raw + b'\x00' * (NAME_SIZE - len(raw))
        off = (style - 1) * TABLE_STRIDE + i * NAME_SIZE
        blob[off:off + NAME_SIZE] = raw
        counters[style] = i + 1
    o = _va2off(exe, TABLE_BASE)
    data[o:o + len(blob)] = bytes(blob)
    _write(exe, data)

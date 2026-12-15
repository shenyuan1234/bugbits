#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BugBits 文本编解码库
--------------------
lang4.vln 编码规则（逆向结果，已被字节级往返验证）：

  * ASCII (<0x80)           -> 原样 1 字节
  * 字形号 gid 0x80..0xFE   -> 1 字节
  * 字形号 gid >= 0xFF      -> 0xFF, 0x81+((gid-128)>>7), 0x80+((gid-128)&0x7F)

字形号来自 lang4_chars.vsc（Unicode 码点 -> gid）。
"""
import os
import re
import time
import shutil


class TextCodec:
    def __init__(self, chars_path):
        self.chars_path = chars_path
        self.g2u = {}
        self.u2g = {}
        self._load()

    def _load(self):
        with open(self.chars_path, 'r', encoding='latin-1') as f:
            for line in f:
                t = line.split()
                if len(t) == 3 and t[0] == 'char':
                    cp = int(t[1], 16)
                    gid = int(t[2])
                    self.g2u[gid] = cp
                    self.u2g[cp] = gid

    # ---------- 解码 ----------
    def decode(self, data: bytes) -> str:
        out = []
        i = 0
        n = len(data)
        while i < n:
            c = data[i]
            if c == 0xFF and i + 2 < n:
                b1, b2 = data[i + 1], data[i + 2]
                gid = 128 + (b1 - 0x81) * 128 + (b2 - 0x80)
                i += 3
                cp = self.g2u.get(gid)
                out.append(chr(cp) if cp else '\uFFFD')
            elif c >= 0x80:
                i += 1
                cp = self.g2u.get(c)
                out.append(chr(cp) if cp else '\uFFFD')
            else:
                i += 1
                out.append(chr(c))
        return ''.join(out)

    # ---------- 编码 ----------
    def missing_chars(self, text: str):
        bad = []
        for ch in text:
            cp = ord(ch)
            if cp < 0x80:
                continue
            if cp not in self.u2g:
                if ch not in bad:
                    bad.append(ch)
        return bad

    def unsafe_chars(self, text: str):
        """返回不能安全往返的字符：
        * 没映射；
        * 映射到 gid < 0x80（那一段被 ASCII 字面量占用，解码会变成控制字符）；
        * gid 回读出来是别的字（表里有冲突）。
        """
        bad = []
        for ch in text:
            cp = ord(ch)
            if cp < 0x80:
                continue
            gid = self.u2g.get(cp)
            if gid is None or gid < 0x80 or self.g2u.get(gid) != cp:
                if ch not in bad:
                    bad.append(ch)
        return bad

    def encode(self, text: str) -> bytes:
        out = bytearray()
        for ch in text:
            cp = ord(ch)
            if cp < 0x80:
                out.append(cp)
                continue
            gid = self.u2g.get(cp)
            if gid is None:
                raise ValueError('字库中没有这个字符：%s (U+%04X)' % (ch, cp))
            if gid <= 0xFE:
                out.append(gid)
            else:
                idx = gid - 128
                out += bytes((0xFF, 0x81 + (idx >> 7), 0x80 + (idx & 0x7F)))
        return bytes(out)


class VlnFile:
    """lang4.vln：一串 (key, value) 对，key 与 value 均以 \\0 结尾。"""

    def __init__(self, path, codec: TextCodec):
        self.path = path
        self.codec = codec
        self.pairs = []      # [(key:str, raw:bytes)]
        self.tail = b''
        self.load()

    def load(self):
        with open(self.path, 'rb') as f:
            b = f.read()
        pairs = []
        i = 0
        n = len(b)
        while i < n:
            e = b.find(b'\x00', i)
            if e < 0:
                break
            key = b[i:e].decode('latin-1')
            if not key:
                break
            vstart = e + 1
            ve = b.find(b'\x00', vstart)
            if ve < 0:
                break
            pairs.append((key, b[vstart:ve]))
            i = ve + 1
        self.pairs = pairs
        self.tail = b[i:]
        self._orig = b

    def get(self, key, default=''):
        for k, v in self.pairs:
            if k == key:
                return self.codec.decode(v)
        return default

    def set(self, key, text):
        raw = self.codec.encode(text)
        for i, (k, v) in enumerate(self.pairs):
            if k == key:
                self.pairs[i] = (k, raw)
                return True
        self.pairs.append((key, raw))
        return False

    def to_bytes(self):
        out = bytearray()
        for k, v in self.pairs:
            out += k.encode('latin-1') + b'\x00' + v + b'\x00'
        out += self.tail
        return bytes(out)

    def changed(self):
        return self.to_bytes() != self._orig


def default_game_dir():
    for p in (r'E:\bubinst\BugBits魔改版v1.06',
              r'D:\bubinst\BugBits魔改版v1.06',
              r'C:\bubinst\BugBits魔改版v1.06'):
        if os.path.isdir(os.path.join(p, 'data', 'scripts')):
            return p
    return ''


def vln_path(game_dir):
    return os.path.join(game_dir, 'data', 'scripts', 'lang4.vln')


def chars_path(game_dir):
    return os.path.join(game_dir, 'data', 'scripts', 'lang4_chars.vsc')


def backup_dir(game_dir):
    return os.path.join(game_dir, '_备份')


def make_backup(path, tag='lang4'):
    bdir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(path))), '_备份')
    os.makedirs(bdir, exist_ok=True)
    name = '%s.%s.bak' % (tag, time.strftime('%Y%m%d_%H%M%S'))
    dst = os.path.join(bdir, name)
    shutil.copy2(path, dst)
    return dst


def list_backups(game_dir, tag='lang4'):
    bdir = backup_dir(game_dir)
    if not os.path.isdir(bdir):
        return []
    items = [f for f in os.listdir(bdir) if f.startswith(tag + '.') and f.endswith('.bak')]
    items.sort(reverse=True)
    return [os.path.join(bdir, f) for f in items]


def write_atomic(path, data: bytes):
    tmp = path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(data)
    os.replace(tmp, path)


def char_report(codec: TextCodec, text: str):
    """返回 (总字符数, 缺字列表, 编码后字节数/None)"""
    bad = codec.missing_chars(text)
    try:
        size = len(codec.encode(text))
    except Exception:
        size = None
    return len(text), bad, size

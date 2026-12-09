# -*- coding: utf-8 -*-
"""BugBits 字库扩展库（黑体版）

CN 字体图集：横向固定 32 列，格子边长 = 图集宽/32，行数 = 图集高/格子边长。
重建后为 2048×4096（64 行）= 2048 个字形槽；lowres 为 1024×2048。
字形风格与游戏原生一致：白色填充 + 黑色描边 + 柔和外缘（见 core/fontbuild.py）。
"""
import os
import shutil
import time

import numpy as np
from PIL import Image

from . import vtx
from .fontbuild import ATLASES, GRID_COLS, VFM_ENTRY, render_glyph

FONT_FILES = ATLASES          # [(名字, 格子像素)]


def _vfm_path(game_dir, name):
    return os.path.join(game_dir, 'data', 'fontmetrics', name + '.vfm')


class FontSet(object):
    def __init__(self, game_dir):
        self.game_dir = game_dir
        self.tex_dir = os.path.join(game_dir, 'data', 'textures', 'fonts')
        self.chars_path = os.path.join(game_dir, 'data', 'scripts', 'lang4_chars.vsc')
        self._cache = {}
        self._cap = None

    # ---------- 字库映射 ----------
    def read_map(self):
        g2u, u2g = {}, {}
        for ln in open(self.chars_path, 'r', encoding='latin-1'):
            t = ln.split()
            if len(t) == 3 and t[0] == 'char':
                cp = int(t[1], 16)
                gid = int(t[2])
                g2u[gid] = cp
                u2g[cp] = gid
        return g2u, u2g

    # ---------- 容量 ----------
    def capacity(self):
        """返回 (格子边长, 行数, 总槽位数)。按 4 张 CN 图集里最大的算。"""
        if self._cap is not None:
            return self._cap
        cell, rows = 64, 0
        for name, c in FONT_FILES:
            p = os.path.join(self.tex_dir, name + '.vtx')
            if not os.path.isfile(p):
                continue
            v = vtx.Vtx.load(p)
            r = v.height // c
            if r > rows:
                rows, cell = r, c
        self._cap = (cell, rows, rows * GRID_COLS)
        return self._cap

    # ---------- 图集读写 ----------
    def _load(self, name):
        if name in self._cache:
            return self._cache[name]
        p = os.path.join(self.tex_dir, name + '.vtx')
        v = vtx.Vtx.load(p)
        self._cache[name] = (p, v, np.array(v.image))
        return self._cache[name]

    def cell_slice(self, arr, gid, cell):
        c = gid % GRID_COLS
        r = gid // GRID_COLS
        return arr[r * cell:(r + 1) * cell, c * cell:(c + 1) * cell]

    def cell_blank(self, name, gid, cell):
        p, v, arr = self._load(name)
        return int(self.cell_slice(arr, gid, cell)[:, :, 3].max()) <= 8

    # ---------- 空闲槽 ----------
    def free_slots(self):
        g2u, u2g = self.read_map()
        _cell, _rows, cap = self.capacity()
        hires = [f for f in FONT_FILES if f[1] == 64]
        free = []
        # 0x20~0x7F 这一段被 ASCII 字面量占用，不能分给汉字
        for gid in range(128, cap):
            if gid in g2u:
                continue
            if all(self.cell_blank(name, gid, cell) for name, cell in hires):
                free.append(gid)
        return free

    # ---------- 添加字符 ----------
    def add_chars(self, chars):
        """返回 {char: gid}；已存在的直接复用。"""
        g2u, u2g = self.read_map()
        free = self.free_slots()
        added = {}
        for ch in chars:
            cp = ord(ch)
            gid = u2g.get(cp)
            if gid is not None and gid >= 128 and g2u.get(gid) == cp:
                added[ch] = gid
                continue
            if cp < 0x20:
                continue
            if not free:
                raise RuntimeError('字库空闲槽已用完（共 %d 个槽位）' % self.capacity()[2])
            gid = free.pop(0)
            for name, cell in FONT_FILES:
                p, v, arr = self._load(name)
                g = render_glyph(ch, cell)
                sl = self.cell_slice(arr, gid, cell)
                sl[:, :, :] = g
            added[ch] = gid
            g2u[gid] = cp
            u2g[cp] = gid
        return added

    def flush(self, backup=True):
        """把缓存中的图集写回磁盘（并备份一次）。"""
        bdir = None
        if backup:
            bdir = os.path.join(self.game_dir, '_backup',
                                'font_' + time.strftime('%Y%m%d_%H%M%S'))
            os.makedirs(bdir, exist_ok=True)
            for name, _ in FONT_FILES:
                src = os.path.join(self.tex_dir, name + '.vtx')
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(bdir, name + '.vtx'))
            shutil.copy2(self.chars_path, os.path.join(bdir, 'lang4_chars.vsc'))
        for name, (p, v, arr) in self._cache.items():
            v.image = Image.fromarray(arr, 'RGBA')
            v.save(p)
            self._ensure_vfm(name)
        return bdir

    def _ensure_vfm(self, name):
        """保证 .vfm 覆盖到图集容量（每个 gid 8 字节）。"""
        (p, v, arr) = self._cache[name]
        cell = v.width // GRID_COLS
        rows = v.height // cell
        fpath = _vfm_path(self.game_dir, name)
        data = open(fpath, 'rb').read() if os.path.isfile(fpath) else b''
        need = rows * GRID_COLS * 8
        if len(data) < need:
            import struct
            pad = struct.pack('<4H', *VFM_ENTRY) * ((need - len(data)) // 8)
            with open(fpath, 'wb') as f:
                f.write(data + pad)

    def append_map(self, added):
        """把新增映射追加到 lang4_chars.vsc。"""
        g2u, u2g = self.read_map()
        lines = []
        for ch, gid in added.items():
            cp = ord(ch)
            if u2g.get(cp) == gid:
                continue
            lines.append('char %04X %d' % (cp, gid))
        if not lines:
            return
        with open(self.chars_path, 'ab') as f:
            for ln in lines:
                f.write((ln + '\r\n').encode('latin-1'))

    # ---------- 回收 ----------
    def reclaimable(self, used_chars):
        """已映射、但文本里从未出现的字符数（这些字形可以回收）。"""
        g2u, _u2g = self.read_map()
        return [g for g, cp in g2u.items()
                if cp >= 0x80 and chr(cp) not in used_chars]

    def recycle(self, used_chars, backup=True):
        """回收未被使用的字形：删掉 lang4_chars 映射并清空 4 张图集里的格子。

        返回 (回收的 gid 列表, 现在的空闲槽数)。
        """
        gids = set(self.reclaimable(used_chars))
        if not gids:
            return [], len(self.free_slots())
        # 备份
        if backup:
            bdir = os.path.join(self.game_dir, '_backup',
                                'font_recycle_' + time.strftime('%Y%m%d_%H%M%S'))
            os.makedirs(bdir, exist_ok=True)
            shutil.copy2(self.chars_path, os.path.join(bdir, 'lang4_chars.vsc'))
            for name, _ in FONT_FILES:
                src = os.path.join(self.tex_dir, name + '.vtx')
                if os.path.exists(src):
                    shutil.copy2(src, os.path.join(bdir, name + '.vtx'))
        # 重写映射表
        keep = []
        for ln in open(self.chars_path, 'r', encoding='latin-1'):
            t = ln.split()
            if len(t) == 3 and t[0] == 'char':
                gid = int(t[2])
                if gid in gids:
                    continue
            keep.append(ln.rstrip('\r\n'))
        with open(self.chars_path, 'wb') as f:
            for ln in keep:
                f.write((ln + '\r\n').encode('latin-1'))
        # 清空图集格子
        for name, cell in FONT_FILES:
            p, v, arr = self._load(name)
            for gid in gids:
                if gid // GRID_COLS >= v.height // cell:
                    continue
                sl = self.cell_slice(arr, gid, cell)
                sl[:, :, :] = 0
        self.flush(backup=False)
        return sorted(gids), len(self.free_slots())


def collect_used_chars(paths):
    """统计所有文本/脚本里出现的字符及次数。"""
    import collections
    from .lang import TextCodec, VlnFile
    cnt = collections.Counter()
    try:
        vln = VlnFile(paths.lang_vln, TextCodec(paths.lang_chars))
        for k, _ in vln.pairs:
            cnt.update(vln.get(k) or '')
    except Exception:
        pass
    for sub in ('bugs', 'buginfos', 'levels'):
        d = os.path.join(getattr(paths, sub, ''), '')
        if not os.path.isdir(d):
            continue
        for fn in os.listdir(d):
            if not fn.lower().endswith('.vsc'):
                continue
            try:
                with open(os.path.join(d, fn), 'r', encoding='latin-1') as f:
                    cnt.update(f.read())
            except OSError:
                pass
    return cnt


def make_room(paths, need, backup=True):
    """字库满时，回收「用得最少」的字形来腾位置。返回被回收的字列表。"""
    fs = FontSet(paths.root)
    free = fs.free_slots()
    if len(free) >= need:
        return []
    cnt = collect_used_chars(paths)
    g2u, _u2g = fs.read_map()
    # 候选：已映射的汉字，按使用次数升序（最少用的先回收）
    cands = []
    for gid, cp in g2u.items():
        if cp < 0x80:
            continue
        ch = chr(cp)
        cands.append((cnt.get(ch, 0), gid, ch))
    cands.sort()
    need_drop = need - len(free)
    drop = cands[:need_drop]
    if len(drop) < need_drop:
        raise RuntimeError('字库已无可用字形')
    drop_chars = set(ch for _n, _g, ch in drop)
    used = set(cnt.keys())
    keep = used - drop_chars
    fs.recycle(keep, backup=backup)
    # 回收后把被丢弃的字从映射里去掉，避免再被当成已有
    return sorted(drop_chars)

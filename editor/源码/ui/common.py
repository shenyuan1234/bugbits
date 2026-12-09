# -*- coding: utf-8 -*-
"""页面共用的小工具：语言缓存、保存流程、单位显示名、贴图查找。"""
import os

import numpy as np

from core import vscdoc, vtx
from core.lang import TextCodec, VlnFile

_LANG_CACHE = {}
_TEX_INDEX = {}
_TEX_CACHE = {}


def tex_index(paths):
    """{相对路径小写: 全路径}，建立一个贴图名索引（按 textures 目录缓存）。"""
    root = paths.textures
    idx = _TEX_INDEX.get(root)
    if idx is not None:
        return idx
    idx = {}
    for dp, _dn, fns in os.walk(root):
        for fn in fns:
            if not fn.lower().endswith('.vtx'):
                continue
            full = os.path.join(dp, fn)
            rel = os.path.relpath(full, root).replace('\\', '/')
            idx[rel.lower()] = full
            idx.setdefault(os.path.basename(rel).lower(), full)
    _TEX_INDEX[root] = idx
    return idx


def find_texture(paths, name):
    """把模型里记录的贴图名解析成 vtx 路径；找不到返回 ''。"""
    if not name or paths is None:
        return ''
    direct = os.path.join(paths.textures,
                          name.replace('/', os.sep) + '.vtx')
    if os.path.isfile(direct):
        return direct
    idx = tex_index(paths)
    hit = idx.get((name + '.vtx').lower())
    if hit:
        return hit
    return idx.get(os.path.basename(name).lower() + '.vtx', '')


def load_tex_arrays(paths, names):
    """{贴图名: HxWx4 uint8}；找不到的跳过。按路径缓存，避免反复解码。"""
    out = {}
    for n in names:
        if not n:
            continue
        src = find_texture(paths, n)
        if not src:
            continue
        arr = _TEX_CACHE.get(src)
        if arr is None:
            try:
                arr = np.array(vtx.Vtx.load(src).image.convert('RGBA'))
            except Exception:
                arr = None
            _TEX_CACHE[src] = arr
        if arr is not None:
            out[n] = arr
    return out



def get_lang(paths):
    """返回 (codec, vln)；失败返回 (None, None)。"""
    if paths is None:
        return None, None
    key = paths.lang_vln
    if key in _LANG_CACHE:
        return _LANG_CACHE[key]
    try:
        codec = TextCodec(paths.lang_chars)
        vln = VlnFile(paths.lang_vln, codec)
        _LANG_CACHE[key] = (codec, vln)
    except Exception:
        _LANG_CACHE[key] = (None, None)
    return _LANG_CACHE[key]


def clear_lang_cache():
    _LANG_CACHE.clear()


def lang_text(paths, key, default=''):
    codec, vln = get_lang(paths)
    if vln is None or not key:
        return default
    t = vln.get(key, '')
    return t or default


def load_doc(path):
    return vscdoc.VscDoc.load(path)


def apply_values(doc, values):
    """把 {key: new_value} 写进文档，返回实际改动数。"""
    n = 0
    for k, v in values.items():
        hits = doc.find(k)
        if hits:
            if hits[0].value != str(v):
                doc.set(k, v)
                n += 1
        else:
            if str(v) != '':
                doc.add_sp(k, v)
                n += 1
    return n


def save_doc(doc, backup, tag=None):
    bak = backup.write(doc.path, doc.to_bytes(), make_backup=True)
    return bak


def fmt_num(v, default=0.0):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return default
    if abs(f - round(f)) < 1e-9 and abs(f) < 1e15:
        return str(int(round(f)))
    return ('%.4f' % f).rstrip('0').rstrip('.')


def bug_titles(paths, ids):
    """{bug_id: 中文名}（来自 buginfos 的 NameText + lang4.vln）。"""
    out = {}
    d = paths.buginfos
    for bid in ids:
        p = os.path.join(d, bid + '.vsc')
        name = ''
        if os.path.isfile(p):
            doc = vscdoc.VscDoc.load(p)
            name = lang_text(paths, (doc.get('NameText', '') or '').strip(), '')
        out[bid] = name or bid
    return out


def pretty(text, maxlen=70):
    t = (text or '').replace('\r', ' ').replace('\n', ' ')
    return t if len(t) <= maxlen else t[:maxlen - 1] + '…'

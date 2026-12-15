# -*- coding: utf-8 -*-
"""v3d 与 OBJ 互转（编辑器内置）

特性：
  * 流式解析 OBJ（支持超大文件）
  * 自动减面：顶点聚类，把几十万面的模型压到游戏能用的规模
  * safe 模式沿用模板容量，文件结构字节级不变
  * expand 模式可任意增减顶点/索引（实验性）
"""
import os
import struct

import numpy as np

from core import v3d as V3D

#: 引擎索引是 u16，单网格顶点不能超过 65536
MAX_VERTS = 65535


# ---------------------------------------------------------------- v3d 结构
def read_v3d(path):
    data = open(path, 'rb').read()
    return data, V3D.V3D.load(path)


def mesh_span(data, mesh):
    m2 = mesh.voff - 76
    start = m2 - 4 - len(mesh.name)
    g = mesh.groups[-1]
    ts = g.ioff + g.ic * 2
    te = data.find(b'\x00', ts) + 1
    return start, m2, ts, te


def build_mesh_obj(name, vc, verts, groups, tex_name, matrix64=None,
                   sub=None, tex_pad=0):
    """verts: (vc,8) float32 数组 [pos3, nrm3, uv2]，或 (pos,nrm,uv) 序列。"""
    name_b = name.encode('latin-1', 'replace')
    out = bytearray()
    out += struct.pack('<I', len(name_b)) + name_b
    out += matrix64 if matrix64 else struct.pack(
        '<16f', 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1)
    out += struct.pack('<i', -1)
    sub = sub if sub is not None else len(groups)
    out += struct.pack('<I', sub)
    out += struct.pack('<I', vc)

    if isinstance(verts, np.ndarray) and verts.ndim == 2 and verts.shape[1] == 8:
        arr = np.zeros((vc, 8), dtype='f4')
        n = min(vc, len(verts))
        arr[:n] = verts[:n]
        if vc > n:
            arr[n:] = verts[0]
    else:
        arr = np.zeros((vc, 8), dtype='f4')
        n = min(vc, len(verts))
        for i in range(n):
            p_, n_, t_ = verts[i]
            arr[i, 0:3] = p_
            arr[i, 3:6] = n_
            arr[i, 6:8] = t_
        if vc > n and n:
            arr[n:] = arr[0]

    # 引擎顶点 36 字节：pos(3f) + nrm(3f) + color(u32) + uv(2f)
    head = np.zeros((vc, 36), dtype=np.uint8)
    head[:, 0:12] = arr[:, 0:3].view(np.uint8).reshape(vc, 12)
    head[:, 12:24] = arr[:, 3:6].view(np.uint8).reshape(vc, 12)
    head[:, 24:28] = np.frombuffer(struct.pack('<I', 0xFFFFFFFF) * vc,
                                   dtype=np.uint8).reshape(vc, 4)
    head[:, 28:36] = arr[:, 6:8].view(np.uint8).reshape(vc, 8)
    out += head.tobytes()

    out += struct.pack('<I', sub)
    for idx in groups:
        idx = np.asarray(idx, dtype='<u2')
        out += struct.pack('<I', len(idx))
        out += idx.tobytes()

    tb = tex_name.encode('latin-1', 'replace')
    if tex_pad and len(tb) + 1 < tex_pad:
        tb = tb + b'\x00' * (tex_pad - len(tb) - 1)
    out += tb + b'\x00'
    return bytes(out)


def info(path):
    data, m = read_v3d(path)
    rows = []
    for mesh in m.meshes:
        g = mesh.groups[-1]
        ts = g.ioff + g.ic * 2
        te = data.find(b'\x00', ts) + 1
        rows.append({
            'name': mesh.name,
            'verts': mesh.vc,
            'indices': sum(len(x.idx) for x in mesh.groups),
            'sub': mesh.sub,
            'tex': data[ts:te - 1].decode('latin-1', 'replace'),
        })
    return rows, len(m.bones), struct.unpack_from('<I', data, 0)[0], len(data)


# ---------------------------------------------------------------- OBJ 解析
def scan_obj(path):
    """快速统计（不建对象），用于超大文件预警。"""
    nv = nvt = nf = 0
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            c = line[:2]
            if c == 'v ':
                nv += 1
            elif c == 'vt':
                nvt += 1
            elif c == 'f ':
                nf += 1
    return nv, nvt, nf


def _parse_idx(tok, count):
    i = int(tok)
    return i - 1 if i > 0 else count + i


def load_obj_arrays(path):
    """返回 (P(N,3), T(M,2), F(K,3), FT(K,3), texname)。"""
    pos, uv = [], []
    fv, ft = [], []
    texname = None
    base = os.path.dirname(path)
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if not line:
                continue
            c = line[:2]
            if c == 'v ':
                p = line.split()
                pos.append((float(p[1]), float(p[2]), float(p[3])))
            elif c == 'vt':
                p = line.split()
                uv.append((float(p[1]), float(p[2]) if len(p) > 2 else 0.0))
            elif c == 'f ':
                parts = line.split()[1:]
                poly = []
                for tok in parts:
                    s = tok.split('/')
                    vi = _parse_idx(s[0], len(pos))
                    ti = _parse_idx(s[1], len(uv)) if len(s) > 1 and s[1] else -1
                    poly.append((vi, ti))
                for k in range(1, len(poly) - 1):
                    (a, ta), (b, tb), (c2, tc) = poly[0], poly[k], poly[k + 1]
                    fv.append((a, b, c2))
                    ft.append((ta, tb, tc))
    if not fv:
        raise ValueError('OBJ 里没有任何面（f）')

    P = np.array(pos, dtype='f4') if pos else np.zeros((0, 3), 'f4')
    T = np.array(uv, dtype='f4') if uv else np.zeros((0, 2), 'f4')
    F = np.array(fv, dtype='i4')
    FT = np.array(ft, dtype='i4')

    # mtllib 里的贴图名
    try:
        for line in open(path, encoding='utf-8', errors='replace'):
            if line.startswith('mtllib'):
                mtl = os.path.join(base, line.split(None, 1)[1].strip())
                for ml in open(mtl, encoding='utf-8', errors='replace'):
                    if ml.strip().startswith('map_Kd'):
                        name = os.path.basename(ml.split(None, 1)[1].strip())
                        texname = os.path.splitext(name)[0]
                        break
                break
    except Exception:
        pass
    return P, T, F, FT, texname


def _occupied(P, n):
    """按 n×n×n 网格统计占用格子数。"""
    lo = P.min(axis=0)
    hi = P.max(axis=0)
    span = np.maximum(hi - lo, 1e-9)
    q = np.clip(((P - lo) / span * (n - 1e-6)).astype('i8'), 0, n - 1)
    key = (q[:, 0] * n + q[:, 1]) * n + q[:, 2]
    return np.unique(key, return_inverse=True)


def cluster_decimate(P, F, target):
    """顶点聚类减面：返回 (new_P, vid_of_vertex, 网格分辨率)。"""
    lo = P.min(axis=0)
    hi = P.max(axis=0)
    span = np.maximum(hi - lo, 1e-9)

    def encode(n):
        q = np.clip(((P - lo) / span * (n - 1e-6)).astype('i8'), 0, n - 1)
        return (q[:, 0] * n + q[:, 1]) * n + q[:, 2]

    # 二分找「占用格子数最接近 target 且不超过」
    best_n, best_cnt, best_inv = 8, None, None
    lo_n, hi_n = 4, 256
    cache = {}
    for _ in range(8):
        n = (lo_n + hi_n) // 2
        if n in cache:
            break
        uniq, inv = np.unique(encode(n), return_inverse=True)
        cache[n] = (len(uniq), inv)
        cnt = len(uniq)
        if cnt <= target:
            if best_cnt is None or cnt > best_cnt:
                best_n, best_cnt, best_inv = n, cnt, inv
            lo_n = n + 1
        else:
            hi_n = n - 1
        if lo_n > hi_n:
            break
    if best_inv is None:
        n = 4
        uniq, inv = np.unique(encode(n), return_inverse=True)
        best_n, best_cnt, best_inv = n, len(uniq), inv

    cnt = np.bincount(best_inv)
    sums = np.zeros((len(cnt), 3), 'f8')
    for k in range(3):
        sums[:, k] = np.bincount(best_inv, weights=P[:, k].astype('f8'))
    newP = (sums / np.maximum(cnt, 1)[:, None]).astype('f4')
    return newP, best_inv, best_n


def build_normals(P, F):
    n = np.zeros_like(P, dtype='f8')
    a = P[F[:, 0]]
    b = P[F[:, 1]]
    c = P[F[:, 2]]
    fn = np.cross(b - a, c - a)
    ln = np.linalg.norm(fn, axis=1)
    ok = ln > 1e-12
    fn[ok] /= ln[ok][:, None]
    for k in range(3):
        np.add.at(n, F[ok, k], fn[ok])
    ln = np.linalg.norm(n, axis=1)
    bad = ln < 1e-9
    n[bad] = (0, 1, 0)
    ln[bad] = 1
    return (n / ln[:, None]).astype('f4')


def obj_to_mesh(obj_path, target=None, flip_v=True):
    """解析 + 可选减面，返回 (pos, uv, faces, texname)。"""
    P, T, F, FT, texname = load_obj_arrays(obj_path)
    if target and len(P) > target:
        newP, inv, grid = cluster_decimate(P, F, int(target))
        # UV：按角落累加到新顶点
        vi = inv[F.reshape(-1)]
        ti = FT.reshape(-1)
        uvs = np.zeros((len(ti), 2), 'f8')
        good = ti >= 0
        uvs[good] = T[ti[good]]
        cnt = np.bincount(vi, minlength=len(newP))
        s = np.zeros((len(newP), 2), 'f8')
        for k in range(2):
            s[:, k] = np.bincount(vi, weights=uvs[:, k], minlength=len(newP))
        U = (s / np.maximum(cnt, 1)[:, None]).astype('f4')
        nf = vi.reshape(-1, 3)
        keep = (nf[:, 0] != nf[:, 1]) & (nf[:, 1] != nf[:, 2]) & (nf[:, 0] != nf[:, 2])
        nf = nf[keep]
        # 去掉重复面
        key = np.sort(nf, axis=1)
        _, first = np.unique(key, axis=0, return_index=True)
        nf = nf[np.sort(first)]
        P, F = newP, nf.astype('i4')
        UV_of_vertex = U
        info_ = {'decimated': True, 'grid': grid, 'orig_verts': len(inv)}
    else:
        # 未减面：按 (顶点, UV) 去重
        key = np.zeros((F.size, 2), 'i8')
        key[:, 0] = F.reshape(-1)
        key[:, 1] = FT.reshape(-1)
        uniq, first, inv2 = np.unique(key, axis=0, return_index=True,
                                      return_inverse=True)
        F = inv2.reshape(-1, 3).astype('i4')
        P = P[uniq[:, 0]]
        UV_of_vertex = np.zeros((len(uniq), 2), 'f4')
        g = uniq[:, 1] >= 0
        UV_of_vertex[g] = T[uniq[g, 1]]
        info_ = {'decimated': False, 'grid': 0, 'orig_verts': len(P)}

    if flip_v:
        UV_of_vertex[:, 1] = 1.0 - UV_of_vertex[:, 1]
    N = build_normals(P, F)
    verts = np.zeros((len(P), 8), 'f4')
    verts[:, 0:3] = P
    verts[:, 3:6] = N
    verts[:, 6:8] = UV_of_vertex
    info_.update({'verts': len(P), 'tris': len(F), 'texname': texname})
    return verts, F, info_


# ---------------------------------------------------------------- 转换
def donor_capacity(path):
    data, m = read_v3d(path)
    if not m.meshes:
        raise ValueError('模板里没有网格')
    mesh = m.meshes[0]
    return mesh.vc, sum(len(g.idx) for g in mesh.groups)


def obj_to_bytes(obj_path, donor_path, mode='safe', tex=None, fit=True,
                 flip_v=True, target=None):
    data, dm = read_v3d(donor_path)
    if not dm.meshes:
        raise ValueError('模板里没有网格')
    mesh = dm.meshes[0]
    start, m2, ts, te = mesh_span(data, mesh)
    donor_vc = mesh.vc
    donor_ic = sum(len(g.idx) for g in mesh.groups)

    raw = np.frombuffer(data[mesh.voff:mesh.voff + donor_vc * 36],
                        dtype=np.uint8).reshape(donor_vc, 36)
    dv = raw[:, :12].copy().view('f4').reshape(donor_vc, 3)
    dlo, dhi = dv.min(axis=0), dv.max(axis=0)

    verts, faces, info_ = obj_to_mesh(obj_path, target=target, flip_v=flip_v)

    # 缩放到模板包围盒
    if fit:
        lo = verts[:, 0:3].min(axis=0)
        hi = verts[:, 0:3].max(axis=0)
        size = np.maximum(hi - lo, 1e-6)
        dsize = np.maximum(dhi - dlo, 1e-6)
        s = float(np.min(dsize / size))
        center = (lo + hi) / 2.0
        dcenter = (dlo + dhi) / 2.0
        verts[:, 0:3] = (verts[:, 0:3] - center) * s + dcenter
    else:
        s = 1.0

    nv = len(verts)
    ni = len(faces) * 3
    tex_name = tex or info_.get('texname') or data[ts:te - 1].decode('latin-1', 'replace')

    if nv > MAX_VERTS:
        raise ValueError('顶点 %d 超过引擎上限 %d，请把目标顶点设小一些' % (nv, MAX_VERTS))

    if mode == 'safe':
        if len(tex_name) + 1 > (te - ts):
            raise ValueError('贴图名 %r 太长（模板只允许 %d 字节），'
                             '换个短名字或用扩展模式' % (tex_name, te - ts - 1))
        if nv > donor_vc:
            raise ValueError('顶点 %d 超过模板容量 %d：把目标顶点调小、换更大的模板，'
                             '或用扩展模式' % (nv, donor_vc))
        if ni > donor_ic:
            raise ValueError('索引 %d 超过模板容量 %d：把目标顶点调小、换更大的模板，'
                             '或用扩展模式' % (ni, donor_ic))
        idx = faces.reshape(-1).tolist()
        idx += [0] * (donor_ic - len(idx))
        new_mesh = build_mesh_obj(mesh.name, donor_vc, verts,
                                  [np.array(idx, dtype='<u2')], tex_name,
                                  matrix64=data[m2:m2 + 64], tex_pad=te - ts)
    else:
        if nv > MAX_VERTS:
            raise ValueError('扩展模式也受 u16 索引限制（≤ %d 顶点）' % MAX_VERTS)
        new_mesh = build_mesh_obj(mesh.name, nv, verts,
                                  [faces.reshape(-1).astype('<u2')], tex_name,
                                  matrix64=data[m2:m2 + 64])

    out = bytes(data[:start]) + new_mesh + bytes(data[te:])
    return out, {
        'verts': nv, 'tris': len(faces), 'indices': ni, 'scale': s,
        'tex': tex_name, 'donor_cap': (donor_vc, donor_ic), 'size': len(out),
        'mode': mode, 'decimated': info_.get('decimated', False),
        'grid': info_.get('grid', 0),
    }


def obj_to_v3d(obj_path, out_path, donor_path, **kw):
    blob, stat = obj_to_bytes(obj_path, donor_path, **kw)
    tmp = out_path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(blob)
    os.replace(tmp, out_path)
    return stat


def v3d_to_obj(v3d_path, obj_path, flip_v=True):
    data, m = read_v3d(v3d_path)
    if not m.meshes:
        raise ValueError('没有网格')
    mesh = m.meshes[0]
    v = mesh.v
    g = mesh.groups[-1]
    ts = g.ioff + g.ic * 2
    te = data.find(b'\x00', ts) + 1
    tex = data[ts:te - 1].decode('latin-1', 'replace')

    lines = ['# BugBits 编辑器导出', 'mtllib %s.mtl' % tex, 'usemtl %s' % tex]
    for i in range(mesh.vc):
        p = v['p'][i]
        lines.append('v %.6f %.6f %.6f' % (p[0], p[1], p[2]))
    for i in range(mesh.vc):
        n = v['n'][i]
        lines.append('vn %.6f %.6f %.6f' % (n[0], n[1], n[2]))
    for i in range(mesh.vc):
        t = v['t'][i]
        vv = (1.0 - t[1]) if flip_v else t[1]
        lines.append('vt %.6f %.6f' % (t[0], vv))
    tri = 0
    for grp in mesh.groups:
        idx = grp.idx
        for k in range(0, len(idx) - 2, 3):
            a, b, c = int(idx[k]) + 1, int(idx[k + 1]) + 1, int(idx[k + 2]) + 1
            lines.append('f %d/%d/%d %d/%d/%d %d/%d/%d'
                         % (a, a, a, b, b, b, c, c, c))
            tri += 1
    with open(obj_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    mtl = os.path.splitext(obj_path)[0] + '.mtl'
    with open(mtl, 'w', encoding='utf-8') as f:
        f.write('newmtl %s\nmap_Kd %s.vtx\n' % (tex, tex))
    return {'verts': mesh.vc, 'tris': tri, 'tex': tex}


def donors(models_dir):
    rows = []
    try:
        names = os.listdir(models_dir)
    except OSError:
        return rows
    for fn in sorted(names):
        if not fn.lower().endswith('.v3d'):
            continue
        try:
            vc, ic = donor_capacity(os.path.join(models_dir, fn))
        except Exception:
            continue
        rows.append((fn[:-4], vc, ic))
    rows.sort(key=lambda r: (-r[1], r[0]))
    return rows

# ---------------------------------------------------------------- 独立文件（不用模板）
BONE_IDENTITY = struct.pack('<16f', 1, 0, 0, 0,
                            0, 1, 0, 0,
                            0, 0, 1, 0,
                            0, 0, 0, 1)


def build_bone_obj(name, matrix=BONE_IDENTITY):
    nb = name.encode('latin-1', 'replace')
    return struct.pack('<I', len(nb)) + nb + matrix + struct.pack('<2i', -1, 0)


def obj_to_standalone_bytes(obj_path, tex=None, target=None, flip_v=True,
                            mesh_name='Mesh', bone_name='thorax',
                            fit_len=10.0):
    """从零构造一个 v3d（不依赖任何模板）：1 网格 + 1 骨骼。"""
    verts, faces, info_ = obj_to_mesh(obj_path, target=target, flip_v=flip_v)
    if len(verts) > MAX_VERTS:
        raise ValueError('顶点 %d 超过引擎上限 %d，请把目标顶点调小'
                         % (len(verts), MAX_VERTS))

    if fit_len and fit_len > 0:
        lo = verts[:, 0:3].min(axis=0)
        hi = verts[:, 0:3].max(axis=0)
        size = float(max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2], 1e-6))
        s = fit_len / size
        center = (lo + hi) / 2.0
        verts[:, 0:3] = (verts[:, 0:3] - center) * s
        # 底部对齐到 y=0
        verts[:, 1] -= verts[:, 1].min()
    else:
        s = 1.0

    tex_name = tex or info_.get('texname') or 'texture'
    mesh_obj = build_mesh_obj(mesh_name, len(verts), verts,
                              [faces.reshape(-1).astype('<u2')], tex_name)
    bone_obj = build_bone_obj(bone_name)
    out = struct.pack('<I', 2) + mesh_obj + bone_obj
    return out, {
        'verts': len(verts), 'tris': len(faces), 'indices': len(faces) * 3,
        'scale': s, 'tex': tex_name, 'size': len(out),
        'decimated': info_.get('decimated', False), 'grid': info_.get('grid', 0),
        'standalone': True,
    }


def obj_to_standalone(obj_path, out_path, **kw):
    blob, stat = obj_to_standalone_bytes(obj_path, **kw)
    tmp = out_path + '.tmp'
    with open(tmp, 'wb') as f:
        f.write(blob)
    os.replace(tmp, out_path)
    return stat


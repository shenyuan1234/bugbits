# -*- coding: utf-8 -*-
"""`.v3d` 模型容器（Void Engine 二进制网格）。

逆向结论（41 个模型文件验证通过）::

    u32 objectCount                       # 对象总数（网格 + 骨骼）
    object:
        u32 nameLen
        char name[nameLen]                # 无 NUL 结尾
        f32  matrix[16]                   # 局部变换（非 4 字节对齐）
        u32  0xFFFFFFFF
        u32  type                         # 1 = 网格, 0 = 骨骼
        type==1:
            u32 vertexCount
            Vertex vertices[vc]           # 36B: pos[3] normal[3] color uv[2]
            u32 subMeshCount
            subMesh ×:
                u32 indexCount
                u16 indices[ic]
                char textureName[]        # NUL 结尾
                f32 uvMatrix[16] + 引擎附加字段
        type==0: 骨骼数据（本工具只记录名字，不改写）

修改策略：只就地改写顶点/索引数组（长度不变），其余字节原样保留，
**文件长度永远不变**，也不会踩到没完全搞懂的尾部字段。
"""
import os
import struct

import numpy as np

VERTEX = np.dtype([('p', '<f4', (3,)), ('n', '<f4', (3,)),
                   ('c', '<u4'), ('t', '<f4', (2,))])
assert VERTEX.itemsize == 36


class MeshGroup(object):
    """一个子网格（材质组）：一段索引缓冲 + 贴图名。"""
    __slots__ = ('ic', 'ioff', 'idx', 'toff', 'tlen')

    def __init__(self, ic, ioff, idx, toff=0, tlen=0):
        self.ic = ic
        self.ioff = ioff
        self.idx = idx
        self.toff = toff          # 贴图名在文件里的起始偏移
        self.tlen = tlen          # 贴图名字节数（不含结尾 \0）


class Mesh(object):
    __slots__ = ('name', 'vc', 'voff', 'groups', 'sub', 'tex', 'v', 'typ')

    def __init__(self, name, vc, voff, v, groups, sub, tex, typ=1):
        self.name = name
        self.vc = vc
        self.voff = voff
        self.v = v
        self.groups = groups
        self.sub = sub
        self.tex = tex
        self.typ = typ

    @property
    def idx(self):
        if len(self.groups) == 1:
            return self.groups[0].idx
        return np.concatenate([g.idx for g in self.groups])

    @property
    def tris(self):
        return sum(len(g.idx) // 3 for g in self.groups)

    @property
    def after(self):
        g = self.groups[-1]
        return g.ioff + g.ic * 2

    def bounds(self):
        p = self.v['p']
        return p.min(axis=0), p.max(axis=0)

    def center(self):
        lo, hi = self.bounds()
        return (lo + hi) * 0.5

    def size(self):
        lo, hi = self.bounds()
        return hi - lo

    # ---- 变换 ----
    def translate(self, d):
        self.v['p'] += np.asarray(d, dtype=np.float32)

    def scale(self, s, origin=None):
        o = np.asarray(origin if origin is not None else self.center(), dtype=np.float32)
        self.v['p'] = (self.v['p'] - o) * np.float32(s) + o
        self.recompute_normals()

    def rotate_z(self, deg, origin=None):
        a = np.radians(deg)
        ca, sa = np.cos(a), np.sin(a)
        o = np.asarray(origin if origin is not None else self.center(), dtype=np.float32)
        p = self.v['p'] - o
        x = p[:, 0] * ca - p[:, 1] * sa
        y = p[:, 0] * sa + p[:, 1] * ca
        self.v['p'][:, 0] = x + o[0]
        self.v['p'][:, 1] = y + o[1]
        self.recompute_normals()

    def set_color(self, rgba):
        self.v['c'] = np.uint32(rgba)

    def recompute_normals(self):
        """按面积加权重算顶点法线（地形抬升后必须调用）。"""
        p = self.v['p'].astype(np.float64)
        vn = np.zeros_like(p)
        for g in self.groups:
            idx = g.idx.astype(np.int64)
            tri = idx[:len(idx) // 3 * 3].reshape(-1, 3)
            if not len(tri):
                continue
            a, b, c = p[tri[:, 0]], p[tri[:, 1]], p[tri[:, 2]]
            n = np.cross(b - a, c - a)
            for k in range(3):
                np.add.at(vn, tri[:, k], n)
        ln = np.linalg.norm(vn, axis=1)
        ln[ln < 1e-12] = 1.0
        self.v['n'] = (vn / ln[:, None]).astype(np.float32)

    def set_z(self, fn):
        p = self.v['p']
        p[:, 2] = np.asarray(fn(p[:, 0], p[:, 1]), dtype=np.float32)
        self.recompute_normals()


class Bone(object):
    __slots__ = ('name', 'off')

    def __init__(self, name, off):
        self.name = name
        self.off = off


class V3D(object):
    def __init__(self, path=''):
        self.path = path
        self.data = b''
        self.meshes = []
        self.bones = []
        self.object_count = 0

    @classmethod
    def load(cls, path):
        obj = cls(path)
        with open(path, 'rb') as f:
            obj.data = f.read()
        obj.parse()
        return obj

    def parse(self):
        b = self.data
        if len(b) < 8:
            raise ValueError('文件太小')
        self.object_count = struct.unpack_from('<I', b, 0)[0]
        if self.object_count > 10000:
            raise ValueError('对象数异常：%d' % self.object_count)
        self.meshes, self.bones = _scan_objects(b)
        if not self.meshes:
            raise ValueError('没有找到任何网格')

    # ---- 保存 ----
    def patch_bytes(self):
        buf = bytearray(self.data)
        for m in self.meshes:
            if m.v is not None:
                buf[m.voff:m.voff + m.vc * 36] = m.v.tobytes()
            for g in m.groups:
                buf[g.ioff:g.ioff + g.ic * 2] = g.idx.astype('<u2').tobytes()
        return bytes(buf)

    # ---- 贴图 ----
    def texture_items(self):
        """返回 [(网格序号, 组序号, 网格名, 贴图名)]"""
        out = []
        for mi, m in enumerate(self.meshes):
            for gi in range(len(m.groups)):
                name = m.tex[gi] if gi < len(m.tex) else ''
                out.append((mi, gi, m.name, name))
        return out

    def replace_texture(self, mesh_index, group_index, new_name):
        """改某个材质组的贴图名。会重排文件字节（名字长度可变），随后重新解析。"""
        name = (new_name or '').strip()
        if not name:
            raise ValueError('贴图名不能为空')
        if len(name) > 63:
            raise ValueError('贴图名最长 63 个字符')
        if not all(33 <= ord(c) < 127 for c in name):
            raise ValueError('贴图名只能是可见 ASCII 字符（不能有中文/空格）')
        if mesh_index >= len(self.meshes):
            raise ValueError('网格序号超范围')
        m = self.meshes[mesh_index]
        if group_index >= len(m.groups):
            raise ValueError('材质组序号超范围')
        g = m.groups[group_index]
        if not g.tlen:
            raise ValueError('这个材质组没有可用的贴图名，无法修改')

        start, end = g.toff, g.toff + g.tlen
        new_bytes = name.encode('latin-1')
        old_name = self.data[start:end].decode('latin-1', 'replace')

        # 安全模式：长度必须一致，否则整份文件会位移，游戏可能崩溃
        if len(new_bytes) != g.tlen:
            raise ValueError(
                '为安全起见，新贴图名必须和原名长度相同：\n'
                '  原名：%s（%d 个字符）\n'
                '  新名：%s（%d 个字符）\n\n'
                '名字长度变化会让文件后面所有数据位移，实测会导致游戏崩溃。\n'
                '请改成同样长度的名字（例：ant -> bee、ant0 -> ant1）。'
                % (old_name, g.tlen, name, len(new_bytes)))

        old = self.data
        buf = bytearray(old)
        buf[start:end] = new_bytes          # 等长替换，文件大小不变
        self.data = bytes(buf)
        try:
            self.parse()
        except Exception as e:
            self.data = old
            raise ValueError('改写后结构校验失败（%s），已取消' % e)
        return True

    def save(self, path=None, backup=None):
        path = path or self.path
        data = self.patch_bytes()
        if backup is not None:
            backup.write(path, data)
        else:
            tmp = path + '.tmp'
            with open(tmp, 'wb') as f:
                f.write(data)
            os.replace(tmp, path)
        self.data = data
        return path

    def dirty(self):
        return self.patch_bytes() != self.data

    # ---- 导出 ----
    def export_obj(self, out_dir, tex_map=None):
        os.makedirs(out_dir, exist_ok=True)
        tex_map = tex_map or {}
        obj = ['# BugBits .v3d export', 'mtllib model.mtl']
        mtl, used = [], []
        vo = 1
        for mi, m in enumerate(self.meshes):
            obj.append('o %s' % m.name)
            obj.append('g %s' % m.name)
            for p in m.v['p']:
                obj.append('v %.6f %.6f %.6f' % (p[0], p[1], p[2]))
            for t in m.v['t']:
                obj.append('vt %.6f %.6f' % (t[0], t[1]))
            for n in m.v['n']:
                obj.append('vn %.6f %.6f %.6f' % (n[0], n[1], n[2]))
            for gi, g in enumerate(m.groups):
                mat = tex_map.get(m.name) or (m.tex[gi] if gi < len(m.tex) else '')
                mat = mat or 'default'
                obj.append('usemtl %s' % mat)
                obj.append('s 1')
                I = g.idx
                for i in range(0, len(I) - 2, 3):
                    a, b2, c = I[i] + vo, I[i + 1] + vo, I[i + 2] + vo
                    obj.append('f %d/%d/%d %d/%d/%d %d/%d/%d'
                               % (a, a, a, b2, b2, b2, c, c, c))
                if mat not in used:
                    used.append(mat)
                    mtl += ['newmtl %s' % mat, 'Ka 1 1 1', 'Kd 1 1 1', 'Ks 0 0 0',
                            'd 1', 'illum 2', '']
            vo += m.vc
        open(os.path.join(out_dir, 'model.obj'), 'w', encoding='ascii',
             newline='\n').write('\n'.join(obj) + '\n')
        open(os.path.join(out_dir, 'model.mtl'), 'w', encoding='ascii',
             newline='\n').write('\n'.join(mtl))
        return out_dir

    def summary(self):
        rows = []
        for m in self.meshes:
            lo, hi = m.bounds()
            rows.append(dict(name=m.name, verts=m.vc, tris=m.tris, sub=m.sub,
                             tex=list(m.tex), lo=lo.tolist(), hi=hi.tolist()))
        return rows

    def total_tris(self):
        return sum(m.tris for m in self.meshes)


# ---------------------------------------------------------------- 扫描
def _plausible_name(b, cand):
    L = struct.unpack_from('<I', b, cand)[0]
    if not (1 <= L <= 96):
        return None
    name = b[cand + 4:cand + 4 + L]
    if not all(32 <= c < 127 for c in name):
        return None
    m2 = cand + 4 + L
    if m2 + 72 > len(b):
        return None
    if b[m2 + 64:m2 + 68] != b'\xff' * 4:
        return None
    typ = struct.unpack_from('<I', b, m2 + 68)[0]
    if typ not in (0, 1):
        return None
    f = np.frombuffer(b, dtype='<f4', count=16, offset=m2)
    if not np.all(np.isfinite(f)):
        return None
    return name.decode('latin-1'), m2, typ


def _find_group(b, p, vc, window):
    n = len(b)
    for cand in range(p, min(p + window + 1, n - 8)):
        ic = struct.unpack_from('<I', b, cand)[0]
        if not (3 <= ic <= 2000000) or ic % 3:
            continue
        if cand + 4 + ic * 2 > n:
            continue
        idx = np.frombuffer(b, dtype='<u2', count=ic, offset=cand + 4)
        if int(idx.max()) >= vc:
            continue
        return ic, cand + 4, idx.astype(np.int32)
    return None


def _scan_objects(b):
    n = len(b)
    meshes, bones = [], []
    o = 4
    guard = 0
    while o < n - 80 and guard < 5000:
        guard += 1
        hit = None
        for cand in range(o, min(o + 131072, n - 80)):
            r = _plausible_name(b, cand)
            if not r:
                continue
            name, m2, typ = r
            if typ == 0:
                hit = ('bone', cand, name, m2)
                break
            vc = struct.unpack_from('<I', b, m2 + 72)[0]
            if not (2 < vc < 400000):
                continue
            voff = m2 + 76
            if voff + vc * 36 + 8 > n:
                continue
            if not _vertex_ok(b, voff) or not _vertex_ok(b, voff + (vc - 1) * 36):
                continue
            p = voff + vc * 36
            sub = struct.unpack_from('<I', b, p)[0]
            if not (0 < sub <= 32):
                continue
            groups = []
            q = p + 4
            okg = True
            for k in range(sub):
                g = _find_group(b, q, vc, 0 if k == 0 else 1024)
                if not g:
                    okg = False
                    break
                ic, ioff, idx = g
                groups.append(MeshGroup(ic, ioff, idx))
                q = ioff + ic * 2
            if not okg or not groups:
                continue
            hit = ('mesh', cand, name, m2, vc, voff, sub, groups)
            break
        if not hit:
            break
        if hit[0] == 'bone':
            _, cand, name, m2 = hit
            bones.append(Bone(name, cand))
            o = m2 + 72
        else:
            _, cand, name, m2, vc, voff, sub, groups = hit
            v = np.frombuffer(b, dtype=VERTEX, count=vc, offset=voff).copy()
            tex = []
            for g in groups:
                tstart = g.ioff + g.ic * 2
                z = b.find(b'\x00', tstart)
                s = b[tstart:z] if z > 0 else b''
                g.toff = tstart
                g.tlen = len(s) if (0 < len(s) < 64 and
                                    all(32 <= c < 127 for c in s)) else 0
                tex.append(s.decode('latin-1') if g.tlen else '')
            meshes.append(Mesh(name, vc, voff, v, groups, sub, tex))
            o = groups[-1].ioff + groups[-1].ic * 2
    return meshes, bones


def _vertex_ok(b, off):
    if b[off + 24:off + 28] != b'\xff' * 4:
        return False
    vals = struct.unpack_from('<6f', b, off) + struct.unpack_from('<2f', b, off + 28)
    x, y, z, nx, ny, nz, u, v = vals
    if any(t != t or t in (float('inf'), float('-inf')) for t in vals):
        return False
    if max(abs(x), abs(y), abs(z)) > 50000:
        return False
    return -32 <= u <= 32 and -32 <= v <= 32


def load_world(path):
    """世界模型：返回 V3D 与地形网格（名字叫 ground 或 XY 面积最大的网格）。"""
    v = V3D.load(path)
    ground = None
    for m in v.meshes:
        if m.name.lower() == 'ground':
            ground = m
            break
    if ground is None and v.meshes:
        ground = max(v.meshes, key=lambda m: m.size()[0] * m.size()[1])
    return v, ground


# ---------------------------------------------------------------- 渲染
PALETTE = [(150, 160, 120), (172, 142, 112), (132, 152, 166), (166, 156, 132),
           (142, 166, 140), (176, 152, 160), (122, 136, 156), (162, 166, 146)]


def mesh_color(m):
    h = 0
    for ch in m.name:
        h = (h * 131 + ord(ch)) & 0xFFFF
    return PALETTE[h % len(PALETTE)]


def _rotation(yaw, pitch):
    ry, rp = np.radians(yaw), np.radians(pitch)
    cz, sz = np.cos(ry), np.sin(ry)
    cx, sx = np.cos(rp), np.sin(rp)
    Rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], dtype=np.float64)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], dtype=np.float64)
    return Rx @ Rz


def project(points, R, width, height, fit=True, margin=0.88):
    """返回屏幕坐标与拟合参数。"""
    P = points @ R.T
    X, Y, Z = P[:, 0], P[:, 1], P[:, 2]
    # 正交投影 + 自动缩放（模型查看器不需要透视畸变）
    x0, x1 = X.min(), X.max()
    y0, y1 = Z.min(), Z.max()
    span = max(x1 - x0, y1 - y0, 1e-6)
    sc = min(width, height) * margin / span
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    sx = (X - cx) * sc + width * 0.5
    sy = -(Z - cy) * sc + height * 0.5
    return sx, sy, Y, sc


def render(meshes, width=760, height=560, yaw=35.0, pitch=26.0, bg=(22, 24, 30),
           wire=False, light=(0.42, 0.5, 0.75), tex_colors=None, flip=False,
           tex_imgs=None, use_tex=False, alpha_cut=40):
    """画家算法软件渲染，返回 PIL.Image。

    use_tex=True 且传入 tex_imgs（{贴图名: HxWx4 uint8}）时，改用带 Z 缓冲的
    纹理光栅化：每个三角面按 UV 采样贴图，乘上光照系数。
    """
    if use_tex and tex_imgs and not wire:
        try:
            return _render_textured(meshes, width, height, yaw, pitch, bg, light,
                                    flip, tex_imgs, tex_colors, alpha_cut)
        except Exception:
            pass
    from PIL import Image, ImageDraw
    img = Image.new('RGB', (width, height), bg)
    dr = ImageDraw.Draw(img)
    if not meshes:
        return img
    allp = np.concatenate([m.v['p'] for m in meshes]).astype(np.float64)
    R = _rotation(yaw, pitch if not flip else -pitch)
    sx, sy, depth, sc = project(allp, R, width, height)
    # 用整体投影反推每个网格的屏幕坐标
    off = 0
    L = np.asarray(light, dtype=np.float64)
    L /= (np.linalg.norm(L) + 1e-9)
    polys = []
    for m in meshes:
        n = m.vc
        sxi, syi, di = sx[off:off + n], sy[off:off + n], depth[off:off + n]
        off += n
        N = (m.v['n'].astype(np.float64) @ R.T)
        base = (tex_colors or {}).get(m.name) or mesh_color(m)
        for g in m.groups:
            tri = g.idx.reshape(-1, 3)
            for t in tri:
                nn = N[t[0]] + N[t[1]] + N[t[2]]
                ln = np.linalg.norm(nn)
                sh = 0.34 + 0.66 * abs(float(nn @ L) / (ln + 1e-9))
                col = (min(255, int(base[0] * sh)), min(255, int(base[1] * sh)),
                       min(255, int(base[2] * sh)))
                d = float(di[t[0]] + di[t[1]] + di[t[2]])
                polys.append((d, (sxi[t[0]], syi[t[0]], sxi[t[1]], syi[t[1]],
                                  sxi[t[2]], syi[t[2]]), col))
    polys.sort(key=lambda p: -p[0])
    for _, pts, col in polys:
        if wire:
            dr.line([pts[0], pts[1], pts[2], pts[3], pts[4], pts[5], pts[0], pts[1]],
                    fill=col, width=1)
        else:
            dr.polygon(pts, fill=col)
    return img


def _render_textured(meshes, width, height, yaw, pitch, bg, light, flip,
                     tex_imgs, tex_colors=None, alpha_cut=40):
    """带 Z 缓冲的纹理光栅化（正交投影）。"""
    from PIL import Image
    allp = np.concatenate([m.v['p'] for m in meshes]).astype(np.float64)
    R = _rotation(yaw, pitch if not flip else -pitch)
    sx, sy, depth, _sc = project(allp, R, width, height)
    buf = np.empty((height, width, 3), dtype=np.uint8)
    buf[:, :] = np.asarray(bg, dtype=np.uint8)
    zbuf = np.full((height, width), np.inf, dtype=np.float64)
    L = np.asarray(light, dtype=np.float64)
    L /= (np.linalg.norm(L) + 1e-9)
    off = 0
    for m in meshes:
        n = m.vc
        sxi = sx[off:off + n]
        syi = sy[off:off + n]
        di = depth[off:off + n]
        off += n
        N = (m.v['n'].astype(np.float64) @ R.T)
        uv = m.v['t'].astype(np.float64)
        base = (tex_colors or {}).get(m.name) or mesh_color(m)
        for gi, g in enumerate(m.groups):
            tname = m.tex[gi] if gi < len(m.tex) else ''
            tex = tex_imgs.get(tname) if tname else None
            for t in g.idx.reshape(-1, 3):
                x0, x1, x2 = float(sxi[t[0]]), float(sxi[t[1]]), float(sxi[t[2]])
                y0, y1, y2 = float(syi[t[0]]), float(syi[t[1]]), float(syi[t[2]])
                z0, z1, z2 = float(di[t[0]]), float(di[t[1]]), float(di[t[2]])
                minx = max(0, int(np.floor(min(x0, x1, x2))))
                maxx = min(width - 1, int(np.ceil(max(x0, x1, x2))))
                miny = max(0, int(np.floor(min(y0, y1, y2))))
                maxy = min(height - 1, int(np.ceil(max(y0, y1, y2))))
                if minx > maxx or miny > maxy:
                    continue
                area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if abs(area) < 1e-9:
                    continue
                gx, gy = np.meshgrid(
                    np.arange(minx, maxx + 1, dtype=np.float64) + 0.5,
                    np.arange(miny, maxy + 1, dtype=np.float64) + 0.5)
                w0 = ((x1 - gx) * (y2 - gy) - (x2 - gx) * (y1 - gy)) / area
                w1 = ((x2 - gx) * (y0 - gy) - (x0 - gx) * (y2 - gy)) / area
                w2 = 1.0 - w0 - w1
                hit = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
                if not hit.any():
                    continue
                zz = w0 * z0 + w1 * z1 + w2 * z2
                sub = zbuf[miny:maxy + 1, minx:maxx + 1]
                hit &= zz < sub
                if not hit.any():
                    continue
                nn = N[t[0]] + N[t[1]] + N[t[2]]
                ln = np.linalg.norm(nn)
                sh = 0.45 + 0.55 * abs(float(nn @ L) / (ln + 1e-9))
                if tex is not None:
                    th, tw = tex.shape[0], tex.shape[1]
                    u = w0 * uv[t[0], 0] + w1 * uv[t[1], 0] + w2 * uv[t[2], 0]
                    v = w0 * uv[t[0], 1] + w1 * uv[t[1], 1] + w2 * uv[t[2], 1]
                    tx = np.mod((u * tw).astype(np.int64), tw)
                    ty = np.mod((v * th).astype(np.int64), th)
                    pix = tex[ty, tx]
                    hit &= pix[..., 3] >= alpha_cut
                    if not hit.any():
                        continue
                    col = pix[..., :3].astype(np.float64) * sh
                else:
                    col = np.empty(buf[miny:maxy + 1, minx:maxx + 1].shape,
                                   dtype=np.float64)
                    col[:, :] = np.asarray(base, dtype=np.float64) * sh
                region = buf[miny:maxy + 1, minx:maxx + 1]
                region[hit] = np.clip(col[hit], 0, 255).astype(np.uint8)
                sub[hit] = zz[hit]
    return Image.fromarray(buf, 'RGB')




def _rot2(u, v, rotate):
    rotate = int(rotate) % 360
    if rotate == 90:
        return (-v, u)
    if rotate == 180:
        return (-u, -v)
    if rotate == 270:
        return (v, -u)
    return (u, v)


def plane_points(mesh, plane=(0, 1), rotate=0):
    """取网格在地面平面上的二维坐标（可选 90/180/270 度旋转）。"""
    p = mesh.v['p']
    u = p[:, plane[0]].astype(np.float64)
    v = p[:, plane[1]].astype(np.float64)
    rotate = int(rotate) % 360
    if rotate == 90:          # 顺时针 90°
        return np.stack([-v, u], axis=1)
    if rotate == 180:
        return np.stack([-u, -v], axis=1)
    if rotate == 270:
        return np.stack([v, -u], axis=1)
    return np.stack([u, v], axis=1)


def render_top(meshes, top, width=None, height=None, bg=(16, 18, 24),
               tex_imgs=None, use_tex=False, alpha_cut=40,
               plane=(0, 1), up=2, rotate=0):
    """俯视渲染（世界 XY → 屏幕），可给网格贴图，带 Z 缓冲。

    top 是 TopView，负责世界坐标 → 屏幕坐标的映射（调用方可以自己控制范围，
    这样把实体点叠上去时位置能对齐）。
    """
    from PIL import Image
    width = int(width or top.width)
    height = int(height or top.height)
    buf = np.empty((height, width, 3), dtype=np.uint8)
    buf[:, :] = np.asarray(bg, dtype=np.uint8)
    zbuf = np.full((height, width), -1e18, dtype=np.float64)
    for m in meshes:
        p = m.v['p']
        uv = m.v['t'].astype(np.float64)
        nz = m.v['n'][:, up].astype(np.float64)
        base = mesh_color(m)
        for gi, g in enumerate(m.groups):
            tname = m.tex[gi] if gi < len(m.tex) else ''
            tex = tex_imgs.get(tname) if (use_tex and tex_imgs and tname) else None
            for t in g.idx.reshape(-1, 3):
                xs = []
                ys = []
                zs = []
                for k in t:
                    uu, vv = _rot2(float(p[k][plane[0]]),
                                   float(p[k][plane[1]]), rotate)
                    sx, sy = top.to_screen(uu, vv)
                    xs.append(sx)
                    ys.append(sy)
                    zs.append(float(p[k][up]))
                minx = max(0, int(np.floor(min(xs))))
                maxx = min(width - 1, int(np.ceil(max(xs))))
                miny = max(0, int(np.floor(min(ys))))
                maxy = min(height - 1, int(np.ceil(max(ys))))
                if minx > maxx or miny > maxy:
                    continue
                x0, x1, x2 = xs
                y0, y1, y2 = ys
                area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
                if abs(area) < 1e-9:
                    continue
                gx, gy = np.meshgrid(
                    np.arange(minx, maxx + 1, dtype=np.float64) + 0.5,
                    np.arange(miny, maxy + 1, dtype=np.float64) + 0.5)
                w0 = ((x1 - gx) * (y2 - gy) - (x2 - gx) * (y1 - gy)) / area
                w1 = ((x2 - gx) * (y0 - gy) - (x0 - gx) * (y2 - gy)) / area
                w2 = 1.0 - w0 - w1
                hit = (w0 >= -1e-7) & (w1 >= -1e-7) & (w2 >= -1e-7)
                if not hit.any():
                    continue
                zz = w0 * zs[0] + w1 * zs[1] + w2 * zs[2]
                sub = zbuf[miny:maxy + 1, minx:maxx + 1]
                hit &= zz > sub
                if not hit.any():
                    continue
                sh = 0.55 + 0.45 * abs(float((nz[t[0]] + nz[t[1]] + nz[t[2]]) / 3.0))
                if tex is not None:
                    th, tw = tex.shape[0], tex.shape[1]
                    u = w0 * uv[t[0], 0] + w1 * uv[t[1], 0] + w2 * uv[t[2], 0]
                    v = w0 * uv[t[0], 1] + w1 * uv[t[1], 1] + w2 * uv[t[2], 1]
                    tx = np.mod((u * tw).astype(np.int64), tw)
                    ty = np.mod((v * th).astype(np.int64), th)
                    pix = tex[ty, tx]
                    hit &= pix[..., 3] >= alpha_cut
                    if not hit.any():
                        continue
                    col = pix[..., :3].astype(np.float64) * sh
                else:
                    col = np.empty(buf[miny:maxy + 1, minx:maxx + 1].shape,
                                   dtype=np.float64)
                    col[:, :] = np.asarray(base, dtype=np.float64) * sh
                region = buf[miny:maxy + 1, minx:maxx + 1]
                region[hit] = np.clip(col[hit], 0, 255).astype(np.uint8)
                sub[hit] = zz[hit]
    return Image.fromarray(buf, 'RGB')


class TopView(object):
    """俯视图投影（地形编辑 / 地图编辑器共用）。"""

    def __init__(self, lo, hi, width, height, pad=16):
        self.width = width
        self.height = height
        self.lo = np.asarray(lo, dtype=np.float64)
        self.hi = np.asarray(hi, dtype=np.float64)
        span = max(self.hi[0] - self.lo[0], self.hi[1] - self.lo[1], 1e-6)
        self.scale = (min(width, height) - 2 * pad) / span
        self.cx = (self.lo[0] + self.hi[0]) * 0.5
        self.cy = (self.lo[1] + self.hi[1]) * 0.5

    def to_screen(self, x, y):
        return (self.width * 0.5 + (x - self.cx) * self.scale,
                self.height * 0.5 - (y - self.cy) * self.scale)

    def to_world(self, sx, sy):
        return ((sx - self.width * 0.5) / self.scale + self.cx,
                -(sy - self.height * 0.5) / self.scale + self.cy)

    def span_world(self):
        return (self.width / self.scale, self.height / self.scale)


def render_terrain(ground, top, zrange=None, width=None, height=None,
                   bg=(16, 18, 24), show_edges=True, plane=(0, 1), up=2,
                   rotate=0):
    """地形俯视高度图（顶点尺寸随高度着色）。"""
    from PIL import Image, ImageDraw
    width = width or top.width
    height = height or top.height
    img = Image.new('RGB', (width, height), bg)
    dr = ImageDraw.Draw(img)
    P = ground.v['p']
    zlo, zhi = zrange or (float(P[:, up].min()), float(P[:, up].max()))
    if abs(zhi - zlo) < 1e-6:
        zhi = zlo + 1.0
    for g in ground.groups:
        for t in g.idx.reshape(-1, 3):
            pts = [top.to_screen(*_rot2(float(P[i][plane[0]]),
                                        float(P[i][plane[1]]), rotate))
                   for i in t]
            z = float((P[t[0]][up] + P[t[1]][up] + P[t[2]][up]) / 3.0)
            f = min(1.0, max(0.0, (z - zlo) / (zhi - zlo)))
            r = int(30 + 215 * f)
            gg = int(70 + 165 * (1.0 - abs(f - 0.55) * 1.8))
            b = int(100 + 105 * (1.0 - f))
            col = (max(0, r), max(0, gg), max(0, b))
            dr.polygon(pts, fill=col, outline=(28, 32, 40) if show_edges else None)
    return img

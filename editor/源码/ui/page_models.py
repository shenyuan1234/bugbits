# -*- coding: utf-8 -*-
"""模型页：v3d 预览（旋转/缩放）、网格过滤、导出 OBJ、整体变换与还原。"""
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import numpy as np
from PIL import Image, ImageTk

from app import Page
from core import v3d, vtx
from ui import kit
from ui.kit import BG, PANEL, PANEL2, BORDER, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM, FONT_MONO

# (目录名, 中文名, Paths 属性)
MODEL_GROUPS = [
    ('bugs', '虫子', 'model_bugs'),
    ('props', '道具', 'model_props'),
    ('worlds', '地图', 'model_worlds'),
]


class _MeshProxy(object):
    """拖拽时的轻量网格：只保留渲染需要的字段。"""

    __slots__ = ('name', 'vc', 'v', 'groups', 'tex')

    def __init__(self, name, vc, v, groups, tex=None):
        self.name = name
        self.vc = vc
        self.v = v
        self.groups = groups
        self.tex = list(tex or [])


class ModelsPage(Page):
    HIGH = (900, 700)          # 松手后的高清渲染尺寸
    DRAG = (480, 360)          # 拖动时的低分辨率渲染尺寸
    DECIMATE_OVER = 8000       # 三角面超过这个数，拖动时抽稀

    def build(self):
        self.header()
        self.status = self.app.status

        # ---- 状态
        self.v = None
        self.cur_path = ''
        self._base = None          # 最近一次 render 的 PIL.Image
        self._base_size = (0, 0)
        self._photo = None
        self.yaw = 35.0
        self.pitch = 26.0
        self.zoom = 1.0
        self._drag_origin = None
        self._drag_job = None
        self._resize_job = None
        self._last_ms = 0.0
        self._tex_index = None
        self.mesh_filter = None
        self.hidden = set()
        self._iid_path = {}
        self._groups = []
        self.models = []

        self._build_toolbar()

        if self.paths is None:
            tk.Label(self, text='还没有设置游戏目录。\n请点右上角「切换目录」选择有主程序（.exe）的游戏根目录。',
                     bg=BG, fg=MUTED, font=FONT_UI, justify='left').pack(
                anchor='w', padx=28, pady=30)
            return

        self._build_body()
        self._scan()
        self.after(30, self._select_first)

    # ================================================================ 界面
    def _build_toolbar(self):
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))

        self.lbl_cur = tk.Label(bar, text='未选择模型', bg=BG, fg=MUTED,
                                font=FONT_SM, anchor='w')
        self.lbl_cur.pack(side='left')

        specs = [
            ('还原原版', self.restore_original, 'TButton'),
            ('改贴图', self.dlg_texture, 'Gold.TButton'),
            ('整体平移', self.dlg_translate, 'TButton'),
            ('整体旋转 Z', self.dlg_rotate, 'TButton'),
            ('整体缩放 x', self.dlg_scale, 'Gold.TButton'),
            ('导出 OBJ', self.export_obj, 'Accent.TButton'),
            ('导入 OBJ（转 v3d）', lambda: self.app.show_page('convert'), 'Accent.TButton'),
        ]
        for text, cmd, style in specs:
            ttk.Button(bar, text=text, command=cmd, style=style).pack(
                side='right', padx=3)

    def _build_body(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))

        # ---------------- 左：模型库
        left = tk.Frame(body, bg=PANEL, width=250)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        tk.Label(left, text='模型库', bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=10, pady=(8, 0))
        tk.Label(left, text='按目录分组 · 单击载入', bg=PANEL, fg=DIM,
                 font=FONT_SM, anchor='w').pack(fill='x', padx=10)

        frame, self.tv = kit.make_tree(left, [('name', '模型')],
                                       widths={'name': 220}, height=22,
                                       show='tree')
        frame.pack(fill='both', expand=True, padx=6, pady=(6, 2))
        self.tv.column('#0', width=216, minwidth=120, stretch=True)
        self.tv.tag_configure('grp', foreground=GOLD, font=FONT_UI_B)
        self.tv.tag_configure('file', foreground=FG, font=FONT_SM)
        self.tv.bind('<<TreeviewSelect>>', self._on_tree_pick)
        self.lbl_lib = tk.Label(left, text='', bg=PANEL, fg=DIM, font=FONT_SM,
                                anchor='w')
        self.lbl_lib.pack(fill='x', padx=10, pady=(0, 8))

        # ---------------- 右
        right = tk.Frame(body, bg=BG)
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))

        # 先占右侧固定宽度的网格栏，剩余空间给预览
        mframe = tk.Frame(right, bg=BG, width=380)
        mframe.pack(side='right', fill='y')
        mframe.pack_propagate(False)
        mcard = kit.Card(mframe, '网格列表', '双击 = 只看')
        mcard.pack(fill='both', expand=True)
        mcard.add_tool('全部显示', self.show_all_meshes)
        frame, self.mesh_tree = kit.make_tree(
            mcard.content,
            [('show', ''), ('name', '网格名'), ('verts', '顶点'),
             ('tris', '三角'), ('tex', '贴图')],
            widths={'show': 30, 'name': 96, 'verts': 58, 'tris': 58, 'tex': 96},
            height=10)
        frame.pack(fill='both', expand=True)
        self.mesh_tree.column('show', width=30, minwidth=26, stretch=False,
                              anchor='center')
        self.mesh_tree.column('name', width=96, minwidth=60, stretch=True)
        self.mesh_tree.column('verts', width=58, minwidth=48, stretch=False,
                              anchor='e')
        self.mesh_tree.column('tris', width=58, minwidth=48, stretch=False,
                              anchor='e')
        self.mesh_tree.column('tex', width=96, minwidth=60, stretch=True)
        for cid in ('verts', 'tris'):
            self.mesh_tree.heading(cid, anchor='e')
        self.mesh_tree.bind('<Button-1>', self._on_mesh_click)
        self.mesh_tree.bind('<Double-1>', self._on_mesh_dbl)

        card = kit.Card(right, '3D 预览', '左键拖动 = 旋转 · 滚轮 = 缩放')
        card.pack(side='left', fill='both', expand=True, padx=(0, 10))

        bar = tk.Frame(card.content, bg=PANEL)
        bar.pack(fill='x')
        ttk.Button(bar, text='复位', command=self.reset_view).pack(side='left')
        self.var_wire = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='线框', variable=self.var_wire,
                        command=self._on_wire).pack(side='left', padx=(8, 0))
        self.var_only = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='只看选中', variable=self.var_only,
                        command=self._on_only).pack(side='left', padx=(8, 0))
        self.var_tex = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='贴图', variable=self.var_tex,
                        command=self._on_tex).pack(side='left', padx=(8, 0))
        self.lbl_zoom = tk.Label(bar, text='×1.00', bg=PANEL, fg=MUTED,
                                 font=FONT_SM)
        self.lbl_zoom.pack(side='right')

        self.canvas = tk.Canvas(card.content, bg='#16181e', height=300,
                                highlightthickness=0, bd=0, cursor='crosshair')
        self.canvas.pack(fill='both', expand=True, pady=(6, 4))
        self.canvas.bind('<ButtonPress-1>', self._on_press)
        self.canvas.bind('<B1-Motion>', self._on_motion)
        self.canvas.bind('<ButtonRelease-1>', self._on_release)
        self.canvas.bind('<MouseWheel>', self._on_wheel)
        self.canvas.bind('<Configure>', self._on_canvas)
        self.canvas.bind('<Enter>', lambda e: self.canvas.focus_set())

        stats = tk.Frame(card.content, bg=PANEL)
        stats.pack(fill='x')
        self.lbl_stats = tk.Label(stats, text='', bg=PANEL, fg=MUTED,
                                  font=FONT_SM, anchor='w')
        self.lbl_stats.pack(side='left')

    # ================================================================ 数据
    def _scan(self):
        total_files = 0
        total_models = 0
        self._groups = []
        first_iid = None
        for gkey, gname, attr in MODEL_GROUPS:
            d = getattr(self.paths, attr)
            try:
                names = sorted(os.listdir(d))
            except OSError:
                names = []
            files = [n for n in names
                     if os.path.isfile(os.path.join(d, n))]
            models = [n for n in files if n.lower().endswith('.v3d')]
            total_files += len(files)
            total_models += len(models)
            parent = 'g::' + gkey
            self.tv.insert('', 'end', iid=parent, open=True,
                           text='%s · %d 个' % (gname, len(models)),
                           tags=('grp',))
            for fn in models:
                full = os.path.join(d, fn)
                iid = 'm::' + gkey + '/' + fn
                self.tv.insert(parent, 'end', iid=iid, text=fn,
                               tags=('file',))
                self._iid_path[iid] = full
                if first_iid is None:
                    first_iid = iid
            self._groups.append((gkey, gname, d, models))
        self.first_iid = first_iid
        self.lbl_lib.configure(text='共 %d 个 .v3d（目录内 %d 个文件）'
                               % (total_models, total_files))

    def _select_first(self):
        if not getattr(self, 'first_iid', None) or self.v is not None:
            return
        if not self.tv.exists(self.first_iid):
            return
        # 不调用 see()，否则会把分组行滚出可视区
        self.tv.selection_set(self.first_iid)
        path = self._iid_path.get(self.first_iid)
        if path:
            self.load_model(path)

    def _on_tree_pick(self, _e=None):
        sel = self.tv.selection()
        if not sel:
            return
        path = self._iid_path.get(sel[0])
        if path:
            self.load_model(path)

    def _rel_label(self, path):
        try:
            rel = os.path.relpath(path, self.paths.models)
            if not rel.startswith('..'):
                rel = rel.replace('\\', '/')
                return rel if len(rel) <= 58 else '…' + rel[-57:]
        except ValueError:
            pass
        return os.path.basename(path) + '（外部文件）'

    def load_model(self, path, force=False):
        if self.paths is None:
            return
        path = os.path.abspath(path)
        if not force and path == self.cur_path and self.v is not None:
            return
        t0 = time.perf_counter()
        try:
            v = v3d.V3D.load(path)
        except Exception as e:
            self.v = None
            self.cur_path = path
            self._tex_np = None
            self._base = None
            self.hidden = set()
            self.mesh_filter = None
            self.mesh_tree.delete(*self.mesh_tree.get_children())
            self.canvas.delete('all')
            self.canvas.create_text(
                max(120, self.canvas.winfo_width() // 2),
                max(80, self.canvas.winfo_height() // 2),
                text='无法解析这个模型：%s' % e, fill=ERR, font=FONT_UI)
            self.lbl_cur.configure(text=self._rel_label(path), fg=ERR)
            self.lbl_stats.configure(text='')
            self.status.error('模型解析失败：%s' % e)
            return
        load_ms = (time.perf_counter() - t0) * 1000.0

        self.v = v
        self.cur_path = path
        self._tex_np = None
        self._base = None
        self._base_size = (0, 0)
        self.hidden = set()
        self.mesh_filter = None
        self.zoom = 1.0
        self.var_only.set(False)
        self._fill_meshes()
        self.lbl_zoom.configure(text='×1.00')
        try:
            size = os.path.getsize(path)
            sz = '%d KB' % max(1, size // 1024)
        except OSError:
            sz = '?'
        self.lbl_cur.configure(
            text='%s · %s · 载入 %.0f ms' % (self._rel_label(path), sz, load_ms),
            fg=MUTED)
        self._update_stats()
        self.render_now('high')
        self.status.info('%s：%d 个网格 / %d 个骨骼 / %d 个对象（载入 %.0f ms）'
                         % (os.path.basename(path), len(v.meshes), len(v.bones),
                            v.object_count, load_ms))

    def _fill_meshes(self):
        tv = self.mesh_tree
        tv.delete(*tv.get_children())
        if self.v is None:
            return
        for i, m in enumerate(self.v.meshes):
            texs = sorted({t for t in m.tex if t})
            tex = ', '.join(texs) if texs else '—'
            tv.insert('', 'end', iid=str(i), values=(
                '☑', m.name, '%d' % m.vc, '%d' % m.tris, tex),
                tags=('odd' if i % 2 else 'even',))

    def _update_mesh_row(self, i):
        iid = str(i)
        if not self.mesh_tree.exists(iid) or self.v is None:
            return
        m = self.v.meshes[i]
        vals = list(self.mesh_tree.item(iid, 'values'))
        if not vals:
            return
        vals[0] = '☐' if i in self.hidden else '☑'
        self.mesh_tree.item(iid, values=vals)

    # ================================================================ 渲染
    def visible_meshes(self):
        if self.v is None:
            return []
        if self.var_only.get() and self.mesh_filter is not None:
            if 0 <= self.mesh_filter < len(self.v.meshes):
                return [self.v.meshes[self.mesh_filter]]
        return [m for i, m in enumerate(self.v.meshes) if i not in self.hidden]

    def _drag_meshes(self, meshes):
        """三角面太多时，拖动阶段把索引抽稀，保证交互不卡死。"""
        total = sum(m.tris for m in meshes)
        if total <= self.DECIMATE_OVER:
            return meshes
        stride = 2 if total <= 20000 else 3
        out = []
        for m in meshes:
            groups = []
            for g in m.groups:
                n = len(g.idx) // 3
                if n > 120:
                    idx = g.idx[:n * 3].reshape(-1, 3)[::stride].reshape(-1)
                else:
                    idx = g.idx
                groups.append(v3d.MeshGroup(len(idx), g.ioff, idx))
            out.append(_MeshProxy(m.name, m.vc, m.v, groups, m.tex))
        return out

    def render_now(self, quality='high', quiet=False):
        if self.v is None:
            return
        meshes = self.visible_meshes()
        if not meshes:
            self._base = None
            self.canvas.delete('all')
            self.canvas.create_text(
                max(120, self.canvas.winfo_width() // 2),
                max(80, self.canvas.winfo_height() // 2),
                text='全部网格已隐藏（点「全部显示」恢复）', fill=DIM,
                font=FONT_UI)
            self._update_stats()
            return
        w, h = self.DRAG if quality == 'drag' else self.HIGH
        use = self._drag_meshes(meshes) if quality == 'drag' else meshes
        t0 = time.perf_counter()
        try:
            img = v3d.render(use, w, h, yaw=self.yaw, pitch=self.pitch,
                             wire=self.var_wire.get(),
                             tex_imgs=self._tex_arrays(),
                             use_tex=self.var_tex.get())
        except Exception as e:
            self.status.error('渲染失败：%s' % e)
            return
        ms = (time.perf_counter() - t0) * 1000.0
        self._last_ms = ms
        self._base = img
        self._base_size = (w, h)
        self._display()
        self._update_stats()
        if not quiet:
            self.status.info('3D 预览 %.0f ms/帧（%d×%d，%d 个三角面）'
                             % (ms, w, h, sum(m.tris for m in use)))

    def _update_stats(self):
        if self.v is None:
            self.lbl_stats.configure(text='')
            return
        vis = self.visible_meshes()
        nv = sum(m.vc for m in vis)
        nt = sum(m.tris for m in vis)
        extra = ''
        if len(vis) != len(self.v.meshes):
            extra = ' · 显示 %d/%d' % (len(vis), len(self.v.meshes))
        self.lbl_stats.configure(
            text='网格 %d · 骨骼 %d · 对象 %d · 顶点 %s · 三角 %s%s'
                 % (len(self.v.meshes), len(self.v.bones), self.v.object_count,
                    '{:,}'.format(nv), '{:,}'.format(nt), extra))

    def _display(self):
        if not self.winfo_exists():
            return
        cw = self.canvas.winfo_width()
        ch = self.canvas.winfo_height()
        if cw < 20 or ch < 20:
            cw, ch = 640, 470
        self.canvas.delete('all')
        if self._base is None:
            self.canvas.create_text(cw // 2, ch // 2,
                                    text='选择左侧模型开始预览', fill=DIM,
                                    font=FONT_UI)
            return
        base = self._base
        fit = min(cw / float(base.width), ch / float(base.height))
        scale = fit * self.zoom
        nw = max(1, int(round(base.width * scale)))
        nh = max(1, int(round(base.height * scale)))
        if abs(scale - 1.0) > 0.02:
            resample = Image.LANCZOS if scale < 1.0 else Image.BICUBIC
            im = base.resize((nw, nh), resample)
        else:
            im = base
        if nw > cw or nh > ch:
            left = max(0, (nw - cw) // 2)
            top = max(0, (nh - ch) // 2)
            im = im.crop((left, top, min(nw, left + cw), min(nh, top + ch)))
        try:
            self._photo = ImageTk.PhotoImage(im)
        except Exception:
            return
        self.canvas.create_image(cw // 2, ch // 2, image=self._photo, tags='img')
        self._draw_overlay(cw, ch)

    def _draw_overlay(self, cw, ch):
        # 视角文字
        self.canvas.create_text(
            12, 10, anchor='nw', fill=MUTED, font=FONT_SM, tags='ov',
            text='yaw %.0f°   pitch %.0f°   ×%.2f'
                 % (self.yaw, self.pitch, self.zoom))
        if self._last_ms and self._base_size[0]:
            self.canvas.create_text(
                cw - 12, 10, anchor='ne', fill=DIM, font=FONT_SM, tags='ov',
                text='%d×%d · %.0f ms' % (self._base_size[0],
                                          self._base_size[1], self._last_ms))
        # 轴向指示（X 右 / Y 纵深 / Z 上）
        ox, oy = 40, ch - 40
        L = 22
        self.canvas.create_line(ox, oy, ox + L, oy, fill='#ff5f6d', width=2,
                                tags='ov')
        self.canvas.create_text(ox + L + 7, oy, text='X', fill='#ff5f6d',
                                font=FONT_SM, anchor='w', tags='ov')
        self.canvas.create_line(ox, oy, ox + L * 0.62, oy - L * 0.78,
                                fill='#41c07a', width=2, tags='ov')
        self.canvas.create_text(ox + L * 0.62 + 4, oy - L * 0.78 - 2,
                                text='Y', fill='#41c07a', font=FONT_SM,
                                anchor='w', tags='ov')
        self.canvas.create_line(ox, oy, ox, oy - L, fill='#5aa2ff', width=2,
                                tags='ov')
        self.canvas.create_text(ox - 2, oy - L - 4, text='Z', fill='#5aa2ff',
                                font=FONT_SM, anchor='s', tags='ov')
        self.canvas.create_text(12, ch - 12, anchor='sw', fill=DIM,
                                font=FONT_SM, tags='ov', text='轴指示')

    # ================================================================ 交互
    def _on_canvas(self, _e=None):
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except tk.TclError:
                pass
        self._resize_job = self.after(70, self._redisplay)

    def _redisplay(self):
        self._resize_job = None
        if self.winfo_exists():
            self._display()

    def _on_press(self, e):
        if self.v is None:
            return
        self._drag_origin = (e.x, e.y, self.yaw, self.pitch)
        self.canvas.configure(cursor='fleur')

    def _on_motion(self, e):
        if self._drag_origin is None or self.v is None:
            return
        x0, y0, yaw0, pitch0 = self._drag_origin
        self.yaw = (yaw0 + (e.x - x0) * 0.55) % 360.0
        self.pitch = max(-89.0, min(89.0, pitch0 + (e.y - y0) * 0.4))
        if self._drag_job is None:
            self._drag_job = self.after(25, self._drag_render)

    def _drag_render(self):
        self._drag_job = None
        if not self.winfo_exists():
            return
        if self._drag_origin is not None:
            self.render_now('drag', quiet=True)

    def _on_release(self, _e=None):
        if self._drag_origin is None:
            return
        self._drag_origin = None
        self.canvas.configure(cursor='crosshair')
        if self._drag_job:
            try:
                self.after_cancel(self._drag_job)
            except tk.TclError:
                pass
            self._drag_job = None
        self.render_now('high')

    def _on_wheel(self, e):
        if self.v is None:
            return 'break'
        step = 1.12 if e.delta > 0 else (1 / 1.12)
        self.zoom = max(0.3, min(4.0, self.zoom * step))
        self.lbl_zoom.configure(text='×%.2f' % self.zoom)
        self._display()
        return 'break'

    def reset_view(self):
        self.yaw, self.pitch, self.zoom = 35.0, 26.0, 1.0
        self.lbl_zoom.configure(text='×1.00')
        if self.v is not None:
            self.render_now('high')

    def _on_tex(self):
        self._tex_np = None if not self.var_tex.get() else self._tex_np
        self.render_now(quiet=False)

    def _tex_arrays(self):
        """把当前模型用到的贴图读成 numpy 数组（带缓存）。"""
        if self.v is None or not self.var_tex.get():
            return None
        if getattr(self, '_tex_np', None) is None:
            self._tex_np = {}
        cache = self._tex_np
        for m in self.v.meshes:
            for t in m.tex:
                if not t or t in cache:
                    continue
                src = self._find_texture(t)
                if not src:
                    cache[t] = None
                    continue
                try:
                    img = vtx.Vtx.load(src).image
                    cache[t] = np.array(img.convert('RGBA'))
                except Exception:
                    cache[t] = None
        return {k: v for k, v in cache.items() if v is not None}

    def _on_wire(self):
        if self.v is not None:
            self.render_now('high')

    def _on_only(self):
        if self.v is None:
            return
        if self.var_only.get():
            if self.mesh_filter is None:
                sel = self.mesh_tree.selection()
                self.mesh_filter = int(sel[0]) if sel else 0
        self.render_now('high')

    def _on_mesh_click(self, e):
        if self.mesh_tree.identify_region(e.x, e.y) != 'cell':
            return
        if self.mesh_tree.identify_column(e.x) != '#1':
            return
        row = self.mesh_tree.identify_row(e.y)
        if not row:
            return
        i = int(row)
        if i in self.hidden:
            self.hidden.discard(i)
        else:
            self.hidden.add(i)
        self._update_mesh_row(i)
        if self.v is not None:
            self.render_now('high')
        return 'break'

    def _on_mesh_dbl(self, _e=None):
        sel = self.mesh_tree.selection()
        if not sel or self.v is None:
            return
        self.mesh_filter = int(sel[0])
        self.var_only.set(True)
        self.render_now('high')
        self.status.info('只显示网格：%s' % self.v.meshes[self.mesh_filter].name)

    def show_all_meshes(self):
        self.hidden.clear()
        self.var_only.set(False)
        self.mesh_filter = None
        if self.v is not None:
            for i in range(len(self.v.meshes)):
                self._update_mesh_row(i)
            self.render_now('high')

    # ================================================================ 保存
    def _ready(self):
        if self.paths is None or self.v is None or not self.cur_path:
            self.status.warn('先选择一个模型')
            return False
        return True

    def _center(self):
        pts = np.concatenate([m.v['p'] for m in self.v.meshes]).astype(np.float64)
        return (pts.min(axis=0) + pts.max(axis=0)) * 0.5

    def _confirm(self, desc):
        return messagebox.askyesno(
            '确认修改模型',
            '%s\n\n这会改写游戏模型文件：\n%s\n\n保存前会自动把原版备份到 _备份，确定继续？'
            % (desc, self.cur_path), parent=self)

    def _save_and_reload(self, action):
        path = self.v.path
        try:
            self.v.save(path, backup=self.backup)
        except Exception as e:
            self.status.error('保存失败：%s' % e)
            messagebox.showerror('保存失败', '写入模型失败：\n%s' % e, parent=self)
            return False
        self.status.ok('%s 已保存（%s）' % (os.path.basename(path), action))
        self.load_model(path, force=True)
        return True

    def do_scale(self, k, confirm=True):
        if not self._ready():
            return False
        if k <= 0:
            self.status.warn('缩放系数必须大于 0')
            return False
        desc = '把 %d 个网格整体缩放 %.4g 倍（以整体中心为原点）' % (
            len(self.v.meshes), k)
        if confirm and not self._confirm(desc):
            return False
        o = self._center()
        try:
            for m in self.v.meshes:
                m.scale(k, origin=o)
        except Exception as e:
            self.status.error('变换失败：%s' % e)
            return False
        return self._save_and_reload('缩放 x%.4g' % k)

    def do_rotate_z(self, deg, confirm=True):
        if not self._ready():
            return False
        desc = '把 %d 个网格整体绕 Z 轴旋转 %.4g°（以整体中心为原点）' % (
            len(self.v.meshes), deg)
        if confirm and not self._confirm(desc):
            return False
        o = self._center()
        try:
            for m in self.v.meshes:
                m.rotate_z(deg, origin=o)
        except Exception as e:
            self.status.error('变换失败：%s' % e)
            return False
        return self._save_and_reload('旋转 Z %.4g°' % deg)

    def do_translate(self, dx, dy, dz, confirm=True):
        if not self._ready():
            return False
        desc = '把 %d 个网格整体平移 (%.4g, %.4g, %.4g)' % (
            len(self.v.meshes), dx, dy, dz)
        if confirm and not self._confirm(desc):
            return False
        try:
            for m in self.v.meshes:
                m.translate((dx, dy, dz))
        except Exception as e:
            self.status.error('变换失败：%s' % e)
            return False
        return self._save_and_reload('平移')

    def restore_original(self):
        if not self._ready():
            return
        p = self.v.path
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', '这个模型还没有备份过原始版本。\n'
                                           '第一次保存时会自动建立原版备份。', parent=self)
            return
        if not messagebox.askyesno(
                '还原原版', '把下面这个模型还原成游戏原始版本？\n%s\n\n当前文件会先备份一份。' % p,
                parent=self):
            return
        try:
            self.backup.restore_original(p)
        except Exception as e:
            self.status.error('还原失败：%s' % e)
            return
        self.load_model(p, force=True)
        self.status.ok('%s 已还原为原版' % os.path.basename(p))

    # ================================================================ 变换对话框
    def _param_dialog(self, title, hint, specs):
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.configure(bg=BG)
        dlg.transient(self.winfo_toplevel())
        dlg.resizable(False, False)
        tk.Label(dlg, text=title, bg=BG, fg=GOLD,
                 font=('SimHei', 13, 'bold')).pack(
            anchor='w', padx=18, pady=(14, 2))
        tk.Label(dlg, text=hint, bg=BG, fg=MUTED, font=FONT_SM,
                 wraplength=380, justify='left').pack(anchor='w', padx=18)
        box = tk.Frame(dlg, bg=BG)
        box.pack(fill='x', padx=18, pady=(10, 4))
        vars_ = {}
        for i, (key, label, default) in enumerate(specs):
            tk.Label(box, text=label, bg=BG, fg=FG, font=FONT_UI, anchor='e',
                     width=12).grid(row=i, column=0, sticky='e', pady=4,
                                    padx=(0, 8))
            var = tk.StringVar(value=str(default))
            vars_[key] = var
            e = tk.Entry(box, textvariable=var, bg=PANEL2, fg=FG,
                         insertbackground=FG, relief='flat', width=16,
                         font=FONT_MONO)
            e.grid(row=i, column=1, sticky='w', pady=4, ipady=4)
            if i == 0:
                e.focus_set()
                e.select_range(0, 'end')

        result = {}

        def ok(_e=None):
            try:
                for key, _lbl, _d in specs:
                    result[key] = float(vars_[key].get().strip())
            except ValueError:
                messagebox.showerror('输入有误', '请输入数字。', parent=dlg)
                return
            dlg.destroy()

        dlg.bind('<Return>', ok)
        dlg.bind('<Escape>', lambda e: dlg.destroy())
        bf = tk.Frame(dlg, bg=BG)
        bf.pack(fill='x', padx=18, pady=(8, 14))
        ttk.Button(bf, text='应用', command=ok,
                   style='Accent.TButton').pack(side='right')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(
            side='right', padx=(0, 6))
        dlg.update_idletasks()
        try:
            x = self.winfo_rootx() + 200
            y = self.winfo_rooty() + 140
            dlg.geometry('+%d+%d' % (x, y))
        except tk.TclError:
            pass
        dlg.grab_set()
        dlg.wait_window()
        return result or None

    # ---------------------------------------------------------------- 改贴图
    def _tex_name_list(self):
        """所有可用贴图名（相对 textures 的路径，不带 .vtx）"""
        if self.paths is None:
            return []
        root = self.paths.textures
        names = []
        for dp, _dn, fns in os.walk(root):
            for fn in fns:
                if not fn.lower().endswith('.vtx'):
                    continue
                rel = os.path.relpath(os.path.join(dp, fn), root)
                rel = rel.replace('\\', '/')
                names.append(os.path.splitext(rel)[0])
        names.sort(key=lambda x: (x.count('/'), x.lower()))
        return names

    def dlg_texture(self):
        if not self._ready():
            return
        items = self.v.texture_items()
        if not items:
            messagebox.showinfo('没有材质组', '这个模型没有可改的材质组。', parent=self)
            return

        d = tk.Toplevel(self)
        d.title('更改模型贴图 — %s' % os.path.basename(self.cur_path))
        d.configure(bg=BG)
        d.geometry('720x430')
        d.transient(self)

        tk.Label(d, text='选左侧材质组，再选右侧贴图名。\n'
                         '⚠ 新贴图名必须和原名【等长】（长度不同会让文件整体位移、游戏崩溃）',
                 bg=BG, fg=GOLD, font=FONT_SM, anchor='w', justify='left').pack(
                     fill='x', padx=12, pady=(10, 4))

        body = tk.Frame(d, bg=BG)
        body.pack(fill='both', expand=True, padx=12)

        lf = tk.Frame(body, bg=PANEL)
        lf.pack(side='left', fill='both', expand=True)
        sb = tk.Scrollbar(lf)
        sb.pack(side='right', fill='y')
        lb = tk.Listbox(lf, bg=PANEL2, fg=FG, selectbackground=kit.SELECT_BG,
                        relief='flat', font=FONT_SM, yscrollcommand=sb.set,
                        activestyle='none', exportselection=False)
        lb.pack(side='left', fill='both', expand=True)
        sb.configure(command=lb.yview)

        rows = []
        for (mi, gi, mname, tex) in items:
            rows.append((mi, gi, mname, tex))
            lb.insert('end', '%-24s 组%d   %s' % (mname[:24], gi, tex or '(无)'))

        rf = tk.Frame(body, bg=BG, width=260)
        rf.pack(side='left', fill='y', padx=(10, 0))
        rf.pack_propagate(False)

        tk.Label(rf, text='新贴图名', bg=BG, fg=MUTED, font=FONT_SM,
                 anchor='w').pack(fill='x')
        names = self._tex_name_list()
        v_tex = tk.StringVar()
        cb = ttk.Combobox(rf, textvariable=v_tex, values=names, width=30)
        cb.pack(fill='x', pady=(2, 6))

        lbl_len = tk.Label(rf, text='', bg=BG, fg=GOLD, font=FONT_SM,
                           anchor='w', wraplength=240, justify='left')
        lbl_len.pack(fill='x', pady=(0, 4))

        lbl_state = tk.Label(rf, text='', bg=BG, fg=DIM, font=FONT_SM,
                             anchor='w', wraplength=240, justify='left')
        lbl_state.pack(fill='x', pady=(0, 8))

        def show_cur(_e=None):
            sel = lb.curselection()
            if not sel:
                return
            mi, gi, mname, tex = rows[sel[0]]
            want = len(tex or '')
            same = [n for n in names if len(os.path.basename(n)) == want]
            cb.configure(values=same if same else names)
            v_tex.set(tex or '')
            lbl_len.configure(
                text=('原名 %r（%d 字符）→ 新名也必须 %d 个字符' % (tex, want, want))
                if want else '（这个材质组没有贴图名，不能改）')
            _check()

        def _check(*_a):
            nm = v_tex.get().strip()
            if not nm:
                lbl_state.configure(text='', fg=DIM)
                return
            sel = lb.curselection()
            want = len(rows[sel[0]][3] or '') if sel else 0
            if want and len(os.path.basename(nm)) != want:
                lbl_state.configure(
                    text='× 长度不符：原文 %d 字符，当前 %d 字符'
                         % (want, len(os.path.basename(nm))), fg=ERR)
                return
            hit = self._find_texture(nm)
            if hit:
                lbl_state.configure(text='√ 找到：%s' % os.path.basename(hit), fg=OK)
            else:
                lbl_state.configure(text='× 找不到这个贴图文件（名字写对了吗？）', fg=ERR)

        v_tex.trace_add('write', _check)
        lb.bind('<<ListboxSelect>>', show_cur)

        def apply_to(all_groups=False):
            sel = lb.curselection()
            if not sel and not all_groups:
                messagebox.showinfo('先选一项', '先在左边选一个材质组。', parent=d)
                return
            nm = v_tex.get().strip()
            if not nm:
                messagebox.showinfo('先填贴图名', '请填或选一个新贴图名。', parent=d)
                return
            if not self._find_texture(nm):
                if not messagebox.askyesno('贴图不存在',
                                           '找不到 %s.vtx，仍然写入吗？\n（游戏里会显示成空白/粉色）' % nm,
                                           parent=d):
                    return
            targets = []
            if all_groups:
                targets = [(mi, gi) for (mi, gi, _a, _b) in rows]
            else:
                mi, gi, _m, _t = rows[sel[0]]
                targets = [(mi, gi)]
            if not messagebox.askyesno(
                    '确认改贴图',
                    '把 %d 个材质组的贴图改成：\n\n%s\n\n会改写模型文件：\n%s\n\n继续？'
                    % (len(targets), nm, self.cur_path), parent=self):
                return
            done = 0
            for (mi, gi) in targets:
                try:
                    self.v.replace_texture(mi, gi, nm)
                    done += 1
                except Exception as e:
                    messagebox.showerror('修改失败', str(e), parent=d)
                    return
            if self._save_and_reload('改贴图 %s（%d 组）' % (nm, done)):
                d.destroy()

        bf = tk.Frame(d, bg=BG)
        bf.pack(fill='x', pady=10, padx=12)
        ttk.Button(bf, text='应用到选中', command=lambda: apply_to(False),
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='应用到全部组', command=lambda: apply_to(True)).pack(
            side='left', padx=8)
        ttk.Button(bf, text='关闭', command=d.destroy).pack(side='right')

        if rows:
            lb.selection_set(0)
            show_cur()

    def dlg_scale(self):
        if not self._ready():
            return
        r = self._param_dialog(
            '整体缩放', '所有网格以整体中心为原点等比缩放。1.0 = 原大，0.5 = 缩小一半。',
            [('k', '缩放系数', 1.0)])
        if not r:
            return
        self.do_scale(r['k'])

    def dlg_rotate(self):
        if not self._ready():
            return
        r = self._param_dialog(
            '整体旋转 Z', '所有网格绕 Z 轴（竖直轴）旋转，正数为逆时针。',
            [('deg', '角度（度）', 90.0)])
        if not r:
            return
        self.do_rotate_z(r['deg'])

    def dlg_translate(self):
        if not self._ready():
            return
        r = self._param_dialog(
            '整体平移', '所有网格沿世界坐标平移。单位与模型一致，通常 1~100。',
            [('dx', 'X 偏移', 0.0), ('dy', 'Y 偏移', 0.0), ('dz', 'Z 偏移', 0.0)])
        if not r:
            return
        self.do_translate(r['dx'], r['dy'], r['dz'])

    # ================================================================ 导出
    def _build_tex_index(self):
        idx = {}
        if self.paths is None:
            return idx
        root = self.paths.textures
        for dp, _dn, fns in os.walk(root):
            for fn in fns:
                if not fn.lower().endswith('.vtx'):
                    continue
                full = os.path.join(dp, fn)
                rel = os.path.relpath(full, root).replace('\\', '/')
                idx[rel.lower()] = full
                idx.setdefault(os.path.basename(rel).lower(), full)
        return idx

    def _find_texture(self, name):
        """把模型里记录的贴图名（如 GUI/main/x 或 ant）解析成 vtx 路径。"""
        if not name:
            return ''
        direct = os.path.join(self.paths.textures,
                              name.replace('/', os.sep) + '.vtx')
        if os.path.isfile(direct):
            return direct
        if self._tex_index is None:
            self._tex_index = self._build_tex_index()
        key = (name + '.vtx').lower()
        hit = self._tex_index.get(key)
        if hit:
            return hit
        return self._tex_index.get(os.path.basename(name).lower() + '.vtx', '')

    def export_obj(self):
        if not self._ready():
            return
        from core import gamepaths as _gp
        st = _gp.load_settings()
        last = st.get('obj_export_dir') or ''
        if not (last and os.path.isdir(last)):
            last = ''
        out = filedialog.askdirectory(title='选择 OBJ 导出目录',
                                      initialdir=last or None, parent=self)
        if not out:
            return
        st['obj_export_dir'] = out
        _gp.save_settings(st)
        out = os.path.abspath(out)
        try:
            self.v.export_obj(out)
        except Exception as e:
            self.status.error('导出 OBJ 失败：%s' % e)
            messagebox.showerror('导出失败', '写入 OBJ 失败：\n%s' % e, parent=self)
            return

        texdir = os.path.join(out, 'textures')
        os.makedirs(texdir, exist_ok=True)
        seen = {}
        missing = []
        for m in self.v.meshes:
            for t in m.tex:
                if not t or t in seen:
                    continue
                src = self._find_texture(t)
                if not src:
                    missing.append(t)
                    seen[t] = None
                    continue
                png = os.path.basename(t.replace('\\', '/')) + '.png'
                try:
                    img = vtx.Vtx.load(src).image
                    img.save(os.path.join(texdir, png))
                    seen[t] = png
                except Exception as e:
                    missing.append('%s（%s）' % (t, e))
                    seen[t] = None

        # 给 mtl 补上贴图引用，双击 obj 就能看到颜色
        mtl = os.path.join(out, 'model.mtl')
        if os.path.isfile(mtl):
            try:
                with open(mtl, 'r', encoding='ascii', errors='replace') as f:
                    lines = f.read().splitlines()
                new = []
                for ln in lines:
                    new.append(ln)
                    if ln.startswith('newmtl '):
                        mat = ln[7:].strip()
                        png = seen.get(mat)
                        if png:
                            new.append('map_Kd textures/%s' % png)
                with open(mtl, 'w', encoding='ascii', newline='\n') as f:
                    f.write('\n'.join(new) + '\n')
            except OSError:
                pass

        ok_n = sum(1 for v in seen.values() if v)
        self.status.ok('已导出 OBJ 到 %s（%d 张贴图 → textures\\）'
                       % (out, ok_n))
        if missing:
            messagebox.showwarning(
                '部分贴图缺失',
                '以下 %d 张网格贴图在 data\\textures 里找不到或不合法，已跳过：\n\n%s'
                % (len(missing), '\n'.join(missing[:12])), parent=self)
        else:
            messagebox.showinfo('导出完成',
                                '已导出 %s\n\n贴图已转成 PNG 放在 textures\\ 下，'
                                'model.mtl 也已写入 map_Kd。\n缺失贴图：0'
                                % os.path.basename(out), parent=self)

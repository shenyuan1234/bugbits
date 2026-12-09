# -*- coding: utf-8 -*-
"""地形页：地表高度雕刻（抬升 / 压低 / 平整 / 平滑），实时预览。"""
import math
import os
import tkinter as tk
from tkinter import ttk, messagebox

import numpy as np
from PIL import Image, ImageDraw, ImageTk

from app import Page
from core import v3d
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, FONT_UI_B, \
    FONT_SM, FONT_MONO


class TerrainCanvas(tk.Canvas):
    def __init__(self, parent, **kw):
        tk.Canvas.__init__(self, parent, bg='#0b0d12', highlightthickness=0,
                           bd=0, **kw)
        self._photo = None
        self.img = None
        self.top = None
        self.brush_r = 30.0
        self.on_paint = None
        self.on_commit = None
        self._painting = False
        self.cursor = None
        self.enable_paint = True
        self.on_rotate = None
        self._last = None
        self.bind('<Configure>', self._on_conf)
        self.bind('<B1-Motion>', self._drag)
        self.bind('<ButtonPress-1>', self._press)
        self.bind('<ButtonRelease-1>', self._release)
        self.bind('<Motion>', self._move)
        self.bind('<Leave>', lambda e: self._hide_cursor())

    def set_image(self, img, top):
        self.img = img
        self.top = top
        self._photo = ImageTk.PhotoImage(img)
        self.delete('all')
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        self.create_image(w // 2, h // 2, image=self._photo)
        self.cursor = self.create_oval(0, 0, 0, 0, outline='#ffb454', width=2,
                                       dash=(4, 3))
        self.refresh_cursor()

    def _on_conf(self, _e):
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        if self._photo is not None:
            for item in self.find_all():
                if self.type(item) == 'image':
                    self.coords(item, w // 2, h // 2)
        self.refresh_cursor()

    def _wpos(self, ev):
        if not self.top:
            return None
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        # 图片居中放置，与 top 的坐标系对齐
        sx = ev.x - (w * 0.5 - self.top.width * 0.5)
        sy = ev.y - (h * 0.5 - self.top.height * 0.5)
        return self.top.to_world(sx, sy)

    def _move(self, ev):
        self.refresh_cursor(ev.x, ev.y)

    def refresh_cursor(self, x=None, y=None):
        if self.cursor is None or not self.top or not self.enable_paint:
            self._hide_cursor()
            return
        if x is None:
            x = self.winfo_width() // 2
            y = self.winfo_height() // 2
        r = self.brush_r * self.top.scale
        self.coords(self.cursor, x - r, y - r, x + r, y + r)

    def _hide_cursor(self):
        if self.cursor:
            self.coords(self.cursor, -100, -100, -100, -100)

    def _press(self, ev):
        self._last = (ev.x, ev.y)
        if not self.enable_paint:
            return
        self._painting = True
        self._drag(ev)

    def _drag(self, ev):
        if not self.enable_paint:
            if self.on_rotate and self._last:
                self.on_rotate(ev.x - self._last[0], ev.y - self._last[1])
                self._last = (ev.x, ev.y)
            return
        if not self._painting:
            return
        p = self._wpos(ev)
        if p and self.on_paint:
            self.on_paint(p[0], p[1])
        self.refresh_cursor(ev.x, ev.y)

    def _release(self, ev):
        if self.enable_paint and self._painting and self.on_commit:
            self.on_commit()
        self._painting = False
        self._last = None


class TerrainPage(Page):
    MODES = [('raise', '抬升'), ('lower', '压低'), ('flatten', '平整'), ('smooth', '平滑')]

    def build(self):
        self.header()
        P = self.paths
        self.world_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.model_worlds)
                                if f.lower().endswith('.v3d'))
        self.v = None
        self.mesh = None
        self.undo = []
        self.dirty = False
        self.top = None
        self._pending = None
        self.yaw = 35.0
        self.pitch = 26.0

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='世界', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_world = tk.StringVar(value=self.world_ids[0] if self.world_ids else '')
        cb = ttk.Combobox(bar, textvariable=self.v_world, values=self.world_ids,
                          width=12, state='readonly')
        cb.pack(side='left', padx=6)
        cb.bind('<<ComboboxSelected>>', lambda e: self.load_world())
        tk.Label(bar, text='网格', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left',
                                                                       padx=(10, 0))
        self.v_mesh = tk.StringVar()
        self.cb_mesh = ttk.Combobox(bar, textvariable=self.v_mesh, width=18,
                                    state='readonly')
        self.cb_mesh.pack(side='left', padx=6)
        self.cb_mesh.bind('<<ComboboxSelected>>', lambda e: self.pick_mesh())
        ttk.Button(bar, text='保存地形', command=self.save_world,
                   style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='撤销', command=self.do_undo).pack(side='right', padx=3)
        ttk.Button(bar, text='还原原版', command=self.restore).pack(side='right', padx=3)

        tools = tk.Frame(self, bg=PANEL)
        tools.pack(fill='x', padx=22, pady=(0, 8))
        self.mode = tk.StringVar(value='raise')
        for key, label in self.MODES:
            tk.Radiobutton(tools, text=label, value=key, variable=self.mode,
                           bg=PANEL, fg=FG, selectcolor=PANEL2, activebackground=PANEL,
                           activeforeground=GOLD, font=FONT_UI,
                           command=self.redraw).pack(side='left', padx=(12, 2), pady=6)
        tk.Label(tools, text='半径', bg=PANEL, fg=MUTED, font=FONT_SM).pack(
            side='left', padx=(18, 4))
        self.v_r = tk.DoubleVar(value=30.0)
        sc = ttk.Scale(tools, from_=5, to=160, variable=self.v_r, length=140,
                       command=lambda *a: self._r_changed())
        sc.pack(side='left')
        tk.Label(tools, text='强度', bg=PANEL, fg=MUTED, font=FONT_SM).pack(
            side='left', padx=(18, 4))
        self.v_s = tk.DoubleVar(value=6.0)
        ttk.Scale(tools, from_=-30, to=30, variable=self.v_s, length=140).pack(side='left')
        self.var_3d = tk.BooleanVar(value=False)
        ttk.Checkbutton(tools, text='3D 观察', variable=self.var_3d,
                        command=self._on_view).pack(side='right', padx=(0, 8))
        self.var_tex = tk.BooleanVar(value=False)
        ttk.Checkbutton(tools, text='贴图', variable=self.var_tex,
                        command=self._on_view).pack(side='right', padx=(0, 8))
        self.var_meshes = tk.BooleanVar(value=False)
        ttk.Checkbutton(tools, text='模型', variable=self.var_meshes,
                        command=self._on_view).pack(side='right', padx=(0, 8))
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))
        self.lbl_info = tk.Label(body, text='', bg=BG, fg=MUTED, font=FONT_SM,
                                 anchor='w')
        self.lbl_info.pack(fill='x', pady=(0, 4))
        self.cv = TerrainCanvas(body, height=560)
        self.cv.pack(fill='both', expand=True)
        self.cv.on_paint = self.paint
        self.cv.on_commit = self.commit
        self.cv.on_rotate = self._rotate
        self.cv.bind('<Configure>', lambda e: self._schedule_redraw(), add='+')

        tk.Label(body, text='提示：鼠标左键在地形上拖动即可雕刻；「平整」把区域内顶点拉到同一高度，'
                            '「平滑」做邻域平均。改完点「保存地形」才写入 v3d（会自动重算法线）。',
                 bg=BG, fg=DIM, font=FONT_SM, anchor='w').pack(fill='x', pady=(6, 0))

        self.load_world()

    # ------------------------------------------------------------------
    def load_world(self):
        wid = self.v_world.get()
        if not wid:
            return
        p = os.path.join(self.paths.model_worlds, wid + '.v3d')
        try:
            self.v = v3d.V3D.load(p)
        except Exception as e:
            self.status.error('模型读取失败：%s' % e)
            return
        self.dirty = False
        self.undo = []
        names = ['%s (%d tris)' % (m.name, m.tris) for m in self.v.meshes]
        self.cb_mesh.configure(values=names)
        if names:
            idx = 0
            for i, m in enumerate(self.v.meshes):
                if m.name.lower() == 'ground':
                    idx = i
                    break
            self.cb_mesh.current(idx)
            self.v_mesh.set(names[idx])
            self.mesh = self.v.meshes[idx]
        self.redraw()

    def pick_mesh(self):
        i = self.cb_mesh.current()
        if 0 <= i < len(self.v.meshes):
            self.mesh = self.v.meshes[i]
            self.redraw()

    def _r_changed(self):
        self.cv.brush_r = self.v_r.get()
        self.cv.refresh_cursor()

    def _on_view(self):
        self.cv.enable_paint = not self.var_3d.get()
        self.cv.refresh_cursor()
        self._do_redraw()

    def _rotate(self, dx, dy):
        self.yaw = (self.yaw + dx * 0.5) % 360.0
        self.pitch = max(-85.0, min(85.0, self.pitch - dy * 0.4))
        self._schedule_redraw()

    def _meshes_now(self):
        if self.var_meshes.get() and self.v:
            return list(self.v.meshes)
        return [self.mesh] if self.mesh else []

    def _tex_now(self, meshes):
        if not self.var_tex.get():
            return None
        names = set()
        for m in meshes:
            names.update([t for t in m.tex if t])
        return common.load_tex_arrays(self.paths, names)

    def _render(self, w, h):
        """返回 (PIL 图, TopView 或 None)。"""
        meshes = self._meshes_now()
        if not meshes:
            return None, None
        tex = self._tex_now(meshes)
        if self.var_3d.get():
            img = v3d.render(meshes, w, h, yaw=self.yaw, pitch=self.pitch,
                             tex_imgs=tex, use_tex=bool(tex), alpha_cut=0)
            return img, None
        lo = hi = None
        for m in meshes:
            p = m.v['p']
            pl = np.stack([p[:, 0], p[:, 2]], axis=1)
            l, hh = pl.min(axis=0), pl.max(axis=0)
            lo = l if lo is None else np.minimum(lo, l)
            hi = hh if hi is None else np.maximum(hi, hh)
        top = v3d.TopView(lo, hi, w, h, pad=8)
        if tex is not None or self.var_meshes.get():
            img = v3d.render_top(meshes, top, w, h, tex_imgs=tex,
                                 use_tex=bool(tex), plane=(0, 2), up=1, alpha_cut=0)
        else:
            img = v3d.render_terrain(self.mesh, top, width=w, height=h,
                                     plane=(0, 2), up=1)
        return img, top

    def redraw(self):
        if not self.mesh:
            return
        w = max(400, self.cv.winfo_width())
        h = max(300, self.cv.winfo_height())
        if w < 60:
            w, h = 900, 560
        img, top = self._render(w, h)
        if img is None:
            return
        self.cv.brush_r = self.v_r.get()
        self.cv.set_image(img, top)
        m = self.mesh
        ys = m.v['p'][:, 1]
        self.lbl_info.configure(text='%d 顶点 · %d 三角形 · 高度 %.1f ~ %.1f'
                                % (m.vc, m.tris, float(ys.min()), float(ys.max())))

    # ------------------------------------------------------------------ 画笔
    def paint(self, wx, wy):
        m = self.mesh
        if m is None:
            return
        r = float(self.v_r.get())
        strength = float(self.v_s.get())
        p = m.v['p']
        d2 = (p[:, 0] - wx) ** 2 + (p[:, 2] - wy) ** 2
        mask = d2 <= r * r
        if not mask.any():
            return
        if not self.undo or self.undo[-1].shape != p[:, 1].shape:
            self.undo.append(p[:, 1].copy())
        if len(self.undo) > 30:
            self.undo.pop(0)
        mode = self.mode.get()
        t = 1.0 - (d2[mask].astype('float64') ** 0.5) / r
        fall = t * t * (3 - 2 * t)
        if mode == 'raise':
            p[mask, 1] += (fall * strength).astype('float32')
        elif mode == 'lower':
            p[mask, 1] -= (fall * strength).astype('float32')
        elif mode == 'flatten':
            target = float(p[mask, 1].mean())
            p[mask, 1] = (p[mask, 1] * (1 - fall * 0.35) + target * fall * 0.35).astype('float32')
        elif mode == 'smooth':
            self._smooth(mask, fall)
        self.dirty = True
        self._schedule_redraw()

    def _smooth(self, mask, fall):
        """邻域平均（按索引连通性）。"""
        m = self.mesh
        p = m.v['p']
        acc = np.zeros(m.vc, dtype='float64')
        cnt = np.zeros(m.vc, dtype='float64')
        idx = m.idx.astype('int64').reshape(-1, 3)
        for a, b, c in ((0, 1), (1, 2), (2, 0)):
            i0, i1 = idx[:, a], idx[:, b]
            np.add.at(acc, i0, p[i1, 1])
            np.add.at(acc, i1, p[i0, 1])
            np.add.at(cnt, i0, 1)
            np.add.at(cnt, i1, 1)
        cnt[cnt == 0] = 1
        avg = acc / cnt
        sel = mask
        p[sel, 1] = (p[sel, 1] * (1 - fall * 0.5) + avg[sel] * fall * 0.5).astype('float32')

    def _schedule_redraw(self):
        if self._pending:
            self.after_cancel(self._pending)
        self._pending = self.after(80, self._do_redraw)

    def _do_redraw(self):
        self._pending = None
        if self.mesh is None:
            return
        w = max(300, self.cv.winfo_width())
        h = max(240, self.cv.winfo_height())
        img, top = self._render(w, h)
        if img is None:
            return
        self.cv.set_image(img, top)
        self.cv.refresh_cursor()

    def commit(self):
        self._do_redraw()

    def do_undo(self):
        if not self.undo or self.mesh is None:
            self.status.info('没有可撤销的操作')
            return
        z = self.undo.pop()
        self.mesh.v['p'][:, 1] = z
        self.dirty = True
        self._do_redraw()
        self.status.ok('已撤销一步')

    # ------------------------------------------------------------------ 保存
    def save_world(self):
        if not self.v or not self.dirty:
            self.status.info('地形没有改动')
            return
        if not messagebox.askyesno('保存地形', '把所有改过的网格写回 %s.v3d？\n'
                                    '（会自动重算法线，并先备份原文件）' % self.v_world.get()):
            return
        for m in self.v.meshes:
            m.recompute_normals()
        try:
            self.v.save(self.v.path, backup=self.backup)
        except Exception as e:
            self.status.error('保存失败：%s' % e)
            return
        self.dirty = False
        self.undo = []
        self.status.ok('地形已保存到 %s.v3d' % self.v_world.get())

    def restore(self):
        wid = self.v_world.get()
        p = os.path.join(self.paths.model_worlds, wid + '.v3d')
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', '这个地形还没有备份过。')
            return
        if not messagebox.askyesno('还原', '还原 %s 的原始地形？' % wid):
            return
        self.backup.restore_original(p)
        self.load_world()
        self.status.ok('%s 地形已还原' % wid)

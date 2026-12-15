# -*- coding: utf-8 -*-
"""世界页：9 张地图的路径点、出生点、道具、光照、雾与相机，可视化编辑。"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from PIL import Image, ImageTk

from app import Page
from core import vscdoc, v3d, vtx
from core.vscdoc import SLine
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, BORDER, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM, FONT_MONO

WORLD_PARAMS = [
    ('Width', '宽度', 'float'), ('Height', '高度', 'float'),
    ('Offset', '中心偏移', 'text'), ('FlyHeight', '飞行高度', 'float'),
    ('FogType', '雾类型', 'text'), ('FogColor', '雾颜色', 'text'),
    ('FogStart', '雾开始', 'float'), ('FogEnd', '雾结束', 'float'),
    ('MinAngle', '最小俯角', 'float'), ('MaxYaw', '最大偏航', 'float'),
    ('MinCamDistance', '最近相机', 'float'), ('MaxCamDistance', '最远相机', 'float'),
    ('AmbientSfx', '环境音', 'text'), ('DustParticle', '尘土颜色', 'text'),
    ('DustType', '尘土类型', 'text'), ('WindParticle', '风粒子', 'text'),
]

ENTITY_COLORS = {
    'WAYPOINT': '#5aa2ff', 'START': '#41c07a', 'FLOWER': '#ffb454',
    'LIGHT': '#ffe066', 'STATIC': '#c792ea',
}
ENTITY_CN = {'WAYPOINT': '路点', 'START': '出生点', 'FLOWER': '花', 'LIGHT': '灯光',
             'STATIC': '布景'}


class WorldEntity(object):
    def __init__(self, name, cls, spawn_line, open_line, close_idx):
        self.name = name
        self.cls = cls
        self.spawn_line = spawn_line
        self.open_line = open_line
        self.close_idx = close_idx
        self.props = {}

    @property
    def pos(self):
        t = self.props.get('Position')
        if not t:
            return None
        try:
            f = [float(x) for x in t.value.split()[:3]]
        except ValueError:
            return None
        return f if len(f) == 3 else None


class MapCanvas(tk.Canvas):
    def __init__(self, parent, **kw):
        tk.Canvas.__init__(self, parent, bg='#0c0e13', highlightthickness=0, bd=0, **kw)
        self.bg_img = None
        self._photo = None
        self.bounds = (0, 0, 100, 100)
        self.scale = 1.0
        self.ox = 0
        self.oy = 0
        self.zoom = 1.0
        self.entities = []
        self.selected = None
        self.on_move = None
        self.on_select = None
        self._drag = None
        self._pan = None
        self.bind('<Configure>', lambda e: self.fit())
        self.bind('<Button-1>', self._down)
        self.bind('<B1-Motion>', self._move)
        self.bind('<ButtonRelease-1>', self._up)
        self.bind('<Button-3>', self._rclick)
        self.bind('<MouseWheel>', self._wheel)
        self.bind('<Button-2>', self._pan_start)
        self.bind('<B2-Motion>', self._pan_move)
        self.context_menu = None

    # ---- 坐标 ----
    def set_bounds(self, lo, hi):
        self.bounds = (lo[0], lo[1], hi[0], hi[1])
        self.fit()

    def fit(self):
        x0, y0, x1, y1 = self.bounds
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        span = max(x1 - x0, y1 - y0, 1e-6)
        self.scale = min(w, h) * 0.92 / span
        self.ox = w * 0.5 - (x0 + x1) * 0.5 * self.scale
        self.oy = h * 0.5 + (y0 + y1) * 0.5 * self.scale
        self.redraw()
    def to_screen(self, x, y):
        return (self.ox + x * self.scale, self.oy - y * self.scale)

    def to_world(self, sx, sy):
        return ((sx - self.ox) / self.scale, (self.oy - sy) / self.scale)

    # ---- 绘制 ----
    def set_background(self, img, world_bounds=None):
        self.bg_img = img
        self.bg_bounds = world_bounds
        self.redraw()

    def set_entities(self, ents):
        self.entities = ents
        self.redraw()

    def redraw(self):
        self.delete('all')
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        if self.bg_img is not None and self.bg_bounds:
            lo, hi = self.bg_bounds
            x0, y0 = self.to_screen(lo[0], hi[1])
            x1, y1 = self.to_screen(hi[0], lo[1])
            tw = max(1, int(x1 - x0))
            th = max(1, int(y1 - y0))
            im = self.bg_img.resize((tw, th), Image.BILINEAR)
            self._photo = ImageTk.PhotoImage(im)
            self.create_image(x0, y0, image=self._photo, anchor='nw')
        # 连线
        by_name = {e.name: e for e in self.entities}
        for e in self.entities:
            t = e.props.get('ConnectTo')
            if not t:
                continue
            p = e.pos
            if not p:
                continue
            for tok in t.tokens[1:]:
                tgt = by_name.get(tok[0])
                if not tgt or not tgt.pos:
                    continue
                x1, y1 = self.to_screen(p[0], p[1])
                x2, y2 = self.to_screen(tgt.pos[0], tgt.pos[1])
                col = '#2c3a55' if e.cls == 'WAYPOINT' else '#243044'
                self.create_line(x1, y1, x2, y2, fill=col, width=1)
        # 实体
        for e in self.entities:
            p = e.pos
            if not p:
                continue
            x, y = self.to_screen(p[0], p[1])
            col = ENTITY_COLORS.get(e.cls, '#8b93a7')
            r = 5 if e.cls in ('WAYPOINT', 'START') else 4
            sel = (e is self.selected)
            if e.cls == 'WAYPOINT':
                self.create_oval(x - r, y - r, x + r, y + r, fill=col,
                                 outline='#ffffff' if sel else col, width=2 if sel else 1)
            elif e.cls == 'START':
                self.create_polygon(x, y - 6, x + 6, y + 4, x - 6, y + 4, fill=col,
                                    outline='#fff' if sel else '')
            else:
                self.create_rectangle(x - r, y - r, x + r, y + r, fill=col,
                                      outline='#fff' if sel else col)
            if sel or e.cls in ('START',):
                self.create_text(x, y - 10, text=e.name, fill='#dfe5f0', font=('SimHei', 8))

    # ---- 交互 ----
    def _pick(self, sx, sy):
        best = None
        bd = 12
        for e in self.entities:
            p = e.pos
            if not p:
                continue
            x, y = self.to_screen(p[0], p[1])
            d = ((x - sx) ** 2 + (y - sy) ** 2) ** 0.5
            if d < bd:
                bd = d
                best = e
        return best

    def _down(self, ev):
        e = self._pick(ev.x, ev.y)
        self.selected = e
        self._drag = e
        if self.on_select:
            self.on_select(e)
        self.redraw()

    def _move(self, ev):
        if not self._drag:
            return
        x, y = self.to_world(ev.x, ev.y)
        p = self._drag.pos
        if p:
            p[0], p[1] = x, y
        if self.on_move:
            self.on_move(self._drag)
        self.redraw()

    def _up(self, ev):
        self._drag = None

    def _rclick(self, ev):
        e = self._pick(ev.x, ev.y)
        if self.context_menu:
            self.context_menu.destroy()
        m = tk.Menu(self, tearoff=0)
        if e:
            m.add_command(label='编辑属性', command=lambda: self.on_select and self.on_select(e))
            m.add_command(label='从这里连到其它路点…',
                          command=lambda: self.page.connect_from(e))
            m.add_command(label='删除实体', command=lambda: self.page.delete_entity(e))
        else:
            x, y = self.to_world(ev.x, ev.y)
            m.add_command(label='在这里新增路点',
                          command=lambda: self.page.add_waypoint(x, y))
            m.add_command(label='在这里新增花朵',
                          command=lambda: self.page.add_flower('flower', x, y))
            m.add_command(label='在这里新增莲花',
                          command=lambda: self.page.add_flower('lotus', x, y))
            m.add_command(label='在这里新增仙人掌',
                          command=lambda: self.page.add_flower('cactus', x, y))
        m.tk_popup(ev.x_root, ev.y_root)
        self.context_menu = m

    def _wheel(self, ev):
        if ev.delta > 0:
            self.zoom *= 1.1
        else:
            self.zoom /= 1.1
        self.redraw()

    def _pan_start(self, ev):
        self._pan = (ev.x, ev.y, self.ox, self.oy)

    def _pan_move(self, ev):
        if not self._pan:
            return
        x0, y0, ox, oy = self._pan
        self.ox = ox + (ev.x - x0)
        self.oy = oy + (ev.y - y0)
        self.redraw()


class WorldsPage(Page):
    def build(self):
        self.header()
        P = self.paths
        self.world_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.worlds_script)
                                if f.lower().endswith('.vsc'))
        self.docs = {}
        self.dirty = set()
        self.cur = None
        self.entities = []
        self.selected = None
        self.bg_cache = {}
        self._scale_file = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), '资源', 'world_scales.json')
        self._scales = self._load_scales()

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='地图', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_world = tk.StringVar(value=self.world_ids[0] if self.world_ids else '')
        cb = ttk.Combobox(bar, textvariable=self.v_world, values=self.world_ids,
                          width=14, state='readonly')
        cb.pack(side='left', padx=8)
        cb.bind('<<ComboboxSelected>>', lambda e: self.load_world(self.v_world.get()))
        self.lbl_stat = tk.Label(bar, text='', bg=BG, fg=MUTED, font=FONT_SM)
        self.lbl_stat.pack(side='left', padx=8)
        ttk.Button(bar, text='全部保存', command=self.save_all).pack(side='right', padx=3)
        ttk.Button(bar, text='还原本篇', command=self.restore_current).pack(side='right', padx=3)
        ttk.Button(bar, text='保存本篇', command=self.save_current,
                   style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='新增仙人掌',
                   command=lambda: self.add_flower('cactus')).pack(side='right', padx=3)
        ttk.Button(bar, text='新增莲花',
                   command=lambda: self.add_flower('lotus')).pack(side='right', padx=3)
        ttk.Button(bar, text='新增花朵',
                   command=lambda: self.add_flower('flower')).pack(side='right', padx=3)
        ttk.Button(bar, text='新增路点', command=lambda: self.add_waypoint()).pack(
            side='right', padx=3)
        self.var_tex = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='贴图', variable=self.var_tex,
                        command=self._on_view).pack(side='right', padx=(0, 8))
        self.var_meshes = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text='模型', variable=self.var_meshes,
                        command=self._on_view).pack(side='right', padx=(0, 8))
        tk.Label(bar, text='缩放 %', bg=BG, fg=MUTED, font=FONT_SM).pack(
            side='right', padx=(6, 2))
        self.v_scale = tk.StringVar(value='100')
        sp = ttk.Spinbox(bar, from_=10, to=300, increment=5, width=5,
                         textvariable=self.v_scale, command=self._on_scale)
        sp.pack(side='right')
        sp.bind('<Return>', lambda e: self._on_scale())
        sp.bind('<FocusOut>', lambda e: self._on_scale())
        tk.Label(bar, text='贴图已顺时针旋转 270°', bg=BG, fg=MUTED,
                 font=FONT_SM).pack(side='right', padx=(0, 8))

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))
        left = tk.Frame(body, bg=PANEL, width=250)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        tk.Label(left, text='实体', bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=10, pady=(8, 4))
        self.ent_lst = tk.Listbox(left, bg=PANEL, fg=FG, font=FONT_SM, relief='flat',
                                  highlightthickness=0, bd=0, width=30,
                                  selectbackground=kit.SEL, selectforeground=GOLD,
                                  activestyle='none')
        self.ent_lst.pack(fill='both', expand=True, padx=4, pady=4)
        self.ent_lst.bind('<<ListboxSelect>>', lambda e: self._pick_from_list())

        right = tk.Frame(body, bg=BG)
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))
        side = tk.Frame(right, bg=BG, width=392)
        side.pack(side='right', fill='y', padx=(10, 0))
        side.pack_propagate(False)
        self.canvas = MapCanvas(right, height=430)
        self.canvas.pack(side='left', fill='both', expand=True)
        self.canvas.page = self
        self.canvas.on_select = self.on_select_entity
        self.canvas.on_move = self.on_move_entity

        self.props_card = kit.Card(side, '实体属性', '拖动地图上的点即可移动')
        self.props_card.pack(fill='x')
        self.props_box = self.props_card.content

        self.params_card = kit.Card(side, '世界参数')
        self.params_card.pack(fill='both', expand=True, pady=(8, 0))
        self.pform = kit.Form(self.params_card.content, label_width=9)
        for k, lab, kind in WORLD_PARAMS:
            self.pform.add(k, lab, kind='text', width=15)

        self.load_world(self.v_world.get())

    # ------------------------------------------------------------------
    def load_world(self, wid):
        if not wid:
            return
        self.v_world.set(wid)
        self.cur = wid
        path = os.path.join(self.paths.worlds_script, wid + '.vsc')
        if wid not in self.docs:
            self.docs[wid] = vscdoc.VscDoc.load(path)
        doc = self.docs[wid]
        self._wvals = {k: doc.get(k, '') for k, _, _ in WORLD_PARAMS}
        self.pform.set_values(self._wvals)
        self.parse_entities(doc)
        self.lbl_stat.configure(text='%d 个实体 · %d 条连线' % (
            len(self.entities), sum(len(e.props['ConnectTo'].tokens) - 1
                                    for e in self.entities if 'ConnectTo' in e.props)))
        self.v_scale.set('%d' % round(self._cur_scale()))
        self.show_background(wid)
        self.refresh_list()

    def _on_view(self):
        self.bg_cache = {}
        self._scale_file = os.path.join(os.path.dirname(os.path.dirname(
            os.path.abspath(__file__))), '资源', 'world_scales.json')
        self._scales = self._load_scales()
        if self.cur:
            self.show_background(self.cur)

    def show_background(self, wid):
        rot = 270
        key = (wid, self.var_tex.get(), self.var_meshes.get())
        if key in self.bg_cache:
            img, bounds = self.bg_cache[key]
            self.canvas.set_background(img, bounds)
            self.set_bounds_from_entities(bounds)
            return
        p = os.path.join(self.paths.model_worlds, wid + '.v3d')
        img, bounds = None, None
        if os.path.isfile(p):
            try:
                v, ground = v3d.load_world(p)
                if ground is not None:
                    import numpy as _np
                    pl = v3d.plane_points(ground, (0, 2), rot)
                    lo, hi = pl.min(axis=0), pl.max(axis=0)
                    bg_bounds, img_size = self._fit_bounds(lo, hi)
                    top = v3d.TopView(lo, hi, img_size[0], img_size[1], pad=0)
                    meshes = v.meshes if self.var_meshes.get() else [ground]
                    tex = None
                    if self.var_tex.get():
                        names = set()
                        for m in meshes:
                            names.update([t for t in m.tex if t])
                        tex = common.load_tex_arrays(self.paths, names)
                    if tex is not None or self.var_meshes.get():
                        img = v3d.render_top(meshes, top, img_size[0], img_size[1],
                                             tex_imgs=tex, use_tex=bool(tex),
                                             plane=(0, 2), up=1, alpha_cut=0,
                                             rotate=rot)
                    else:
                        img = v3d.render_terrain(ground, top, width=img_size[0],
                                                 height=img_size[1], plane=(0, 2),
                                                 up=1, rotate=rot)
                    bounds = bg_bounds
            except Exception:
                img, bounds = None, None
        self.bg_cache[key] = (img, bounds)
        self.canvas.set_background(img, bounds)
        self.set_bounds_from_entities(bounds)

    def _load_scales(self):
        try:
            import json
            with open(self._scale_file, 'r', encoding='utf-8') as f:
                d = json.load(f)
            return {k: float(v) for k, v in d.items()}
        except Exception:
            return {}

    def _save_scales(self):
        try:
            import json
            os.makedirs(os.path.dirname(self._scale_file), exist_ok=True)
            with open(self._scale_file, 'w', encoding='utf-8') as f:
                json.dump(self._scales, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _cur_scale(self):
        wid = self.cur or ''
        if wid in self._scales:
            return self._scales[wid]
        return 100.0

    def _on_scale(self):
        try:
            v = float(self.v_scale.get())
        except ValueError:
            v = 100.0
        v = max(10.0, min(300.0, v))
        self.v_scale.set('%d' % round(v))
        if self.cur:
            self._scales[self.cur] = v
            self._save_scales()
        self.bg_cache = {}
        if self.cur:
            self.show_background(self.cur)

    def _fit_bounds(self, lo, hi):
        """返回 (背景世界范围, 图片尺寸)。以世界宽度为基准等比缩放，按缩放百分比收缩。"""
        mw = max(1e-6, float(hi[0]) - float(lo[0]))
        mh = max(1e-6, float(hi[1]) - float(lo[1]))
        vals = getattr(self, '_wvals', {}) or {}
        try:
            ww = float(vals.get('Width') or 0)
        except (TypeError, ValueError):
            ww = 0.0
        if ww <= 0:
            ww = mw
        sc = (ww / mw) * (self._cur_scale() / 100.0)
        cw, ch = mw * sc, mh * sc
        cx = cy = 0.0
        try:
            parts = [float(x) for x in str(vals.get('Offset') or '').split()]
            if len(parts) >= 2:
                cx, cy = parts[0], parts[1]
        except ValueError:
            pass
        img_w = 1200
        img_h = max(1, min(1400, int(round(img_w * ch / max(1e-6, cw)))))
        return ((cx - cw * 0.5, cy - ch * 0.5), (cx + cw * 0.5, cy + ch * 0.5)), (img_w, img_h)

    def set_bounds_from_entities(self, bw=None):
        pts = [e.pos for e in self.entities if e.pos]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        if xs:
            pad_x = max(8.0, (max(xs) - min(xs)) * 0.06)
            pad_y = max(8.0, (max(ys) - min(ys)) * 0.06)
            self.canvas.set_bounds((min(xs) - pad_x, min(ys) - pad_y),
                                   (max(xs) + pad_x, max(ys) + pad_y))
        elif bw:
            self.canvas.set_bounds(bw[0], bw[1])
        else:
            self.canvas.set_bounds((-150, -150), (150, 150))
        self.canvas.set_entities(self.entities)

    def parse_entities(self, doc):
        cls_of = {}
        for ln in doc.lines:
            if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0] == 'SpawnEntity':
                if len(ln.tokens) >= 3:
                    cls_of[ln.tokens[1][0]] = ln.tokens[2][0]
        ents = []
        for blk, name, si, ei in doc.blocks(depth=0):
            cls = cls_of.get(name, '')
            if cls not in ENTITY_CN:
                continue
            e = WorldEntity(name, cls, None, blk, ei)
            for ln in doc.lines[si + 1:ei]:
                if ln.kind == 'sp' and ln.key in ('Position', 'Direction', 'Index',
                                                  'SideID', 'Water', 'FlowerType'):
                    e.props[ln.key] = ln
                elif ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0] == 'ConnectTo':
                    e.props['ConnectTo'] = ln
            ents.append(e)
        self.entities = ents

    def refresh_list(self):
        self.ent_lst.delete(0, 'end')
        order = {'START': 0, 'WAYPOINT': 1, 'FLOWER': 2, 'LIGHT': 3, 'STATIC': 4}
        for e in sorted(self.entities, key=lambda x: (order.get(x.cls, 9), x.name)):
            label = '%s %s' % (ENTITY_CN.get(e.cls, e.cls), e.name)
            if e.cls == 'FLOWER':
                fl = e.props.get('FlowerType')
                ft = int(float(fl.value)) if fl is not None else 1
                label += '  [%s]' % {1: '花朵', 2: '莲花', 3: '仙人掌'}.get(ft, '类型%d' % ft)
            self.ent_lst.insert('end', label)
        self._ent_sorted = sorted(self.entities, key=lambda x: (order.get(x.cls, 9), x.name))

    def _pick_from_list(self):
        sel = self.ent_lst.curselection()
        if not sel:
            return
        e = self._ent_sorted[sel[0]]
        self.canvas.selected = e
        self.canvas.redraw()
        self.show_entity(e)

    def on_select_entity(self, e):
        self.show_entity(e)

    def show_entity(self, e):
        for w in self.props_box.winfo_children():
            w.destroy()
        if e is None:
            tk.Label(self.props_box, text='点击地图上的点，或从左侧列表选择实体',
                     bg=PANEL, fg=MUTED, font=FONT_SM).pack(anchor='w')
            self.cur_ent = None
            return
        self.cur_ent = e
        top = tk.Frame(self.props_box, bg=PANEL)
        top.pack(fill='x')
        tk.Label(top, text=e.name, bg=PANEL, fg=GOLD, font=FONT_UI_B).pack(side='left')
        tk.Label(top, text='  %s' % ENTITY_CN.get(e.cls, e.cls), bg=PANEL, fg=MUTED,
                 font=FONT_SM).pack(side='left')
        form = kit.Form(self.props_box, label_width=8)
        self.efields = {}
        p = e.pos or [0.0, 0.0, 0.0]
        for i, lab in enumerate(('X', 'Y', 'Z')):
            f = form.add('pos%d' % i, lab, kind='float', width=12)
            f.set('%.4f' % p[i])
            self.efields['pos%d' % i] = f
        for k in ('Index', 'SideID', 'Water'):
            if k in e.props:
                f = form.add(k, k, kind='float', width=12)
                f.set(e.props[k].value)
                self.efields[k] = f
        if 'ConnectTo' in e.props:
            names = ' '.join(t[0] for t in e.props['ConnectTo'].tokens[1:]) or '（无）'
            tk.Label(self.props_box, text='连线 → ' + common.pretty(names, 70),
                     bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w').pack(fill='x', pady=(4, 0))
        bf = tk.Frame(self.props_box, bg=PANEL)
        bf.pack(fill='x', pady=(6, 0))
        ttk.Button(bf, text='应用坐标', command=self.apply_entity,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='删除实体', command=lambda: self.delete_entity(e)).pack(
            side='left', padx=6)

    def apply_entity(self):
        e = getattr(self, 'cur_ent', None)
        if not e or not hasattr(self, 'efields'):
            return
        try:
            x = float(self.efields['pos0'].get())
            y = float(self.efields['pos1'].get())
            z = float(self.efields['pos2'].get())
        except ValueError:
            self.status.error('坐标必须是数字')
            return
        self._set_position(e, x, y, z)
        for k in ('Index', 'SideID', 'Water'):
            if k in self.efields and k in e.props:
                e.props[k].set_value(self.efields[k].get().strip())
        self.dirty.add(self.cur)
        self.canvas.redraw()
        self.status.ok('%s 已更新（未写盘）' % e.name)

    def _set_position(self, e, x, y, z):
        ln = e.props.get('Position')
        if ln is None:
            return
        ln.set_value('%0.10f %0.10f %0.10f' % (x, y, z))

    def on_move_entity(self, e):
        """地图拖动时实时写回（未落盘）。"""
        p = e.pos
        if p:
            self._set_position(e, p[0], p[1], p[2] if len(p) > 2 else 0.0)
            self.dirty.add(self.cur)

    # ------------------------------------------------------------------ 增删
    #: 花类实体预设：key -> (FlowerType, 名字前缀, 中文名)
    FLOWER_PRESETS = {
        'flower': (1.0, 'flower', '花朵'),
        'lotus': (2.0, 'lotus', '莲花'),
        'cactus': (3.0, 'cactus', '仙人掌'),
    }

    def _center_world(self):
        cw = max(self.canvas.winfo_width(), 10)
        ch = max(self.canvas.winfo_height(), 10)
        return self.canvas.to_world(cw // 2, ch // 2)

    def add_entity_at(self, cls, prefix, extra_props=None, x=None, y=None,
                      extra_lines=None):
        """在指定位置插入一个实体（SpawnEntity + 属性块）。"""
        if not self.cur:
            return None
        doc = self.docs[self.cur]
        existing = {e.name for e in self.entities}
        n = 0
        while '%s_%d' % (prefix, n) in existing:
            n += 1
        name = '%s_%d' % (prefix, n)
        if x is None or y is None:
            x, y = self._center_world()
        z = 0.0
        eol = doc.lines[0].eol

        idx = 0
        for i, ln in enumerate(doc.lines):
            if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0] == 'SpawnEntity':
                idx = i + 1
        doc.lines.insert(idx, SLine('SpawnEntity "%s" "%s"' % (name, cls), eol))

        # 按引擎序列化习惯：属性按字母序输出
        props = {
            'Direction': '0.0000000000 1.0000000000 0.0000000000',
            'Position': '%0.10f %0.10f %0.10f' % (x, y, z),
        }
        for k, v in (extra_props or []):
            props[k] = '%0.10f' % v
        block = ['> "%s"' % name]
        for k in sorted(props):
            block.append('\tsp "%s" %s' % (k, props[k]))
        for ln in (extra_lines or []):
            block.append(ln)
        block += ['<', '']
        for t in block:
            doc.lines.append(SLine(t, eol))

        doc._reindex()
        self.dirty.add(self.cur)
        self.parse_entities(doc)
        self.canvas.set_entities(self.entities)
        self.refresh_list()
        self.set_bounds_from_entities()
        return name

    def add_waypoint(self, x=None, y=None):
        name = self.add_entity_at('WAYPOINT', 'waypoint', x=x, y=y,
                                  extra_props=[('Water', 0.0)])
        if name:
            self.status.ok('新增路点 %s' % name)

    def add_flower(self, kind, x=None, y=None):
        """kind: flower / lotus / cactus"""
        ftype, prefix, cn = self.FLOWER_PRESETS[kind]
        name = self.add_entity_at('FLOWER', prefix, x=x, y=y,
                                  extra_props=[('FlowerType', ftype)])
        if name:
            self.status.ok('新增%s %s（类型 %d）' % (cn, name, int(ftype)))

    def delete_entity(self, e):
        if not self.cur or e is None:
            return
        if not messagebox.askyesno('删除', '删除实体 %s？' % e.name):
            return
        doc = self.docs[self.cur]
        si = doc.lines.index(e.open_line)
        ei = e.close_idx
        # 删块（含可能的空行）
        end = ei + 1
        if end < len(doc.lines) and not doc.lines[end].raw.strip():
            end += 1
        del doc.lines[si:end]
        for ln in list(doc.lines):
            if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0] == 'SpawnEntity' \
                    and len(ln.tokens) > 1 and ln.tokens[1][0] == e.name:
                doc.lines.remove(ln)
        doc._reindex()
        self.dirty.add(self.cur)
        self.parse_entities(doc)
        self.canvas.set_entities(self.entities)
        self.canvas.selected = None
        self.show_entity(None)
        self.refresh_list()
        self.status.ok('已删除 %s' % e.name)

    def connect_from(self, e):
        names = [x.name for x in self.entities if x is not e]
        if not names:
            return
        dlg = tk.Toplevel(self)
        dlg.title('连接')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        tk.Label(dlg, text='把 %s 连到：' % e.name, bg=BG, fg=FG).pack(padx=14, pady=10)
        v = tk.StringVar(value=names[0])
        ttk.Combobox(dlg, textvariable=v, values=names, width=24,
                     state='readonly').pack(padx=14)

        def ok():
            ln = e.props.get('ConnectTo')
            if ln is not None:
                ln.raw = ln.raw.rstrip() + ' "%s"' % v.get()
                ln.tokens = []
                ln.kind = 'cmd'
                ln._parse()
            else:
                doc = self.docs[self.cur]
                si = doc.lines.index(e.open_line)
                doc.lines.insert(si + 1, SLine('ConnectTo "%s"' % v.get(),
                                               doc.lines[si].eol))
                doc._reindex()
                e.props['ConnectTo'] = doc.lines[si + 1]
            self.dirty.add(self.cur)
            self.canvas.redraw()
            self.show_entity(e)
            dlg.destroy()
            self.status.ok('已连接')

        ttk.Button(dlg, text='确定', command=ok, style='Accent.TButton').pack(pady=10)

    # ------------------------------------------------------------------ 保存
    def apply_params(self):
        doc = self.docs[self.cur]
        n = 0
        for k, _, _ in WORLD_PARAMS:
            v = self.pform.fields[k].get().strip()
            if doc.get(k, '') != v:
                if doc.has(k):
                    doc.set(k, v)
                elif v:
                    doc.add_sp(k, v)
                n += 1
        return n

    def save_current(self):
        if not self.cur:
            return
        n = self.apply_params()
        if not n and self.cur not in self.dirty:
            self.status.info('没有改动')
            return
        try:
            self.backup.write(self.docs[self.cur].path, self.docs[self.cur].to_bytes())
        except Exception as e:
            self.status.error('保存失败：%s' % e)
            return
        self.dirty.discard(self.cur)
        self.status.ok('%s 已保存' % self.cur)

    def save_all(self):
        self.apply_params()
        n = 0
        for wid in list(self.dirty):
            try:
                self.backup.write(self.docs[wid].path, self.docs[wid].to_bytes())
                n += 1
            except Exception as e:
                self.status.error('%s: %s' % (wid, e))
        self.dirty.clear()
        self.status.ok('已保存 %d 个世界' % n if n else '没有需要保存的改动')

    def restore_current(self):
        if not self.cur:
            return
        p = os.path.join(self.paths.worlds_script, self.cur + '.vsc')
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', '这个世界还没有备份。')
            return
        if not messagebox.askyesno('还原', '还原 %s 的原版？' % self.cur):
            return
        self.backup.restore_original(p)
        self.docs[self.cur] = vscdoc.VscDoc.load(p)
        self.dirty.discard(self.cur)
        self.load_world(self.cur)
        self.status.ok('%s 已还原' % self.cur)

    def on_show(self):
        if self.canvas.winfo_width() > 10:
            self.canvas.fit()

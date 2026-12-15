# -*- coding: utf-8 -*-
"""关卡地图位置窗口（v2.00+）：大地图 + 关卡点位 + 按类型开关。"""
import os
import tkinter as tk
from tkinter import ttk

from core import vtx
from ui import kit

try:
    from PIL import Image, ImageTk
except Exception:
    Image = ImageTk = None

# (类型键, 中文名)
CATS = [('battle', '战斗'), ('gather', '采集'), ('defense', '防守'),
        ('challenge', '挑战'), ('rescue', '救援'), ('multibattle', '多人对战'),
        ('multirandom', '多人随机'), ('menu', '菜单'), ('other', '其他')]
CAT_KEYS = [c[0] for c in CATS]
CAT_CN = dict(CATS)


class LevelMapWindow(tk.Toplevel):
    """大地图：背景取自 data/textures/gui/map/map_bg_hires.vtx。"""

    _no_auto_scale = True   # 地图窗口自己定大小，不参与全局放大/贴按钮

    def __init__(self, master, page):
        tk.Toplevel.__init__(self, master)
        self.page = page
        self.title('关卡地图位置')
        self.configure(bg=kit.BG)
        self.geometry('1380x800')
        self.minsize(1000, 600)
        try:
            self.transient(master.winfo_toplevel())
            self.grab_set()
        except Exception:
            pass

        top = tk.Frame(self, bg=kit.BG)
        top.pack(fill='x', padx=12, pady=(10, 0))
        tk.Label(top, text='关卡地图位置', bg=kit.BG, fg=kit.FG,
                 font=('SimHei', 15, 'bold')).pack(side='left')
        tk.Label(top, text='把鼠标放到圆点上看关卡；点击圆点切换关卡；当前关卡带脉冲黄圈',
                 bg=kit.BG, fg=kit.MUTED, font=kit.FONT_SM).pack(side='left', padx=12)
        ttk.Button(top, text='关闭', command=self.destroy).pack(side='right')
        ttk.Button(top, text='刷新', command=self.refresh).pack(side='right', padx=6)

        self.canvas = tk.Canvas(self, bg='#0b0d12', highlightthickness=0)
        self.canvas.pack(fill='both', expand=True, padx=12, pady=8)

        # ---------- 底部：类型开关（可视化开关选项） ----------
        bar = tk.Frame(self, bg=kit.BG)
        bar.pack(fill='x', padx=12, pady=(0, 8))
        self._levels_all = self._levels()
        counts = {}
        for lv in self._levels_all:
            counts[self._cat(lv['type'])] = counts.get(self._cat(lv['type']), 0) + 1
        colors = kit.type_colors()
        self.v_types = {}
        self._swatch = {}
        for key, label in CATS:
            n = counts.get(key, 0)
            if n == 0 and key == 'other':
                continue
            cell = tk.Frame(bar, bg=kit.BG)
            cell.pack(side='left', padx=(0, 4))
            sw = tk.Canvas(cell, width=20, height=20, bg=kit.BG,
                           highlightthickness=0, bd=0, cursor='hand2')
            sw.pack(side='left')
            col = colors.get(key, '#8b93a7')
            kit.draw_marker(sw, kit.marker_shape(key), 10, 10, 6, col,
                            outline='#101218', width=1)
            v = tk.BooleanVar(value=True)
            cb = tk.Checkbutton(
                cell, text='%s %d' % (label, n), variable=v,
                command=self._redraw, bg=kit.BG, fg=kit.FG,
                selectcolor=kit.PANEL2, activebackground=kit.BG,
                activeforeground=kit.GOLD, font=kit.FONT_SM,
                highlightthickness=0, bd=0, padx=0)
            cb.pack(side='left')
            sw.bind('<Button-1>', lambda e, var=v: self._toggle(var))
            self.v_types[key] = v
            self._swatch[key] = sw
        for w in (bar, self):
            w.bind('<Control-a>', lambda e: self._all(True))

        ctrl = tk.Frame(self, bg=kit.BG)
        ctrl.pack(fill='x', padx=12, pady=(0, 8))
        ttk.Button(ctrl, text='全选', command=lambda: self._all(True)).pack(side='left')
        ttk.Button(ctrl, text='全不选', command=lambda: self._all(False)).pack(
            side='left', padx=4)
        self.v_labels = tk.BooleanVar(value=False)
        tk.Checkbutton(ctrl, text='显示关卡编号', variable=self.v_labels,
                       command=self._redraw, bg=kit.BG, fg=kit.FG,
                       selectcolor=kit.PANEL2, activebackground=kit.BG,
                       activeforeground=kit.GOLD, font=kit.FONT_SM).pack(
            side='left', padx=(8, 0))
        self.info = tk.Label(ctrl, text='', bg=kit.BG, fg=kit.FG,
                             font=kit.FONT_SM, anchor='e')
        self.info.pack(side='right')

        self._bg = self._load_bg()
        self._photo = None
        self._dots = []
        self._ox = self._oy = 0
        self._k = 1.0
        self._resize_job = None
        self._hover_id = None
        self._pulse_item = None
        self._pulse_cx = self._pulse_cy = 0
        self._pulse_r = 12
        self._pulse_job = None

        self.canvas.bind('<Configure>', self._on_resize)
        self.canvas.bind('<Button-1>', self._on_click)
        self.canvas.bind('<Motion>', self._on_motion)
        self.bind('<Destroy>', self._on_destroy)
        self._resize_job = self.after(60, self._redraw)
        self._pulse_job = self.after(180, self._pulse)

    # ------------------------------------------------------------ 分类
    @staticmethod
    def _cat(t):
        t = (t or '').strip()
        return t if t in CAT_KEYS else 'other'

    def _all(self, on):
        for v in self.v_types.values():
            v.set(bool(on))
        self._redraw()

    def _toggle(self, var):
        var.set(not var.get())
        self._redraw()

    # ------------------------------------------------------------ 数据
    def _load_bg(self):
        p = os.path.join(self.page.paths.root, 'data', 'textures', 'gui',
                         'map', 'map_bg_hires.vtx')
        try:
            return vtx.Vtx.load(p).image.convert('RGB')
        except Exception:
            return None

    @staticmethod
    def _name_of(page, lid):
        try:
            from ui import common
            doc = page.docs.get(lid)
            if doc is not None:
                return common.lang_text(page.paths, doc.get('NameText', ''), '') or ''
        except Exception:
            pass
        return ''

    def _levels(self):
        page = self.page
        out = []
        for lid, doc in page.docs.items():
            try:
                x = float(doc.get('MapX'))
                y = float(doc.get('MapY'))
            except Exception:
                continue
            if lid == page.cur:
                for key, attr in (('MapX', 'x'), ('MapY', 'y')):
                    try:
                        f = page.fields.get(key)
                        if f is not None and f.get().strip():
                            v = float(f.get())
                            if attr == 'x':
                                x = v
                            else:
                                y = v
                    except Exception:
                        pass
            out.append({'id': lid, 'x': x, 'y': y,
                        'type': (doc.get('Type', '') or '').strip(),
                        'name': self._name_of(page, lid)})
        return out

    # ------------------------------------------------------------ 绘制
    def refresh(self):
        self._bg = self._load_bg()
        self._redraw()

    def _on_resize(self, _e=None):
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.after(80, self._redraw)

    def _visible(self, lv):
        v = self.v_types.get(self._cat(lv['type']))
        return True if v is None else bool(v.get())

    def _redraw(self):
        self._resize_job = None
        cv = self.canvas
        w = cv.winfo_width()
        h = cv.winfo_height()
        if w < 20 or h < 20:
            self.after(80, self._redraw)
            return
        cv.delete('all')
        self._dots = []
        self._pulse_item = None
        if self._bg is not None and Image is not None:
            iw, ih = self._bg.size
            k = min(w / float(iw), h / float(ih))
            nw, nh = max(1, int(iw * k)), max(1, int(ih * k))
            im = self._bg.resize((nw, nh), Image.LANCZOS)
            self._photo = ImageTk.PhotoImage(im)
            ox, oy = (w - nw) // 2, (h - nh) // 2
            cv.create_image(ox, oy, image=self._photo, anchor='nw')
        else:
            ox, oy = 0, 0
            k = min(w / 2048.0, h / 1024.0)
        self._ox, self._oy, self._k = ox, oy, k

        colors = kit.type_colors()
        visible = [lv for lv in self._levels_all if self._visible(lv)]
        cur = self.page.cur
        # 先画其它，再画当前 / 悬停（保证在最上层）
        visible.sort(key=lambda lv: (lv['id'] == cur,
                                     lv['id'] == self._hover_id))
        for lv in visible:
            cx = ox + lv['x'] * k
            cy = oy + lv['y'] * k
            cat = self._cat(lv['type'])
            color = colors.get(cat, '#8b93a7')
            shape = kit.marker_shape(cat)
            r = 7 if lv['id'] != self._hover_id else 9
            # 深色外圈 → 彩色主体 → 亮边，提高在复杂地图上的可见度
            kit.draw_marker(cv, shape, cx, cy, r + 2.2, '#0c0f13',
                            outline='#0c0f13', width=1)
            kit.draw_marker(cv, shape, cx, cy, r, color,
                            outline='#ffffff', width=1)
            self._dots.append((lv, cx, cy))
            if lv['id'] == self._hover_id:
                cv.create_text(cx + r + 8, cy, text='%s' % lv['id'],
                               fill='#ffffff', anchor='w',
                               font=('SimHei', 9, 'bold'))
            elif bool(self.v_labels.get()):
                cv.create_text(cx, cy - r - 6, text=lv['id'].replace('level_', 'L')
                               .replace('challenge_', 'C').replace('rescue_', 'R')
                               .replace('multi_', 'M').replace('multirandom_', 'MR')
                               .replace('mainmenu_', 'MENU'),
                               fill='#fff2c8', anchor='s', font=('SimHei', 7))
            if lv['id'] == cur:
                self._pulse_cx, self._pulse_cy = cx, cy
                self._pulse_item = cv.create_oval(
                    cx - 12, cy - 12, cx + 12, cy + 12, outline='#ffd84d',
                    width=3)
                cv.create_text(cx + 12, max(10, cy - 12),
                               text='%s  %s' % (lv['id'], lv['name']),
                               fill='#ffe28a', anchor='w',
                               font=('SimHei', 9, 'bold'))
        self.info.configure(
            text='显示 %d / %d 个关卡   当前：%s'
                 % (len(visible), len(self._levels_all), cur or ''))

    # ------------------------------------------------------------ 当前关卡脉冲圈
    def _on_destroy(self, ev):
        if getattr(ev, 'widget', None) is self:
            for name in ('_pulse_job', '_resize_job'):
                job = getattr(self, name, None)
                if job:
                    try:
                        self.after_cancel(job)
                    except Exception:
                        pass
                    setattr(self, name, None)

    def _pulse(self):
        try:
            if not self.winfo_exists():
                return
            self._pulse_r = 12 + (self._pulse_r - 12 + 2) % 7
            if self._pulse_item is not None:
                r = self._pulse_r
                try:
                    self.canvas.coords(self._pulse_item,
                                       self._pulse_cx - r, self._pulse_cy - r,
                                       self._pulse_cx + r, self._pulse_cy + r)
                except Exception:
                    pass
            self._pulse_job = self.after(170, self._pulse)
        except Exception:
            pass

    # ------------------------------------------------------------ 交互
    def _hit(self, x, y, radius=14):
        best = None
        for lv, cx, cy in self._dots:
            d = (x - cx) ** 2 + (y - cy) ** 2
            if d <= radius * radius and (best is None or d < best[0]):
                best = (d, lv)
        return best[1] if best else None

    def _on_motion(self, e):
        lv = self._hit(e.x, e.y)
        hid = lv['id'] if lv else None
        if hid != self._hover_id:
            self._hover_id = hid
            if self._resize_job is None:
                self._redraw()
        if lv:
            self.info.configure(
                text='%s  %s   [%s]   MapX=%g  MapY=%g'
                     % (lv['id'], lv['name'], CAT_CN.get(self._cat(lv['type'])),
                        lv['x'], lv['y']))
        else:
            self.info.configure(
                text='当前：%s' % (self.page.cur or ''))

    def _on_click(self, e):
        lv = self._hit(e.x, e.y, radius=16)
        if not lv or lv['id'] == self.page.cur:
            return
        try:
            self.page.map_switch(lv['id'])
        except Exception:
            pass
        self._hover_id = None
        self.after(60, self._redraw)

# -*- coding: utf-8 -*-
"""界面工具箱：深色主题、卡片、表单、滚动容器、图片框、状态栏。"""
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont
import os
import time

from PIL import Image, ImageTk

# ------------------------------------------------------------------ 配色 / 主题
import math

DARK = dict(
    BG='#101218', NAV='#151821', PANEL='#1a1e27', PANEL2='#222735',
    BORDER='#2c3242', FG='#e7eaf2', MUTED='#8b93a7', DIM='#5d6579',
    ACCENT='#5aa2ff', ACCENT_DK='#2b5f9e', GOLD='#ffb454', OK='#41c07a',
    ERR='#ff5f6d', SEL='#233048',
    INPUT_BG='#2e333a', LOG_BG='#15171a', LOG_FG='#9fd6ff',
    WARN_BG='#3a1d22', WARN_FG='#ffb3ba', NOTICE_BG='#3a2a15',
    NOTICE_FG='#ffd89a', CHIP_BG='#252b38', LINK_FG='#7aa2c8',
    NAV_SUB='#4c5364', NAV_SUB_SEL='#6f7891',
    THUMB_BG='#141821', THUMB_SEL_BG='#1a1e27', THUMB2_BG='#20242f',
    BTN_HOVER='#2c3446', BTN_DISABLED='#1b1f28', ACCENT_HOVER='#3a76c0',
    ACCENT_PRESS='#25507f', GOLD_BG='#6b4a19', GOLD_FG='#ffd89a',
    GOLD_HOVER='#8a5f22', HEAD_HOVER='#2a3142', BAD_BG='#4a1c22',
    SCROLL_BG='#141822', SCROLL_THUMB='#4a5673', SCROLL_HOVER='#6a7a9c',
    SCROLL_ARROW='#c6cfe0', SELECT_BG='#2d6cd6',
    TOOLTIP_BG='#2b3040',
)

LIGHT = dict(
    BG='#eef1f7', NAV='#e2e7f0', PANEL='#ffffff', PANEL2='#e8edf6',
    BORDER='#c4cddc', FG='#1b2230', MUTED='#4f5b73', DIM='#7c869b',
    ACCENT='#2a6fd8', ACCENT_DK='#2459ac', GOLD='#a35b00', OK='#127a45',
    ERR='#c62828', SEL='#cfdffb',
    INPUT_BG='#f3f6fb', LOG_BG='#f5f8fc', LOG_FG='#0b4a6f',
    WARN_BG='#fde9e9', WARN_FG='#8f1d1d', NOTICE_BG='#fdf2d6',
    NOTICE_FG='#7a5200', CHIP_BG='#e3e9f5', LINK_FG='#1c5aa3',
    NAV_SUB='#7a8598', NAV_SUB_SEL='#3b4659',
    THUMB_BG='#e8edf5', THUMB_SEL_BG='#d3e0f7', THUMB2_BG='#dde5f0',
    BTN_HOVER='#d6deec', BTN_DISABLED='#eef1f6', ACCENT_HOVER='#3f83e5',
    ACCENT_PRESS='#1c4f9c', GOLD_BG='#f0d49a', GOLD_FG='#5a3a00',
    GOLD_HOVER='#e6c684', HEAD_HOVER='#dce4f2', BAD_BG='#f7c9c9',
    SCROLL_BG='#dfe5ef', SCROLL_THUMB='#7d8ba6', SCROLL_HOVER='#5b6b8c',
    SCROLL_ARROW='#33404f', SELECT_BG='#2a6fd8',
    TOOLTIP_BG='#e6ebf5',
)

# 虫虫大作战原版 UI 皮肤：取自 BugBits 原版素材（木纹棕面板 + 薄荷绿按钮 + 金色描边）
GAME_SKIN = dict(
    BG='#1d1209', NAV='#291a0e', PANEL='#33210f', PANEL2='#452c14',
    BORDER='#8a5a24', FG='#f7eed7', MUTED='#cbb58e', DIM='#94785a',
    ACCENT='#7fd6b0', ACCENT_DK='#2e7d5f', GOLD='#f3c74a', OK='#7bd898',
    ERR='#e8604a', SEL='#4a2d15',
    INPUT_BG='#24170d', LOG_BG='#160e08', LOG_FG='#ffd98a',
    WARN_BG='#4a2312', WARN_FG='#ffc9a8', NOTICE_BG='#4a3714',
    NOTICE_FG='#ffe08a', CHIP_BG='#3a2512', LINK_FG='#ffd27a',
    NAV_SUB='#8c7250', NAV_SUB_SEL='#d0aa6c',
    THUMB_BG='#1d1209', THUMB_SEL_BG='#3a2512', THUMB2_BG='#3a2512',
    BTN_HOVER='#4a2f16', BTN_DISABLED='#2a1c10', ACCENT_HOVER='#9ae5c2',
    ACCENT_PRESS='#22614a', GOLD_BG='#5c3d16', GOLD_FG='#ffe3a0',
    GOLD_HOVER='#7a5120', HEAD_HOVER='#4a2f16', BAD_BG='#5c1f16',
    SCROLL_BG='#1d1209', SCROLL_THUMB='#a06c33', SCROLL_HOVER='#c98a48',
    SCROLL_ARROW='#ffe0a0', SELECT_BG='#8a5a2a',
    TOOLTIP_BG='#3a2512',
)

# 色盲友好（Okabe-Ito 调色板）
CB_TYPES = {
    'battle': '#D55E00', 'gather': '#F0E442', 'defense': '#0072B2',
    'challenge': '#CC79A7', 'rescue': '#56B4E9', 'multibattle': '#E69F00',
    'multirandom': '#E69F00', 'menu': '#999999',
}
TYPES = {
    'battle': '#ff7b7b', 'gather': '#ffd166', 'defense': '#7bd0ff',
    'challenge': '#c792ea', 'rescue': '#7ce38b', 'multibattle': '#ffa94d',
    'multirandom': '#ffa94d', 'menu': '#8b93a7',
}
# 浅色主题下用深一点的同色系，保证在外观/白色面板上也看得清
LIGHT_TYPES = {
    'battle': '#c0392b', 'gather': '#9a6b00', 'defense': '#1565c0',
    'challenge': '#7b3fa0', 'rescue': '#1b7a3d', 'multibattle': '#b85c00',
    'multirandom': '#b85c00', 'menu': '#5b6478',
}
LIGHT_CB_TYPES = {
    'battle': '#C24E00', 'gather': '#8a6d00', 'defense': '#0072B2',
    'challenge': '#9b4a7a', 'rescue': '#1583b8', 'multibattle': '#b35c00',
    'multirandom': '#b35c00', 'menu': '#666666',
}
CB_SHAPES = {
    'battle': 'circle', 'gather': 'square', 'defense': 'triangle',
    'challenge': 'diamond', 'rescue': 'cross', 'multibattle': 'hex',
    'multirandom': 'hex', 'menu': 'dot',
}

THEME = 'dark'
SKIN = 'flat'
COLORBLIND = False
RAINBOW = True
RAIN_SAT = 0.86
RAIN_VAL = 1.0
RAIN_GOLD = (255, 208, 72)
RAIN_DARK_OUTLINE = False
CANVAS_BG = '#0b0d12'

# 这些名字在导入页面模块之前由 configure() 设定
BG = NAV = PANEL = PANEL2 = BORDER = FG = MUTED = DIM = ACCENT = ACCENT_DK = ''
GOLD = OK = ERR = SEL = INPUT_BG = LOG_BG = LOG_FG = WARN_BG = WARN_FG = ''
NOTICE_BG = NOTICE_FG = CHIP_BG = LINK_FG = NAV_SUB = NAV_SUB_SEL = ''
THUMB_BG = THUMB_SEL_BG = THUMB2_BG = BTN_HOVER = BTN_DISABLED = ''
ACCENT_HOVER = ACCENT_PRESS = GOLD_BG = GOLD_FG = GOLD_HOVER = HEAD_HOVER = ''
BAD_BG = SCROLL_BG = SCROLL_THUMB = SCROLL_HOVER = SCROLL_ARROW = SELECT_BG = ''
TOOLTIP_BG = ''

FONT_UI = ('SimHei', 10)
FONT_UI_B = ('SimHei', 10, 'bold')
FONT_TITLE = ('SimHei', 20, 'bold')
FONT_H2 = ('SimHei', 13, 'bold')
FONT_SM = ('SimHei', 9)
FONT_MONO = ('SimHei', 10)


def configure(theme='dark', colorblind=False, skin='flat', rainbow=True):
    """切换整套配色。必须在导入 ui.page_* 之前调用（app.py 顶部做了这件事）。"""
    global THEME, SKIN, COLORBLIND, RAINBOW
    THEME = theme if theme in ('dark', 'light') else 'dark'
    SKIN = skin if skin in ('flat', 'game') else 'flat'
    COLORBLIND = bool(colorblind)
    RAINBOW = bool(rainbow)
    if SKIN == 'game' and THEME == 'dark':
        pal = dict(GAME_SKIN)
    else:
        pal = dict(LIGHT if THEME == 'light' else DARK)
    if COLORBLIND:
        if THEME == 'light':
            pal.update(OK='#0072B2', ERR='#D55E00', GOLD='#8a5200', SEL='#cfe0ff')
        else:
            pal.update(OK='#56B4E9', ERR='#E69F00', GOLD='#F0E442', SEL='#26405e')
    # 彩虹标题在浅色底上要压暗一点才看得清
    global RAIN_SAT, RAIN_VAL, RAIN_GOLD, RAIN_DARK_OUTLINE, _HUE_LUT
    if THEME == 'light':
        RAIN_SAT, RAIN_VAL = 0.94, 0.90
        RAIN_GOLD, RAIN_DARK_OUTLINE = (150, 95, 0), True
    else:
        RAIN_SAT, RAIN_VAL = 0.86, 1.0
        RAIN_GOLD, RAIN_DARK_OUTLINE = (255, 208, 72), False
    _HUE_LUT = None
    g = globals()
    for k, v in pal.items():
        g[k] = v
    return pal


def type_colors():
    if COLORBLIND:
        return dict(LIGHT_CB_TYPES if THEME == 'light' else CB_TYPES)
    return dict(LIGHT_TYPES if THEME == 'light' else TYPES)


def marker_shape(t):
    return CB_SHAPES.get(t, 'circle') if COLORBLIND else 'circle'


def draw_marker(cv, shape, cx, cy, r, fill, outline='#101218', width=1):
    """地图上画点：色盲模式用形状区分关卡类型（不只靠颜色）。"""
    if shape == 'square':
        return cv.create_rectangle(cx - r, cy - r, cx + r, cy + r,
                                   fill=fill, outline=outline, width=width)
    if shape == 'triangle':
        return cv.create_polygon(cx, cy - r - 1, cx - r - 1, cy + r,
                                 cx + r + 1, cy + r, fill=fill, outline=outline,
                                 width=width)
    if shape == 'diamond':
        return cv.create_polygon(cx, cy - r - 1, cx + r + 1, cy, cx, cy + r + 1,
                                 cx - r - 1, cy, fill=fill, outline=outline,
                                 width=width)
    if shape == 'hex':
        pts = []
        for i in range(6):
            ang = math.pi / 3.0 * i
            pts += [cx + r * math.cos(ang), cy + r * math.sin(ang)]
        return cv.create_polygon(*pts, fill=fill, outline=outline, width=width)
    if shape == 'cross':
        a = max(2, r // 2)
        cv.create_rectangle(cx - r, cy - a, cx + r, cy + a, fill=fill,
                            outline=outline, width=width)
        return cv.create_rectangle(cx - a, cy - r, cx + a, cy + r, fill=fill,
                                   outline=outline, width=width)
    rr = r + 2 if shape == 'dot' else r
    return cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr, fill=fill,
                          outline=outline, width=width)


def resource_dir():
    """编辑器自带的『资源』文件夹（含 资源\\skin 皮肤图片）。"""
    import os
    import sys
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    meip = getattr(sys, '_MEIPASS', '')
    for d in (os.path.join(meip, '资源') if meip else '',
              os.path.join(exe_dir, '资源'),
              os.path.join(base, '资源'),
              os.path.join(base, '..', '资源')):
        if d and os.path.isdir(d):
            return d
    return ''


def skin_asset(name):
    """读取自带皮肤图片（PIL Image），找不到返回 None。"""
    import os
    d = resource_dir()
    if not d:
        return None
    p = os.path.join(d, 'skin', name)
    try:
        return Image.open(p).convert('RGBA')
    except Exception:
        return None


def init_style(root):
    st = ttk.Style(root)
    try:
        st.theme_use('clam')
    except tk.TclError:
        pass
    root.configure(bg=BG)
    try:
        root.option_add('*TCombobox*Listbox.background', PANEL)
        root.option_add('*TCombobox*Listbox.foreground', FG)
        root.option_add('*TCombobox*Listbox.selectBackground', ACCENT_DK)
        root.option_add('*TCombobox*Listbox.selectForeground', '#ffffff')
    except Exception:
        pass
    st.configure('.', background=BG, foreground=FG, fieldbackground=PANEL2,
                 bordercolor=BORDER, lightcolor=PANEL2, darkcolor=PANEL2,
                 troughcolor=PANEL, font=FONT_UI, arrowsize=13)
    st.configure('TFrame', background=BG)
    st.configure('Panel.TFrame', background=PANEL)
    st.configure('TLabel', background=BG, foreground=FG, font=FONT_UI)
    st.configure('Muted.TLabel', background=BG, foreground=MUTED, font=FONT_SM)
    st.configure('Card.TLabel', background=PANEL, foreground=FG)
    st.configure('CardTitle.TLabel', background=PANEL, foreground=GOLD, font=FONT_H2)
    st.configure('TButton', background=PANEL2, foreground=FG, borderwidth=0,
                 focusthickness=0, padding=(12, 7), font=FONT_UI)
    st.map('TButton',
           background=[('active', BTN_HOVER), ('pressed', ACCENT_DK),
                       ('disabled', BTN_DISABLED)],
           foreground=[('disabled', DIM)])
    st.configure('Accent.TButton', background=ACCENT_DK, foreground='#ffffff')
    st.map('Accent.TButton', background=[('active', ACCENT_HOVER),
                                         ('pressed', ACCENT_PRESS)])
    st.configure('Gold.TButton', background=GOLD_BG, foreground=GOLD_FG)
    st.map('Gold.TButton', background=[('active', GOLD_HOVER)])
    st.configure('TEntry', fieldbackground=PANEL2, foreground=FG, insertcolor=FG,
                 borderwidth=0, padding=6)
    st.configure('TCombobox', fieldbackground=PANEL2, background=PANEL2,
                 foreground=FG, arrowcolor=FG, borderwidth=0, padding=5)
    st.map('TCombobox', fieldbackground=[('readonly', PANEL2)],
           foreground=[('readonly', FG)])
    st.configure('TCheckbutton', background=PANEL, foreground=FG, font=FONT_UI)
    st.map('TCheckbutton', background=[('active', PANEL)])
    st.configure('Treeview', background=PANEL, fieldbackground=PANEL,
                 foreground=FG, borderwidth=0, rowheight=26, font=FONT_UI)
    st.configure('Treeview.Heading', background=PANEL2, foreground=MUTED,
                 font=FONT_SM, borderwidth=0, padding=(6, 6))
    st.map('Treeview', background=[('selected', SEL)], foreground=[('selected', FG)])
    st.map('Treeview.Heading', background=[('active', HEAD_HOVER)])
    st.configure('TNotebook', background=BG, borderwidth=0)
    st.configure('TNotebook.Tab', background=PANEL, foreground=MUTED,
                 padding=(14, 7), font=FONT_UI)
    st.map('TNotebook.Tab', background=[('selected', PANEL2)],
           foreground=[('selected', GOLD)])
    st.configure('TScale', background=PANEL, troughcolor=PANEL2)
    # 滚动条做明显一点：更宽的滑块、亮对比、带凹槽
    for nm in ('Vertical.TScrollbar', 'Horizontal.TScrollbar'):
        st.configure(nm, background=SCROLL_THUMB, troughcolor=SCROLL_BG,
                     bordercolor=SCROLL_BG, lightcolor=SCROLL_THUMB,
                     darkcolor=SCROLL_THUMB, arrowcolor=SCROLL_ARROW,
                     arrowsize=20, borderwidth=0, relief='flat', width=20)
        st.map(nm, background=[('active', SCROLL_HOVER),
                               ('pressed', ACCENT)],
               arrowcolor=[('active', SCROLL_ARROW)])
    st.configure('TSeparator', background=BORDER)
    return st


# ------------------------------------------------------------------ 滚动容器
class ScrollFrame(tk.Frame):
    def __init__(self, parent, bg=None, **kw):
        if bg is None:
            bg = BG
        tk.Frame.__init__(self, parent, bg=bg, **kw)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vs = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vs.set)
        self.vs.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor='nw')
        self.inner.bind('<Configure>', self._on_inner)
        self.canvas.bind('<Configure>', self._on_canvas)
        self.canvas.bind('<Enter>', lambda e: self._bind_wheel(True))
        self.canvas.bind('<Leave>', lambda e: self._bind_wheel(False))

    def _on_inner(self, _e):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def _on_canvas(self, e):
        self.canvas.itemconfigure(self._win, width=e.width)

    def _bind_wheel(self, on):
        if on:
            self.canvas.bind_all('<MouseWheel>', self._wheel)
        else:
            self.canvas.unbind_all('<MouseWheel>')

    def _wheel(self, e):
        first, last = self.canvas.yview()
        if first <= 0.0 and last >= 1.0:
            return
        self.canvas.yview_scroll(int(-e.delta / 120), 'units')


# ------------------------------------------------------------------ 卡片
class Card(tk.Frame):
    def __init__(self, parent, title='', subtitle='', accent=None, **kw):
        if accent is None:
            accent = BORDER
        tk.Frame.__init__(self, parent, bg=accent, **kw)
        self.body = tk.Frame(self, bg=PANEL)
        self.body.pack(fill='both', expand=True, padx=1, pady=1)
        self.head = None
        if title:
            self.head = tk.Frame(self.body, bg=PANEL)
            self.head.pack(fill='x', padx=14, pady=(11, 0))
            tk.Label(self.head, text=title, bg=PANEL, fg=GOLD,
                     font=FONT_H2).pack(side='left')
            if subtitle:
                tk.Label(self.head, text='  ' + subtitle, bg=PANEL, fg=MUTED,
                         font=FONT_SM).pack(side='left', pady=(4, 0))
            self.tools = tk.Frame(self.head, bg=PANEL)
            self.tools.pack(side='right')
        self.content = tk.Frame(self.body, bg=PANEL)
        self.content.pack(fill='both', expand=True, padx=14, pady=(8, 12))

    def add_tool(self, text, cmd, style='TButton'):
        b = ttk.Button(self.tools, text=text, command=cmd, style=style)
        b.pack(side='right', padx=(6, 0))
        return b


# ------------------------------------------------------------------ 表单字段
class Field(object):
    """一行表单：说明标签 + 输入控件 + 单位/提示。"""

    def __init__(self, form, key, label, kind='text', hint='', values=None,
                 width=16, readonly=False, validator=None):
        self.form = form
        self.key = key
        self.label = label
        self.kind = kind
        self.hint = hint
        self.validator = validator
        self.widget = None
        self.var = tk.StringVar(value='')
        self._readonly = readonly
        self._build(values, width)

    def _build(self, values, width):
        parent = self.form.grid
        row = self.form.rows
        self.form.rows += 1
        lbl = tk.Label(parent, text=self.label, bg=PANEL, fg=FG,
                       font=FONT_UI, anchor='e', width=self.form.label_width)
        lbl.grid(row=row, column=0, sticky='e', padx=(0, 8), pady=3)
        if self.kind == 'bool':
            self.widget = ttk.Combobox(parent, textvariable=self.var, width=width,
                                       state='readonly', values=['0', '1'])
            self.widget.grid(row=row, column=1, sticky='w', pady=3)
            self.widget.bind('<<ComboboxSelected>>', lambda e: self._validate())
        elif values:
            self.widget = ttk.Combobox(parent, textvariable=self.var, width=width,
                                       values=list(values))
            self.widget.grid(row=row, column=1, sticky='w', pady=3)
            self.widget.bind('<<ComboboxSelected>>', lambda e: self._validate())
        else:
            e = tk.Entry(parent, textvariable=self.var, bg=PANEL2, fg=FG,
                         insertbackground=FG, relief='flat', width=width,
                         font=FONT_MONO, disabledbackground=PANEL2,
                         disabledforeground=MUTED)
            e.grid(row=row, column=1, sticky='w', pady=3, ipady=4)
            self.widget = e
            if self._readonly:
                e.configure(state='disabled')
        if self.hint:
            tk.Label(parent, text=self.hint, bg=PANEL, fg=DIM, font=FONT_SM,
                     anchor='w').grid(row=row, column=2, sticky='w', padx=(10, 0))
        self.var.trace_add('write', lambda *a: self._validate())

    def _validate(self):
        if self.kind not in ('float', 'int'):
            return
        s = self.var.get().strip()
        ok = True
        try:
            v = float(s)
            if self.kind == 'int' and abs(v - round(v)) > 1e-9:
                ok = False
        except ValueError:
            ok = False
        col = PANEL2 if ok else BAD_BG
        try:
            self.widget.configure(bg=col)
        except tk.TclError:
            pass
        if self.validator:
            self.validator(self.key, s, ok)

    # ---- 值 ----
    def get(self):
        return self.var.get()

    def set(self, v):
        self.var.set('' if v is None else str(v))

    def number(self, default=0.0):
        try:
            return float(self.var.get())
        except ValueError:
            return default


class Form(object):
    """把若干 Field 铺进网格。"""

    def __init__(self, parent, columns=1, label_width=13):
        self.parent = parent
        self.grid = tk.Frame(parent, bg=PANEL)
        self.grid.pack(fill='x')
        self.rows = 0
        self.label_width = label_width
        self.fields = {}

    def add(self, key, label, **kw):
        f = Field(self, key, label, **kw)
        self.fields[key] = f
        return f

    def add_row_widget(self, label, widget, hint=''):
        row = self.rows
        self.rows += 1
        tk.Label(self.grid, text=label, bg=PANEL, fg=FG, font=FONT_UI,
                 anchor='e', width=self.label_width).grid(
            row=row, column=0, sticky='e', padx=(0, 8), pady=3)
        widget.grid(row=row, column=1, sticky='w', pady=3)
        if hint:
            tk.Label(self.grid, text=hint, bg=PANEL, fg=DIM, font=FONT_SM).grid(
                row=row, column=2, sticky='w', padx=(10, 0))
        return widget

    def set_values(self, data):
        for k, f in self.fields.items():
            if k in data:
                f.set(data[k])

    def values(self):
        return {k: f.get() for k, f in self.fields.items()}


# ------------------------------------------------------------------ 图片框
class ImageView(tk.Canvas):
    def __init__(self, parent, size=(640, 420), bg='#0b0d12', **kw):
        tk.Canvas.__init__(self, parent, width=size[0], height=size[1],
                           bg=bg, highlightthickness=0, bd=0, **kw)
        self._size = size
        self._photo = None
        self._src = None
        self.placeholder = ''

    def show(self, img, fit=True):
        self._src = img
        if img is None:
            self.delete('all')
            if self.placeholder:
                self.create_text(self._size[0] // 2, self._size[1] // 2,
                                 text=self.placeholder, fill=DIM, font=FONT_UI)
            return
        w, h = self._size
        im = img.copy()
        if fit:
            k = min(w / float(im.width), h / float(im.height))
            im = im.resize((max(1, int(im.width * k)), max(1, int(im.height * k))),
                           Image.LANCZOS)
        self._photo = ImageTk.PhotoImage(im)
        self.delete('all')
        self.create_image(w // 2, h // 2, image=self._photo)

    def resize_to(self, w, h):
        self._size = (w, h)
        self.configure(width=w, height=h)
        if self._src:
            self.show(self._src)


# ------------------------------------------------------------------ 状态栏
class StatusBar(tk.Frame):
    def __init__(self, parent):
        tk.Frame.__init__(self, parent, bg=NAV, height=30)
        self.dot = tk.Label(self, text='●', bg=NAV, fg=OK, font=FONT_SM)
        self.dot.pack(side='left', padx=(12, 4))
        self.msg = tk.Label(self, text='就绪', bg=NAV, fg=MUTED, font=FONT_SM,
                            anchor='w')
        self.msg.pack(side='left', fill='x', expand=True)
        self.right = tk.Label(self, text='', bg=NAV, fg=DIM, font=FONT_SM)
        self.right.pack(side='right', padx=12)
        self._job = None

    def info(self, text, ms=4000):
        self._say(text, MUTED, ms)

    def ok(self, text, ms=4000):
        self._say(text, OK, ms)

    def warn(self, text, ms=6000):
        self._say(text, GOLD, ms)

    def error(self, text, ms=9000):
        self._say(text, ERR, ms)

    def _say(self, text, color, ms):
        self.msg.configure(text=text, fg=color)
        self.dot.configure(fg=color)
        if self._job:
            self.after_cancel(self._job)
        if ms:
            self._job = self.after(ms, lambda: self.msg.configure(text='就绪', fg=MUTED))


# ------------------------------------------------------------------ 小工具
_OrigToplevel = tk.Toplevel   # app.py 会把 tk.Toplevel 换成 BigToplevel


class BigToplevel(tk.Toplevel):
    """统一弹出窗口：默认尺寸放大一倍，出现在呼出它的按钮（鼠标）附近。

    在 app.py 里把 tk.Toplevel 指到这个类（见 app.py 顶部）。个别窗口若不想被
    改动（例如关卡地图窗口、提示气泡），在类上设 `_no_auto_scale = True` 或
    设为 overrideredirect 即可不受影响。
    """

    _no_auto_scale = False
    _auto_placed = False

    def __init__(self, master=None, *a, **kw):
        _OrigToplevel.__init__(self, master, *a, **kw)
        if not getattr(self, '_no_auto_scale', False):
            try:
                self.after(35, self._auto_place)
            except Exception:
                pass

    # ------------------------------------------------------------ 放置
    def _near_pointer(self, w, h):
        sw = max(320, self.winfo_screenwidth())
        sh = max(240, self.winfo_screenheight())
        try:
            px, py = self.winfo_pointerxy()
        except Exception:
            px, py = sw // 2, sh // 3
        w = max(160, min(int(w), sw - 40))
        h = max(100, min(int(h), sh - 80))
        x = int(px - w / 2.0)
        y = int(py + 18)
        if y + h + 40 > sh:
            y = int(py - h - 18)
        x = max(8, min(x, sw - w - 8))
        y = max(8, min(y, sh - h - 60))
        return int(w), int(h), int(x), int(y)

    def geometry(self, spec=None):
        if spec is None:
            return _OrigToplevel.geometry(self)
        if getattr(self, '_no_auto_scale', False):
            return _OrigToplevel.geometry(self, spec)
        text = str(spec).strip()
        size = text.split('+')[0].strip()
        parts = size.lower().split('x')
        if len(parts) >= 2 and parts[0].strip().isdigit() \
                and parts[1].strip().split('+')[0].strip().isdigit():
            try:
                w = int(float(parts[0])) * 2
                h = int(float(parts[1].split('+')[0])) * 2
            except Exception:
                return _OrigToplevel.geometry(self, spec)
            w, h, x, y = self._near_pointer(w, h)
            self._auto_placed = True
            return _OrigToplevel.geometry(self, '%dx%d+%d+%d' % (w, h, x, y))
        # 只给了 +x+y：忽略原位置，等 _auto_place 统一放到按钮附近
        return None

    def _auto_place(self):
        if self._auto_placed:
            return
        try:
            if not self.winfo_exists():
                return
            if self.overrideredirect():
                return
            self._auto_placed = True
            self.update_idletasks()
            w = self.winfo_reqwidth() * 2
            h = self.winfo_reqheight() * 2
            w, h, x, y = self._near_pointer(w, h)
            _OrigToplevel.geometry(self, '%dx%d+%d+%d' % (w, h, x, y))
        except Exception:
            pass


class Tooltip(object):
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind('<Enter>', self._show, add='+')
        widget.bind('<Leave>', self._hide, add='+')

    def _show(self, _e=None):
        if self.tip or not self.text:
            return
        x = self.widget.winfo_rootx() + 18
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry('+%d+%d' % (x, y))
        tk.Label(self.tip, text=self.text, bg=TOOLTIP_BG, fg=FG, font=FONT_SM,
                 padx=8, pady=4, justify='left').pack()

    def _hide(self, _e=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


def hline(parent, pady=6, bg=None):
    if bg is None:
        bg = BORDER
    f = tk.Frame(parent, bg=bg, height=1)
    f.pack(fill='x', pady=pady)
    return f


def section(parent, text, bg=None):
    if bg is None:
        bg = PANEL
    tk.Label(parent, text=text, bg=bg, fg=ACCENT, font=FONT_UI_B,
             anchor='w').pack(fill='x', pady=(10, 2))


def make_tree(parent, columns, widths=None, height=12, show='headings', stretch=None):
    frame = tk.Frame(parent, bg=PANEL)
    tv = ttk.Treeview(frame, columns=[c[0] for c in columns], show=show,
                      height=height, selectmode='browse')
    for i, (cid, title) in enumerate(columns):
        tv.heading(cid, text=title, anchor='w')
        w = (widths or {}).get(cid, 110)
        tv.column(cid, width=w, minwidth=40, anchor='w',
                  stretch=True if stretch is None else stretch)
    vs = ttk.Scrollbar(frame, orient='vertical', command=tv.yview)
    tv.configure(yscrollcommand=vs.set)
    tv.pack(side='left', fill='both', expand=True)
    vs.pack(side='right', fill='y')
    tv.tag_configure('odd', background=PANEL)
    tv.tag_configure('even', background=PANEL2)
    return frame, tv


def fill_tree(tv, rows, cols):
    tv.delete(*tv.get_children())
    for i, row in enumerate(rows):
        tv.insert('', 'end', iid=str(i), values=[row.get(c, '') for c in cols],
                  tags=('odd' if i % 2 else 'even',))


# ------------------------------------------------------------------ 皮肤图片
def skin_strip(name, width, height):
    """把自带皮肤条（如 top.png 金属边框）横向平铺成 width×height 的图片。"""
    from PIL import Image as _I
    src = skin_asset(name)
    w = max(1, int(width))
    h = max(1, int(height))
    if src is None:
        return _I.new('RGBA', (w, h), (20, 26, 30, 255))
    pw = max(1, int(src.width * h / float(src.height)))
    tile = src.resize((pw, h), _I.LANCZOS)
    out = _I.new('RGBA', (w, h), (0, 0, 0, 0))
    # 左右两端（圆角边框）用原图两端，中间平铺 → 一条长面板的样子
    cap = min(max(8, pw // 5), pw // 2)
    if pw > cap * 3 and w > cap * 2:
        out.paste(tile.crop((0, 0, cap, h)), (0, 0))
        out.paste(tile.crop((pw - cap, 0, pw, h)), (w - cap, 0))
        mid = tile.crop((cap, 0, pw - cap, h))
        x = cap
        while x < w - cap:
            out.paste(mid, (x, 0))
            x += mid.width
        return out
    x = 0
    while x < w:
        out.paste(tile, (x, 0))
        x += pw
    return out


def banner_image(title, subtitle='', width=900, height=66):
    """把页面标题画到金属条上（游戏皮肤用）。"""
    from PIL import Image as _I, ImageDraw, ImageFont
    im = skin_strip('top.png', width, height)
    d = ImageDraw.Draw(im)
    f1 = f2 = None
    for fp in (r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\msyh.ttc',
               r'C:\Windows\Fonts\simhei.ttf'):
        try:
            f1 = ImageFont.truetype(fp, max(12, int(height * 0.44)))
            f2 = ImageFont.truetype(fp, max(8, int(height * 0.21)))
            break
        except Exception:
            continue
    if f1 is None:
        f1 = f2 = ImageFont.load_default()
    tx = max(18, int(height * 0.85))
    d.text((tx, int(height * 0.16)), str(title), font=f1,
           fill=(255, 232, 160, 255), stroke_width=2,
           stroke_fill=(0, 0, 0, 220))
    if subtitle:
        d.text((tx, int(height * 0.66)), str(subtitle), font=f2,
               fill=(190, 232, 236, 255))
    return im


# ------------------------------------------------------------------ 彩虹流光标题
def _rgb(c):
    """'#rrggbb' / tk 颜色名 -> (r, g, b)。"""
    try:
        c = str(c).strip()
        if c.startswith('#') and len(c) >= 7:
            return (int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16))
    except Exception:
        pass
    try:
        r = tk._default_root
        if r is not None:
            rr, gg, bb = r.winfo_rgb(c)
            return (rr >> 8, gg >> 8, bb >> 8)
    except Exception:
        pass
    return (255, 255, 255)


def font_px(pt):
    """点数 -> 像素（跟随 Tk scaling，也就是设置里的字号缩放）。"""
    try:
        r = tk._default_root
        s = float(r.tk.call('tk', 'scaling')) if r is not None else 1.3333
    except Exception:
        s = 1.3333
    return max(6, int(round(float(pt) * s)))


_FONT_PATHS = {
    True: (r'C:\Windows\Fonts\msyhbd.ttc', r'C:\Windows\Fonts\simhei.ttf',
           r'C:\Windows\Fonts\msyh.ttc'),
    False: (r'C:\Windows\Fonts\msyh.ttc', r'C:\Windows\Fonts\simhei.ttf',
            r'C:\Windows\Fonts\msyhbd.ttc'),
}


def _pil_font(px, bold=True):
    from PIL import ImageFont
    for fp in _FONT_PATHS.get(bool(bold), _FONT_PATHS[False]):
        try:
            return ImageFont.truetype(fp, int(px))
        except Exception:
            continue
    return ImageFont.load_default()


_HUE_LUT = None


def _hue_lut():
    """512 级彩虹色查表（避免每帧逐色 colorsys）。"""
    global _HUE_LUT
    if _HUE_LUT is None:
        import colorsys
        _HUE_LUT = [tuple(int(c * 255) for c in colorsys.hsv_to_rgb(
            i / 512.0, RAIN_SAT, RAIN_VAL)) for i in range(512)]
    return _HUE_LUT


def _rainbow_gradient(w, h, hue=0.0):
    from PIL import Image as _I
    w = max(1, int(w))
    lut = _hue_lut()
    n = len(lut)
    row = _I.new('RGB', (w, 1))
    row.putdata([lut[int(((hue + x / float(w) * 0.72) % 1.0) * n) % n]
                 for x in range(w)])
    return row.resize((w, max(1, int(h))))


def _flame_gradient(w, h, hue=0.0):
    """金色流光：亮金色高光带沿文字横向流动。"""
    import math as _m
    from PIL import Image as _I
    w = max(1, int(w))
    row = _I.new('RGB', (w, 1))
    px = []
    for x in range(w):
        u = x / float(w)
        band = 0.5 + 0.5 * _m.sin((u * 3.2 - hue * 3.0) * 2 * _m.pi)
        band2 = 0.5 + 0.5 * _m.sin((u * 6.4 - hue * 5.0) * 2 * _m.pi)
        r = min(255, int(255 * (0.86 + 0.14 * band)))
        g = min(255, int(150 + 92 * band + 10 * band2))
        b = min(255, int(14 + 160 * max(0.0, band - 0.62) / 0.38))
        px.append((r, g, b))
    row.putdata(px)
    return row.resize((w, max(1, int(h))))


def _outline_layer(im, mask, W, H, color, blur, alpha):
    from PIL import Image as _I, ImageFilter
    m = mask
    if blur > 0:
        m = m.filter(ImageFilter.GaussianBlur(blur))
    layer = _I.new('RGBA', (W, H), color + (0,))
    layer.putalpha(m.point(lambda v: min(255, int(v * alpha))))
    im.alpha_composite(layer)


def title_image(text, pt=20, bold=True, hue=0.0, bg=None, strip=None,
                width=None, height=None, subtitle='', sub_pt=9,
                sub_color=None, padx=10, pady=8, gold=None, mode='rainbow'):
    """标题图（PIL）。
    mode='rainbow'：彩虹渐变流动 + 金色描边 + 金光。
    mode='flame'  ：金色流光填充 + 火焰描边（外红橙 / 内亮橙 / 随帧闪烁）。
    """
    from PIL import Image as _I, ImageDraw, ImageFilter
    import math as _m
    f = _pil_font(font_px(pt), bold)
    fs = _pil_font(font_px(sub_pt), False) if subtitle else None
    probe = ImageDraw.Draw(_I.new('RGBA', (8, 8)))
    tb = probe.textbbox((0, 0), str(text), font=f)
    if subtitle:
        sb = probe.textbbox((0, 0), str(subtitle), font=fs)
    else:
        sb = (0, 0, 0, 0)
    gap = max(4, font_px(4))
    need_w = max(tb[2], sb[2]) + padx * 2 + 10
    need_h = (tb[3] - tb[1]) + ((gap + (sb[3] - sb[1])) if subtitle else 0) + pady * 2
    W = int(width) if width else need_w
    H = int(height) if height else need_h
    if strip:
        im = skin_strip(strip, W, H)
    else:
        im = _I.new('RGBA', (W, H), _rgb(bg or BG) + (255,))
    tx = padx + 4
    content_h = (tb[3] - tb[1]) + ((gap + (sb[3] - sb[1])) if subtitle else 0)
    ty = max(2, (H - content_h) // 2) - tb[1]
    sy = ty + tb[3] + gap - sb[1]
    gg = gold if gold is not None else RAIN_GOLD
    if not isinstance(gg, tuple):
        gg = _rgb(gg)

    mask_fill = _I.new('L', (W, H), 0)
    ImageDraw.Draw(mask_fill).text((tx, ty), str(text), font=f, fill=255)

    if mode == 'flame':
        # 浅色主题：深色托底，火焰在浅底上也清晰
        if RAIN_DARK_OUTLINE:
            m_dk = _I.new('L', (W, H), 0)
            ImageDraw.Draw(m_dk).text((tx, ty), str(text), font=f, fill=255,
                                      stroke_width=6, stroke_fill=255)
            _outline_layer(im, m_dk, W, H, (40, 26, 12), 0, 0.85)
        flick = 0.5 + 0.5 * _m.sin(hue * 2 * _m.pi * 3.0)
        m_out = _I.new('L', (W, H), 0)
        ImageDraw.Draw(m_out).text((tx, ty), str(text), font=f, fill=255,
                                   stroke_width=5, stroke_fill=255)
        m_mid = _I.new('L', (W, H), 0)
        ImageDraw.Draw(m_mid).text((tx, ty), str(text), font=f, fill=255,
                                   stroke_width=3, stroke_fill=255)
        # 外发光（红橙、闪烁）
        _outline_layer(im, m_out, W, H, (255, 96, 16), 5.0, 0.50 + 0.28 * flick)
        # 外圈红橙
        outer = _I.new('RGBA', (W, H), (214, 62, 8, 0))
        outer.putalpha(m_out.point(lambda v: min(255, int(v * (0.78 + 0.22 * flick)))))
        im.alpha_composite(outer)
        # 内圈亮橙
        mid = _I.new('RGBA', (W, H), (255, 150, 24, 0))
        mid.putalpha(m_mid.point(lambda v: min(255, int(v * 0.96))))
        im.alpha_composite(mid)
        # 金色流光填充
        grad = _flame_gradient(W, H, hue)
        im.paste(grad, (0, 0), mask_fill)
    else:
        # 浅色主题：深色细边托底，保证彩虹字在浅底上也看得清
        if RAIN_DARK_OUTLINE:
            m_dk = _I.new('L', (W, H), 0)
            ImageDraw.Draw(m_dk).text((tx, ty), str(text), font=f, fill=255,
                                      stroke_width=3, stroke_fill=255)
            _outline_layer(im, m_dk, W, H, (40, 30, 18), 0, 0.85)
        mask_gold = _I.new('L', (W, H), 0)
        ImageDraw.Draw(mask_gold).text((tx, ty), str(text), font=f, fill=255,
                                       stroke_width=2, stroke_fill=255)
        _outline_layer(im, mask_gold, W, H, gg, 3.2, 0.9)
        gold_layer = _I.new('RGBA', (W, H), gg + (0,))
        gold_layer.putalpha(mask_gold)
        im.alpha_composite(gold_layer)
        grad = _rainbow_gradient(W, H, hue)
        im.paste(grad, (0, 0), mask_fill)

    if subtitle:
        sc = _rgb(sub_color or MUTED)
        ImageDraw.Draw(im).text((tx, sy), str(subtitle), font=fs,
                                fill=sc + (255,))
    return im


class RainbowLabel(tk.Label):
    """标题动画文字（v2.00.1 性能优化版）。

    静态层（背景 / 描边 / 光晕 / 副标题）只画一次；
    每帧只重建渐变并 paste 到同一张 PhotoImage，约 20~25 FPS；
    页面隐藏时暂停。
    """

    def __init__(self, parent, text, pt=20, bold=True, bg=None, strip=None,
                 width=None, height=None, subtitle='', sub_pt=9,
                 interval=35, mode='rainbow', speed=0.35):
        self._text = str(text)
        self._pt = pt
        self._bold = bold
        self._bg = bg or BG
        self._strip = strip
        self._width = width
        self._height = height
        self._subtitle = subtitle or ''
        self._sub_pt = sub_pt
        self._interval = int(interval)
        self._mode = mode
        self._speed = float(speed)
        self._t0 = time.time()
        self._last_hue = None
        self._job = None
        self._photo = None
        self._alive = True
        tk.Label.__init__(self, parent, bg=self._bg, bd=0, padx=0, pady=0)
        self._prep()
        self.configure(image=self._photo)
        if RAINBOW:
            self._job = self.after(self._interval, self._tick)
        self.bind('<Destroy>', self._on_destroy)

    # 静态层只画一次
    def _prep(self):
        from PIL import Image as _I, ImageDraw, ImageFilter, ImageTk
        f = _pil_font(font_px(self._pt), self._bold)
        fs = _pil_font(font_px(self._sub_pt), False) if self._subtitle else None
        probe = ImageDraw.Draw(_I.new('RGBA', (8, 8)))
        tb = probe.textbbox((0, 0), self._text, font=f)
        if self._subtitle:
            sb = probe.textbbox((0, 0), self._subtitle, font=fs)
        else:
            sb = (0, 0, 0, 0)
        padx, pady, gap = 10, 8, max(4, font_px(4))
        need_w = max(tb[2], sb[2]) + padx * 2 + 10
        need_h = (tb[3] - tb[1]) + ((gap + (sb[3] - sb[1])) if self._subtitle
                                    else 0) + pady * 2
        W = int(self._width) if self._width else need_w
        H = int(self._height) if self._height else need_h
        self._W, self._H = W, H
        tx = padx + 4
        content_h = (tb[3] - tb[1]) + ((gap + (sb[3] - sb[1]))
                                       if self._subtitle else 0)
        ty = max(2, (H - content_h) // 2) - tb[1]
        sy = ty + tb[3] + gap - sb[1]
        if self._strip:
            bgimg = skin_strip(self._strip, W, H)
        else:
            bgimg = _I.new('RGBA', (W, H), _rgb(self._bg) + (255,))
        self._mask_fill = _I.new('L', (W, H), 0)
        ImageDraw.Draw(self._mask_fill).text((tx, ty), self._text, font=f, fill=255)
        gg = tuple(RAIN_GOLD) if isinstance(RAIN_GOLD, tuple) else _rgb(RAIN_GOLD)
        bases = []
        if self._mode == 'flame':
            masks = {}
            for sw, key in ((5, 'out'), (3, 'mid')):
                m = _I.new('L', (W, H), 0)
                ImageDraw.Draw(m).text((tx, ty), self._text, font=f, fill=255,
                                       stroke_width=sw, stroke_fill=255)
                masks[key] = m
            glow_mask = masks['out'].filter(ImageFilter.GaussianBlur(5.0))
            dark_mask = None
            if RAIN_DARK_OUTLINE:
                dark_mask = _I.new('L', (W, H), 0)
                ImageDraw.Draw(dark_mask).text((tx, ty), self._text, font=f,
                                               fill=255, stroke_width=6,
                                               stroke_fill=255)
            # 3 档明暗做火焰闪烁（每档的静态层只做一次）
            for fl in (0.10, 0.50, 0.88):
                b = bgimg.copy()
                if dark_mask is not None:
                    _outline_layer(b, dark_mask, W, H, (40, 26, 12), 0, 0.85)
                _outline_layer(b, glow_mask, W, H, (255, 96, 16), 0,
                               0.50 + 0.28 * fl)
                outer = _I.new('RGBA', (W, H), (214, 62, 8, 0))
                a_out = 0.78 + 0.22 * fl
                outer.putalpha(masks['out'].point(
                    lambda v, a=a_out: min(255, int(v * a))))
                b.alpha_composite(outer)
                mid = _I.new('RGBA', (W, H), (255, 150, 24, 0))
                mid.putalpha(masks['mid'].point(lambda v: min(255, int(v * 0.96))))
                b.alpha_composite(mid)
                bases.append(b)
        else:
            b = bgimg.copy()
            if RAIN_DARK_OUTLINE:
                m_dk = _I.new('L', (W, H), 0)
                ImageDraw.Draw(m_dk).text((tx, ty), self._text, font=f,
                                          fill=255, stroke_width=3,
                                          stroke_fill=255)
                _outline_layer(b, m_dk, W, H, (40, 30, 18), 0, 0.85)
            mg = _I.new('L', (W, H), 0)
            ImageDraw.Draw(mg).text((tx, ty), self._text, font=f, fill=255,
                                    stroke_width=2, stroke_fill=255)
            _outline_layer(b, mg, W, H, gg, 3.2, 0.9)
            gl = _I.new('RGBA', (W, H), gg + (0,))
            gl.putalpha(mg)
            b.alpha_composite(gl)
            bases.append(b)
        if self._subtitle:
            sc = _rgb(MUTED)
            for b in bases:
                ImageDraw.Draw(b).text((tx, sy), self._subtitle, font=fs,
                                       fill=sc + (255,))
        self._bases = bases
        self._photo = ImageTk.PhotoImage(bases[0])
        self._render(force=True)

    def _tick(self):
        if not self._alive:
            return
        try:
            # 页面切走（不可见）时只保持定时器，不重建画面
            if self.winfo_ismapped():
                self._render()
            self._job = self.after(self._interval, self._tick)
        except Exception:
            self._job = None

    def _render(self, force=False):
        hue = ((time.time() - self._t0) * self._speed) % 1.0
        if not force and self._last_hue is not None \
                and abs(hue - self._last_hue) < 0.002:
            return
        self._last_hue = hue
        idx = 0
        if len(self._bases) > 1:
            fl = 0.5 + 0.5 * math.sin(hue * 2 * math.pi * 3.0)
            idx = min(len(self._bases) - 1, int(fl * len(self._bases)))
        im = self._bases[idx].copy()
        if self._mode == 'flame':
            grad = _flame_gradient(self._W, self._H, hue)
        else:
            grad = _rainbow_gradient(self._W, self._H, hue)
        im.paste(grad, (0, 0), self._mask_fill)
        try:
            self._photo.paste(im)
        except Exception:
            pass

    def _on_destroy(self, ev):
        if getattr(ev, 'widget', None) is self:
            self._alive = False
            if self._job:
                try:
                    self.after_cancel(self._job)
                except Exception:
                    pass
                self._job = None


# 初始化默认（深色）配色；app.py 会在导入页面之前按设置再 configure()
configure('dark')

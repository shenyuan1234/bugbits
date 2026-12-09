# -*- coding: utf-8 -*-
"""界面工具箱：深色主题、卡片、表单、滚动容器、图片框、状态栏。"""
import tkinter as tk
from tkinter import ttk
from tkinter import font as tkfont

from PIL import Image, ImageTk

# ------------------------------------------------------------------ 配色
BG = '#101218'
NAV = '#151821'
PANEL = '#1a1e27'
PANEL2 = '#222735'
BORDER = '#2c3242'
FG = '#e7eaf2'
MUTED = '#8b93a7'
DIM = '#5d6579'
ACCENT = '#5aa2ff'
ACCENT_DK = '#2b5f9e'
GOLD = '#ffb454'
OK = '#41c07a'
ERR = '#ff5f6d'
SEL = '#233048'

FONT_UI = ('SimHei', 10)
FONT_UI_B = ('SimHei', 10, 'bold')
FONT_TITLE = ('SimHei', 20, 'bold')
FONT_H2 = ('SimHei', 13, 'bold')
FONT_SM = ('SimHei', 9)
FONT_MONO = ('SimHei', 10)


def init_style(root):
    st = ttk.Style(root)
    try:
        st.theme_use('clam')
    except tk.TclError:
        pass
    root.configure(bg=BG)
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
           background=[('active', '#2c3446'), ('pressed', ACCENT_DK), ('disabled', '#1b1f28')],
           foreground=[('disabled', DIM)])
    st.configure('Accent.TButton', background=ACCENT_DK, foreground='#ffffff')
    st.map('Accent.TButton', background=[('active', '#3a76c0'), ('pressed', '#25507f')])
    st.configure('Gold.TButton', background='#6b4a19', foreground='#ffd89a')
    st.map('Gold.TButton', background=[('active', '#8a5f22')])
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
    st.map('Treeview.Heading', background=[('active', '#2a3142')])
    st.configure('TNotebook', background=BG, borderwidth=0)
    st.configure('TNotebook.Tab', background=PANEL, foreground=MUTED,
                 padding=(14, 7), font=FONT_UI)
    st.map('TNotebook.Tab', background=[('selected', PANEL2)],
           foreground=[('selected', GOLD)])
    st.configure('TScale', background=PANEL, troughcolor=PANEL2)
    st.configure('Vertical.TScrollbar', background=PANEL2, troughcolor=BG,
                 borderwidth=0, arrowsize=12)
    st.configure('Horizontal.TScrollbar', background=PANEL2, troughcolor=BG,
                 borderwidth=0, arrowsize=12)
    st.configure('TSeparator', background=BORDER)
    return st


# ------------------------------------------------------------------ 滚动容器
class ScrollFrame(tk.Frame):
    def __init__(self, parent, bg=BG, **kw):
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
    def __init__(self, parent, title='', subtitle='', accent=BORDER, **kw):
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
        col = PANEL2 if ok else '#4a1c22'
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
        tk.Label(self.tip, text=self.text, bg='#2b3040', fg=FG, font=FONT_SM,
                 padx=8, pady=4, justify='left').pack()

    def _hide(self, _e=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


def hline(parent, pady=6, bg=BORDER):
    f = tk.Frame(parent, bg=bg, height=1)
    f.pack(fill='x', pady=pady)
    return f


def section(parent, text, bg=PANEL):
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
    tv.tag_configure('even', background='#1e2230')
    return frame, tv


def fill_tree(tv, rows, cols):
    tv.delete(*tv.get_children())
    for i, row in enumerate(rows):
        tv.insert('', 'end', iid=str(i), values=[row.get(c, '') for c in cols],
                  tags=('odd' if i % 2 else 'even',))

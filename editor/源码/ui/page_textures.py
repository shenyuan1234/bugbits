# -*- coding: utf-8 -*-
"""贴图页：data/textures 下全部 .vtx 的分组浏览、预览、导出与替换。

布局：左侧分组树 / 中间 160x160 缩略图网格 / 底部大图预览（棋盘格底衬）。
缩略图全部懒加载：先占位，进入页面后按可见优先用 after() 分批解码并缓存。
"""
import collections
import os
import struct
import time
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from tkinter import font as tkfont

from PIL import Image, ImageDraw, ImageTk

from app import Page
from core import vtx
from core.gamepaths import human_size
from ui import kit
from ui.kit import BG, PANEL, PANEL2, BORDER, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM, FONT_H2

THUMB = (160, 160)          # 缩略图尺寸（硬性要求）
TXT_W = 186                 # 格子文字区的像素宽度
TILE_STEP = 196             # 每个格子的水平占位，用来算每行几个
PREVIEW = (250, 168)        # 预览画布尺寸
CHECK_A = (27, 31, 40)
CHECK_B = (34, 39, 51)

_checker_cache = {}


def short_size(n):
    """格子里的紧凑体积文字：64 KB / 4 MB / 16 MB。"""
    if n >= 1048576:
        v = n / 1048576.0
        return ('%.1f MB' % v).replace('.0 MB', ' MB')
    if n >= 1024:
        return '%d KB' % int(round(n / 1024.0))
    return '%d B' % n


def checker_image(size, cell=12):
    """棋盘格底衬（缓存）。"""
    if size in _checker_cache:
        return _checker_cache[size]
    w, h = size
    img = Image.new('RGB', size, CHECK_A)
    d = ImageDraw.Draw(img)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            if ((x // cell) + (y // cell)) % 2 == 0:
                d.rectangle([x, y, x + cell - 1, y + cell - 1], fill=CHECK_B)
    _checker_cache[size] = img
    return img


class PreviewCanvas(tk.Canvas):
    """带棋盘格底衬的预览画布，透明通道一目了然。"""

    def __init__(self, parent, size=PREVIEW, **kw):
        tk.Canvas.__init__(self, parent, width=size[0], height=size[1],
                           bg=kit.CANVAS_BG, highlightthickness=0, bd=0, **kw)
        self.size = size
        self._photo = None

    def show(self, img=None, text='载入中…'):
        w, h = self.size
        base = checker_image(self.size).convert('RGBA')
        if img is not None:
            im = img if img.mode == 'RGBA' else img.convert('RGBA')
            k = min((w - 8) / float(im.width), (h - 8) / float(im.height))
            nw = max(1, int(im.width * k))
            nh = max(1, int(im.height * k))
            if (nw, nh) != im.size:
                im = im.resize((nw, nh), Image.LANCZOS)
            base.alpha_composite(im, ((w - nw) // 2, (h - nh) // 2))
        self._photo = ImageTk.PhotoImage(base.convert('RGB'))
        self.delete('all')
        self.create_image(w // 2, h // 2, image=self._photo)
        if img is None and text:
            self.create_text(w // 2, h // 2, text=text, fill=DIM, font=FONT_SM)


class TexturesPage(Page):
    def build(self):
        self.header()

        self.files = []
        self.by_rel = {}
        self.groups = []
        self.tiles = {}
        self.thumbs = {}
        self.order = []
        self.queue = collections.deque()
        self.cur_rel = None
        self.group = None
        self._cols = 0
        self._last_canvas_w = 0
        self._thumb_job = None
        self._scroll_job = None
        self._filter_job = None
        self._preview_gen = 0
        self._preview_vtx = None
        self._export_running = False
        self._ph = ImageTk.PhotoImage(self._make_placeholder())
        self._font_sm = tkfont.Font(font=FONT_SM)
        self._line_h = max(16, self._font_sm.metrics('linespace'))

        if self.paths is None:
            tk.Label(self, text='还没有设置游戏目录。', bg=BG, fg=MUTED,
                     font=FONT_UI).pack(anchor='w', padx=22, pady=(10, 2))
            tk.Label(self, text='请点右上角「切换目录」，选择有主程序（.exe）的游戏根目录。',
                     bg=BG, fg=DIM, font=FONT_SM).pack(anchor='w', padx=22)
            return

        self._scan()
        self._build_toolbar()
        self._build_body()
        self._build_tree()
        self._fill_grid()
        self._queue_thumbs()
        if self.order:
            self.after(10, lambda: self._select(self.order[0]))

    # ================================================================ 数据
    def _make_placeholder(self):
        img = checker_image(THUMB, cell=16).copy()
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, THUMB[0] - 1, THUMB[1] - 1], outline='#3a4152')
        return img

    def _scan(self):
        root = self.paths.textures
        if not os.path.isdir(root):
            self.status.error('贴图目录不存在：%s' % root)
            return
        for dp, dns, fns in os.walk(root):
            dns.sort()
            for fn in sorted(fns):
                if not fn.lower().endswith('.vtx'):
                    continue
                path = os.path.join(dp, fn)
                rel = os.path.relpath(path, root)
                group = os.path.dirname(rel)
                w = h = 0
                try:
                    with open(path, 'rb') as f:
                        head = f.read(16)
                    if len(head) >= 8:
                        w, h = struct.unpack_from('<2I', head, 0)
                except OSError:
                    pass
                try:
                    size = os.path.getsize(path)
                except OSError:
                    size = 0
                e = dict(rel=rel, path=path, group=group, w=w, h=h, size=size,
                         name=fn)
                self.files.append(e)
                self.by_rel[rel] = e

        self.files.sort(key=lambda e: (e['group'].lower(), e['name'].lower()))
        groups = []
        for e in self.files:
            if e['group'] not in groups:
                groups.append(e['group'])
        self.groups = sorted(groups, key=lambda g: (g != '', g.lower()))

    # ================================================================ 界面
    def _build_toolbar(self):
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='搜索', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.q = tk.StringVar()
        tk.Entry(bar, textvariable=self.q, bg=PANEL2, fg=FG, insertbackground=FG,
                 relief='flat', width=24, font=FONT_UI).pack(side='left', padx=6,
                                                              ipady=4)
        tk.Label(bar, text='文件名 / 相对路径', bg=BG, fg=DIM,
                 font=FONT_SM).pack(side='left')
        self.q.trace_add('write', lambda *a: self._filter_later())

        ttk.Button(bar, text='打开贴图目录', command=self.open_dir).pack(
            side='right', padx=3)
        ttk.Button(bar, text='全部导出…', command=self.export_all,
                   style='Gold.TButton').pack(side='right', padx=3)
        self.lbl_prog = tk.Label(bar, text='', bg=BG, fg=DIM, font=FONT_SM)
        self.lbl_prog.pack(side='right', padx=(0, 10))

    def _build_body(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 14))

        left = tk.Frame(body, bg=PANEL, width=208)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        self.left = left
        tk.Label(left, text='贴图分组', bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=10, pady=(8, 0))
        self.lbl_total = tk.Label(left, text='', bg=PANEL, fg=DIM, font=FONT_SM,
                                  anchor='w')
        self.lbl_total.pack(fill='x', padx=10, pady=(1, 4))

        tw = tk.Frame(left, bg=PANEL)
        tw.pack(fill='both', expand=True, padx=4, pady=4)
        self.tree = ttk.Treeview(tw, show='tree', selectmode='browse')
        vs = ttk.Scrollbar(tw, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side='left', fill='both', expand=True)
        vs.pack(side='right', fill='y')
        self.tree.tag_configure('all', foreground=GOLD)
        self.tree.tag_configure('grp', foreground=FG)
        self.tree.tag_configure('file', foreground=MUTED)
        self.tree.bind('<<TreeviewSelect>>', lambda e: self._on_tree())

        right = tk.Frame(body, bg=BG)
        right.pack(side='left', fill='both', expand=True, padx=(10, 0))
        self._build_preview(right)

        self.gsf = kit.ScrollFrame(right, bg=BG)
        self.gsf.pack(fill='both', expand=True)
        self.gsf.canvas.bind('<Configure>', self._on_canvas_resize, add='+')
        self.grid = tk.Frame(self.gsf.inner, bg=BG)
        self.grid.pack(anchor='n', pady=(2, 8))
        for w in (self.grid, self.gsf.inner):
            w.bind('<MouseWheel>', self._on_wheel)

    def _build_preview(self, parent):
        card = kit.Card(parent, '预览')
        card.pack(side='bottom', fill='x', pady=(10, 0))
        self.prev_card = card
        card.add_tool('还原原版', self.restore_original)
        card.add_tool('导入替换…', self.import_replace)
        card.add_tool('导出 PNG…', self.export_png, style='Accent.TButton')

        box = card.content
        self.view = PreviewCanvas(box, PREVIEW)
        self.view.pack(side='left')
        self.view.bind('<Double-Button-1>', lambda e: self.open_big_preview())

        info = tk.Frame(box, bg=PANEL)
        info.pack(side='left', fill='both', expand=True, padx=(14, 0))

        self.lbl_name = tk.Label(info, text='—', bg=PANEL, fg=FG, font=FONT_UI_B,
                                 anchor='w')
        self.lbl_name.pack(fill='x')

        self.info = {}
        rows = [('尺寸', 'dim'), ('文件大小', 'size'), ('尾部数据', 'footer'),
                ('平均色', 'avg'), ('原版备份', 'backup')]
        for lab, key in rows:
            line = tk.Frame(info, bg=PANEL)
            line.pack(fill='x')
            tk.Label(line, text=lab, bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w',
                     width=9).pack(side='left')
            if key == 'avg':
                sw = tk.Frame(line, bg=PANEL, width=12, height=12,
                              highlightthickness=1, highlightbackground=BORDER)
                sw.pack(side='left', padx=(0, 5))
                sw.pack_propagate(False)
                lbl = tk.Label(line, text='—', bg=PANEL, fg=FG, font=FONT_SM,
                               anchor='w')
                lbl.pack(side='left')
                self.swatch = sw
                self.info[key] = lbl
                continue
            lbl = tk.Label(line, text='—', bg=PANEL, fg=FG, font=FONT_SM,
                           anchor='w')
            lbl.pack(side='left')
            self.info[key] = lbl

        tk.Label(info, text='双击预览可放大查看 · 棋盘格处为透明区域',
                 bg=PANEL, fg=DIM, font=FONT_SM, anchor='w').pack(
            anchor='w', pady=(4, 0))

    def _build_tree(self):
        self.lbl_total.configure(text='%d 张 · %d 个分组' % (len(self.files),
                                                           len(self.groups)))
        self.tree.insert('', 'end', iid='all', text='全部贴图 · %d' % len(self.files),
                         tags=('all',), open=False)
        for g in self.groups:
            label = g.replace(os.sep, '/') or '（根目录）'
            items = [e for e in self.files if e['group'] == g]
            gid = 'g|' + g
            self.tree.insert('', 'end', iid=gid,
                             text='%s · %d' % (label, len(items)),
                             tags=('grp',), open=False)
            for e in items:
                self.tree.insert(gid, 'end', iid='f|' + e['rel'], text=e['name'],
                                 tags=('file',))

    # ================================================================ 过滤 / 网格
    def _filter_later(self):
        if self._filter_job:
            self.after_cancel(self._filter_job)
        self._filter_job = self.after(180, self._apply_filter)

    def _apply_filter(self):
        self._filter_job = None
        if self.q.get().strip():
            self.group = None
            try:
                self.tree.selection_remove(*self.tree.selection())
            except tk.TclError:
                pass
        self._fill_grid()

    def _visible_files(self):
        q = self.q.get().strip().lower()
        out = []
        for e in self.files:
            if self.group is not None and e['group'] != self.group:
                continue
            if q and q not in e['rel'].lower():
                continue
            out.append(e)
        return out

    def _fill_grid(self):
        for t in self.tiles.values():
            t['frame'].destroy()
        self.tiles = {}
        self.order = []
        self.queue.clear()
        items = self._visible_files()
        for e in items:
            self.order.append(e['rel'])
            self.tiles[e['rel']] = self._make_tile(e)
        self._pos = {rel: i for i, rel in enumerate(self.order)}
        self._layout(force=True)
        self._queue_thumbs()
        self._update_prog()

    def _make_tile(self, e):
        rel = e['rel']
        f = tk.Frame(self.grid, bg=BORDER, padx=1, pady=1)
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(fill='both', expand=True)
        thumb = tk.Label(inner, image=self._ph, bg=kit.THUMB_BG, bd=0,
                         width=THUMB[0], height=THUMB[1], compound='center', text='')
        thumb.pack(pady=(4, 2))

        # 文字区固定成 TXT_W 像素宽：Tk 的 Label width 是"字符数"，
        # 在 125%/150% 缩放下会把格子撑爆，这里用 place + 像素宽度 + 量宽裁剪。
        line = self._line_h
        txt = tk.Frame(inner, bg=PANEL, width=TXT_W, height=line * 2 + 2)
        txt.pack(pady=(0, 4))
        txt.pack_propagate(False)
        nl = tk.Label(txt, text=self._clip(e['name'], TXT_W - 6), bg=PANEL,
                      fg=FG, font=FONT_SM, anchor='w')
        nl.place(x=0, y=0, width=TXT_W, height=line)
        dims = '%d×%d' % (e['w'], e['h'])
        dl = tk.Label(txt, text=self._clip(dims, TXT_W - 6), bg=PANEL, fg=DIM,
                      font=FONT_SM, anchor='w')
        dl.place(x=0, y=line, width=TXT_W, height=line)

        tile = dict(frame=f, inner=inner, thumb=thumb, name=nl, dims=dl, txt=txt)
        for w in (f, inner, thumb, nl, dl, txt):
            w.bind('<Button-1>', lambda ev, r=rel: self._select(r))
            w.bind('<MouseWheel>', self._on_wheel)
            w.bind('<Enter>', lambda ev, r=rel: self._hover(r, True))
            w.bind('<Leave>', lambda ev, r=rel: self._hover(r, False))
        kit.Tooltip(nl, '%s\n%s · %s' % (rel, dims, short_size(e['size'])))
        if rel in self.thumbs:
            # 网格重建（切分组 / 搜索）时，已经生成过的缩略图要立刻贴回格子
            self._apply_thumb(rel, tile)
        return tile

    def _clip(self, text, px):
        """按像素宽度裁剪文本（Tk 没有像素级 width 选项）。"""
        try:
            if self._font_sm.measure(text) <= px:
                return text
            while text and self._font_sm.measure(text + '…') > px:
                text = text[:-1]
            return text + '…'
        except tk.TclError:
            return text

    def _layout(self, force=False):
        if not self.tiles:
            self._cols = 0
            return
        w = self.gsf.canvas.winfo_width()
        if w <= 1:
            w = 880
        cols = max(1, min(6, int(max(120, w - 8) // TILE_STEP)))
        if cols == self._cols and not force:
            return
        self._cols = cols
        for i, rel in enumerate(self.order):
            t = self.tiles.get(rel)
            if not t:
                continue
            t['frame'].grid(row=i // cols, column=i % cols, padx=4, pady=4,
                            sticky='n')

    def _on_canvas_resize(self, e):
        if abs(e.width - self._last_canvas_w) > 24:
            self._last_canvas_w = e.width
            self._layout()

    def _paint(self, rel, selected):
        t = self.tiles.get(rel)
        if not t:
            return
        t['frame'].configure(bg=GOLD if selected else BORDER)
        t['inner'].configure(bg=PANEL2 if selected else PANEL)
        t['name'].configure(fg=GOLD if selected else FG)
        t['txt'].configure(bg=PANEL2 if selected else PANEL)
        t['dims'].configure(bg=PANEL2 if selected else PANEL)
        t['thumb'].configure(bg=kit.THUMB_SEL_BG if selected else kit.THUMB_BG)
        t['name'].configure(bg=PANEL2 if selected else PANEL)

    def _hover(self, rel, on):
        if rel == self.cur_rel:
            return
        t = self.tiles.get(rel)
        if not t:
            return
        bg = kit.THUMB2_BG if on else PANEL
        t['inner'].configure(bg=bg)
        t['txt'].configure(bg=bg)
        t['name'].configure(bg=bg)
        t['dims'].configure(bg=bg)

    # ================================================================ 选择
    def _on_tree(self):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid == 'all':
            self.group = None
            self._fill_grid()
            return
        if iid.startswith('g|'):
            self.group = iid[2:]
            self.q.set('')
            self._fill_grid()
            if self.order:
                self._select(self.order[0])
            return
        if iid.startswith('f|'):
            rel = iid[2:]
            e = self.by_rel.get(rel)
            if not e:
                return
            if self.group != e['group']:
                self.group = e['group']
                self.q.set('')
                self._fill_grid()
            self._select(rel, scroll=True)

    def _select(self, rel, scroll=False):
        if rel not in self.by_rel or rel not in self.tiles:
            return
        old = self.cur_rel
        if old and old != rel:
            self._paint(old, False)
        self.cur_rel = rel
        self._paint(rel, True)
        if scroll:
            self.update_idletasks()
            try:
                y = self.tiles[rel]['frame'].winfo_rooty() - \
                    self.gsf.inner.winfo_rooty()
                total = max(1, self.gsf.inner.winfo_height())
                self.gsf.canvas.yview_moveto(max(0.0, (y - 30) / float(total)))
            except tk.TclError:
                pass
        self._show_preview(rel)
        self._queue_visible()

    # ================================================================ 预览
    def _show_preview(self, rel):
        self._preview_gen += 1
        gen = self._preview_gen
        e = self.by_rel.get(rel)
        self.lbl_name.configure(text=(e['name'] if e else '—'))
        self.view.show(None, '载入中…')
        for k in ('dim', 'size', 'footer', 'backup'):
            self.info[k].configure(text='—', fg=MUTED)
        self.info['avg'].configure(text='—')
        self.swatch.configure(bg=PANEL)
        self.after(1, lambda: self._load_preview(rel, gen))

    def _load_preview(self, rel, gen):
        if gen != self._preview_gen or not self.winfo_exists():
            return
        e = self.by_rel.get(rel)
        if not e:
            return
        try:
            v = vtx.Vtx.load(e['path'])
        except Exception as ex:
            self.view.show(None, '无法读取')
            self.info['dim'].configure(text='读取失败：%s' % ex, fg=ERR)
            return
        if gen != self._preview_gen:
            return
        self._preview_vtx = v
        self.view.show(v.image)
        self.lbl_name.configure(text=e['rel'].replace(os.sep, '/'))
        self.info['dim'].configure(text='%d × %d 像素' % (v.width, v.height), fg=FG)
        self.info['size'].configure(text='%s（%d 字节）' % (human_size(e['size']),
                                                        e['size']), fg=FG)
        if v.missing:
            self.info['footer'].configure(
                text='缺失 %d 字节（文件被截断，已补 0）' % v.missing, fg=ERR)
        elif v.footer:
            self.info['footer'].configure(
                text='%d 字节（TGA 页脚）' % len(v.footer), fg=GOLD)
        else:
            self.info['footer'].configure(text='无', fg=MUTED)
        try:
            rgb = v.average_color()
            self.swatch.configure(bg='#%02x%02x%02x' % rgb)
            self.info['avg'].configure(text='#%02x%02x%02x  (R%d G%d B%d)'
                                       % (rgb + rgb), fg=FG)
        except Exception:
            self.info['avg'].configure(text='—')
        bak = self.backup is not None and self.backup.has_original(e['path'])
        self.info['backup'].configure(
            text='已保存原版备份' if bak else '未备份（首次修改时自动备份）',
            fg=OK if bak else MUTED)

    def _ensure_selected(self):
        if not self.cur_rel:
            self.status.warn('先选中一张贴图')
            return None
        return self.by_rel.get(self.cur_rel)

    def open_big_preview(self):
        e = self._ensure_selected()
        if not e:
            return
        try:
            v = vtx.Vtx.load(e['path'])
        except Exception as ex:
            self.status.error('读取失败：%s' % ex)
            return
        win = tk.Toplevel(self)
        win.title('预览 · %s' % e['rel'])
        win.configure(bg=BG)
        win.transient(self)
        sw = max(640, min(1100, self.winfo_screenwidth() - 120))
        sh = max(420, min(760, self.winfo_screenheight() - 160))
        k = min(sw / float(v.width), sh / float(v.height), 1.0)
        cw = max(320, int(v.width * k))
        ch = max(240, int(v.height * k))
        cv = PreviewCanvas(win, (cw, ch))
        cv.pack(padx=14, pady=14)
        cv.show(v.image)
        tk.Label(win, text='%s · %d×%d · %s' % (e['rel'], v.width, v.height,
                                               human_size(e['size'])),
                 bg=BG, fg=MUTED, font=FONT_SM).pack(pady=(0, 12))

    # ================================================================ 缩略图
    def _queue_thumbs(self):
        """只给可见区域（外加下几行）排队，滚动时再补，避免一进页面就解码 208 张。"""
        if not self.tiles:
            self.lbl_prog.configure(text='')
            return
        if self.gsf.canvas.winfo_width() <= 1:
            # 布局还没算出来，等一帧再排
            self.after(120, self._queue_thumbs)
            return
        vis = self._visible_rels()
        if not vis and self.order:
            # 刚重建网格时几何还没算完，vis 会是空的；等一帧再排队
            self.after(120, self._queue_thumbs)
            return
        extra = []
        if vis:
            last = max(self._pos.get(r, 0) for r in vis)
            extra = self.order[last + 1:last + 9]
        seen = set()
        q = collections.deque()
        for rel in vis + extra:
            if rel not in self.thumbs and rel not in seen:
                q.append(rel)
                seen.add(rel)
        self.queue = q
        self._ensure_tick()

    def _queue_visible(self):
        if not self.tiles or self.gsf.canvas.winfo_width() <= 1:
            return
        vis = [r for r in self._visible_rels()
               if r not in self.thumbs and r in self.tiles]
        if not vis:
            return
        viset = set(vis)
        keep = collections.deque(r for r in self.queue
                                 if r not in viset and r in self.tiles)
        self.queue = collections.deque(vis) + keep
        self._ensure_tick()

    def _visible_rels(self):
        out = []
        if not self.tiles:
            return out
        try:
            top = self.gsf.canvas.canvasy(0)
            bot = top + self.gsf.canvas.winfo_height()
            base = self.gsf.inner.winfo_rooty()
        except tk.TclError:
            return self.order[:]
        for rel in self.order:
            t = self.tiles.get(rel)
            if not t:
                continue
            y = t['frame'].winfo_rooty() - base
            h = t['frame'].winfo_height() or 210
            if y + h >= top - 120 and y <= bot + 200:
                out.append(rel)
        return out

    def _ensure_tick(self):
        if self._thumb_job is None and self.queue:
            self._thumb_job = self.after(30, self._thumb_tick)

    def _thumb_tick(self):
        self._thumb_job = None
        if not self.winfo_exists():
            return
        if not self.tiles:
            return
        if not self.winfo_ismapped():
            self._thumb_job = self.after(400, self._thumb_tick)
            return
        t0 = time.time()
        while self.queue and time.time() - t0 < 0.045:
            rel = self.queue.popleft()
            if rel in self.thumbs or rel not in self.tiles:
                continue
            e = self.by_rel.get(rel)
            try:
                im = vtx.Vtx.load(e['path']).thumbnail(THUMB)
                self.thumbs[rel] = ImageTk.PhotoImage(im)
            except Exception:
                self.thumbs[rel] = False
            self._apply_thumb(rel)
            if e and e['size'] > 6 * 1024 * 1024:
                break       # 大文件一张一个 tick，避免卡顿
        self._update_prog()
        if self.queue:
            self._thumb_job = self.after(25, self._thumb_tick)

    def _apply_thumb(self, rel, tile=None):
        t = tile or self.tiles.get(rel)
        if not t:
            return
        photo = self.thumbs.get(rel)
        if photo:
            t['thumb'].configure(image=photo, text='')
        elif photo is False:
            t['thumb'].configure(image=self._ph, text='读取失败', fg=ERR)

    def _update_prog(self):
        total = len(self.order)
        if not total:
            self.lbl_prog.configure(text='')
            return
        done = sum(1 for r in self.order if r in self.thumbs)
        if done >= total:
            self.lbl_prog.configure(text='缩略图就绪 %d/%d' % (done, total))
        else:
            self.lbl_prog.configure(text='已载入 %d/%d' % (done, total))

    def _on_wheel(self, e):
        c = self.gsf.canvas
        first, last = c.yview()
        if first > 0.0 or last < 1.0:
            c.yview_scroll(int(-e.delta / 120), 'units')
            if self._scroll_job:
                self.after_cancel(self._scroll_job)
            self._scroll_job = self.after(200, self._after_scroll)
        return 'break'

    def _after_scroll(self):
        self._scroll_job = None
        self._queue_visible()

    # ================================================================ 操作
    def open_dir(self):
        if self.paths is None:
            return
        try:
            os.startfile(self.paths.textures)
        except OSError as e:
            self.status.error('打不开目录：%s' % e)

    def export_png(self):
        e = self._ensure_selected()
        if not e:
            return
        base = os.path.splitext(e['name'])[0] + '.png'
        from core import gamepaths as _gp
        st = _gp.load_settings()
        last = st.get('tex_export_dir') or os.path.dirname(e['path'])
        if not os.path.isdir(last):
            last = os.path.dirname(e['path'])
        out = filedialog.asksaveasfilename(
            title='导出 PNG', defaultextension='.png', initialfile=base,
            initialdir=last,
            filetypes=[('PNG 图片', '*.png'), ('所有文件', '*.*')])
        if not out:
            return
        st['tex_export_dir'] = os.path.dirname(out)
        _gp.save_settings(st)
        self.status.info('正在导出 %s …' % e['name'], 0)
        self.update_idletasks()
        try:
            v = vtx.Vtx.load(e['path'])
            v.image.save(out, 'PNG')
        except Exception as ex:
            self.status.error('导出失败：%s' % ex)
            return
        self.status.ok('已导出：%s' % out)

    def import_replace(self):
        e = self._ensure_selected()
        if not e:
            return
        src = filedialog.askopenfilename(
            title='选择要导入的图片（会自动适配为 %d×%d）' % (e['w'], e['h']),
            filetypes=[('图片', '*.png *.jpg *.jpeg *.bmp'),
                       ('PNG', '*.png'), ('JPEG', '*.jpg *.jpeg'),
                       ('BMP', '*.bmp'), ('所有文件', '*.*')])
        if not src:
            return
        try:
            img = Image.open(src)
            img.load()
        except Exception as ex:
            messagebox.showerror('图片读取失败', str(ex), parent=self)
            return
        if img.mode not in ('RGB', 'RGBA'):
            img = img.convert('RGBA')
        msg = ('把 %s\n\n%s × %s\n\n替换为这张图？\n\n'
               '目标尺寸：%d × %d（导入图会等比缩放并居中，空白处透明）\n'
               '原文件会先备份到 _备份 目录。'
               % (e['rel'].replace(os.sep, '/'), img.width, img.height,
                  e['w'], e['h']))
        if not messagebox.askyesno('确认替换贴图', msg, parent=self):
            return
        self.status.info('正在写入 %s …' % e['name'], 0)
        self.update_idletasks()
        try:
            v = vtx.Vtx.load(e['path'])
            v.set_image(img)
            v.save(e['path'], backup=self.backup)
        except Exception as ex:
            self.status.error('写入失败：%s' % ex)
            return
        e['size'] = os.path.getsize(e['path'])
        self._invalidate(e['rel'])
        self.status.ok('%s 已替换（原版已备份）' % e['name'])

    def restore_original(self):
        e = self._ensure_selected()
        if not e:
            return
        if self.backup is None or not self.backup.has_original(e['path']):
            messagebox.showinfo('没有原版',
                                '这张贴图还没有备份过原始版本。\n（第一次替换时会自动备份）',
                                parent=self)
            return
        if not messagebox.askyesno('还原原版',
                                   '把 %s 还原成第一次修改前的版本？'
                                   % e['rel'].replace(os.sep, '/'), parent=self):
            return
        try:
            ok = self.backup.restore_original(e['path'])
        except Exception as ex:
            self.status.error('还原失败：%s' % ex)
            return
        if not ok:
            self.status.error('找不到原版备份')
            return
        e['size'] = os.path.getsize(e['path'])
        self._invalidate(e['rel'])
        self.status.ok('%s 已还原' % e['name'])

    def _invalidate(self, rel):
        """丢掉缩略图缓存并刷新预览。"""
        self.thumbs.pop(rel, None)
        t = self.tiles.get(rel)
        if t:
            t['thumb'].configure(image=self._ph, text='', fg=DIM)
        if rel == self.cur_rel:
            self._show_preview(rel)
        self.queue.appendleft(rel)
        self._update_prog()
        self._ensure_tick()

    # ---------------------------------------------------------------- 批量导出
    def export_all(self):
        if self._export_running:
            self.status.warn('批量导出正在进行中')
            return
        if not self.files:
            self.status.warn('没有可导出的贴图')
            return
        from core import gamepaths as _gp
        st = _gp.load_settings()
        last = st.get('tex_export_all_dir') or ''
        if not (last and os.path.isdir(last)):
            last = ''
        outdir = filedialog.askdirectory(title='选择 PNG 导出目录', initialdir=last or None)
        if not outdir:
            return
        st['tex_export_all_dir'] = outdir
        st['tex_export_dir'] = outdir
        _gp.save_settings(st)
        try:
            os.makedirs(outdir, exist_ok=True)
        except OSError as ex:
            messagebox.showerror('目录不可用', str(ex), parent=self)
            return

        dlg = tk.Toplevel(self)
        dlg.title('批量导出贴图')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.geometry('520x190+%d+%d' % (self.winfo_rootx() + 160,
                                        self.winfo_rooty() + 200))
        dlg.resizable(False, False)
        tk.Label(dlg, text='把 %d 张贴图导出为 PNG' % len(self.files), bg=BG, fg=GOLD,
                 font=FONT_H2).pack(anchor='w', padx=18, pady=(16, 2))
        tk.Label(dlg, text='文件名按相对路径扁平化，例如 gui_map_map_bg_hires.png；'
                           '同时生成 清单.txt', bg=BG, fg=MUTED, font=FONT_SM,
                 wrapLength=480, justify='left').pack(anchor='w', padx=18)
        track = tk.Frame(dlg, bg=PANEL2, height=10)
        track.pack(fill='x', padx=18, pady=(14, 6))
        track.pack_propagate(False)
        fill = tk.Frame(track, bg=ACCENT, width=2)
        fill.place(x=0, y=0, relheight=1.0, width=2)
        lbl = tk.Label(dlg, text='0 / %d' % len(self.files), bg=BG, fg=MUTED,
                       font=FONT_SM)
        lbl.pack(anchor='w', padx=18)
        bf = tk.Frame(dlg, bg=BG)
        bf.pack(fill='x', padx=18, pady=10, side='bottom')

        state = dict(i=0, ok=0, fail=0, cancel=False, lines=[],
                     total=max(1, len(self.files)))
        self._export_running = True

        def stop():
            state['cancel'] = True

        ttk.Button(bf, text='取消', command=stop).pack(side='right')

        def finish():
            self._export_running = False
            if state['lines']:
                man = os.path.join(outdir, '清单.txt')
                try:
                    with open(man, 'w', encoding='utf-8-sig') as f:
                        f.write('BugBits 贴图导出清单\n')
                        f.write('源目录：%s\n' % self.paths.textures)
                        f.write('数量：%d（成功 %d / 失败 %d）\n\n'
                                % (len(self.files), state['ok'], state['fail']))
                        f.write('相对路径\t尺寸\t字节\t导出文件\n')
                        for line in state['lines']:
                            f.write(line + '\n')
                except OSError as ex:
                    self.status.error('清单写入失败：%s' % ex)
            try:
                dlg.destroy()
            except tk.TclError:
                pass
            if state['cancel']:
                self.status.warn('已取消，导出了 %d 张' % state['ok'])
            elif state['fail']:
                self.status.error('导出完成：成功 %d，失败 %d' % (state['ok'],
                                                             state['fail']))
            else:
                self.status.ok('已导出 %d 张 PNG 到 %s' % (state['ok'], outdir))

        def step():
            if not dlg.winfo_exists():
                self._export_running = False
                return
            t0 = time.time()
            while state['i'] < len(self.files) and time.time() - t0 < 0.08:
                e = self.files[state['i']]
                flat = e['rel'].replace(os.sep, '_').replace('/', '_')
                out = os.path.join(outdir, os.path.splitext(flat)[0] + '.png')
                try:
                    v = vtx.Vtx.load(e['path'])
                    v.image.save(out, 'PNG')
                    state['ok'] += 1
                    state['lines'].append('%s\t%d x %d\t%d\t%s'
                                          % (e['rel'], e['w'], e['h'], e['size'],
                                             os.path.basename(out)))
                except Exception as ex:
                    state['fail'] += 1
                    state['lines'].append('%s\t读取失败\t-1\t%s'
                                          % (e['rel'], ex))
                state['i'] += 1
                if state['cancel']:
                    break
            done = state['i']
            frac = done / float(state['total'])
            fill.place_configure(width=max(2, int(track.winfo_width() * frac)))
            lbl.configure(text='%d / %d（成功 %d，失败 %d）'
                               % (done, len(self.files), state['ok'], state['fail']))
            if done < len(self.files) and not state['cancel']:
                self.after(8, step)
            else:
                finish()

        self.after(30, step)

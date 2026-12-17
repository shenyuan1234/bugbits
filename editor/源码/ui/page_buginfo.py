# -*- coding: utf-8 -*-
"""图鉴页：商店元数据（buginfos）——名称/描述文本键、按钮图、价格、顺位、冷却。"""
import os
import re
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from app import Page
from core import inline, vscdoc, vtx
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM, FONT_MONO

# (key, 中文标签, 类型, 提示)
FIELDS = [
    ('NameText', '名称键', 'text', ''),
    ('StatText', '数据键', 'text', ''),
    ('DescText', '描述键', 'text', ''),
    ('ButtonImage', '按钮图片', 'text', 'GUI/main/…'),
    ('Priority', '商店顺位', 'int', '越小越靠前'),
    ('Price', '价格', 'int', '负数 = 不可建造'),
    ('ReloadTime', '冷却时间', 'int', '秒'),
]
TEXT_KEYS = ('NameText', 'StatText', 'DescText')
# 可在本页直接改文本内容（写回 lang4.vln）的两个字段：字段名 / 中文名 / 新键前缀
TEXT_FIELDS = (('StatText', '数据文本', 'BUGSTAT'),
               ('DescText', '描述文本', 'BUGDESC'))
NUM_KEYS = ('Priority', 'Price', 'ReloadTime')
TABLE_COLS = [
    ('unit', '单位', 115),
    ('file', '文件', 115),
    ('price', '价格', 80),
    ('priority', '顺位', 80),
    ('reload', '冷却', 80),
    ('note', '状态', 150),
]


class _MiniField(object):
    """和 kit.Field 相同的 get/set/var 接口，用于紧凑的数值输入框。"""

    def __init__(self, var):
        self.var = var

    def get(self):
        return self.var.get()

    def set(self, v):
        self.var.set('' if v is None else str(v))


class BugInfoPage(Page):
    def build(self):
        self.header()
        # app.Page.status 是方法，覆盖成状态栏实例，方便直接调 .info/.ok
        self.status = self.app.status

        self.ids = []
        self.docs = {}
        self.sizes = {}
        self.titles = {}
        self.dirty = set()
        self.cur = None
        self._view = []
        self._rows = []
        self._prio_counts = {}
        self._loading = True
        self._sync = False
        self._hint_job = None
        self._tex_index = None
        self._thumb_cache = {}
        self.sort_col = 'priority'
        self.sort_desc = False

        self._build_toolbar()
        if self.paths is None:
            tk.Label(self, text='还没有设置游戏目录。\n请点右上角「切换目录」选择有主程序（.exe）的游戏根目录。',
                     bg=BG, fg=MUTED, font=FONT_UI, justify='left').pack(
                anchor='w', padx=28, pady=30)
            return
        self._build_body()
        self._load_all()

    # ================================================================ 界面
    def _build_toolbar(self):
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        specs = [
            ('价格/冷却 批量', self.batch_dialog, 'Gold.TButton'),
            ('全部保存', self.save_all, 'TButton'),
            ('还原本篇', self.restore_current, 'TButton'),
            ('保存本篇', self.save_current, 'Accent.TButton'),
        ]
        for text, cmd, style in specs:
            ttk.Button(bar, text=text, command=cmd, style=style).pack(
                side='right', padx=3)
        self.lbl_sum = tk.Label(bar, text='', bg=BG, fg=MUTED, font=FONT_SM,
                                anchor='w', justify='left')
        self.lbl_sum.pack(side='left', fill='x', expand=True)

    def _build_body(self):
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))

        # ---------------- 左：单位列表
        left = tk.Frame(body, bg=PANEL, width=232)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        tk.Label(left, text='单位列表', bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=10, pady=(8, 0))
        tk.Label(left, text='中文名 · 文件名 · * 未保存', bg=PANEL, fg=DIM,
                 font=FONT_SM, anchor='w').pack(fill='x', padx=10)
        lw = tk.Frame(left, bg=PANEL)
        lw.pack(fill='both', expand=True, padx=4, pady=6)
        self.lst = tk.Listbox(lw, bg=PANEL, fg=FG, font=FONT_SM, relief='flat',
                              highlightthickness=0, bd=0, width=24,
                              selectbackground=kit.SEL, selectforeground=GOLD,
                              activestyle='none', exportselection=False)
        vs = ttk.Scrollbar(lw, orient='vertical', command=self.lst.yview)
        self.lst.configure(yscrollcommand=vs.set)
        self.lst.pack(side='left', fill='both', expand=True)
        vs.pack(side='right', fill='y')
        self.lst.bind('<<ListboxSelect>>', self.on_pick)

        # ---------------- 右（详情 / 表格两个标签页，避免窗口矮时互相挤）
        right = tk.Frame(body, bg=BG)
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))

        self.nb = ttk.Notebook(right)
        self.nb.pack(fill='both', expand=True)
        tab_detail = tk.Frame(self.nb, bg=BG)
        tab_table = tk.Frame(self.nb, bg=BG)
        self.nb.add(tab_detail, text='详情编辑')
        self.nb.add(tab_table, text='全部单位表格')
        self.tab_table = tab_table

        card = kit.Card(tab_detail, '单位元数据', '文本键 · 按钮图 · 商店参数')
        card.pack(fill='both', expand=True)
        grid = card.content
        grid.columnconfigure(0, weight=5)
        grid.columnconfigure(1, weight=3)
        grid.rowconfigure(1, weight=1)

        head = tk.Frame(grid, bg=PANEL)
        head.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 6))
        self.lbl_title = tk.Label(head, text='', bg=PANEL, fg=FG,
                                  font=('SimHei', 15, 'bold'))
        self.lbl_title.pack(side='left')
        self.lbl_sub = tk.Label(head, text='', bg=PANEL, fg=DIM, font=FONT_SM)
        self.lbl_sub.pack(side='left', padx=(10, 0), pady=(5, 0))

        left_col = tk.Frame(grid, bg=PANEL)
        left_col.grid(row=1, column=0, sticky='nw')
        right_col = tk.Frame(grid, bg=PANEL)
        right_col.grid(row=1, column=1, sticky='nw', padx=(16, 0))

        self.form = kit.Form(left_col, label_width=10)
        self.fields = {}
        self.hints = {}
        for key, label, kind, hint in FIELDS:
            if key in NUM_KEYS:
                continue
            row = self.form.rows
            f = self.form.add(key, label, kind=kind, width=22,
                              hint=hint or ' ')
            f.var.trace_add('write', self._on_edit_trace)
            self.fields[key] = f
            slaves = self.form.grid.grid_slaves(row=row, column=2)
            if slaves:
                lbl = slaves[0]
                lbl.configure(wraplength=215, justify='left')
                self.hints[key] = lbl

        # 三个数值字段压成一行，给下面的表格留高度
        nbox = tk.Frame(left_col, bg=PANEL)
        nbox.pack(fill='x', pady=(10, 0))
        tk.Label(nbox, text='商店参数', bg=PANEL, fg=ACCENT, font=FONT_UI_B,
                 anchor='w').grid(row=0, column=0, columnspan=3, sticky='w',
                                  pady=(0, 3))
        for col, (key, label, hint) in enumerate(
                (('Priority', '商店顺位', '越小越靠前'),
                 ('Price', '价格', '负数 = 不可建造'),
                 ('ReloadTime', '冷却时间', '秒'))):
            cell = tk.Frame(nbox, bg=PANEL)
            cell.grid(row=1, column=col, sticky='w', padx=(0, 18))
            tk.Label(cell, text=label, bg=PANEL, fg=FG, font=FONT_SM,
                     anchor='w').pack(anchor='w')
            var = tk.StringVar()
            mf = _MiniField(var)
            self.fields[key] = mf
            e = tk.Entry(cell, textvariable=var, bg=PANEL2, fg=FG,
                         insertbackground=FG, relief='flat', width=9,
                         font=FONT_MONO)
            e.pack(anchor='w', ipady=3, pady=(2, 0))
            var.trace_add('write', self._on_edit_trace)
            kit.Tooltip(e, hint)

        # 文本内容（数据 / 描述）：直接改 lang4 里的文本，并可新建文本键
        tbox = tk.Frame(left_col, bg=PANEL)
        tbox.pack(fill='x', pady=(10, 0))
        tk.Label(tbox, text='文本内容 · 数据 / 描述', bg=PANEL, fg=ACCENT,
                 font=FONT_UI_B, anchor='w').pack(fill='x', pady=(0, 2))
        self.lbl_textkeys = {}
        for fld, label, _pre in TEXT_FIELDS:
            row = tk.Frame(tbox, bg=PANEL)
            row.pack(fill='x', pady=1)
            tk.Label(row, text=label, bg=PANEL, fg=MUTED, font=FONT_SM,
                     width=10, anchor='w').pack(side='left')
            kl = tk.Label(row, text='', bg=PANEL, fg=DIM, font=FONT_SM,
                          anchor='w')
            kl.pack(side='left', fill='x', expand=True, padx=(4, 0))
            self.lbl_textkeys[fld] = kl
            ttk.Button(row, text='修改文本…', width=9,
                       command=lambda f=fld, l=label: self._edit_text(f, l)
                       ).pack(side='left', padx=(4, 0))
            ttk.Button(row, text='＋文本键', width=8,
                       command=lambda f=fld, l=label: self._new_text_key(f, l)
                       ).pack(side='left', padx=(3, 0))
        tk.Label(tbox,
                 text='文本内容在 lang4.vln 里；直接写回字库（缺字会提示补字形）。\n'
                      '＋文本键 = 新建键并让字段指向它（原键保留）。',
                 bg=PANEL, fg=DIM, font=FONT_SM, justify='left', anchor='w',
                 wraplength=310).pack(fill='x', pady=(2, 0))

        tk.Label(right_col, text='游戏内显示', bg=PANEL, fg=ACCENT,
                 font=FONT_UI_B, anchor='w').pack(fill='x')
        self.thumb = kit.ImageView(right_col, size=(112, 112), bg=kit.CANVAS_BG)
        self.thumb.placeholder = '（无按钮图片）'
        self.thumb.pack(anchor='w', pady=(4, 2))
        self.lbl_img = tk.Label(right_col, text='', bg=PANEL, fg=MUTED,
                                font=FONT_SM, wraplength=290, justify='left',
                                anchor='w')
        self.lbl_img.pack(fill='x')
        self.txt = tk.Text(right_col, height=7, width=24, bg=PANEL2, fg=FG,
                           font=FONT_SM, relief='flat', bd=0, wrap='word',
                           padx=6, pady=4, insertwidth=0, cursor='arrow',
                           highlightthickness=0)
        self.txt.pack(fill='both', expand=True, pady=(4, 0))
        self.txt.tag_configure('h', foreground=ACCENT)
        self.txt.tag_configure('miss', foreground=ERR)
        self.txt.tag_configure('ok', foreground=FG)
        self.txt.configure(state='disabled')
        self.txt.bind('<MouseWheel>', lambda e: self._txt_wheel(e))

        self.warn = tk.Frame(grid, bg=kit.WARN_BG, padx=10, pady=6)
        self.warn_lbl = tk.Label(self.warn, text='', bg=kit.WARN_BG,
                                 fg=kit.WARN_FG, font=FONT_SM, justify='left',
                                 anchor='w', wraplength=780)
        self.warn_lbl.pack(fill='x')
        self.warn.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(8, 0))
        self.warn.grid_remove()

        # ---------------- 表格
        tcard = kit.Card(tab_table, '全部单位 · 价格 / 顺位 / 冷却',
                         '点击表头排序 · 顺位相同标黄 · 价格 <0 = 不可建造')
        tcard.pack(fill='both', expand=True)
        frame, self.tbl = kit.make_tree(
            tcard.content, [(c[0], c[1]) for c in TABLE_COLS],
            widths={c[0]: c[2] for c in TABLE_COLS}, height=8)
        frame.pack(fill='both', expand=True)
        for cid, _title, _w in TABLE_COLS:
            self.tbl.heading(cid, text=_title, anchor='w',
                             command=lambda c=cid: self.sort_by(c))
        self.tbl.column('unit', anchor='w')
        self.tbl.tag_configure('conflict', background=kit.NOTICE_BG,
                               foreground=kit.NOTICE_FG)
        self.tbl.tag_configure('nobuild', foreground=kit.ERR)
        self.tbl.tag_configure('empty', foreground=ERR)
        self.tbl.bind('<<TreeviewSelect>>', self._on_table_pick)

    # ================================================================ 数据
    def _load_all(self):
        d = self.paths.buginfos
        try:
            names = sorted(os.listdir(d))
        except OSError:
            names = []
        self.ids = [os.path.splitext(f)[0] for f in names
                    if f.lower().endswith('.vsc')]
        self.docs = {}
        self.sizes = {}
        for bid in self.ids:
            p = os.path.join(d, bid + '.vsc')
            try:
                self.sizes[bid] = os.path.getsize(p)
            except OSError:
                self.sizes[bid] = 0
            try:
                self.docs[bid] = vscdoc.VscDoc.load(p)
            except Exception:
                self.docs[bid] = vscdoc.VscDoc(p, '')
        self.titles = common.bug_titles(self.paths, self.ids)
        self.dirty = set()
        self.cur = None
        self._loading = True
        self.fill_list()
        self.refresh_table()
        if self.ids:
            self.show(self.ids[0])

    def fill_list(self):
        self.lst.delete(0, 'end')
        self._view = []
        for bid in self.ids:
            title = self.titles.get(bid, bid)
            empty = self.sizes.get(bid, 1) == 0
            text = '%s · %s%s%s' % (title, bid, '（空）' if empty else '',
                                    ' *' if bid in self.dirty else '')
            if len(text) > 26:
                text = text[:25] + '…'
            idx = len(self._view)
            self.lst.insert('end', text)
            self._view.append(bid)
            if empty:
                self.lst.itemconfig(idx, foreground=ERR)
        if self.cur in self._view:
            idx = self._view.index(self.cur)
            self._sync = True
            try:
                self.lst.selection_clear(0, 'end')
                self.lst.selection_set(idx)
                self.lst.activate(idx)
                self.lst.see(idx)
            finally:
                self._sync = False

    def on_pick(self, _e=None):
        if self._sync:
            return
        sel = self.lst.curselection()
        if not sel:
            return
        bid = self._view[sel[0]]
        if bid != self.cur:
            self.show(bid)

    def show(self, bid):
        if not bid or bid not in self.docs:
            return
        self.cur = bid
        self._loading = True
        doc = self.docs[bid]
        for key, f in self.fields.items():
            f.set(doc.get(key, ''))
        self._loading = False
        self.lbl_title.configure(text=self.titles.get(bid, bid))
        size = self.sizes.get(bid, 0)
        sub = '%s.vsc · %d 字节' % (bid, size)
        if size == 0:
            sub += ' · 空文件'
        self.lbl_sub.configure(text=sub)
        self._update_hints()
        try:
            self._refresh_textkeys()
        except Exception:
            pass
        self._update_preview()
        self._update_warn()
        self._sync_list()
        self._sync_table()

    def _sync_list(self):
        if self.cur not in self._view:
            return
        idx = self._view.index(self.cur)
        self._sync = True
        try:
            self.lst.selection_clear(0, 'end')
            self.lst.selection_set(idx)
            self.lst.activate(idx)
            self.lst.see(idx)
        finally:
            self._sync = False

    def _sync_table(self):
        self._sync = True
        try:
            if self.cur and self.tbl.exists(self.cur):
                self.tbl.selection_set(self.cur)
                self.tbl.see(self.cur)
            else:
                sel = self.tbl.selection()
                if sel:
                    self.tbl.selection_remove(*sel)
        finally:
            self._sync = False

    # ================================================================ 文本/图片预览
    def _texture_path(self, name):
        if not name or self.paths is None:
            return ''
        direct = os.path.join(self.paths.textures,
                              name.replace('/', os.sep) + '.vtx')
        if os.path.isfile(direct):
            return direct
        if self._tex_index is None:
            idx = {}
            for dp, _dn, fns in os.walk(self.paths.textures):
                for fn in fns:
                    if fn.lower().endswith('.vtx'):
                        full = os.path.join(dp, fn)
                        rel = os.path.relpath(full, self.paths.textures)
                        idx[rel.replace('\\', '/').lower()] = full
            self._tex_index = idx
        return self._tex_index.get((name + '.vtx').lower(), '')

    def _update_hints(self):
        for key in TEXT_KEYS:
            f = self.fields.get(key)
            lbl = self.hints.get(key)
            if f is None or lbl is None:
                continue
            raw = f.get().strip()
            if not raw:
                lbl.configure(text='（缺失：未填写文本键）', fg=ERR)
                continue
            actual = common.lang_text(self.paths, raw, '')
            if actual:
                lbl.configure(text=common.pretty(actual.replace('\n', ' / '), 16),
                              fg=MUTED)
            else:
                lbl.configure(text='（缺失）', fg=ERR)
        lbl = self.hints.get('ButtonImage')
        if lbl is not None:
            bi = self.fields['ButtonImage'].get().strip()
            if not bi:
                lbl.configure(text='（未设置按钮图片）', fg=ERR)
            elif self._texture_path(bi):
                lbl.configure(text='✔ 贴图存在', fg=OK)
            else:
                lbl.configure(text='✘ 找不到 %s.vtx' % bi, fg=ERR)

    def _update_preview(self):
        bi = self.fields['ButtonImage'].get().strip()
        src = self._texture_path(bi)
        if src:
            img = self._thumb_cache.get(src)
            if img is None:
                try:
                    img = vtx.Vtx.load(src).thumbnail((112, 112))
                except Exception:
                    img = None
                self._thumb_cache[src] = img
            self.thumb.show(img)
            self.lbl_img.configure(text=bi, fg=MUTED)
        else:
            self.thumb.show(None)
            if bi:
                self.lbl_img.configure(text='%s\n← 找不到对应贴图' % bi, fg=ERR)
            else:
                self.lbl_img.configure(text='（未设置）', fg=DIM)

        t = self.txt
        t.configure(state='normal')
        t.delete('1.0', 'end')
        for key, title in (('NameText', '名称'), ('StatText', '数据'),
                           ('DescText', '描述')):
            raw = self.fields[key].get().strip()
            t.insert('end', '【%s】' % title, 'h')
            if not raw:
                t.insert('end', '（缺失：未填写文本键）\n', 'miss')
                continue
            actual = common.lang_text(self.paths, raw, '')
            if actual:
                t.insert('end', actual.strip() + '\n', 'ok')
            else:
                t.insert('end', '（缺失：%s）\n' % raw, 'miss')
        t.configure(state='disabled')

    def _txt_wheel(self, e):
        self.txt.yview_scroll(-1 if e.delta > 0 else 1, 'units')
        return 'break'

    def _update_warn(self):
        if not self.cur:
            self.warn.grid_remove()
            return
        if self.sizes.get(self.cur, 1) == 0:
            self.warn_lbl.configure(
                text='⚠ %s.vsc 是 0 字节的空文件：游戏读不到它，这个单位不会出现在建造栏。'
                     '填好上面的字段后点「保存本篇」即可生成一个可用的元数据文件。'
                     % self.cur)
            self.warn.grid()
        else:
            self.warn.grid_remove()

    # ================================================================ 表格
    def _num(self, s):
        s = (s or '').strip()
        if not s:
            return None
        try:
            return float(s)
        except ValueError:
            return None

    def refresh_table(self):
        rows = []
        for bid in self.ids:
            doc = self.docs.get(bid)
            if doc is None:
                continue
            rows.append(dict(
                bid=bid, unit=self.titles.get(bid, bid),
                price=self._num(doc.get('Price', '')),
                priority=self._num(doc.get('Priority', '')),
                reload=self._num(doc.get('ReloadTime', '')),
                size=self.sizes.get(bid, 0)))
        counts = {}
        for r in rows:
            p = r['priority']
            if p is not None:
                counts[p] = counts.get(p, 0) + 1
        self._rows = rows
        self._prio_counts = counts
        self._fill_table()
        self._update_summary()

    def _sort_key(self, r):
        col = self.sort_col
        if col in ('price', 'priority', 'reload'):
            v = r[col]
            return (v is None, v if v is not None else 0.0)
        return ((r.get(col) or '').lower(), r['bid'])

    def _fill_table(self):
        self.tbl.delete(*self.tbl.get_children())
        rows = sorted(self._rows, key=self._sort_key, reverse=self.sort_desc)
        for i, r in enumerate(rows):
            tags = ['odd' if i % 2 else 'even']
            notes = []
            conflict = (r['priority'] is not None
                        and self._prio_counts.get(r['priority'], 0) > 1)
            if conflict:
                tags.append('conflict')
                notes.append('顺位冲突 ×%d' % self._prio_counts[r['priority']])
            if r['size'] == 0:
                tags.append('empty')
                notes.append('空文件')
            if r['price'] is not None and r['price'] < 0:
                tags.append('nobuild')
                notes.append('不可建造')
            price = ('—' if r['price'] is None else
                     ('不可建造' if r['price'] < 0 else common.fmt_num(r['price'])))
            priority = ('—' if r['priority'] is None
                        else common.fmt_num(r['priority']))
            reload = ('—' if r['reload'] is None
                      else common.fmt_num(r['reload']))
            unit = r['unit'] + (' *' if r['bid'] in self.dirty else '')
            self.tbl.insert('', 'end', iid=r['bid'], values=(
                unit, r['bid'], price, priority, reload,
                ' · '.join(notes) if notes else '正常'), tags=tuple(tags))
        self._update_headings()

    def _update_headings(self):
        for cid, title, _w in TABLE_COLS:
            mark = ''
            if cid == self.sort_col:
                mark = ' ▼' if self.sort_desc else ' ▲'
            self.tbl.heading(cid, text=title + mark, anchor='w',
                             command=lambda c=cid: self.sort_by(c))

    def sort_by(self, col):
        if col == self.sort_col:
            self.sort_desc = not self.sort_desc
        else:
            self.sort_col = col
            self.sort_desc = False
        self._fill_table()

    def _on_table_pick(self, _e=None):
        if self._sync:
            return
        sel = self.tbl.selection()
        if not sel:
            return
        bid = sel[0]
        if bid != self.cur:
            self.show(bid)

    def _update_summary(self):
        empty = sum(1 for b in self.ids if self.sizes.get(b, 1) == 0)
        conflicts = sum(1 for n in self._prio_counts.values() if n > 1)
        nobuild = sum(1 for r in self._rows
                      if r['price'] is not None and r['price'] < 0)
        self.lbl_sum.configure(
            text='%d 个图鉴 · %d 个空文件 · %d 组顺位冲突 · %d 个不可建造 · %d 个未保存'
                 % (len(self.ids), empty, conflicts, nobuild, len(self.dirty)))
        try:
            self.nb.tab(self.tab_table,
                        text='全部单位表格 · %d' % len(self.ids))
        except tk.TclError:
            pass

    # ================================================================ 编辑/保存
    def _collect(self):
        out = {}
        for key, f in self.fields.items():
            v = f.get()
            out[key] = v.strip() if key in NUM_KEYS else v
        return out

    def _on_edit_trace(self, *_a):
        if self._loading or not self.cur:
            return
        doc = self.docs.get(self.cur)
        if doc is None:
            return
        vals = self._collect()
        changed = any((doc.get(k, '') or '') != (v or '') for k, v in vals.items())
        if changed:
            self.dirty.add(self.cur)
        else:
            self.dirty.discard(self.cur)
        self._update_summary()
        if self._hint_job:
            try:
                self.after_cancel(self._hint_job)
            except tk.TclError:
                pass
        self._hint_job = self.after(250, self._refresh_live)

    def _refresh_live(self):
        self._hint_job = None
        if self._loading or not self.cur:
            return
        self.fill_list()
        self._update_hints()
        try:
            self._refresh_textkeys()
        except Exception:
            pass
        self._update_preview()
        self._update_warn()

    # ================================================================ 文本内容（数据/描述）
    def _cur_text_key(self, fld):
        f = self.fields.get(fld) if hasattr(self, 'fields') else None
        if f is not None:
            return (f.get() or '').strip()
        doc = self.docs.get(self.cur or '')
        return ((doc.get(fld, '') if doc else '') or '').strip()

    def _refresh_textkeys(self):
        labels = getattr(self, 'lbl_textkeys', {})
        if not labels:
            return
        for fld, _label, _pre in TEXT_FIELDS:
            kl = labels.get(fld)
            if kl is None:
                continue
            key = self._cur_text_key(fld)
            if not key:
                kl.configure(text='（未填文本键）', fg=ERR)
                continue
            txt = inline.get_text(self.paths, key)
            if txt:
                kl.configure(text='%s · %d 字' % (key, len(txt)), fg=DIM)
            else:
                kl.configure(text='%s（缺失/空）' % key, fg=ERR)

    def _make_text_key(self, fld):
        pre = ''
        for f, _label, p in TEXT_FIELDS:
            if f == fld:
                pre = p
                break
        who = (self.cur or 'BUG').upper().replace('-', '_')
        n = 1
        while True:
            k = '%s_%s_%d' % (pre or 'BUG', who, n)
            if not inline.key_exists(self.paths, k):
                return k
            n += 1

    def _prompt_text_key(self, fld, parent=None):
        dflt = self._make_text_key(fld)
        k = simpledialog.askstring('新建文本键',
                                   '给这个字段起一个文本键名（字母/数字/下划线）：',
                                   initialvalue=dflt, parent=parent or self)
        if not k:
            return ''
        k = k.strip()
        if not re.match(r'^[A-Za-z0-9_]{2,48}$', k):
            messagebox.showerror('键名不对',
                                 '文本键只能字母/数字/下划线，2~48 位', parent=parent or self)
            return ''
        return k

    def _write_text(self, key, text):
        """把 text 写进 lang4 的 key（缺字时提示补字形）。成功返回 True。"""
        miss = inline.missing_chars(self.paths, text)
        if miss:
            if not messagebox.askyesno(
                    '需要补充字形',
                    '这些字不在字库：%s\n\n要渲染进字库吗？' % ''.join(miss),
                    parent=self):
                return False
            try:
                inline.add_glyphs(self.paths, text)
            except Exception as e:
                messagebox.showerror('补充字形失败', str(e), parent=self)
                return False
        try:
            inline.set_text(self.paths, self.backup, key, text)
        except Exception as e:
            messagebox.showerror('写入失败', str(e), parent=self)
            return False
        try:
            common.clear_lang_cache()
        except Exception:
            pass
        return True

    def _bind_text_key(self, fld, key):
        """把 buginfos 的字段（StatText / DescText）指向 key 并存盘。"""
        doc = self.docs.get(self.cur or '')
        if doc is None:
            raise ValueError('单位没有 buginfos 条目')
        doc.set(fld, key)
        self.backup.write(doc.path, doc.to_bytes())
        self.dirty.discard(self.cur)
        f = self.fields.get(fld)
        if f is not None:
            f.set(key)
        self._refresh_textkeys()
        self._update_hints()
        self._update_preview()

    def _edit_text(self, fld, label):
        """打开多行编辑器改该字段文本；可保存到当前键，或另存为新文本键。"""
        if not self.cur:
            messagebox.showinfo('先选单位', '先选一个单位。', parent=self)
            return
        key = self._cur_text_key(fld)
        old = inline.get_text(self.paths, key) if key else ''
        win = tk.Toplevel(self)
        win.title('修改文本 · %s' % label)
        win.configure(bg=BG)
        win.minsize(680, 440)
        try:
            win.transient(self.winfo_toplevel())
            win.grab_set()
        except Exception:
            pass
        tk.Label(win, text='文本键：%s' % (key or '（还没有键，保存时会自动新建）'),
                 bg=BG, fg=(FG if key else GOLD), font=FONT_SM,
                 anchor='w').pack(fill='x', padx=12, pady=(10, 0))
        tk.Label(win, text='直接改下面的文本（支持换行、#C 颜色码）。保存写回 lang4.vln，自动备份。',
                 bg=BG, fg=MUTED, font=FONT_SM, anchor='w').pack(fill='x', padx=12)
        tf = tk.Frame(win, bg=BG)
        tf.pack(fill='both', expand=True, padx=12, pady=8)
        txt = tk.Text(tf, wrap='word', height=12, width=80, bg=PANEL2, fg=FG,
                      font=FONT_UI, insertbackground=FG, relief='flat', bd=0,
                      padx=8, pady=6, highlightthickness=0)
        sb = ttk.Scrollbar(tf, orient='vertical', command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        txt.insert('1.0', old)

        def body():
            return txt.get('1.0', 'end-1c')

        def save(key_override=None):
            curkey = self._cur_text_key(fld)
            t = body()
            newkey = key_override
            if newkey is None:
                if not curkey:
                    newkey = self._prompt_text_key(fld, win)
                    if not newkey:
                        return
                else:
                    if t == old:
                        messagebox.showinfo('没有改动', '文本没有改动。', parent=win)
                        return
                    if not messagebox.askyesno(
                            '确认修改',
                            '把文本键 %s 的内容改成：\n\n%s\n\n继续？'
                            % (curkey, t[:400]), parent=win):
                        return
            if newkey:
                extra = '（该键已存在，会覆盖它的内容）' if inline.key_exists(
                    self.paths, newkey) else ''
                if not messagebox.askyesno(
                        '新建文本键',
                        '新建文本键 %s 并把「%s」指向它？%s\n原键 %s 保留不动。'
                        % (newkey, label, extra, curkey or '（无）'), parent=win):
                    return
            k = newkey or curkey
            if not self._write_text(k, t):
                return
            if newkey:
                try:
                    self._bind_text_key(fld, newkey)
                except Exception as e:
                    messagebox.showerror('绑定失败', str(e), parent=win)
                    return
            self._refresh_textkeys()
            self._update_hints()
            self._update_preview()
            self.status.ok('%s 文本已%s：%s' % (label, '新建并写入' if newkey else '更新', k))
            win.destroy()

        def save_as_new():
            nk = self._prompt_text_key(fld, win)
            if nk:
                save(nk)

        bf = tk.Frame(win, bg=BG)
        bf.pack(fill='x', padx=12, pady=(0, 12))
        ttk.Button(bf, text='保存', style='Accent.TButton',
                   command=lambda: save(None)).pack(side='right')
        ttk.Button(bf, text='另存为新文本键…', command=save_as_new).pack(
            side='right', padx=6)
        ttk.Button(bf, text='取消', command=win.destroy).pack(side='right')
        return win

    def _new_text_key(self, fld, label):
        """＋文本键：新建文本键（沿用当前文本内容），并让字段指向它。"""
        if not self.cur:
            messagebox.showinfo('先选单位', '先选一个单位。', parent=self)
            return
        k = self._prompt_text_key(fld)
        if not k:
            return
        curkey = self._cur_text_key(fld)
        text = inline.get_text(self.paths, curkey) if curkey else ''
        extra = '（该键已存在，会覆盖它的内容）' if inline.key_exists(
            self.paths, k) else ''
        if not messagebox.askyesno(
                '新建文本键',
                '新建文本键 %s 并把「%s」指向它？%s\n原键 %s 保留不动。'
                % (k, label, extra, curkey or '（无）'), parent=self):
            return
        if text and not self._write_text(k, text):
            return
        try:
            self._bind_text_key(fld, k)
        except Exception as e:
            messagebox.showerror('绑定失败', str(e), parent=self)
            return
        self.status.ok('已新建文本键 %s 并绑定到 %s' % (k, label))

    def _apply_current(self):
        if not self.cur:
            return 0
        doc = self.docs[self.cur]
        n = common.apply_values(doc, self._collect())
        if n:
            self.dirty.add(self.cur)
        return n

    def _reload_doc(self, bid):
        p = os.path.join(self.paths.buginfos, bid + '.vsc')
        try:
            self.docs[bid] = vscdoc.VscDoc.load(p)
        except Exception:
            pass
        try:
            self.sizes[bid] = os.path.getsize(p)
        except OSError:
            self.sizes[bid] = 0

    def _after_write(self, reload_ids):
        for bid in reload_ids:
            self._reload_doc(bid)
        common.clear_lang_cache()
        self.titles = common.bug_titles(self.paths, self.ids)
        self.fill_list()
        self.refresh_table()
        if self.cur:
            self.show(self.cur)
        self._update_summary()

    def save_current(self):
        if not self.cur:
            return
        n = self._apply_current()
        if not n:
            self.status.info('没有改动')
            return
        doc = self.docs[self.cur]
        try:
            self.backup.write(doc.path, doc.to_bytes())
        except Exception as e:
            self.status.error('保存失败：%s' % e)
            return
        self.dirty.discard(self.cur)
        self._after_write([self.cur])
        self.status.ok('%s 已保存（%d 个字段）' % (self.cur, n))

    def save_all(self):
        if not self.paths:
            return
        if self.cur:
            self._apply_current()
        if not self.dirty:
            self.status.info('没有需要保存的改动')
            return
        total = 0
        saved = []
        for bid in sorted(self.dirty):
            doc = self.docs.get(bid)
            if doc is None:
                continue
            try:
                self.backup.write(doc.path, doc.to_bytes())
                total += 1
                saved.append(bid)
            except Exception as e:
                self.status.error('%s 保存失败：%s' % (bid, e))
        self.dirty.clear()
        self._after_write(saved)
        if total:
            self.status.ok('已保存 %d 个图鉴文件' % total)
        else:
            self.status.info('没有需要保存的改动')

    def restore_current(self):
        if not self.cur:
            return
        p = os.path.join(self.paths.buginfos, self.cur + '.vsc')
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', '这个文件还没有备份过原始版本。\n'
                                           '第一次保存时会自动建立原版备份。', parent=self)
            return
        if not messagebox.askyesno('还原', '把 %s 还原成游戏原始版本？' % self.cur,
                                   parent=self):
            return
        try:
            self.backup.restore_original(p)
        except Exception as e:
            self.status.error('还原失败：%s' % e)
            return
        self.dirty.discard(self.cur)
        self._after_write([self.cur])
        self.status.ok('%s 已还原为原版' % self.cur)

    # ================================================================ 批量
    def batch_dialog(self):
        if not self.paths or not self.ids:
            return
        dlg = tk.Toplevel(self)
        dlg.title('价格 / 冷却 批量')
        dlg.configure(bg=BG)
        dlg.transient(self.winfo_toplevel())
        dlg.resizable(False, False)
        tk.Label(dlg, text='价格 / 冷却 批量', bg=BG, fg=GOLD,
                 font=('SimHei', 13, 'bold')).pack(
            anchor='w', padx=18, pady=(14, 2))
        tk.Label(dlg, text='把所有单位的 Price / ReloadTime 乘以系数。\n'
                           '勾选「只处理可建造单位」时，Price ≤ 0 的单位整条跳过。',
                 bg=BG, fg=MUTED, font=FONT_SM, justify='left').pack(
            anchor='w', padx=18)

        box = tk.Frame(dlg, bg=BG)
        box.pack(fill='x', padx=18, pady=(12, 2))
        var_p = tk.StringVar(value='1.5')
        var_r = tk.StringVar(value='1.0')
        for i, (text, var, hint) in enumerate([
                ('价格倍率', var_p, 'Price × 系数'),
                ('冷却倍率', var_r, 'ReloadTime × 系数')]):
            tk.Label(box, text=text, bg=BG, fg=FG, font=FONT_UI, anchor='e',
                     width=10).grid(row=i, column=0, sticky='e', pady=4,
                                    padx=(0, 8))
            tk.Entry(box, textvariable=var, bg=PANEL2, fg=FG,
                     insertbackground=FG, relief='flat', width=14,
                     font=('SimHei', 11)).grid(row=i, column=1, sticky='w',
                                                 pady=4, ipady=4)
            tk.Label(box, text=hint, bg=BG, fg=DIM, font=FONT_SM).grid(
                row=i, column=2, sticky='w', padx=(10, 0))

        var_price = tk.BooleanVar(value=True)
        var_reload = tk.BooleanVar(value=False)
        var_only = tk.BooleanVar(value=True)
        for var, text in ((var_price, '修改 Price（价格）'),
                          (var_reload, '修改 ReloadTime（冷却）'),
                          (var_only, '只处理可建造单位（Price > 0）')):
            tk.Checkbutton(dlg, text=text, variable=var, bg=BG, fg=FG,
                           selectcolor=PANEL2, activebackground=BG,
                           activeforeground=GOLD, font=FONT_UI,
                           anchor='w').pack(fill='x', padx=20, pady=1)

        def run():
            if not var_price.get() and not var_reload.get():
                messagebox.showinfo('没有选择', '请至少勾选价格或冷却中的一项。',
                                    parent=dlg)
                return
            try:
                kp = float(var_p.get()) if var_price.get() else 1.0
                kr = float(var_r.get()) if var_reload.get() else 1.0
            except ValueError:
                messagebox.showerror('错误', '倍率必须是数字。', parent=dlg)
                return
            targets = []
            for bid in self.ids:
                doc = self.docs.get(bid)
                if doc is None:
                    continue
                price = self._num(doc.get('Price', ''))
                reload_t = self._num(doc.get('ReloadTime', ''))
                if var_only.get() and (price is None or price <= 0):
                    continue
                changes = []
                if var_price.get() and price is not None:
                    changes.append(('Price', common.fmt_num(price * kp)))
                if var_reload.get() and reload_t is not None:
                    changes.append(('ReloadTime', common.fmt_num(reload_t * kr)))
                if changes:
                    targets.append((bid, changes))
            if not targets:
                messagebox.showinfo('没有对象', '按当前条件没有需要修改的单位。',
                                    parent=dlg)
                return
            if not messagebox.askyesno(
                    '确认批量修改',
                    '将修改 %d 个单位的元数据并写入游戏脚本（保存前自动备份）。\n\n继续？'
                    % len(targets), parent=dlg):
                return
            saved = 0
            for bid, changes in targets:
                doc = self.docs[bid]
                for key, value in changes:
                    doc.set(key, value)
                try:
                    self.backup.write(doc.path, doc.to_bytes())
                    saved += 1
                except Exception as e:
                    self.status.error('%s 保存失败：%s' % (bid, e))
            dlg.destroy()
            self.dirty.clear()
            self._after_write([bid for bid, _c in targets])
            self.status.ok('已批量修改 %d 个图鉴文件（价格 ×%g / 冷却 ×%g）'
                           % (saved, kp, kr))

        bf = tk.Frame(dlg, bg=BG)
        bf.pack(fill='x', padx=18, pady=(12, 14))
        ttk.Button(bf, text='应用', command=run,
                   style='Accent.TButton').pack(side='right')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(
            side='right', padx=(0, 6))
        dlg.update_idletasks()
        try:
            dlg.geometry('+%d+%d' % (self.winfo_rootx() + 180,
                                     self.winfo_rooty() + 120))
        except tk.TclError:
            pass
        dlg.grab_set()

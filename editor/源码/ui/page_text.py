# -*- coding: utf-8 -*-
"""文本页：lang4.vln 全量编辑 + 新字自动生成字形写进字库。"""
import os
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from app import Page
from core.lang import TextCodec, VlnFile
from core.font import FontSet
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM


class TextPage(Page):
    def build(self):
        self.header()
        P = self.paths
        self.codec = TextCodec(P.lang_chars)
        self.vln = VlnFile(P.lang_vln, self.codec)
        self.fonts = None
        self.dirty = {}
        self.deleted = set()
        self.cur_key = None
        self._undo = []          # [(lang4 内容, 说明), ...]

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='搜索', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.q = tk.StringVar()
        tk.Entry(bar, textvariable=self.q, bg=PANEL2, fg=FG, insertbackground=FG,
                 relief='flat', width=22).pack(side='left', padx=6, ipady=4)
        self.q.trace_add('write', lambda *a: self.fill())
        self.lbl_cnt = tk.Label(bar, text='', bg=BG, fg=MUTED, font=FONT_SM)
        self.lbl_cnt.pack(side='left', padx=8)
        ttk.Button(bar, text='回收字形', command=self.recycle_font).pack(
            side='right', padx=3)
        ttk.Button(bar, text='字库状态', command=self.show_font_status).pack(
            side='right', padx=3)
        ttk.Button(bar, text='保存全部', command=self.save_all,
                   style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='还原原版', command=self.restore).pack(side='right', padx=3)
        ttk.Button(bar, text='撤回修改', command=self.undo_save).pack(
            side='right', padx=3)

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))

        left = tk.Frame(body, bg=PANEL, width=330)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        cols = [('k', '键'), ('v', '文本')]
        tvf, self.tv = kit.make_tree(left, cols, {'k': 150, 'v': 170}, height=20)
        tvf.pack(fill='both', expand=True)
        self.tv.bind('<<TreeviewSelect>>', lambda e: self.on_pick())

        right = tk.Frame(body, bg=BG)
        right.pack(side='left', fill='both', expand=True, padx=(12, 0))
        card = kit.Card(right, '文本内容', '支持任意中文 / 英文 / 符号')
        card.pack(fill='both', expand=True)
        self.lbl_key = tk.Label(card.content, text='（选择左侧任意一条）', bg=PANEL,
                                fg=GOLD, font=FONT_UI_B, anchor='w')
        self.lbl_key.pack(fill='x')
        self.txt = tk.Text(card.content, bg=PANEL2, fg=FG, insertbackground=FG,
                           relief='flat', wrap='word', height=9,
                           font=('SimHei', 11), padx=10, pady=8)
        self.txt.pack(fill='both', expand=True, pady=(6, 0))
        self.txt.bind('<KeyRelease>', lambda e: self.on_edit())
        self.lbl_state = tk.Label(card.content, text='', bg=PANEL, fg=MUTED,
                                  font=FONT_SM, anchor='w', justify='left')
        self.lbl_state.pack(fill='x', pady=(6, 0))

        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(8, 0))
        ttk.Button(bf, text='应用修改', command=self.apply_current,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='新增文本键…', command=self.new_key).pack(side='left', padx=6)
        ttk.Button(bf, text='删除此键', command=self.del_key).pack(side='left')
        tk.Label(bf, text='   未保存 %d 条' % 0, bg=PANEL, fg=MUTED,
                 font=FONT_SM).pack(side='left', padx=10)

        self.bind('<Control-z>', self.undo_save)
        self.fill()

    # ------------------------------------------------------------------
    def fill(self):
        q = self.q.get().strip().lower()
        self.tv.delete(*self.tv.get_children())
        self.keys = []
        for i, (k, raw) in enumerate(self.vln.pairs):
            val = self.codec.decode(raw)
            if q and q not in k.lower() and q not in val.lower():
                continue
            mark = '*' if k in self.dirty else ''
            pv = common.pretty(val, 34)
            self.tv.insert('', 'end', iid=str(i), values=[k + mark, pv])
            self.keys.append(k)
        self.lbl_cnt.configure(text='%d / %d 条' % (len(self.keys), len(self.vln.pairs)))
        if self.keys and self.cur_key is None:
            self.tv.selection_set('0')
            self.show_key(self.keys[0])

    def _row_index(self, key):
        for i, (k, _v) in enumerate(self.vln.pairs):
            if k == key:
                return i
        return -1

    def on_pick(self):
        sel = self.tv.selection()
        if not sel:
            return
        vals = self.tv.item(sel[0], 'values')
        key = vals[0].rstrip('*').strip()
        self.show_key(key)

    def show_key(self, key):
        self.cur_key = key
        i = self._row_index(key)
        if i < 0:
            return
        self.lbl_key.configure(text=key)
        text = self.dirty.get(key, self.codec.decode(self.vln.pairs[i][1]))
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', text)
        self.update_state(text)

    def on_edit(self):
        if not self.cur_key:
            return
        text = self.txt.get('1.0', 'end-1c')
        self.dirty[self.cur_key] = text
        self.update_state(text)

    def update_state(self, text):
        bad = self.codec.unsafe_chars(text)
        try:
            size = len(self.codec.encode(text))
            enc = '编码后 %d 字节' % size
        except Exception:
            enc = ''
        if bad:
            self.lbl_state.configure(
                fg=GOLD,
                text='缺少 %d 个字的字形：%s  （保存时会自动生成并写入字库）%s'
                     % (len(bad), ''.join(bad[:24]), enc))
        else:
            self.lbl_state.configure(fg=OK, text='所有字都能编码 %s' % enc)

    # ------------------------------------------------------------------
    def apply_current(self):
        if not self.cur_key:
            return
        self.dirty[self.cur_key] = self.txt.get('1.0', 'end-1c')
        self.fill()
        self.status.ok('%s 已加入待保存队列' % self.cur_key)

    def new_key(self):
        key = simpledialog.askstring('新增文本键', '键名（如 LEVELNAME_99）',
                                     parent=self)
        if not key:
            return
        key = key.strip()
        if self._row_index(key) >= 0:
            messagebox.showinfo('已存在', '这个键已经存在')
            return
        self.vln.pairs.append((key, b''))
        self.dirty[key] = ''
        self.fill()
        self.show_key(key)

    def del_key(self):
        if not self.cur_key:
            return
        if not messagebox.askyesno('删除', '删除文本键 %s？' % self.cur_key):
            return
        i = self._row_index(self.cur_key)
        if i >= 0:
            self.vln.pairs.pop(i)
        self.deleted.add(self.cur_key)
        self.dirty.pop(self.cur_key, None)
        self.cur_key = None
        self.fill()
        self.status.ok('已标记删除')

    # ------------------------------------------------------------------
    def save_all(self):
        if self.cur_key:
            self.dirty[self.cur_key] = self.txt.get('1.0', 'end-1c')
        if not self.dirty and not self.deleted:
            self.status.info('没有改动')
            return
        # 1. 收集缺字
        missing = []
        for k, t in self.dirty.items():
            if t is None:
                continue
            for ch in self.codec.unsafe_chars(t):
                if ch not in missing:
                    missing.append(ch)
        added = {}
        if missing:
            if self.fonts is None:
                self.fonts = FontSet(self.paths.root)
            try:
                free = self.fonts.free_slots()
            except Exception as e:
                messagebox.showerror('字库读取失败', str(e))
                return
            if len(missing) > len(free):
                # 先尝试回收：把文本里从来没用到的字符的字形腾出来
                used = set()
                for _k, _raw in self.vln.pairs:
                    used |= set(self.codec.decode(_raw))
                for _k, _v in self.dirty.items():
                    if _v:
                        used |= set(_v)
                cand = self.fonts.reclaimable(used)
                if len(cand) >= len(missing) - len(free):
                    if messagebox.askyesno(
                            '字库槽位不足，可以回收',
                            '需要新增 %d 个字，只剩 %d 个空位。\n\n'
                            '可以回收 %d 个「所有文本里都没出现过」的字形来腾位置，'
                            '回收会先备份字库，继续吗？'
                            % (len(missing), len(free), len(cand))):
                        self.fonts.recycle(used, backup=True)
                        free = self.fonts.free_slots()
                        self.codec = TextCodec(self.paths.lang_chars)
                        self.vln.codec = self.codec
                if len(missing) > len(free):
                    messagebox.showerror(
                        '字库槽位不足',
                        '需要新增 %d 个字，但字库只剩 %d 个空闲字形槽。\n'
                        '游戏字库固定为 32x32 网格（1024 槽），无法再扩大；\n'
                        '可以在「工具」页还原字库，或减少新字数量。'
                        % (len(missing), len(free)))
                    return
            if not messagebox.askyesno(
                    '需要扩展字库',
                    '本次要新增 %d 个字的字形：%s\n\n'
                    '会把它们渲染进 4 张字体图集并写入 lang4_chars.vsc，继续？'
                    % (len(missing), ''.join(missing[:30]))):
                return
            try:
                added = self.fonts.add_chars(missing)
                self.fonts.flush(backup=True)
                self.fonts.append_map(added)
            except Exception as e:
                messagebox.showerror('字库写入失败', str(e))
                return
            self.codec = TextCodec(self.paths.lang_chars)
            self.vln.codec = self.codec

        # 2. 编码 + 往返校验
        items = [(k, t) for k, t in self.dirty.items() if t is not None]
        for k, t in items:
            try:
                if self.codec.decode(self.codec.encode(t)) != t:
                    messagebox.showerror('校验失败', '「%s」编码后回读不一致，已放弃保存。' % k)
                    return
            except Exception as e:
                messagebox.showerror('编码失败', '%s：%s' % (k, e))
                return
        # 关键：写入前重新读盘，否则会用打开页面时的旧缓存覆盖别处的修改
        try:
            from core.lang import VlnFile as _VlnFile
            fresh = _VlnFile(self.paths.lang_vln, self.codec)
        except Exception as e:
            messagebox.showerror('读取失败', str(e))
            return
        if getattr(fresh, 'tail', b''):
            messagebox.showerror('语言文件异常',
                                 'lang4.vln 尾部有 %d 字节无法解析，已阻止写入以免丢文本。'
                                 % len(fresh.tail))
            return
        self.vln = fresh
        if self.deleted:
            self.vln.pairs = [(k, v) for k, v in self.vln.pairs
                              if k not in self.deleted]
        try:
            before_n = len(self.vln.pairs)
            for k, t in items:
                self.vln.set(k, t)
            if len(self.vln.pairs) < before_n:
                raise ValueError('条目数减少（%d -> %d）' % (before_n, len(self.vln.pairs)))
        except Exception as e:
            messagebox.showerror('写入失败', str(e))
            return

        data = self.vln.to_bytes()
        try:
            with open(self.paths.lang_vln, 'rb') as _f:
                before = _f.read()
            self._undo.append((before, '保存 %d 条文本' % len(items)))
            if len(self._undo) > 20:
                self._undo.pop(0)
        except OSError:
            pass
        self.backup.write(self.paths.lang_vln, data)
        n = len(items)
        self.dirty = {}
        self.deleted = set()
        self.fill()
        common.clear_lang_cache()
        self.status.ok('已保存 %d 条文本%s' % (n, '，新增 %d 个字' % len(added) if added else ''))

    def undo_save(self, event=None):
        """撤回上一次「保存全部」，把 lang4.vln 恢复成保存前的内容。"""
        if not self._undo:
            self.status.info('没有可撤回的修改')
            return
        if self.dirty:
            if not messagebox.askyesno('有未保存的改动',
                                       '当前还有未保存的改动，撤回会丢弃它们，继续？'):
                return
        before, desc = self._undo.pop()
        self.backup.ensure_original(self.paths.lang_vln)
        self.backup.snapshot(self.paths.lang_vln, 'undo')
        try:
            with open(self.paths.lang_vln, 'wb') as f:
                f.write(before)
        except OSError as e:
            self.status.error('撤回失败：%s' % e)
            return
        self.codec = TextCodec(self.paths.lang_chars)
        self.vln = VlnFile(self.paths.lang_vln, self.codec)
        self.dirty = {}
        self.deleted = set()
        self.cur_key = None
        common.clear_lang_cache()
        self.fill()
        self.status.ok('已撤回（%s），还可再撤回 %d 次' % (desc, len(self._undo)))

    def restore(self):
        p = self.paths.lang_vln
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', 'lang4.vln 还没有备份过原始版本。')
            return
        if not messagebox.askyesno('还原', '把 lang4.vln 还原成最初的原始版本？\n'
                                   '（你后来加的字和文本都会丢失）'):
            return
        self.backup.restore_original(p)
        self.codec = TextCodec(self.paths.lang_chars)
        self.vln = VlnFile(p, self.codec)
        self.dirty = {}
        common.clear_lang_cache()
        self.fill()
        self.status.ok('lang4.vln 已还原')

    def recycle_font(self):
        """回收所有文本里都没出现过的字形，腾出槽位。"""
        if self.fonts is None:
            self.fonts = FontSet(self.paths.root)
        used = set()
        for _k, _raw in self.vln.pairs:
            used |= set(self.codec.decode(_raw))
        for _k, _v in self.dirty.items():
            if _v:
                used |= set(_v)
        cand = self.fonts.reclaimable(used)
        if not cand:
            messagebox.showinfo('没有可回收的字形',
                                '当前所有已映射字符都在文本里出现过。')
            return
        if not messagebox.askyesno(
                '回收字形',
                '有 %d 个已映射字符在所有文本里都没出现过。\n\n'
                '回收它们可以腾出同样多的字形槽（会先备份字库与映射表）。\n'
                '注意：如果游戏里有硬编码文本用到这些字，会显示成空白。\n\n继续？'
                % len(cand)):
            return
        try:
            gids, free = self.fonts.recycle(used, backup=True)
        except Exception as e:
            messagebox.showerror('回收失败', str(e))
            return
        self.codec = TextCodec(self.paths.lang_chars)
        self.vln.codec = self.codec
        self.fill()
        self.status.ok('已回收 %d 个字形，当前空闲槽 %d 个' % (len(gids), free))

    def _font_usage(self):
        """返回 (全部文本用到的字符集合, 每个字符出现次数 dict)"""
        used = set()
        counts = {}
        for _k, _raw in self.vln.pairs:
            try:
                t = self.codec.decode(_raw)
            except Exception:
                continue
            used |= set(t)
            for ch in t:
                counts[ch] = counts.get(ch, 0) + 1
        for _k, _v in self.dirty.items():
            if _v:
                used |= set(_v)
                for ch in _v:
                    counts[ch] = counts.get(ch, 0) + 1
        return used, counts

    def show_font_status(self):
        """字库体检：容量 / 用量 / 可回收明细，可勾选回收。"""
        if self.fonts is None:
            self.fonts = FontSet(self.paths.root)
        try:
            free = self.fonts.free_slots()
        except Exception as e:
            messagebox.showerror('读取失败', str(e))
            return
        used, counts = self._font_usage()
        try:
            cand_gids = self.fonts.reclaimable(used)      # 注意：返回的是 gid 列表
        except Exception:
            cand_gids = []
        cand = []                                         # [(gid, 字符)]
        for gid in sorted(cand_gids):
            cp = self.codec.g2u.get(gid)
            if cp is None:
                continue
            cand.append((gid, chr(cp)))

        dlg = tk.Toplevel(self)
        dlg.title('字库体检')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        dlg.geometry('620x520')

        info = ('图集网格：32 x 32 = 1024 槽（引擎固定，无法加大）\n'
                '已映射字符：%d 个    空闲字形槽：%d 个    可回收：%d 个'
                % (len(self.codec.u2g), len(free), len(cand)))
        tk.Label(dlg, text=info, bg=BG, fg=FG, font=FONT_SM,
                 justify='left').pack(anchor='w', padx=12, pady=(10, 6))

        tk.Label(dlg, text='可回收字形（所有文本里都没出现过；选中后点下面的按钮回收）：',
                 bg=BG, fg=MUTED, font=FONT_SM).pack(anchor='w', padx=12)

        wrap = tk.Frame(dlg, bg=PANEL)
        wrap.pack(fill='both', expand=True, padx=12, pady=(4, 6))
        tv = ttk.Treeview(wrap, columns=('ch', 'cp', 'gid'), show='headings',
                          selectmode='extended', height=12)
        for col, txt, w in (('ch', '字符', 80), ('cp', '码位', 90), ('gid', '槽位', 70)):
            tv.heading(col, text=txt)
            tv.column(col, width=w, anchor='w')
        tv.pack(side='left', fill='both', expand=True)
        sb = ttk.Scrollbar(wrap, orient='vertical', command=tv.yview)
        sb.pack(side='right', fill='y')
        tv.configure(yscrollcommand=sb.set)

        for gid, ch in cand:
            tv.insert('', 'end', values=(ch if ch.isprintable() else '?',
                                         'U+%04X' % ord(ch), gid))
        for iid in tv.get_children():
            tv.selection_add(iid)

        bf = tk.Frame(dlg, bg=BG)
        bf.pack(pady=(0, 12))

        def do_recycle():
            sel = tv.selection()
            if not sel:
                messagebox.showinfo('没有选中', '先在列表里选中要回收的字形。', parent=dlg)
                return
            drop = set()
            for iid in sel:
                vals = tv.item(iid, 'values')
                try:
                    drop.add(int(vals[2]))
                except (ValueError, IndexError):
                    continue
            if not drop:
                return
            if not messagebox.askyesno(
                    '确认回收',
                    '将回收 %d 个字形（清空映射与图集格子）。\n\n'
                    '注意：如果游戏里有硬编码文本用到这些字，会变空白。\n'
                    '会自动备份字库与映射表。继续？' % len(drop), parent=dlg):
                return
            # 让 reclaimable 只回收选中的：把其余可回收字符加进 used
            keep_used = set(used)
            for gid, ch in cand:
                if gid not in drop:
                    keep_used.add(ch)
            try:
                gids, free2 = self.fonts.recycle(keep_used, backup=True)
            except Exception as e:
                messagebox.showerror('回收失败', str(e), parent=dlg)
                return
            self.codec = TextCodec(self.paths.lang_chars)
            self.vln.codec = self.codec
            self.fill()
            self.status.ok('已回收 %d 个字形，当前空闲槽 %d 个' % (len(gids), free2))
            dlg.destroy()

        ttk.Button(bf, text='回收选中', command=do_recycle,
                   style='Accent.TButton').pack(side='left', padx=4)
        ttk.Button(bf, text='全选', command=lambda: tv.selection_set(tv.get_children())
                   ).pack(side='left', padx=4)
        ttk.Button(bf, text='全不选', command=lambda: tv.selection_remove(tv.get_children())
                   ).pack(side='left', padx=4)
        ttk.Button(bf, text='关闭', command=dlg.destroy).pack(side='left', padx=4)

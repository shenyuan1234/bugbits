# -*- coding: utf-8 -*-
"""关卡页：71 个关卡的配置、初始虫、车道、解锁链与剧本可视化编辑。"""
import json
import os
import re
import sys
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

from app import Page
from core import vscdoc, inline
from core.vscdoc import SLine, split_tokens
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, BORDER, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM, FONT_MONO

LEVEL_TYPES = ['battle', 'gather', 'defense', 'challenge', 'rescue', 'multibattle', 'menu']
TYPE_CN = {'battle': '战斗', 'gather': '采集', 'defense': '防守', 'challenge': '挑战',
           'rescue': '救援', 'multibattle': '多人对战', 'menu': '菜单'}
TYPE_COLOR = kit.type_colors()

LEVEL_TEXT_LABEL = {'NameText': '关卡名', 'Description': '描述',
                    'Objective': '目标', 'ObjectiveHint': '提示',
                    'WinText': '胜利', 'LoseText': '失败'}

SP_GROUPS = [
    ('基本设置', [
        ('World', '世界地图', 'choice:world'),
        ('Type', '玩法类型', 'choice:type'),
        ('Music', '背景音乐', 'choice:music'),
        ('IsReversed', '镜像反转', 'bool'),
        ('MapX', '地图 X', 'int'),
        ('MapY', '地图 Y', 'int'),
    ]),
    ('巢穴与资源', [
        ('PlayerBaseSize', '我方巢穴', 'float'),
        ('EnemyBaseSize', '敌方巢穴', 'float'),
        ('InitialNectar', '初始花蜜', 'float'),
        ('NectarOnPaths', '路径花蜜', 'float'),
        ('GoalNectar', '目标花蜜', 'float'),
        ('DefenseTime', '任务时间', 'float'),
        ('TravelDistance', '行军距离', 'float'),
        ('RescueBug', '救援单位', 'choice:bug'),
    ]),
    ('目标与文本', [
        ('NameText', '关卡名键', 'lang'),
        ('Objective', '目标键', 'lang'),
        ('ObjectiveHint', '目标提示键', 'lang'),
        ('Description', '描述键', 'lang'),
        ('WinText', '胜利键', 'lang'),
        ('LoseText', '失败键', 'lang'),
    ]),
]


def _spec_json():
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
    cands = [
        os.path.join(base, 'research', 'script_commands.json'),
        os.path.join(exe_dir, '资源', 'script_commands.json'),
        os.path.join(exe_dir, 'research', 'script_commands.json'),
        os.path.join(getattr(sys, '_MEIPASS', exe_dir), '资源',
                     'script_commands.json'),
        os.path.join(getattr(sys, '_MEIPASS', exe_dir), 'research',
                     'script_commands.json'),
    ]
    for p in cands:
        try:
            with open(p, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            continue
    return {}


CMD_ZH = {
    'sendenemy': '派出敌方单位',
    'sendplayer': '派出我方单位',
    'wait': '等待若干秒',
    'waituntilnectar': '等待花蜜达到指定量',
    'waituntilinteraction': '等待玩家点击/交互',
    'addhint': '显示提示气泡',
    'removehint': '移除提示气泡',
    'sethintfreq': '设置提示出现频率',
    'setflow': '设置某组敌军的波次节奏（组 / 数量 / 间隔秒 / 延迟秒）',
    'setlight': '设置场景灯光',
    'sp': '设置关卡属性',
    'menumode': '菜单模式开关',
}


def _argb(s):
    s = (s or '').strip().lower()
    if len(s) >= 8:
        return s[-6:]
    if len(s) == 6:
        return s
    return '808080'


class LevelsPage(Page):
    def build(self):
        self.header()
        P = self.paths
        self.docs = {}
        self.dirty = set()
        self.cur = None
        self.fields = {}
        self.bug_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.bugs)
                              if f.endswith('.vsc'))
        self.titles = common.bug_titles(P, self.bug_ids)
        self.world_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.worlds_script)
                                if f.endswith('.vsc'))
        # 背景音乐下拉：以音乐文件夹里的实际文件为准，再并入关卡里用过的值
        music = set()
        try:
            for fn in os.listdir(P.music):
                if fn.lower().endswith(('.ogg', '.wav', '.mp3')):
                    music.add(os.path.splitext(fn)[0])
        except OSError:
            pass
        music |= {d.get('Music', '') for d in
                  (self._peek(os.path.join(P.levels, f))
                   for f in os.listdir(P.levels) if f.endswith('.vsc'))}
        music.discard('')
        self.musics = sorted(music)
        spec = _spec_json()
        self.cmd_spec = spec.get('script_commands', {})

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='搜索', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.q = tk.StringVar()
        tk.Entry(bar, textvariable=self.q, bg=PANEL2, fg=FG, insertbackground=FG,
                 relief='flat', width=16).pack(side='left', padx=6, ipady=4)
        self.q.trace_add('write', lambda *a: self.fill_list())
        ttk.Button(bar, text='地图位置…', command=self.open_map_window).pack(
            side='left', padx=(10, 0))
        ttk.Button(bar, text='去文件中编辑', command=self.open_in_editor).pack(
            side='right', padx=3)
        ttk.Button(bar, text='新建关卡…', command=self.new_level,
                   style='Gold.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='删除关卡', command=self.delete_level).pack(
            side='right', padx=3)
        ttk.Button(bar, text='全部保存', command=self.save_all).pack(side='right', padx=3)
        ttk.Button(bar, text='还原本篇', command=self.restore_current).pack(side='right', padx=3)
        ttk.Button(bar, text='保存本篇', command=self.save_current,
                   style='Accent.TButton').pack(side='right', padx=3)

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))
        left = tk.Frame(body, bg=PANEL, width=262)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        tk.Label(left, text='关卡列表', bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=10, pady=(8, 4))
        self.lst = tk.Listbox(left, bg=PANEL, fg=FG, font=FONT_UI, relief='flat',
                              highlightthickness=0, bd=0, width=28,
                              selectbackground=kit.SEL, selectforeground=GOLD,
                              activestyle='none')
        self.lst.pack(fill='both', expand=True, padx=4, pady=4)
        self.lst.bind('<<ListboxSelect>>', lambda e: self.on_pick())

        self.right = tk.Frame(body, bg=BG)
        self.right.pack(side='left', fill='both', expand=True, padx=(12, 0))
        self.sf = kit.ScrollFrame(self.right, bg=BG)
        self.sf.pack(fill='both', expand=True)
        self.holder = tk.Frame(self.sf.inner, bg=BG)
        self.holder.pack(fill='both', expand=True, padx=2, pady=2)

        self.ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.levels)
                          if f.lower().endswith('.vsc'))
        for lid in self.ids:
            self.docs[lid] = vscdoc.VscDoc.load(os.path.join(P.levels, lid + '.vsc'))
        self.fill_list()

    @staticmethod
    def _peek(path):
        try:
            return vscdoc.VscDoc.load(path)
        except Exception:
            return vscdoc.SLine('')

    # ------------------------------------------------------------------ 列表
    def _rescan(self):
        """重新读取等级目录（删除/新建后用）。"""
        P = self.paths
        self.ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.levels)
                          if f.endswith('.vsc'))
        for lid in self.ids:
            if lid not in self.docs:
                try:
                    self.docs[lid] = vscdoc.VscDoc.load(
                        os.path.join(P.levels, lid + '.vsc'))
                except Exception:
                    pass
        self.fields = {}
        self.clear()

    def fill_list(self):
        q = self.q.get().strip().lower()
        self.lst.delete(0, 'end')
        self._view = []
        for lid in self.ids:
            doc = self.docs[lid]
            title = common.lang_text(self.paths, doc.get('NameText', ''), '') or lid
            if q and q not in lid.lower() and q not in title.lower():
                continue
            t = doc.get('Type', '')
            tag = TYPE_CN.get(t, t or '?')
            mark = '*' if lid in self.dirty else ''
            text = '[%s] %s%s' % (tag, title if len(title) < 14 else title[:13] + '…', mark)
            self.lst.insert('end', text)
            self._view.append(lid)
        if self._view:
            idx = self._view.index(self.cur) if self.cur in self._view else 0
            self.lst.selection_clear(0, 'end')
            self.lst.selection_set(idx)
            self.lst.activate(idx)
            self.lst.see(idx)
            if not self.fields:
                self.show(self._view[idx])
        else:
            self.clear()


    PREFIX = {'NameText': 'LEVELNAME', 'Description': 'LEVELDESC',
              'Objective': 'LEVELOBJ', 'ObjectiveHint': 'LEVELOBJHINT',
              'WinText': 'LEVELWIN', 'LoseText': 'LEVELLOSE',
              'BaseText': 'BUGCHAT_BASE'}

    def _make_lang_key(self, base, page_tag):
        pre = self.PREFIX.get(base, 'BUG_%s' % (base or 'TXT').upper())
        who = (self.cur or page_tag).upper().replace('-', '_')
        n = 1
        while True:
            k = '%s_%s_%d' % (pre, who, n)
            if not inline.get_text(self.paths, k) and not inline.key_exists(self.paths, k):
                return k
            n += 1

    # ---------------------------------------------------------- 文本键（照搬单位页）
    LEVEL_TEXT_FIELDS = ('NameText', 'Description', 'Objective', 'WinText', 'LoseText')

    def _row_key(self, field):
        """当前关卡该字段正在使用的文本键（新建后一直用它）"""
        d = getattr(self, '_row_keys', {})
        k = (d.get((self.cur, field)) or '').strip()
        if k:
            return k
        doc = self.docs.get(self.cur)
        return (doc.get(field, '') or '').strip() if doc else ''

    def _set_row_key_label(self, field):
        lbl = getattr(self, '_row_key_labels', {}).get(field)
        if lbl is not None:
            k = self._row_key(field)
            try:
                lbl.configure(text=(k or '（无键）'))
            except Exception:
                pass

    def _bind_field_key(self, field, key):
        """把关卡字段指向 key，并立刻落盘"""
        doc = self.docs.get(self.cur)
        if doc is None:
            raise ValueError('关卡未加载')
        doc.set(field, key)
        self.backup.write(doc.path, doc.to_bytes())
        self.dirty.discard(self.cur)
        if field in getattr(self, 'fields', {}):
            self.fields[field].set(key)
        self._set_row_key_label(field)

    def _new_row_key(self, field, var):
        """新建一个文本键，之后该字段的文本都写进它，直到再新建下一个"""
        if not self.cur:
            messagebox.showinfo('先选关卡', '先选一个关卡。')
            return
        key = self._make_lang_key(field, 'LV')
        try:
            inline.set_text(self.paths, self.backup, key, '*')
        except Exception as e:
            messagebox.showerror('新建文本键失败', str(e))
            return
        if not hasattr(self, '_row_keys'):
            self._row_keys = {}
        self._row_keys[(self.cur, field)] = key
        try:
            self._bind_field_key(field, key)
        except Exception as e:
            messagebox.showerror('绑定到字段失败', str(e))
            return
        var.set('')
        try:
            common.clear_lang_cache()
        except Exception:
            pass
        self.status.ok('已新建文本键 %s —— 之后「%s」的文本都会写进它' % (key, field))

    def _commit_row_text(self, field, var):
        """把输入框里的文本写进"当前文本键"（不新建键）"""
        doc = self.docs.get(self.cur)
        if doc is None:
            return
        key = self._row_key(field)
        if not key:
            self._new_row_key(field, var)
            key = self._row_key(field)
            if not key:
                return
            var.set('')
            return
        text = var.get()
        old = inline.get_text(self.paths, key)
        if text == old:
            return
        if not messagebox.askyesno(
                '确认修改文本',
                '文本键：%s\n\n原文：%s\n新文：%s\n\n继续？'
                % (key, (old[:30] + '…') if len(old) > 30 else old,
                   (text[:30] + '…') if len(text) > 30 else text)):
            var.set(old)
            return
        miss = inline.missing_chars(self.paths, text)
        if miss:
            if not messagebox.askyesno(
                    '需要补充字形',
                    '这些字不在游戏字库里：%s\n\n要把它们渲染进字库吗？' % ''.join(miss)):
                var.set(old)
                return
            try:
                inline.add_glyphs(self.paths, text)
            except Exception as e:
                messagebox.showerror('补充字形失败', str(e))
                var.set(old)
                return
        try:
            inline.set_text(self.paths, self.backup, key, text)
        except Exception as e:
            messagebox.showerror('写入失败', str(e))
            var.set(old)
            return
        try:
            self._bind_field_key(field, key)
        except Exception as e:
            messagebox.showerror('保存失败', str(e))
            return
        var.set(text)
        try:
            common.clear_lang_cache()
            self.fill_list()
        except Exception:
            pass
        self.status.ok('已写入 %s：%s' % (key, (text[:20] + '…') if len(text) > 20 else text))

    def _commit_text(self, field, var, page_tag):
        """输入框修改 -> 确认 -> 新建文本键 -> 写文本 -> 应用到字段 -> 保存。"""
        text = var.get()
        doc = self.docs.get(self.cur)
        if not doc:
            return
        old_key = doc.get(field, '')
        old_key = (old_key or '').strip()
        old_text = inline.get_text(self.paths, old_key)
        if text == old_text:
            return
        new_key = self._make_lang_key(field, page_tag)
        if not messagebox.askyesno(
                '确认修改文本',
                '字段：%s\n新文本：%s\n\n'
                '将新建文本键  %s\n并把该字段指向这个新键（原键 %s 保留不动）。\n\n继续？'
                % (field, (text[:40] + '…') if len(text) > 40 else text,
                   new_key, old_key or '(空)')):
            var.set(old_text)
            return
        miss = inline.missing_chars(self.paths, text)
        if miss:
            if not messagebox.askyesno(
                    '需要补充字形',
                    '这些字不在游戏字库里：%s\n\n要把它们渲染进字库吗？\n（会自动备份字库，槽位不够会失败）'
                    % ''.join(miss)):
                var.set(old_text)
                return
            try:
                inline.add_glyphs(self.paths, text)
            except Exception as e:
                messagebox.showerror('补充字形失败', str(e))
                var.set(old_text)
                return
        try:
            inline.set_text(self.paths, self.backup, new_key, text)
        except ValueError as e:
            messagebox.showerror('写入失败', str(e))
            var.set(old_text)
            return
        doc.set(field, new_key)
        if hasattr(self, 'fields') and field in self.fields:
            self.fields[field].set(new_key)
        try:
            self.backup.write(doc.path, doc.to_bytes())
            self.dirty.discard(self.cur)
        except Exception as e:
            messagebox.showerror('保存失败', str(e))
            return
        self.fill_list()
        self.show(self.cur)
        self.status.ok('已新建 %s 并应用' % new_key)

    def _save_lang(self, key, var):
        doc = self.docs.get(self.cur)
        if not doc:
            return
        lk = doc.get(key, '')
        if not lk:
            return
        text = var.get()
        try:
            inline.set_text(self.paths, self.backup, lk, text)
        except ValueError as e:
            self.status.error('%s：%s' % (lk, e))
            return
        self.status.ok('%s 已更新' % lk)
        self.fill_list()

    def clear(self):
        for w in self.holder.winfo_children():
            w.destroy()
        self.fields = {}

    def on_pick(self):
        sel = self.lst.curselection()
        if sel:
            self.show(self._view[sel[0]])

    # ------------------------------------------------------------------ 详情
    def show(self, lid):
        if lid == self.cur and self.fields:
            return
        self.cur = lid
        self.clear()
        doc = self.docs[lid]

        head = tk.Frame(self.holder, bg=BG)
        head.pack(fill='x', pady=(0, 6))
        title = common.lang_text(self.paths, doc.get('NameText', ''), '') or '(未命名)'
        tk.Label(head, text=title, bg=BG, fg=FG,
                 font=('SimHei', 17, 'bold')).pack(side='left')
        tk.Label(head, text=lid + '.vsc', bg=BG, fg=DIM, font=FONT_SM).pack(
            side='left', padx=(10, 0), pady=(6, 0))
        t = doc.get('Type', '')
        tk.Label(head, text=' ' + TYPE_CN.get(t, t) + ' ', bg=kit.CHIP_BG,
                 fg=TYPE_COLOR.get(t, MUTED), font=FONT_SM).pack(side='left',
                                                                 padx=(12, 0), pady=(6, 0))
        tk.Label(head, text='世界 ' + doc.get('World', '?'), bg=BG, fg=MUTED,
                 font=FONT_SM).pack(side='left', padx=(10, 0), pady=(6, 0))

        cols = tk.Frame(self.holder, bg=BG)
        cols.pack(fill='both', expand=True)
        cols.columnconfigure(0, weight=1, uniform='c')
        cols.columnconfigure(1, weight=1, uniform='c')

        cards = []
        for name, fields in SP_GROUPS:
            hint = '血量/花蜜/时间都在这里改' if name == '巢穴与资源' else ''
            card = kit.Card(cols, name, hint)
            cards.append(card)
            form = kit.Form(card.content, label_width=13)
            for (k, label, kind) in fields:
                values = None
                if kind == 'bool':
                    kind = 'bool'
                elif kind.startswith('choice:'):
                    src = kind.split(':')[1]
                    values = {'world': self.world_ids, 'type': LEVEL_TYPES,
                              'music': self.musics, 'bug': [''] + self.bug_ids}[src]
                    kind = 'text'
                f = form.add(k, label, kind=kind if kind in ('bool',) else 'text',
                             values=values, width=18 if not values else 16)
                f.set(doc.get(k, ''))
                self.fields[k] = f
            if name == '目标与文本':
                tk.Label(card.content, text='下面直接改文本内容（回车/失焦生效）',
                         bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w').pack(
                    fill='x', pady=(6, 2))
                if not hasattr(self, '_row_keys'):
                    self._row_keys = {}
                if not hasattr(self, '_row_key_labels'):
                    self._row_key_labels = {}
                for k in ('NameText', 'Description', 'Objective', 'WinText', 'LoseText'):
                    row = tk.Frame(card.content, bg=PANEL)
                    row.pack(fill='x', pady=1)
                    tk.Label(row, text=LEVEL_TEXT_LABEL.get(k, k), bg=PANEL, fg=MUTED,
                             font=FONT_SM, width=6, anchor='w').pack(side='left')
                    sv = tk.StringVar(value=common.lang_text(self.paths,
                                                             doc.get(k, ''), ''))
                    ent = tk.Entry(row, textvariable=sv, bg=PANEL2, fg=FG,
                                   insertbackground=FG, relief='flat', font=FONT_SM)
                    ent.pack(side='left', fill='x', expand=True, ipady=2)
                    ent.bind('<Return>',
                             lambda e, ff=k, vv=sv: self._commit_row_text(ff, vv))
                    kl = tk.Label(row, text=(doc.get(k, '') or '（无键）'), bg=PANEL,
                                  fg=kit.LINK_FG, font=('Consolas', 8), width=24, anchor='w')
                    kl.pack(side='left', padx=(6, 0))
                    self._row_key_labels[k] = kl
                    ttk.Button(row, text='＋台词键',
                               command=lambda ff=k, vv=sv: self._new_row_key(ff, vv)
                               ).pack(side='left', padx=(4, 0))

        for i, card in enumerate(cards):
            card.grid(row=i // 2, column=i % 2, sticky='new',
                      padx=(0, 6) if i % 2 == 0 else (6, 0), pady=5)

        row = (len(cards) + 1) // 2   # 卡片占满整行，动态区块从下一行开始
        self._build_bugsetup(cols, doc, row)
        self._build_lanes(cols, doc, row)
        self._build_unlocks(cols, doc, row + 1)
        self._build_script(cols, doc, row + 2, colspan=2)
        self._build_light(cols, doc, row + 3)

        warns = self.check(doc)
        if warns:
            box = tk.Frame(self.holder, bg=kit.NOTICE_BG, padx=10, pady=6)
            box.pack(fill='x', pady=(6, 0))
            for w in warns:
                tk.Label(box, text='! ' + w, bg=kit.NOTICE_BG, fg=kit.NOTICE_FG, font=FONT_SM,
                         anchor='w').pack(fill='x')

    # ------------------------------------------------------------------ 地图窗口
    def open_map_window(self):
        """单独的大窗口打开关卡位置图（背景用 map_bg_hires.vtx）。"""
        try:
            from ui.map_window import LevelMapWindow
            win = getattr(self, '_map_win', None)
            if win is not None:
                try:
                    if win.winfo_exists():
                        win.lift()
                        win.refresh()
                        return
                except Exception:
                    pass
            self._map_win = LevelMapWindow(self, self)
        except Exception as e:
            messagebox.showerror('地图窗口', str(e))

    def map_switch(self, lid):
        """地图窗口点到某个圆点：切换关卡。"""
        if lid == self.cur:
            return
        try:
            if lid in self._view:
                i = self._view.index(lid)
                self.lst.selection_clear(0, 'end')
                self.lst.selection_set(i)
                self.lst.activate(i)
                self.lst.see(i)
        except Exception:
            pass
        self.show(lid)

    def _map_click(self, lid):
        self.map_switch(lid)

    # ------------------------------------------------------------------ 场景光

    def _build_light(self, parent, doc, row):
        card = kit.Card(parent, '场景光', 'setlight：过渡秒数 + 3 个颜色 + 强度 + 4 个数值')
        card.grid(row=row, column=0, columnspan=2, sticky='nsew', pady=5)
        cur = None
        for ln in doc.commands('setlight'):
            cur = [t[0] for t in ln.tokens][1:]
            break
        self.light = list(cur) if cur else None
        vals = self.light or ['0', 'ffc0c0ff', '20242420', 'ffffffff',
                              '1', '40', '0', '30', '200']
        self.light_vars = []
        self.light_btns = []
        grid = tk.Frame(card.content, bg=PANEL)
        grid.pack(fill='x')
        labels = ['过渡秒数', '环境色(diffuse)', '漫反射(ambient)', '高光(specular)',
                  '强度', '参数5', '参数6', '参数7', '参数8']
        for i, lab in enumerate(labels):
            r, c = i // 3, i % 3
            cell = tk.Frame(grid, bg=PANEL)
            cell.grid(row=r, column=c, sticky='w', padx=(0, 14), pady=2)
            tk.Label(cell, text=lab, bg=PANEL, fg=MUTED, font=FONT_SM,
                     width=16, anchor='e').pack(side='left')
            v = tk.StringVar(value=vals[i] if i < len(vals) else '')
            self.light_vars.append(v)
            if 1 <= i <= 3:
                btn = tk.Button(cell, text='  ██  ', bg='#%s' % _argb(vals[i]),
                                fg='#fff', relief='flat', font=FONT_SM)
                btn.pack(side='left', padx=4)
                btn.configure(command=lambda idx=i, b=btn: self._pick_light(idx, b))
                self.light_btns.append((btn, i))
            else:
                tk.Entry(cell, textvariable=v, bg=PANEL2, fg=FG, width=12,
                         insertbackground=FG, relief='flat',
                         font=FONT_MONO).pack(side='left', padx=4, ipady=2)
        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(8, 0))
        ttk.Button(bf, text='套用其他关卡…', command=self._copy_light,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='恢复本关原值', command=lambda: self.show(self.cur)).pack(
            side='left', padx=8)
        if self.light is None:
            tk.Label(bf, text='本关没有场景光（保存时会写入你填的值）',
                     bg=PANEL, fg=GOLD, font=FONT_SM).pack(side='left', padx=10)
        else:
            tk.Label(bf, text='已存在场景光', bg=PANEL, fg=OK,
                     font=FONT_SM).pack(side='left', padx=10)

    def _light_color(self, idx):
        return self.light_vars[idx].get().strip()

    def _pick_light(self, idx, btn):
        from tkinter import colorchooser
        cur = self.light_vars[idx].get().strip()
        rgb, hexs = colorchooser.askcolor(color='#%s' % _argb(cur))
        if not hexs:
            return
        alpha = cur[:2] if len(cur) >= 8 else 'ff'
        self.light_vars[idx].set(alpha + hexs[1:].lower())
        btn.configure(bg=hexs)

    def _copy_light(self):
        names = [f[:-4] for f in sorted(os.listdir(self.paths.levels))
                 if f.lower().endswith('.vsc') and f[:-4] != self.cur]
        if not names:
            return
        dlg = tk.Toplevel(self)
        dlg.title('套用其他关卡的场景光')
        dlg.configure(bg=BG)
        dlg.geometry('420x150')
        dlg.transient(self)
        tk.Label(dlg, text='选择要套用的关卡：', bg=BG, fg=FG,
                 font=FONT_UI).pack(anchor='w', padx=12, pady=(12, 6))
        v = tk.StringVar(value=names[0])
        ttk.Combobox(dlg, textvariable=v, values=names, width=30,
                     state='readonly').pack(anchor='w', padx=12)
        def ok():
            src = v.get()
            p = os.path.join(self.paths.levels, src + '.vsc')
            try:
                doc2 = vscdoc.VscDoc.load(p)
            except Exception as e:
                messagebox.showerror('读取失败', str(e))
                return
            for ln in doc2.commands('setlight'):
                vals = [t[0] for t in ln.tokens][1:]
                for i, vv in enumerate(vals[:9]):
                    if i < len(self.light_vars):
                        self.light_vars[i].set(vv)
                for btn, idx in self.light_btns:
                    btn.configure(bg='#%s' % _argb(self.light_vars[idx].get()))
                self.status.ok('已套用 %s 的场景光（保存后生效）' % src)
                dlg.destroy()
                return
            messagebox.showinfo('没有数据', '%s 没有场景光设置。' % src)
        bf = tk.Frame(dlg, bg=BG)
        bf.pack(pady=10)
        ttk.Button(bf, text='套用', command=ok, style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    def check(self, doc):
        out = []
        if not doc.get('World', ''):
            out.append('没有 World，关卡无法加载场景')
        elif doc.get('World', '') not in self.world_ids:
            out.append('World %r 不存在' % doc.get('World'))
        if not doc.get('NameText', ''):
            out.append('NameText 为空，地图按钮会显示空白')
        if not doc.get('MapX') or not doc.get('MapY'):
            out.append('缺少 MapX/MapY，不会出现在地图上')
        if doc.get('Type', '') not in LEVEL_TYPES:
            out.append('未知 Type：%r' % doc.get('Type'))
        return out

    # ------------------------------------------------------------------ 子卡片
    def open_in_editor(self):
        """用系统默认程序打开当前关卡的 .vsc（txt 格式）。"""
        if not self.cur:
            return
        p = os.path.join(self.paths.levels, self.cur + '.vsc')
        if not os.path.isfile(p):
            self.status.error('文件不存在：%s' % p)
            return
        try:
            os.startfile(p)
            self.status.info('已用系统默认程序打开：%s' % os.path.basename(p))
        except Exception as e:
            self.status.error('打开失败：%s' % e)

    def _build_bugsetup(self, parent, doc, row):
        card = kit.Card(parent, '出怪设置', 'BugSetup 组 单位 权重（组 = 出怪批次，0~9）')
        card.grid(row=row, column=0, sticky='nsew', padx=(0, 6), pady=5)

        bar = tk.Frame(card.content, bg=PANEL)
        bar.pack(fill='x', pady=(0, 4))
        tk.Label(bar, text='只看组', bg=PANEL, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_bs_group = tk.StringVar(value='全部')
        self.cb_bs_group = ttk.Combobox(bar, textvariable=self.v_bs_group,
                                        values=['全部'], width=8, state='readonly')
        self.cb_bs_group.pack(side='left', padx=(4, 8))
        self.cb_bs_group.bind('<<ComboboxSelected>>', lambda e: self._refresh_bugsetup())
        ttk.Button(bar, text='新增组', command=self._new_bugsetup_group).pack(side='left')
        self.lbl_bs = tk.Label(bar, text='', bg=PANEL, fg=DIM, font=FONT_SM)
        self.lbl_bs.pack(side='left', padx=8)

        tvf, tv = kit.make_tree(card.content,
                                [('bug', '单位'), ('n', '权重')],
                                {'bug': 170, 'n': 70}, height=7,
                                show='tree headings')
        tvf.pack(fill='both', expand=True)
        tv.heading('#0', text='组')
        tv.column('#0', width=96, minwidth=60, anchor='w')
        tv.tag_configure('grp', foreground=GOLD, font=FONT_UI_B)

        rows = []
        for ln in doc.commands('BugSetup'):
            t = [x[0] for x in ln.tokens]
            if len(t) >= 4:
                rows.append([t[1], t[2], t[3], ln])
        self.bugsetup_rows = rows
        self.bugsetup_tree = tv
        self._bs_sel = {}
        self._refresh_bugsetup()

        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(6, 0))
        ttk.Button(bf, text='添加', command=lambda: self._edit_bugsetup(tv, -1)).pack(
            side='left')
        ttk.Button(bf, text='修改', command=self._edit_selected_bugsetup).pack(
            side='left', padx=4)
        ttk.Button(bf, text='删除', command=lambda: self._del_row(tv)).pack(side='left')
        ttk.Button(bf, text='全加（所有单位）',
                   command=lambda: self._add_all_bugs()).pack(side='right')

    # ---- 组工具 ----
    @staticmethod
    def _row_group(r):
        try:
            return int(str(r[0]).strip())
        except Exception:
            return 0

    def _bugsetup_groups(self):
        gs = []
        for r in self.bugsetup_rows:
            g = self._row_group(r)
            if g not in gs:
                gs.append(g)
        return sorted(gs)

    def _cur_filter_group(self):
        """当前过滤的组；'全部' 返回 None"""
        v = getattr(self, 'v_bs_group', None)
        if v is None:
            return None
        s = v.get().strip()
        if s.startswith('组 '):
            try:
                return int(s[2:])
            except Exception:
                return None
        return None

    def _new_bugsetup_group(self):
        gs = self._bugsetup_groups()
        nxt = (max(gs) + 1) if gs else 0
        v = simpledialog.askinteger(
            '新增出怪组', '要给哪个组添加单位？（组号 0~9）\n当前已有：%s'
            % (', '.join(str(g) for g in gs) or '无'),
            initialvalue=nxt, minvalue=0, maxvalue=9, parent=self)
        if v is None:
            return
        self.v_bs_group.set('组 %d' % v)
        self._refresh_bugsetup()
        self._edit_bugsetup(self.bugsetup_tree, -1)

    def _add_all_bugs(self):
        """把还没在列表里的单位一次性加进 BugSetup（当前过滤组，默认 0）。"""
        rows = self.bugsetup_rows
        g = self._cur_filter_group()
        if g is None:
            g = 0
        have = set((r[1], self._row_group(r)) for r in rows)
        added = 0
        for bid in self.bug_ids:
            if (bid, g) in have:
                continue
            rows.append([str(g), bid, '100', None])
            added += 1
        if added:
            self._refresh_bugsetup()
            self.status.ok('已把 %d 个单位加进组 %d（记得点「保存本篇」）' % (added, g))
        else:
            self.status.info('组 %d 里已经包含全部单位了' % g)

    def _edit_selected_bugsetup(self):
        tv = self.bugsetup_tree
        sel = tv.selection()
        if not sel:
            messagebox.showinfo('先选一项', '先选一个单位（或整组）再点修改。', parent=self)
            return
        iid = sel[0]
        if iid in getattr(self, '_bs_sel', {}):
            self._edit_bugsetup(tv, self._bs_sel[iid])
            return
        # 选中的是组标题 -> 改整组的组号
        try:
            old = int(iid[1:])
        except Exception:
            return
        v = simpledialog.askinteger(
            '改组号', '把「组 %d」里的所有单位改到哪个组？（0~9）' % old,
            initialvalue=old, minvalue=0, maxvalue=9, parent=self)
        if v is None or v == old:
            return
        n = 0
        for r in self.bugsetup_rows:
            if self._row_group(r) == old:
                r[0] = str(v)
                n += 1
        self.dirty.add(self.cur)
        self._refresh_bugsetup()
        self.status.ok('已把组 %d 的 %d 条移到组 %d' % (old, n, v))

    def _edit_bugsetup(self, tv, idx):
        rows = self.bugsetup_rows
        cur = rows[idx] if 0 <= idx < len(rows) else None
        if cur is None:
            g = self._cur_filter_group()
            cur = [str(g if g is not None else 0), 'ant', '100', None]
        dlg = tk.Toplevel(self)
        dlg.title('出怪设置')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()

        tk.Label(dlg, text='组（出怪批次）', bg=BG, fg=FG).grid(
            row=0, column=0, padx=10, pady=(12, 4), sticky='e')
        v_side = tk.StringVar(value=str(cur[0]))
        ttk.Spinbox(dlg, textvariable=v_side, from_=0, to=9, width=6).grid(
            row=0, column=1, sticky='w', pady=(12, 4))

        tk.Label(dlg, text='单位', bg=BG, fg=FG).grid(
            row=1, column=0, padx=10, pady=6, sticky='e')
        v_bug = tk.StringVar(value=cur[1])
        ttk.Combobox(dlg, textvariable=v_bug, values=self.bug_ids, width=22,
                     state='readonly').grid(row=1, column=1, sticky='w')

        tk.Label(dlg, text='权重', bg=BG, fg=FG).grid(
            row=2, column=0, padx=10, pady=6, sticky='e')
        v_n = tk.StringVar(value=cur[2])
        tk.Entry(dlg, textvariable=v_n, bg=PANEL2, fg=FG, width=10,
                 insertbackground=FG, relief='flat').grid(
                     row=2, column=1, sticky='w', ipady=3)

        tk.Label(dlg, text='同组内按权重随机出现，权重越大越多',
                 bg=BG, fg=DIM, font=FONT_SM).grid(row=3, column=0, columnspan=2,
                                                   padx=10, pady=(2, 0), sticky='w')

        def ok():
            line = 'BugSetup %s %s %s' % (v_side.get(), v_bug.get(), v_n.get().strip())
            if 0 <= idx < len(rows):
                rows[idx][0] = v_side.get()
                rows[idx][1] = v_bug.get()
                rows[idx][2] = v_n.get().strip()
            else:
                rows.append([v_side.get(), v_bug.get(), v_n.get().strip(), None])
            dlg.destroy()
            self._refresh_bugsetup()
            self.dirty.add(self.cur)

        bf = tk.Frame(dlg, bg=BG)
        bf.grid(row=4, column=0, columnspan=2, pady=10)
        ttk.Button(bf, text='确定', command=ok, style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    def _refresh_bugsetup(self):
        tv = getattr(self, 'bugsetup_tree', None)
        if tv is None:
            return
        tv.delete(*tv.get_children())
        self._bs_sel = {}
        groups = self._bugsetup_groups()
        if hasattr(self, 'cb_bs_group'):
            vals = ['全部'] + ['组 %d' % g for g in groups]
            self.cb_bs_group.configure(values=vals)
            if self.v_bs_group.get() not in vals:
                self.v_bs_group.set('全部')

        want = self._cur_filter_group()
        for g in groups:
            if want is not None and g != want:
                continue
            idxs = [i for i, r in enumerate(self.bugsetup_rows)
                    if self._row_group(r) == g]
            pid = 'g%d' % g
            tv.insert('', 'end', iid=pid,
                      text='组 %d  (%d)' % (g, len(idxs)),
                      values=('', ''), tags=('grp',), open=True)
            for i in idxs:
                r = self.bugsetup_rows[i]
                cid = 'r%d' % i
                tv.insert(pid, 'end', iid=cid, text='',
                          values=(self.titles.get(r[1], r[1]), r[2]))
                self._bs_sel[cid] = i

        if hasattr(self, 'lbl_bs'):
            total = len(self.bugsetup_rows)
            self.lbl_bs.configure(
                text='共 %d 条 · %d 个组' % (total, len(groups)) if total else '暂无出怪')

    def _del_row(self, tv):
        sel = tv.selection()
        if not sel:
            return
        iid = sel[0]
        if iid in getattr(self, '_bs_sel', {}):
            i = self._bs_sel[iid]
            if 0 <= i < len(self.bugsetup_rows):
                self.bugsetup_rows.pop(i)
        else:
            try:
                g = int(iid[1:])
            except Exception:
                return
            if not messagebox.askyesno('删除整组',
                                       '删除「组 %d」里的所有单位？' % g, parent=self):
                return
            self.bugsetup_rows = [r for r in self.bugsetup_rows
                                  if self._row_group(r) != g]
        self.dirty.add(self.cur)
        self._refresh_bugsetup()


    def _build_lanes(self, parent, doc, row):
        card = kit.Card(parent, '车道', 'SetLanes')
        card.grid(row=row, column=1, sticky='nsew', padx=(6, 0), pady=5)
        tvf, tv = kit.make_tree(card.content, [('lane', '车道')],
                                {'lane': 120}, height=6)
        tvf.pack(fill='both', expand=True)
        self.lanes = []
        for ln in doc.commands('SetLanes'):
            t = [x[0] for x in ln.tokens]
            if len(t) >= 3:
                self.lanes.append([t[1], t[2]])
        self.lane_tree = tv
        self._refresh_lanes()

        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(6, 0))
        self.v_lane_side = tk.StringVar(value='0')
        self.v_lane_no = tk.StringVar(value='0')
        ttk.Combobox(bf, textvariable=self.v_lane_no, values=['0', '1', '2', '3'],
                     width=4, state='readonly').pack(side='left', padx=4)
        ttk.Button(bf, text='添加', command=self._add_lane).pack(side='left')
        ttk.Button(bf, text='删除选中', command=self._del_lane).pack(side='left', padx=4)

    def _refresh_lanes(self):
        tv = self.lane_tree
        tv.delete(*tv.get_children())
        for _s, l in self.lanes:
            tv.insert('', 'end', values=[l])

    def _add_lane(self):
        pair = [self.v_lane_side.get(), self.v_lane_no.get()]
        if pair in self.lanes:
            return
        self.lanes.append(pair)
        self.dirty.add(self.cur)
        self._refresh_lanes()

    def _del_lane(self):
        sel = self.lane_tree.selection()
        if not sel:
            return
        i = self.lane_tree.index(sel[0])
        if 0 <= i < len(self.lanes):
            self.lanes.pop(i)
            self.dirty.add(self.cur)
            self._refresh_lanes()

    def _build_unlocks(self, parent, doc, row):
        card = kit.Card(parent, '前置关卡', 'UnlockLevel：列出的关卡通关后，本关才出现')
        card.grid(row=row, column=0, sticky='nsew', padx=(0, 6), pady=5)
        self.unlocks = [ln.tokens[1][0] for ln in doc.commands('UnlockLevel')
                        if len(ln.tokens) > 1]
        box = tk.Frame(card.content, bg=PANEL)
        box.pack(fill='x')
        self.lb_unlock = tk.Listbox(box, bg=PANEL2, fg=FG, height=4, relief='flat',
                                    highlightthickness=0, bd=0, font=FONT_SM,
                                    selectbackground=kit.SEL)
        self.lb_unlock.pack(fill='x')
        self._refresh_unlocks()
        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(6, 0))
        self.v_unlock = tk.StringVar()
        ttk.Combobox(bf, textvariable=self.v_unlock, values=self.ids, width=16,
                     state='readonly').pack(side='left')
        ttk.Button(bf, text='添加', command=self._add_unlock).pack(side='left', padx=4)
        ttk.Button(bf, text='删除', command=self._del_unlock).pack(side='left')


    def _refresh_unlocks(self):
        self.lb_unlock.delete(0, 'end')
        for u in self.unlocks:
            if u not in self.ids:
                self.lb_unlock.insert('end', u + '  （不存在）')
                continue
            nm = ''
            try:
                nm = common.lang_text(self.paths,
                                      self.docs[u].get('NameText', ''), '') or ''
            except Exception:
                nm = ''
            self.lb_unlock.insert('end', '%s  %s' % (u, nm))

    def _add_unlock(self):
        u = self.v_unlock.get()
        if u and u not in self.unlocks:
            self.unlocks.append(u)
            self.dirty.add(self.cur)
            self._refresh_unlocks()

    def _del_unlock(self):
        sel = self.lb_unlock.curselection()
        if sel:
            self.unlocks.pop(sel[0])
            self.dirty.add(self.cur)
            self._refresh_unlocks()

    # ------------------------------------------------------------------ 剧本
    # ------------------------------------------------------------------ 随机出怪
    def _is_wave_cmd(self, body):
        b = body.strip()
        head = b.split(' ', 1)[0]
        if head in ('wait', 'setflow'):
            return True
        if head in ('sendenemy', 'sendplayer'):
            parts = b.split()
            if len(parts) >= 4 and parts[3].lower() == 'null':
                return True
        return False

    def _level_lanes(self):
        """本关 SetLanes 里出现过的所有车道号（升序）"""
        lanes = set()
        for r in getattr(self, 'lanes', []) or []:
            try:
                lanes.add(int(str(r[1]).strip()))
            except (ValueError, IndexError):
                continue
        return sorted(lanes) or [0, 1, 2, 3]

    def _bugsetup_groups(self):
        groups = {}
        for row in self.bugsetup_rows:
            try:
                g = int(str(row[0]).strip())
                w = int(str(row[2] or 1).strip())
            except (ValueError, IndexError):
                continue
            groups.setdefault(g, []).append((row[1], max(1, w)))
        return groups

    def _gen_waves(self, groups, lanes, waves, wmin, wmax, first):
        """生成命令：每波只出一个单位、一个车道；车道按本关车道轮换。
           指令格式严格为：sendenemy <单位> <车道>"""
        import random
        pool = []
        for _, units in groups.items():
            for u, w in units:
                pool.append((u, max(1, w)))
        if not pool:
            return []
        out = []
        if first > 0:
            out.append('wait %d' % first)
        for n in range(waves):
            lane = lanes[n % len(lanes)]
            total = sum(w for _, w in pool)
            r = random.uniform(0, total)
            acc = 0.0
            unit = pool[-1][0]
            for u, w in pool:
                acc += w
                if r <= acc:
                    unit = u
                    break
            out.append('sendenemy %s %d' % (unit, lane))
            if n < waves - 1:
                out.append('wait %d' % random.randint(wmin, wmax))
        return out

    def _randomize_spawns(self):
        """随机出怪：可选插入到某条剧本命令后面，按本关车道逐条生成"""
        if not self.cur:
            self.status.warn('先选一个关卡')
            return
        groups = self._bugsetup_groups()
        if not groups:
            self.status.warn('这关没有 BugSetup，无法按权重生成')
            return

        lanes = self._level_lanes()
        cmds = list(self.scripts)

        dlg = tk.Toplevel(self)
        dlg.title('随机出怪')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        dlg.geometry('640x440')
        dlg.resizable(False, False)

        rows = [('波数', '20'), ('间隔秒 最小', '8'), ('间隔秒 最大', '20'),
                ('开场等待秒', '6')]
        vs = []
        for i, (lab, dv) in enumerate(rows):
            tk.Label(dlg, text=lab, bg=BG, fg=FG, font=FONT_SM).grid(
                row=i, column=0, padx=12, pady=5, sticky='e')
            v = tk.StringVar(value=dv)
            tk.Entry(dlg, textvariable=v, bg=PANEL2, fg=FG, width=10,
                     insertbackground=FG, relief='flat', font=FONT_MONO).grid(
                row=i, column=1, sticky='w', ipady=3)
            vs.append(v)

        tk.Label(dlg, text='插入位置（在选中的命令后面插入）',
                 bg=BG, fg=FG, font=FONT_SM).grid(
            row=5, column=0, columnspan=2, padx=12, pady=(10, 2), sticky='w')
        choices = ['（末尾）'] + ['%d. %s' % (k + 1, c[:60]) for k, c in enumerate(cmds)]
        v_ins = tk.StringVar(value='（末尾）')
        cb = ttk.Combobox(dlg, textvariable=v_ins, values=choices, width=74,
                          state='readonly')
        cb.grid(row=6, column=0, columnspan=2, padx=12, sticky='w')

        lane_txt = '车道：%s（来自本关 SetLanes，共 %d 条）' % (
            ', '.join(str(x) for x in lanes), len(lanes))
        tk.Label(dlg, text=lane_txt, bg=BG, fg=kit.LINK_FG, font=FONT_SM).grid(
            row=7, column=0, columnspan=2, padx=12, pady=(8, 0), sticky='w')
        tk.Label(dlg, text='每波只出一个：sendenemy <单位> <车道>，'
                           '车道按上面顺序轮换',
                 bg=BG, fg=MUTED, font=FONT_SM, justify='left',
                 wraplength=600).grid(
            row=8, column=0, columnspan=2, padx=12, pady=(2, 0), sticky='w')

        def run():
            try:
                waves = max(1, int(vs[0].get()))
                wmin = max(1, int(vs[1].get()))
                wmax = max(wmin, int(vs[2].get()))
                first = max(0, int(vs[3].get()))
            except ValueError:
                messagebox.showerror('参数错误', '请填整数', parent=dlg)
                return

            sel = v_ins.get()
            pos = len(cmds)
            if sel and sel != '（末尾）':
                try:
                    idx = int(sel.split('.', 1)[0]) - 1
                except ValueError:
                    idx = -1
                if 0 <= idx < len(cmds):
                    pos = idx + 1

            out = self._gen_waves(groups, lanes, waves, wmin, wmax, first)
            self.scripts = cmds[:pos] + out + cmds[pos:]
            self.dirty.add(self.cur)
            self._refresh_scripts()
            dlg.destroy()
            where = '末尾' if pos >= len(cmds) else '第 %d 条之后' % pos
            self.status.ok('已生成 %d 条（每波 1 只，车道轮换），插入到%s（记得点「保存本篇」）'
                           % (len(out), where))

        bf = tk.Frame(dlg, bg=BG)
        bf.grid(row=9, column=0, columnspan=2, pady=14)
        ttk.Button(bf, text='生成', command=run, style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    def _build_script(self, parent, doc, row, colspan=2):
        card = kit.Card(parent, '剧本命令', '按时间顺序执行 · 双击编辑')
        card.grid(row=row, column=0, columnspan=colspan, sticky='nsew', pady=5)
        self.scripts = []
        for ln in doc.lines:
            if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0].lower() == 'script':
                body = ln.tokens[1][0] if len(ln.tokens) > 1 else ''
                self.scripts.append(body)
        tvf, tv = kit.make_tree(card.content, [('i', '#'), ('cmd', '命令'),
                                               ('zh', '说明'), ('args', '参数')],
                                {'i': 40, 'cmd': 130, 'zh': 170, 'args': 360}, height=9)
        tvf.pack(fill='both', expand=True)
        tv.bind('<Double-1>', lambda e: self._edit_script())
        self.script_tree = tv
        self._refresh_scripts()
        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(6, 0))
        ttk.Button(bf, text='随机重写出怪…', command=self._randomize_spawns,
                   style='Gold.TButton').pack(side='left', padx=(0, 6))
        ttk.Button(bf, text='添加命令…', command=lambda: self._edit_script(-1),
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='编辑', command=self._edit_script).pack(side='left', padx=4)
        ttk.Button(bf, text='删除', command=self._del_script).pack(side='left')
        ttk.Button(bf, text='上移', command=lambda: self._move_script(-1)).pack(side='left', padx=4)
        ttk.Button(bf, text='下移', command=lambda: self._move_script(1)).pack(side='left')
        tk.Label(bf, text='  共 %d 条' % len(self.scripts), bg=PANEL, fg=MUTED,
                 font=FONT_SM).pack(side='left', padx=10)

    def _refresh_scripts(self):
        tv = self.script_tree
        tv.delete(*tv.get_children())
        for i, s in enumerate(self.scripts):
            parts = s.split(None, 1)
            c0 = parts[0] if parts else ''
            tv.insert('', 'end', values=[i + 1, c0, CMD_ZH.get(c0.lower(), ''),
                                         parts[1] if len(parts) > 1 else ''])

    def _script_index(self):
        sel = self.script_tree.selection()
        return self.script_tree.index(sel[0]) if sel else -1

    def _del_script(self):
        i = self._script_index()
        if i >= 0:
            self.scripts.pop(i)
            self.dirty.add(self.cur)
            self._refresh_scripts()

    def _move_script(self, d):
        i = self._script_index()
        j = i + d
        if 0 <= i < len(self.scripts) and 0 <= j < len(self.scripts):
            self.scripts[i], self.scripts[j] = self.scripts[j], self.scripts[i]
            self.dirty.add(self.cur)
            self._refresh_scripts()
            self.script_tree.selection_set(self.script_tree.get_children()[j])

    def _edit_script(self, idx=None):
        if idx is None:
            idx = self._script_index()
        cur = self.scripts[idx] if 0 <= idx < len(self.scripts) else 'wait 5'
        dlg = ScriptDialog(self, cur, self.cmd_spec, self.bug_ids)
        self.wait_window(dlg)
        if dlg.result is None:
            return
        if 0 <= idx < len(self.scripts):
            self.scripts[idx] = dlg.result
        else:
            self.scripts.append(dlg.result)
        self.dirty.add(self.cur)
        self._refresh_scripts()

    # ------------------------------------------------------------------ 保存
    def apply(self):
        if not self.cur:
            return 0
        doc = self.docs[self.cur]
        n = 0
        for k, f in self.fields.items():
            v = f.get().strip()
            if doc.get(k, '') != v:
                if doc.has(k):
                    doc.set(k, v)
                elif v:
                    doc.add_sp(k, v)
                n += 1
        n += self._rewrite('BugSetup', ['BugSetup %s %s %s' % tuple(r[:3])
                                        for r in self.bugsetup_rows])
        n += self._rewrite('SetLanes', ['SetLanes %s %s' % tuple(r) for r in self.lanes])
        n += self._rewrite('UnlockLevel', ['UnlockLevel %s' % u for u in self.unlocks])
        n += self._rewrite('Script', ['Script "%s"' % s for s in self.scripts])
        if getattr(self, 'light_vars', None):
            lv = [v.get().strip() for v in self.light_vars]
            if any(lv) and (self.light is not None or any(x for x in lv)):
                line = 'setlight ' + ' '.join(lv)
                n += self._rewrite('setlight', [line])
        if n:
            self.dirty.add(self.cur)
        return n

    def _rewrite(self, keyword, texts):
        doc = self.docs[self.cur]
        old = [i for i, ln in enumerate(doc.lines)
               if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0].lower() == keyword.lower()]
        old_txt = [doc.lines[i].raw for i in old]
        if old_txt == texts:
            return 0
        eol = doc.lines[old[0]].eol if old else '\r\n'
        pos = old[0] if old else len(doc.lines)
        for i in reversed(old):
            doc.lines.pop(i)
        for k, t in enumerate(texts):
            doc.lines.insert(pos + k, SLine(t, eol))
        doc._reindex()
        return 1

    def save_current(self):
        if not self.cur:
            return
        n = self.apply()
        if not n:
            self.status.info('没有改动')
            return
        try:
            self.backup.write(self.docs[self.cur].path, self.docs[self.cur].to_bytes())
        except Exception as e:
            self.status.error('保存失败：%s' % e)
            return
        self.dirty.discard(self.cur)
        common.clear_lang_cache()
        self.fill_list()
        self.status.ok('%s 已保存' % self.cur)

    def save_all(self):
        self.apply()
        n = 0
        for lid in list(self.dirty):
            try:
                self.backup.write(self.docs[lid].path, self.docs[lid].to_bytes())
                n += 1
            except Exception as e:
                self.status.error('%s: %s' % (lid, e))
        self.dirty.clear()
        common.clear_lang_cache()
        self.fill_list()
        self.status.ok('已保存 %d 个关卡' % n if n else '没有需要保存的改动')

    def restore_current(self):
        if not self.cur:
            return
        p = os.path.join(self.paths.levels, self.cur + '.vsc')
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', '这个关卡还没有备份过原始版本。')
            return
        if not messagebox.askyesno('还原', '还原 %s 的原版？' % self.cur):
            return
        self.backup.restore_original(p)
        self.docs[self.cur] = vscdoc.VscDoc.load(p)
        self.dirty.discard(self.cur)
        self.fields = {}
        self.show(self.cur)
        self.fill_list()
        self.status.ok('%s 已还原' % self.cur)

    # ------------------------------------------------------------------ 新建
    def delete_level(self):
        if not self.cur:
            messagebox.showinfo('先选关卡', '先在左边选一个关卡。')
            return
        if not messagebox.askyesno(
                '删除关卡',
                '要删除关卡 %s 吗？\n\n文件会先备份到 _备份\\deleted\\，可以手动恢复。'
                % self.cur):
            return
        p = os.path.join(self.paths.levels, self.cur + '.vsc')
        if not os.path.isfile(p):
            self.status.error('文件不存在')
            return
        dst = self._backup_deleted(p)
        try:
            os.remove(p)
        except OSError as e:
            self.status.error('删除失败：%s' % e)
            return
        self.docs.pop(self.cur, None)
        self.cur = None
        self._rescan()
        self.fill_list()
        self.status.ok('已删除 %s（备份：%s）' % (
            os.path.basename(p), os.path.basename(dst)))

    def _backup_deleted(self, path):
        import time as _t
        d = os.path.join(self.paths.root, '_备份', 'deleted')
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, '%s.%s.bak' % (
            os.path.basename(path), _t.strftime('%Y%m%d_%H%M%S')))
        with open(path, 'rb') as f:
            data = f.read()
        with open(dst, 'wb') as f:
            f.write(data)
        return dst

    def new_level(self):
        dlg = tk.Toplevel(self)
        dlg.title('新建关卡')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        tk.Label(dlg, text='新建的 .vsc 会被游戏自动识别（关卡列表是扫描目录得到的）',
                 bg=BG, fg=MUTED, font=FONT_SM).grid(row=0, column=0, columnspan=2,
                                                     padx=14, pady=(12, 8), sticky='w')
        vals = {}
        rows = [('关卡 id', 'level_32'), ('玩法类型', 'battle'),
                ('世界地图', self.world_ids[0] if self.world_ids else 'world_01'),
                ('地图 X', '600'), ('地图 Y', '400'),
                ('前置关卡', self.cur or ''), ('复制模板', '')]
        for i, (label, default) in enumerate(rows, start=1):
            tk.Label(dlg, text=label, bg=BG, fg=FG).grid(row=i, column=0, padx=12,
                                                         pady=5, sticky='e')
            v = tk.StringVar(value=default)
            if label in ('玩法类型', '世界地图', '复制模板', '前置关卡'):
                w = ttk.Combobox(dlg, textvariable=v, width=22, state='readonly',
                                 values=LEVEL_TYPES if label == '玩法类型'
                                 else (self.world_ids if label == '世界地图'
                                       else ([''] + self.ids
                                             if label == '前置关卡'
                                             else [''] + self.ids)))
            else:
                w = tk.Entry(dlg, textvariable=v, bg=PANEL2, fg=FG, width=24,
                             insertbackground=FG, relief='flat')
            w.grid(row=i, column=1, padx=12, pady=5, sticky='w', ipady=3)
            vals[label] = v

        def ok():
            lid = vals['关卡 id'].get().strip()
            if not lid or not all(c.isalnum() or c in '_-' for c in lid):
                messagebox.showerror('错误', 'id 只能包含字母数字下划线')
                return
            path = os.path.join(self.paths.levels, lid + '.vsc')
            if os.path.exists(path):
                messagebox.showerror('已存在', '%s.vsc 已存在' % lid)
                return
            tpl = vals['复制模板'].get()
            if tpl and tpl in self.docs:
                doc = vscdoc.VscDoc(tpl, self.docs[tpl].to_text())
            else:
                doc = vscdoc.VscDoc(lid, '')
            for k, v in (('World', vals['世界地图'].get()), ('Type', vals['玩法类型'].get()),
                         ('MapX', vals['地图 X'].get()), ('MapY', vals['地图 Y'].get()),
                         ('NameText', ''), ('Description', ''), ('Objective', 'LEVELOBJ_DESTROY'),
                         ('WinText', ''), ('LoseText', ''), ('IsReversed', '0'),
                         ('PlayerBaseSize', '10'), ('EnemyBaseSize', '10'),
                         ('InitialNectar', '10'), ('NectarOnPaths', '8'),
                         ('Music', 'grass')):
                if doc.has(k):
                    doc.set(k, v)
                else:
                    doc.add_sp(k, v)
            prev = vals['前置关卡'].get().strip()
            idxs = [i for i, ln in enumerate(doc.lines)
                    if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0] == 'UnlockLevel']
            eol = self.docs[tpl].lines[0].eol if tpl in self.docs and self.docs[tpl].lines else '\r\n'
            pos = idxs[0] if idxs else len(doc.lines)
            for i in reversed(idxs):
                doc.lines.pop(i)
            if prev:
                doc.lines.insert(pos, SLine('UnlockLevel %s' % prev, eol))
            doc._reindex()
            with open(path, 'wb') as f:
                f.write(doc.to_bytes())
            self.docs[lid] = vscdoc.VscDoc.load(path)
            self.ids.append(lid)
            self.ids.sort()
            dlg.destroy()
            self.fields = {}
            self.cur = lid
            self.fill_list()
            self.status.ok('已创建 %s.vsc（记得在文本页给它加名字）' % lid)

        bf = tk.Frame(dlg, bg=BG)
        bf.grid(row=len(rows) + 1, column=0, columnspan=2, sticky='e', padx=12, pady=12)
        ttk.Button(bf, text='创建', command=ok, style='Accent.TButton').pack(side='right')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='right', padx=6)


class ScriptDialog(tk.Toplevel):
    """剧本命令编辑对话框：按命令类型生成参数控件。"""

    def __init__(self, parent, text, spec, bug_ids):
        tk.Toplevel.__init__(self, parent)
        self.title('编辑剧本命令')
        self.configure(bg=BG)
        self.transient(parent)
        self.grab_set()
        self.result = None
        self.spec = spec
        self.bug_ids = bug_ids
        parts = text.split(None, 1)
        self.cmd = parts[0] if parts else 'wait'
        self.rest = parts[1] if len(parts) > 1 else ''

        top = tk.Frame(self, bg=BG)
        top.pack(fill='x', padx=14, pady=(12, 4))
        tk.Label(top, text='命令', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_cmd = tk.StringVar(value=self.cmd)
        names = sorted(spec.keys())
        self._disp = {'%s — %s' % (n, CMD_ZH.get(n.lower(), '')): n for n in names}
        cur_disp = next((k for k, v in self._disp.items() if v == self.cmd),
                        '%s — %s' % (self.cmd, CMD_ZH.get(self.cmd.lower(), '')))
        self.v_disp = tk.StringVar(value=cur_disp)
        cb = ttk.Combobox(top, textvariable=self.v_disp, width=32,
                          values=list(self._disp.keys()), state='readonly')
        cb.pack(side='left', padx=8)
        cb.bind('<<ComboboxSelected>>', lambda e: self._on_pick())
        self.lbl_desc = tk.Label(top, text=CMD_ZH.get(self.cmd.lower(), ''),
                                 bg=BG, fg=GOLD, font=FONT_SM)
        self.lbl_desc.pack(side='left', padx=6)

        self.body = tk.Frame(self, bg=BG)
        self.body.pack(fill='both', expand=True, padx=14, pady=6)
        self.vars = []
        self._build_args(self.cmd, self.rest)

        bottom = tk.Frame(self, bg=BG)
        bottom.pack(fill='x', padx=14, pady=(4, 12))
        tk.Label(bottom, text='原始文本', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_raw = tk.StringVar(value=text)
        tk.Entry(bottom, textvariable=self.v_raw, bg=PANEL2, fg=FG, width=46,
                 insertbackground=FG, relief='flat', font=FONT_MONO).pack(
            side='left', padx=8, ipady=3)
        ttk.Button(bottom, text='确定', command=self._ok,
                   style='Accent.TButton').pack(side='right')
        ttk.Button(bottom, text='取消', command=self.destroy).pack(side='right', padx=6)

    def _arg_spec(self, cmd):
        info = self.spec.get(cmd) or {}
        return info.get('positional') or []

    def _build_args(self, cmd, rest):
        for w in self.body.winfo_children():
            w.destroy()
        self.vars = []
        args = self._arg_spec(cmd)
        vals = rest.split()
        if not args:
            tk.Label(self.body, text='该命令没有参数定义，可直接改原始文本',
                     bg=BG, fg=MUTED, font=FONT_SM).pack(anchor='w')
            return
        for i, a in enumerate(args):
            row = tk.Frame(self.body, bg=BG)
            row.pack(fill='x', pady=3)
            name = a.get('name', 'arg%d' % i)
            tk.Label(row, text='%d. %s' % (i + 1, name), bg=BG, fg=FG, font=FONT_UI,
                     width=14, anchor='e').pack(side='left')
            v = tk.StringVar(value=vals[i] if i < len(vals) else '')
            if a.get('type') == 'bugname':
                w = ttk.Combobox(row, textvariable=v, values=self.bug_ids, width=18)
            else:
                w = tk.Entry(row, textvariable=v, bg=PANEL2, fg=FG, width=20,
                             insertbackground=FG, relief='flat', font=FONT_MONO)
            w.pack(side='left', padx=8, ipady=3)
            d = a.get('desc', '')
            if d:
                tk.Label(row, text=common.pretty(d, 46), bg=BG, fg=DIM,
                         font=FONT_SM).pack(side='left', padx=6)
            if name == 'dialog':
                tk.Button(row, text='改台词…', relief='flat', font=FONT_SM,
                          bg=PANEL2, fg=GOLD,
                          command=lambda vv=v: self._edit_dialog_text(vv)).pack(
                    side='left', padx=6)
            self.vars.append(v)

        # setflow 专用说明
        if cmd.lower() == 'setflow':
            tip = tk.Frame(self.body, bg=PANEL, highlightthickness=1,
                           highlightbackground=kit.ACCENT_DK)
            tip.pack(fill='x', pady=(10, 0))
            lines = [
                '格式：setflow <组号> <每波数量> <间隔秒> <首波延迟秒>',
                '· 组号对应「出怪设置」里的 BugSetup 组（0~3），不是车道',
                '· 组走哪几条路由 SetLanes 决定',
                '· 三个数字全 0 = 关闭该组自动出兵',
                '· 实测：间隔秒写 3 → 每 3 秒出一批；写 10 → 首波约 10 秒后',
                '· 改完要重新进入关卡才生效',
                '例：setflow 0 4 15 10  →  0 组，每波 4 只，间隔 15 秒，10 秒后开始',
            ]
            for i, l in enumerate(lines):
                tk.Label(tip, text=l, bg=PANEL, fg=(GOLD if i == 0 else MUTED),
                         font=FONT_SM, anchor='w', justify='left',
                         wraplength=460).pack(fill='x', padx=10,
                                              pady=(8 if i == 0 else 1, 2))
            tk.Frame(tip, bg=PANEL, height=6).pack()

    def _on_pick(self):
        self.cmd = self._disp.get(self.v_disp.get(), self.cmd)
        self.lbl_desc.configure(text=CMD_ZH.get(self.cmd.lower(), ''))
        self._build_args(self.cmd, '')

    def _edit_dialog_text(self, key_var):
        """直接修改/新建该条台词文本。"""
        from core import gamepaths as _gp
        from core import inline as _il
        paths = getattr(self.master, 'paths', None) or getattr(self, 'paths', None)
        if paths is None:
            try:
                paths = _gp.Paths(_gp.load_settings().get('last_root') or '')
            except Exception:
                paths = None
        key = (key_var.get() or '').strip()
        if not key:
            key = simpledialog.askstring('新建台词键', '给这条台词起一个文本键名：',
                                         parent=self)
            if not key:
                return
            key_var.set(key)
        cur = _il.get_text(paths, key) if paths else ''
        dlg = tk.Toplevel(self)
        dlg.title('台词文本 - %s' % key)
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.geometry('520x220')
        tk.Label(dlg, text='键名：%s' % key, bg=BG, fg=MUTED,
                 font=FONT_SM).pack(anchor='w', padx=12, pady=(10, 4))
        txt = tk.Text(dlg, bg=PANEL2, fg=FG, insertbackground=FG, relief='flat',
                      font=FONT_SM, height=5)
        txt.pack(fill='both', expand=True, padx=12)
        txt.insert('1.0', cur)

        def _get_backup():
            for obj in (self, getattr(self, 'master', None),
                        getattr(getattr(self, 'master', None), 'app', None)):
                bk = getattr(obj, 'backup', None)
                if bk is not None:
                    return bk
            return None

        def save():
            bk = _get_backup()
            if bk is None:
                messagebox.showerror('写入失败', '拿不到备份对象，无法写入', parent=dlg)
                return
            new = txt.get('1.0', 'end').rstrip('\n')
            if new == cur:
                dlg.destroy(); return
            miss = _il.missing_chars(paths, new)
            if miss:
                if not messagebox.askyesno('需要补充字形',
                                           '这些字不在字库里：%s\n要渲染进去吗？'
                                           % ''.join(miss), parent=dlg):
                    return
                try:
                    _il.add_glyphs(paths, new)
                except Exception as e:
                    messagebox.showerror('补充字形失败', str(e), parent=dlg)
                    return
            try:
                _il.set_text(paths, bk, key, new)
            except Exception as e:
                messagebox.showerror('写入失败', str(e), parent=dlg)
                return
            dlg.destroy()
            messagebox.showinfo('完成', '台词已写入 %s' % key, parent=self)

        bf = tk.Frame(dlg, bg=BG)
        bf.pack(pady=8)
        ttk.Button(bf, text='保存', command=save,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    def _rebuild(self):
        self.cmd = self.v_cmd.get() if hasattr(self, 'v_cmd') else self.cmd
        self._build_args(self.cmd, '')

    def _ok(self):
        if self.vars:
            self.result = ' '.join([self.cmd] + [v.get().strip() for v in self.vars]).strip()
        else:
            self.result = self.v_raw.get().strip()
        self.destroy()

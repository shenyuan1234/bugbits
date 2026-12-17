# -*- coding: utf-8 -*-
"""存档页（v1.98 重做）：存档选择（显示昵称）、一键通关、选择性解锁、
成就（奖章）进度、香精/统计修改。"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from core import gamepaths, vscdoc
from core.vscdoc import SLine
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, \
    FONT_UI_B, FONT_SM

STATS = [
    ('PlayerName', '昵称', 'text'),
    ('TotalEssence', '香精总数', 'float'),
    ('TotalWins', '总胜场', 'float'),
    ('TotalLosses', '总败场', 'float'),
    ('TotalWinsMulti', '多人总胜场', 'float'),
    ('TotalLossesMulti', '多人总败场', 'float'),
    ('CurrentWinsMulti', '多人当前胜场', 'float'),
    ('PlayTime', '游戏时长', 'float'),
    ('MusicVolume', '音乐音量', 'float'),
    ('SFXVolume', '音效音量', 'float'),
    ('CustomCursors', '自定义指针', 'float'),
]

MEDAL_COUNT = 10


class SavePage(Page):
    key = 'save'

    def build(self):
        self.header()
        self.profiles = []
        self.labels = []
        self.doc = None
        self.dirty = False
        self.complete = set()
        self.medal_values = [0] * MEDAL_COUNT

        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='存档', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_prof = tk.StringVar()
        self.cb_prof = ttk.Combobox(bar, textvariable=self.v_prof, width=62,
                                    state='readonly')
        self.cb_prof.pack(side='left', padx=8)
        self.cb_prof.bind('<<ComboboxSelected>>', lambda e: self.on_pick())
        ttk.Button(bar, text='重新扫描', command=self.rescan).pack(side='left', padx=2)
        ttk.Button(bar, text='保存存档', command=self.save,
                   style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='一键通关', command=self.oneshot,
                   style='Gold.TButton').pack(side='right', padx=3)

        self.sf, self.body = self.scroll_body()
        self.lbl_path = tk.Label(self.body, text='', bg=BG, fg=DIM, font=FONT_SM,
                                 anchor='w')
        self.lbl_path.pack(fill='x', pady=(0, 6))
        self.rescan()

    # ------------------------------------------------------------------ 存档列表
    def rescan(self):
        root = self.paths.root if self.paths is not None else None
        try:
            self.profiles = gamepaths.profile_paths(root)
        except Exception:
            self.profiles = []
        self.labels = []
        for p in self.profiles:
            nick = ''
            try:
                nick = gamepaths.profile_nickname(p, root)
            except Exception:
                nick = ''
            try:
                tag = gamepaths.profile_dir_tag(p)
            except Exception:
                tag = ''
            self.labels.append('%s  —  %s  [%s]'
                               % (os.path.basename(p), nick or '（无昵称）', tag))
        self.cb_prof['values'] = self.labels
        if not self.profiles:
            self.v_prof.set('')
            self._render_empty('没有找到存档文件（已搜索 APPDATA / LOCALAPPDATA / '
                               'ProgramData / VirtualStore 下 AlderGames 各子目录、'
                               '游戏目录等）')
            return
        cur = self.v_prof.get()
        idx = self.labels.index(cur) if cur in self.labels else 0
        self.cb_prof.current(idx)
        self.load_current()

    def on_pick(self):
        cur = self.v_prof.get()
        if cur in self.labels:
            self.load_current()

    def profile_path(self):
        cur = self.v_prof.get()
        if cur in self.labels:
            return self.profiles[self.labels.index(cur)]
        return self.profiles[0] if self.profiles else ''

    def _render_empty(self, msg):
        for w in self.body.winfo_children():
            if w is self.lbl_path:
                continue
            w.destroy()
        tk.Label(self.body, text=msg, bg=BG, fg=MUTED, font=FONT_UI,
                 justify='left', wraplength=900).pack(anchor='w', pady=10)

    # ------------------------------------------------------------------ 读取
    def _ids_of(self, keyword):
        out = set()
        for ln in self.doc.commands(keyword):
            if len(ln.tokens) > 1:
                out.add(ln.tokens[1][0])
        return out

    def load_current(self):
        p = self.profile_path()
        if not p:
            return
        try:
            tag = gamepaths.profile_dir_tag(p)
        except Exception:
            tag = ''
        hint = ''
        if tag == 'VirtualStore':
            hint = '   （32 位程序虚拟化副本；若游戏里没生效，换另一份同名存档）'
        elif tag == 'ProgramData':
            hint = '   （公共存档；若游戏里没生效，换 VirtualStore 那份同名存档）'
        self.lbl_path.configure(text=p + hint)
        try:
            self.doc = vscdoc.VscDoc.load(p)
        except Exception as e:
            messagebox.showerror('读取失败', str(e))
            return
        self.dirty = False
        self.complete = self._ids_of('CompleteLevel')
        self.medal_values = [0] * MEDAL_COUNT
        for ln in self.doc.commands('AddMedal'):
            try:
                i = int(ln.tokens[1][0])
                v = int(float(ln.tokens[2][0]))
            except Exception:
                continue
            if 0 <= i < MEDAL_COUNT:
                self.medal_values[i] = v
        self.render()

    # ------------------------------------------------------------------ 渲染
    def render(self):
        for w in self.body.winfo_children():
            if w is self.lbl_path:
                continue
            w.destroy()
        P = self.paths
        try:
            level_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.levels)
                               if f.lower().endswith('.vsc'))
        except OSError:
            level_ids = []
        try:
            bug_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.bugs)
                             if f.lower().endswith('.vsc'))
        except OSError:
            bug_ids = []
        unlocked_lv = self._ids_of('UnlockLevel')
        unlocked_bug = self._ids_of('UnlockBug')

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill='x')
        row.columnconfigure(0, weight=1)
        row.columnconfigure(1, weight=1)

        c1 = kit.Card(row, '解锁关卡',
                      '%d / %d（勾选=解锁；已通关 %d）'
                      % (len(unlocked_lv), len(level_ids), len(self.complete)))
        c1.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        self.v_levels = {}
        grid = tk.Frame(c1.content, bg=PANEL)
        grid.pack(fill='both', expand=True)
        for i, lid in enumerate(level_ids):
            v = tk.BooleanVar(value=lid in unlocked_lv)
            tk.Checkbutton(grid, text=lid, variable=v, bg=PANEL, fg=FG,
                           selectcolor=PANEL2, activebackground=PANEL,
                           activeforeground=GOLD, font=FONT_SM, anchor='w').grid(
                row=i // 3, column=i % 3, sticky='w', padx=2)
            self.v_levels[lid] = v
        bf1 = tk.Frame(c1.content, bg=PANEL)
        bf1.pack(fill='x', pady=(6, 0))
        ttk.Button(bf1, text='全选', command=lambda: self._set_all(self.v_levels, True)).pack(side='left')
        ttk.Button(bf1, text='全不选', command=lambda: self._set_all(self.v_levels, False)).pack(side='left', padx=4)
        ttk.Button(bf1, text='把勾选的标为已完成', command=self.mark_complete).pack(side='left', padx=4)

        c2 = kit.Card(row, '解锁单位', '%d / %d' % (len(unlocked_bug), len(bug_ids)))
        c2.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        self.v_bugs = {}
        g2 = tk.Frame(c2.content, bg=PANEL)
        g2.pack(fill='both', expand=True)
        try:
            titles = common.bug_titles(P, bug_ids)
        except Exception:
            titles = {}
        for i, bid in enumerate(bug_ids):
            v = tk.BooleanVar(value=bid in unlocked_bug)
            tk.Checkbutton(g2, text=titles.get(bid, bid), variable=v, bg=PANEL,
                           fg=FG, selectcolor=PANEL2, activebackground=PANEL,
                           activeforeground=GOLD, font=FONT_SM, anchor='w').grid(
                row=i // 2, column=i % 2, sticky='w', padx=2)
            self.v_bugs[bid] = v
        bf2 = tk.Frame(c2.content, bg=PANEL)
        bf2.pack(fill='x', pady=(6, 0))
        ttk.Button(bf2, text='全选', command=lambda: self._set_all(self.v_bugs, True)).pack(side='left')
        ttk.Button(bf2, text='全不选', command=lambda: self._set_all(self.v_bugs, False)).pack(side='left', padx=4)

        # ---- 成就 / 奖章 ----
        cm = kit.Card(self.body, '成就（奖章）',
                      'AddMedal <编号> <进度>；10 个奖章，进度可填 0~5（满 = 5）')
        cm.pack(fill='x', pady=(10, 0))
        self.medal_vars = []
        mg = tk.Frame(cm.content, bg=PANEL)
        mg.pack(fill='x')
        for i in range(MEDAL_COUNT):
            nm = ''
            try:
                nm = common.lang_text(P, 'MEDAL_NAME_%02d' % (i + 1), '')
            except Exception:
                nm = ''
            nm = nm or ('奖章 %d' % (i + 1))
            cell = tk.Frame(mg, bg=PANEL)
            cell.grid(row=i // 2, column=i % 2, sticky='w', padx=(0, 16), pady=2)
            tk.Label(cell, text=nm, bg=PANEL, fg=FG, font=FONT_SM,
                     width=12, anchor='w').pack(side='left')
            v = tk.StringVar(value=str(self.medal_values[i]))
            tk.Entry(cell, textvariable=v, bg=PANEL2, fg=FG, width=6,
                     insertbackground=FG, relief='flat', font=FONT_SM).pack(
                side='left', padx=4, ipady=2)
            self.medal_vars.append(v)
        mf = tk.Frame(cm.content, bg=PANEL)
        mf.pack(fill='x', pady=(6, 0))
        tk.Label(mf, text='全部设为', bg=PANEL, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_medal_all = tk.StringVar(value='5')
        tk.Entry(mf, textvariable=self.v_medal_all, bg=PANEL2, fg=FG, width=5,
                 insertbackground=FG, relief='flat', font=FONT_SM).pack(
            side='left', padx=4, ipady=2)
        ttk.Button(mf, text='应用全部奖章', command=self.apply_all_medals).pack(
            side='left', padx=4)

        # ---- 统计与设置 ----
        c3 = kit.Card(self.body, '统计与设置', '昵称 / 香精总数 / 胜场等')
        c3.pack(fill='x', pady=(10, 0))
        self.sform = kit.Form(c3.content, label_width=12)
        for k, lab, kind in STATS:
            f = self.sform.add(k, lab, kind='text', width=20)
            f.set(self.doc.get(k, ''))

        c4 = kit.Card(self.body, '其它')
        c4.pack(fill='x', pady=(10, 0))
        self.mform = kit.Form(c4.content, label_width=12)
        for k, lab in (('MissionInProgress', '进行中的任务（0=无）'),):
            f = self.mform.add(k, lab, kind='text', width=20)
            f.set(self.doc.get(k, ''))

    # ------------------------------------------------------------------ 操作
    @staticmethod
    def _set_all(vars_, val):
        for v in vars_.values():
            v.set(val)

    def mark_complete(self):
        self.complete |= {k for k, v in self.v_levels.items() if v.get()}
        self.status.info('已标记 %d 个关卡为已完成（保存后生效）' % len(self.complete))
        self.render()

    def apply_all_medals(self):
        try:
            v = str(int(str(self.v_medal_all.get()).strip() or '0'))
        except Exception:
            messagebox.showwarning('数值不对', '请输入整数')
            return
        for mv in self.medal_vars:
            mv.set(v)

    def oneshot(self):
        if self.doc is None:
            return
        if not messagebox.askyesno(
                '一键通关',
                '解锁所有关卡与单位、把所有关卡标记为已完成、\n'
                '把所有奖章进度拉满（5/5）、把香精总数设为 9999？\n\n'
                '填好后会自动保存（旧存档先备份到 _备份）。'):
            return
        for v in self.v_levels.values():
            v.set(True)
        for v in self.v_bugs.values():
            v.set(True)
        self.complete = set(self.v_levels.keys())
        for i in range(MEDAL_COUNT):
            self.medal_vars[i].set('5')
        f = self.sform.fields.get('TotalEssence')
        if f is not None:
            f.set('9999')
        n = self.apply()
        try:
            self.backup.write(self.profile_path(), self.doc.to_bytes())
        except Exception as e:
            messagebox.showerror('保存失败', str(e))
            self.status.error('保存失败：%s' % e)
            return
        self.status.ok('一键通关已写入存档（%d 处改动）' % n)
        self.rescan()

    # ------------------------------------------------------------------ 应用/保存
    def apply(self):
        if self.doc is None:
            return 0
        n = 0
        cur = self._ids_of('UnlockLevel')
        want = {k for k, v in self.v_levels.items() if v.get()}
        if cur != want:
            n += self._rewrite('UnlockLevel', ['UnlockLevel "%s"' % x for x in sorted(want)])
        curb = self._ids_of('UnlockBug')
        wantb = {k for k, v in self.v_bugs.items() if v.get()}
        if curb != wantb:
            n += self._rewrite('UnlockBug', ['UnlockBug "%s"' % x for x in sorted(wantb)])
        if self.complete != self._ids_of('CompleteLevel'):
            n += self._rewrite('CompleteLevel',
                               ['CompleteLevel "%s"' % x for x in sorted(self.complete)])
        # 奖章
        want_med = {}
        for i in range(MEDAL_COUNT):
            try:
                val = int(str(self.medal_vars[i].get()).strip() or '0')
            except Exception:
                val = 0
            if val:
                want_med[i] = val
        cur_med = {}
        for ln in self.doc.commands('AddMedal'):
            try:
                cur_med[int(ln.tokens[1][0])] = int(float(ln.tokens[2][0]))
            except Exception:
                continue
        if cur_med != want_med:
            n += self._rewrite('AddMedal',
                               ['AddMedal %d %d' % (i, want_med[i])
                                for i in sorted(want_med)])
        # 统计
        for k, lab, kind in STATS:
            f = self.sform.fields[k]
            v = f.get().strip()
            if self.doc.get(k, '') != v:
                if self.doc.has(k):
                    self.doc.set(k, v)
                else:
                    self.doc.add_sp(k, v)
                n += 1
        f = self.mform.fields['MissionInProgress']
        if self.doc.get('MissionInProgress', '') != f.get().strip():
            self.doc.set('MissionInProgress', f.get().strip())
            n += 1
        return n

    def _rewrite(self, keyword, texts):
        doc = self.doc
        idxs = [i for i, ln in enumerate(doc.lines)
                if ln.kind == 'cmd' and ln.tokens
                and ln.tokens[0][0].lower() == keyword.lower()]
        eol = doc.lines[idxs[0]].eol if idxs else '\r\n'
        if idxs:
            pos = idxs[0]
        else:
            # 没有同类行时：插在第一个 sp 行前面（存档的惯例位置）
            pos = len(doc.lines)
            for i, ln in enumerate(doc.lines):
                if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0].lower() == 'sp':
                    pos = i
                    break
        for i in reversed(idxs):
            doc.lines.pop(i)
        for k, t in enumerate(texts):
            doc.lines.insert(pos + k, SLine(t, eol))
        doc._reindex()
        return 1

    def save(self):
        if self.doc is None:
            return
        n = self.apply()
        if not n:
            self.status.info('没有改动')
            return
        try:
            self.backup.write(self.profile_path(), self.doc.to_bytes())
        except Exception as e:
            self.status.error('保存失败（游戏正在运行时可能被占用）：%s' % e)
            return
        self.status.ok('存档已保存（旧档已备份到 _备份）')
        self.dirty = False
        self.rescan()

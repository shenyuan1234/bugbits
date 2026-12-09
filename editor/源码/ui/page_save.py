# -*- coding: utf-8 -*-
"""存档页：解锁关卡 / 解锁单位 / 改统计数值（profile*.vsc）。"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from core import gamepaths, vscdoc
from core.vscdoc import SLine
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, FONT_UI_B, \
    FONT_SM

STATS = [
    ('TotalWins', '总胜场', 'float'), ('TotalLosses', '总败场', 'float'),
    ('TotalEssence', '总精华', 'float'), ('PlayTime', '游戏时长', 'float'),
    ('CurrentWinsMulti', '多人胜场', 'float'), ('TotalWinsMulti', '多人总胜场', 'float'),
    ('TotalLossesMulti', '多人总败场', 'float'), ('PlayerName', '玩家名', 'text'),
    ('MusicVolume', '音乐音量', 'float'), ('SFXVolume', '音效音量', 'float'),
    ('CustomCursors', '自定义指针', 'float'),
]


class SavePage(Page):

    def _clean_bad_unlocks(self):
        """移除指向不存在单位的 UnlockBug（会导致游戏「资料与状况」崩溃）。"""
        import os as _os
        from core import gamepaths as _gp
        ps = _gp.profile_paths()
        if not ps:
            return 0
        prof = ps[0]
        try:
            lines = open(prof, encoding='latin-1').read().splitlines()
        except OSError:
            return 0
        bugs = set(_os.path.splitext(f)[0] for f in _os.listdir(self.paths.bugs)
                   if f.endswith('.vsc'))
        infos = set(_os.path.splitext(f)[0] for f in _os.listdir(self.paths.buginfos)
                    if f.endswith('.vsc'))
        out, removed = [], []
        for l in lines:
            st = l.strip()
            if st.startswith('UnlockBug') and '"' in st:
                name = st.split('"')[1]
                if name not in bugs or name not in infos:
                    removed.append(name)
                    continue
            out.append(l)
        if removed:
            self.backup.ensure_original(prof)
            self.backup.snapshot(prof, 'clean')
            self.backup.write(prof, ('\r\n'.join(out) + '\r\n').encode('latin-1'))
        return len(removed)

    def build(self):
        self.header()
        try:
            n = self._clean_bad_unlocks()
            if n:
                self.status.info('已清理 %d 个无效解锁' % n)
        except Exception:
            pass
        profiles = gamepaths.profile_paths()
        self.docs = {}
        self.dirty = False
        if not profiles:
            tk.Label(self, text='没有找到存档目录：%s' % gamepaths.appdata_dir(),
                     bg=BG, fg=MUTED, font=FONT_UI).pack(anchor='w', padx=22)
            return
        self.profiles = profiles
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='存档', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_prof = tk.StringVar(value=os.path.basename(profiles[0]))
        cb = ttk.Combobox(bar, textvariable=self.v_prof,
                          values=[os.path.basename(p) for p in profiles], width=18,
                          state='readonly')
        cb.pack(side='left', padx=8)
        cb.bind('<<ComboboxSelected>>', lambda e: self.load_current())
        ttk.Button(bar, text='保存存档', command=self.save,
                   style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='还原本篇', command=self.restore).pack(side='right', padx=3)
        ttk.Button(bar, text='一键全解锁', command=self.unlock_all,
                   style='Gold.TButton').pack(side='right', padx=3)

        sf, body = self.scroll_body()
        self.body = body
        self.lbl_path = tk.Label(body, text='', bg=BG, fg=DIM, font=FONT_SM, anchor='w')
        self.lbl_path.pack(fill='x', pady=(0, 6))
        self.load_current()

    def profile_path(self):
        return os.path.join(gamepaths.appdata_dir(), self.v_prof.get())

    def load_current(self):
        p = self.profile_path()
        self.lbl_path.configure(text=p)
        try:
            self.doc = vscdoc.VscDoc.load(p)
        except Exception as e:
            messagebox.showerror('读取失败', str(e))
            return
        self.dirty = False
        self.render()

    def render(self):
        for w in self.body.winfo_children():
            if w is self.lbl_path:
                continue
            w.destroy()
        P = self.paths
        level_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.levels)
                           if f.lower().endswith('.vsc'))
        bug_ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.bugs)
                         if f.lower().endswith('.vsc'))
        unlocked_lv = {t[1][0] for t in
                       (ln.tokens for ln in self.doc.commands('UnlockLevel'))
                       if len(t) > 1}
        unlocked_bug = {t[1][0] for t in
                        (ln.tokens for ln in self.doc.commands('UnlockBug'))
                        if len(t) > 1}

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill='x')
        row.columnconfigure(0, weight=1)
        row.columnconfigure(1, weight=1)

        c1 = kit.Card(row, '解锁关卡', '%d / %d' % (len(unlocked_lv), len(level_ids)))
        c1.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        self.v_levels = {}
        grid = tk.Frame(c1.content, bg=PANEL)
        grid.pack(fill='both', expand=True)
        for i, lid in enumerate(level_ids):
            v = tk.BooleanVar(value=lid in unlocked_lv)
            cb = tk.Checkbutton(grid, text=lid, variable=v, bg=PANEL, fg=FG,
                                selectcolor=PANEL2, activebackground=PANEL,
                                activeforeground=GOLD, font=FONT_SM, anchor='w')
            cb.grid(row=i // 3, column=i % 3, sticky='w', padx=2)
            self.v_levels[lid] = v

        c2 = kit.Card(row, '解锁单位', '%d / %d' % (len(unlocked_bug), len(bug_ids)))
        c2.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        self.v_bugs = {}
        g2 = tk.Frame(c2.content, bg=PANEL)
        g2.pack(fill='both', expand=True)
        titles = common.bug_titles(P, bug_ids)
        for i, bid in enumerate(bug_ids):
            v = tk.BooleanVar(value=bid in unlocked_bug)
            cb = tk.Checkbutton(g2, text=titles.get(bid, bid), variable=v, bg=PANEL,
                                fg=FG, selectcolor=PANEL2, activebackground=PANEL,
                                activeforeground=GOLD, font=FONT_SM, anchor='w')
            cb.grid(row=i // 2, column=i % 2, sticky='w', padx=2)
            self.v_bugs[bid] = v

        c3 = kit.Card(self.body, '统计与设置')
        c3.pack(fill='x', pady=(10, 0))
        self.sform = kit.Form(c3.content, label_width=10)
        for k, lab, kind in STATS:
            f = self.sform.add(k, lab, kind='text', width=16)
            f.set(self.doc.get(k, ''))

        c4 = kit.Card(self.body, '其它')
        c4.pack(fill='x', pady=(10, 0))
        self.mform = kit.Form(c4.content, label_width=10)
        for k, lab in (('MissionInProgress', '进行中的任务（0=无）'),):
            f = self.mform.add(k, lab, kind='text', width=16)
            f.set(self.doc.get(k, ''))

    # ------------------------------------------------------------------
    def apply(self):
        n = 0
        doc = self.doc
        # 关卡
        cur = {t[1][0] for t in (ln.tokens for ln in doc.commands('UnlockLevel'))
               if len(t) > 1}
        want = {k for k, v in self.v_levels.items() if v.get()}
        if cur != want:
            n += self._rewrite('UnlockLevel', ['UnlockLevel "%s"' % x for x in sorted(want)])
        cur = {t[1][0] for t in (ln.tokens for ln in doc.commands('UnlockBug'))
               if len(t) > 1}
        want = {k for k, v in self.v_bugs.items() if v.get()}
        if cur != want:
            n += self._rewrite('UnlockBug', ['UnlockBug "%s"' % x for x in sorted(want)])
        for k, lab, kind in STATS:
            f = self.sform.fields[k]
            v = f.get().strip()
            if doc.get(k, '') != v:
                if doc.has(k):
                    doc.set(k, v)
                else:
                    doc.add_sp(k, v)
                n += 1
        f = self.mform.fields['MissionInProgress']
        if doc.get('MissionInProgress', '') != f.get().strip():
            doc.set('MissionInProgress', f.get().strip())
            n += 1
        return n

    def _rewrite(self, keyword, texts):
        doc = self.doc
        idxs = [i for i, ln in enumerate(doc.lines)
                if ln.kind == 'cmd' and ln.tokens and ln.tokens[0][0] == keyword]
        eol = doc.lines[idxs[0]].eol if idxs else '\r\n'
        pos = idxs[0] if idxs else len(doc.lines)
        for i in reversed(idxs):
            doc.lines.pop(i)
        for k, t in enumerate(texts):
            doc.lines.insert(pos + k, SLine(t, eol))
        doc._reindex()
        return 1

    def save(self):
        n = self.apply()
        if not n:
            self.status.info('没有改动')
            return
        p = self.profile_path()
        bak = os.path.join(gamepaths.appdata_dir(), 'profile.bak')
        try:
            import shutil
            shutil.copy2(p, bak)
            with open(p + '.tmp', 'wb') as f:
                f.write(self.doc.to_bytes())
            os.replace(p + '.tmp', p)
        except Exception as e:
            self.status.error('保存失败（游戏正在运行时可能被占用）：%s' % e)
            return
        self.status.ok('存档已保存（旧档备份到 %s）' % os.path.basename(bak))

    def restore(self):
        p = self.profile_path()
        bak = os.path.join(gamepaths.appdata_dir(), 'profile.bak')
        if not os.path.exists(bak):
            messagebox.showinfo('没有备份', '还没有备份过这个存档。')
            return
        if not messagebox.askyesno('还原', '用上次保存前的备份覆盖当前存档？'):
            return
        import shutil
        shutil.copy2(bak, p)
        self.load_current()
        self.status.ok('已还原')

    def unlock_all(self):
        for v in self.v_levels.values():
            v.set(True)
        for v in self.v_bugs.values():
            v.set(True)
        self.status.warn('已勾选全部解锁，记得点「保存存档」')

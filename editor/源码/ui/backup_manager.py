# -*- coding: utf-8 -*-
"""备份文件管理窗口（v2.00）：快照 / 时间戳备份 / 原版文件，可还原、删除。"""
import os
import shutil
import time
import tkinter as tk
from tkinter import ttk, messagebox

from core.snapshots import SnapshotStore
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_SM, \
    FONT_UI, FONT_H2


def human(n):
    n = float(n or 0)
    for u in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or u == 'GB':
            return ('%d %s' % (n, u)) if u == 'B' else ('%.1f %s' % (n, u))
        n /= 1024.0


class BackupManager(kit.BigToplevel):
    """统一管理 _备份 文件夹里的三类备份。"""

    _no_auto_scale = True

    def __init__(self, master, backup):
        kit.BigToplevel.__init__(self, master)
        self.backup = backup
        self.title('备份文件管理')
        self.configure(bg=BG)
        self.minsize(900, 520)
        self.transient(master.winfo_toplevel()
                       if hasattr(master, 'winfo_toplevel') else master)
        w, h, x, y = self._near_pointer(1420, 800)
        self.geometry('%dx%d+%d+%d' % (w, h, x, y))

        top = tk.Frame(self, bg=BG)
        top.pack(fill='x', padx=14, pady=(12, 4))
        tk.Label(top, text='备份文件管理', bg=BG, fg=FG, font=FONT_H2).pack(side='left')
        tk.Label(top, text='  全部在：%s' % backup.backup_dir, bg=BG, fg=DIM,
                 font=FONT_SM).pack(side='left')
        ttk.Button(top, text='关闭', command=self.destroy).pack(side='right')
        ttk.Button(top, text='打开备份文件夹', command=self._open_dir).pack(
            side='right', padx=6)
        ttk.Button(top, text='刷新', command=self.refresh).pack(side='right', padx=6)

        nb = ttk.Notebook(self)
        nb.pack(fill='both', expand=True, padx=14, pady=(4, 6))
        self.nb = nb

        f1 = tk.Frame(nb, bg=BG)
        nb.add(f1, text='手动快照')
        self.tv_snap, self._snaps = self._tree(
            f1, [('t', '时间'), ('n', '名称'), ('c', '文件数'), ('s', '大小')],
            {'t': 170, 'n': 460, 'c': 90, 's': 110})
        b1 = tk.Frame(f1, bg=BG)
        b1.pack(fill='x', padx=8, pady=6)
        ttk.Button(b1, text='还原选中快照', style='Accent.TButton',
                   command=self.restore_snapshot).pack(side='left')
        ttk.Button(b1, text='删除选中快照', command=self.delete_snapshot).pack(
            side='left', padx=6)
        tk.Label(b1, text='快照还原前会自动把当前状态再备份一份',
                 bg=BG, fg=DIM, font=FONT_SM).pack(side='left', padx=8)

        f2 = tk.Frame(nb, bg=BG)
        nb.add(f2, text='时间戳备份 (.bak)')
        self.tv_bak, self._baks = self._tree(
            f2, [('t', '时间'), ('n', '文件'), ('s', '大小')],
            {'t': 170, 'n': 560, 's': 110})
        b2 = tk.Frame(f2, bg=BG)
        b2.pack(fill='x', padx=8, pady=6)
        ttk.Button(b2, text='还原选中', style='Accent.TButton',
                   command=self.restore_bak).pack(side='left')
        ttk.Button(b2, text='删除选中', command=self.delete_bak).pack(
            side='left', padx=6)

        f3 = tk.Frame(nb, bg=BG)
        nb.add(f3, text='原版文件 (_orig)')
        self.tv_orig, self._origs = self._tree(
            f3, [('n', '原文件（相对游戏目录）'), ('s', '大小')],
            {'n': 760, 's': 110})
        b3 = tk.Frame(f3, bg=BG)
        b3.pack(fill='x', padx=8, pady=6)
        ttk.Button(b3, text='还原选中', style='Accent.TButton',
                   command=self.restore_orig).pack(side='left')
        ttk.Button(b3, text='删除选中', command=self.delete_orig).pack(
            side='left', padx=6)
        tk.Label(b3, text='原版文件是第一次修改前的备份，只在需要完全还原时才用',
                 bg=BG, fg=DIM, font=FONT_SM).pack(side='left', padx=8)

        self.summary = tk.Label(self, text='', bg=BG, fg=MUTED, font=FONT_SM,
                                anchor='w')
        self.summary.pack(fill='x', padx=14, pady=(0, 10))
        self.refresh()

    # ------------------------------------------------------------ 工具
    def _tree(self, parent, cols, widths):
        frame, tv = kit.make_tree(parent, cols, widths, height=14)
        frame.pack(fill='both', expand=True, padx=8, pady=8)
        return tv, []

    def _open_dir(self):
        try:
            os.makedirs(self.backup.backup_dir, exist_ok=True)
            os.startfile(self.backup.backup_dir)
        except Exception:
            pass

    @staticmethod
    def _sel(tv, arr):
        s = tv.selection()
        if not s:
            return None
        try:
            return arr[int(s[0])]
        except Exception:
            return None

    # ------------------------------------------------------------ 刷新
    def refresh(self):
        self._snaps = SnapshotStore(self.backup).list()
        self.tv_snap.delete(*self.tv_snap.get_children())
        for i, inf in enumerate(self._snaps):
            self.tv_snap.insert('', 'end', iid=str(i), tags=('odd' if i % 2 else 'even',),
                                values=[inf['time'], inf['label'], inf['count'],
                                        human(inf['size'])])
        self._baks = self.backup.list_backups()
        self.tv_bak.delete(*self.tv_bak.get_children())
        for i, p in enumerate(self._baks):
            try:
                t = time.strftime('%Y-%m-%d %H:%M:%S',
                                  time.localtime(os.path.getmtime(p)))
                sz = os.path.getsize(p)
            except OSError:
                t, sz = '?', 0
            self.tv_bak.insert('', 'end', iid=str(i), tags=('odd' if i % 2 else 'even',),
                               values=[t, os.path.basename(p), human(sz)])
        self._origs = self.backup.list_originals()
        self.tv_orig.delete(*self.tv_orig.get_children())
        for i, p in enumerate(self._origs):
            try:
                sz = os.path.getsize(p)
                rel = self.backup.orig_rel(p)
            except Exception:
                sz, rel = 0, p
            self.tv_orig.insert('', 'end', iid=str(i), tags=('odd' if i % 2 else 'even',),
                                values=[rel, human(sz)])
        snap_sz = sum(x.get('size') or 0 for x in self._snaps)
        bak_sz = sum(os.path.getsize(p) for p in self._baks if os.path.isfile(p))
        orig_sz = sum(os.path.getsize(p) for p in self._origs if os.path.isfile(p))
        self.summary.configure(
            text='快照 %d 个（%s）  时间戳备份 %d 个（%s）  原版文件 %d 个（%s）  合计 %s'
                 % (len(self._snaps), human(snap_sz), len(self._baks), human(bak_sz),
                    len(self._origs), human(orig_sz),
                    human(snap_sz + bak_sz + orig_sz)))

    # ------------------------------------------------------------ 快照
    def restore_snapshot(self):
        inf = self._sel(self.tv_snap, self._snaps)
        if not inf:
            return
        if not messagebox.askyesno(
                '还原快照',
                '用快照「%s」（%s）里的 %d 个文件覆盖当前数据？\n\n'
                '还原前会自动把当前状态再备份一次。'
                % (inf['label'], inf['time'], inf['count']), parent=self):
            return
        n = SnapshotStore(self.backup).restore(inf)
        self.refresh()
        messagebox.showinfo('还原完成', '已还原 %d 个文件。\n请到对应页面点「重新载入」。' % n,
                            parent=self)

    def delete_snapshot(self):
        inf = self._sel(self.tv_snap, self._snaps)
        if not inf:
            return
        if not messagebox.askyesno('删除快照', '删除快照「%s」（%s）？'
                                   % (inf['label'], inf['time']), parent=self):
            return
        SnapshotStore(self.backup).delete(inf)
        self.refresh()

    # ------------------------------------------------------------ 时间戳备份
    def _guess_target(self, bak_path):
        base = os.path.basename(bak_path).split('.')[0]
        cands = [
            ('data\\scripts', base + '.vsc'),
            ('data\\scripts\\buginfos', base + '.vsc'),
            ('data\\scripts\\levels', base + '.vsc'),
            ('data\\scripts\\bugs', base + '.vsc'),
            ('data\\textures', base + '.vtx'),
            ('data\\models', base + '.v3d'),
        ]
        for sub, fn in cands:
            p = os.path.join(self.backup.root, sub, fn)
            if os.path.isfile(p):
                return p
        # 扫描整个 data 目录找同名文件
        data = os.path.join(self.backup.root, 'data')
        for dp, dn, fns in os.walk(data):
            for fn in fns:
                if fn == base + '.vsc' or fn == base + '.vtx' or fn == base + '.v3d':
                    return os.path.join(dp, fn)
        return ''

    def restore_bak(self):
        p = self._sel(self.tv_bak, self._baks)
        if not p:
            return
        target = self._guess_target(p)
        name = os.path.basename(p)
        if not target:
            messagebox.showinfo('无法定位', '不知道这个备份该还原到哪：%s\n'
                                '（原文件可能已不存在）' % name, parent=self)
            return
        if not messagebox.askyesno('还原备份', '用 %s 覆盖\n%s ？' % (name, target),
                                   parent=self):
            return
        try:
            self.backup.snapshot(target, tag='before_restore')
            shutil.copy2(p, target)
        except Exception as e:
            messagebox.showerror('还原失败', str(e), parent=self)
            return
        self.refresh()
        messagebox.showinfo('还原完成', '已还原 %s' % target, parent=self)

    def delete_bak(self):
        p = self._sel(self.tv_bak, self._baks)
        if not p:
            return
        if not messagebox.askyesno('删除', '删除备份 %s？' % os.path.basename(p),
                                   parent=self):
            return
        try:
            os.remove(p)
        except OSError as e:
            messagebox.showerror('删除失败', str(e), parent=self)
        self.refresh()

    # ------------------------------------------------------------ 原版
    def _target_of_orig(self, orig_path):
        src = orig_path + '.src'
        if os.path.isfile(src):
            try:
                with open(src, 'r', encoding='utf-8') as f:
                    p = f.read().strip()
                if p:
                    return p
            except OSError:
                pass
        rel = self.backup.orig_rel(orig_path)
        return os.path.join(self.backup.root, rel)

    def restore_orig(self):
        p = self._sel(self.tv_orig, self._origs)
        if not p:
            return
        target = self._target_of_orig(p)
        if not messagebox.askyesno('还原本篇', '用原版覆盖\n%s ？' % target,
                                   parent=self):
            return
        try:
            self.backup.snapshot(target, tag='before_restore')
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(p, target)
        except Exception as e:
            messagebox.showerror('还原失败', str(e), parent=self)
            return
        messagebox.showinfo('还原完成', '已还原 %s' % target, parent=self)

    def delete_orig(self):
        p = self._sel(self.tv_orig, self._origs)
        if not p:
            return
        if not messagebox.askyesno('删除', '删除原版备份 %s？' % p, parent=self):
            return
        try:
            os.remove(p)
        except OSError as e:
            messagebox.showerror('删除失败', str(e), parent=self)
        self.refresh()


def open_manager(master, backup):
    for w in master.winfo_children():
        try:
            if isinstance(w, BackupManager) and w.winfo_exists():
                w.lift()
                w.refresh()
                return w
        except Exception:
            pass
    return BackupManager(master, backup)

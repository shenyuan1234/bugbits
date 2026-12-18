# -*- coding: utf-8 -*-
"""补丁管理器窗口（v2.00）：查看 / 应用 / 卸载 所有 exe 补丁。"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from core import patches
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_SM, \
    FONT_UI, FONT_H2


class PatchManager(kit.BigToplevel):
    _no_auto_scale = True

    def __init__(self, master, backup, exe_path):
        kit.BigToplevel.__init__(self, master)
        self.backup = backup
        self.exe = exe_path or ''
        self.title('补丁管理器')
        self.configure(bg=BG)
        self.minsize(900, 520)
        try:
            self.transient(master.winfo_toplevel()
                           if hasattr(master, 'winfo_toplevel') else master)
        except Exception:
            pass
        w, h, x, y = self._near_pointer(1180, 680)
        self.geometry('%dx%d+%d+%d' % (w, h, x, y))

        top = tk.Frame(self, bg=BG)
        top.pack(fill='x', padx=14, pady=(12, 4))
        tk.Label(top, text='补丁管理器', bg=BG, fg=FG, font=FONT_H2).pack(side='left')
        self.lbl_exe = tk.Label(top, text='', bg=BG, fg=DIM, font=FONT_SM)
        self.lbl_exe.pack(side='left', padx=12)
        ttk.Button(top, text='关闭', command=self.destroy).pack(side='right')
        ttk.Button(top, text='刷新', command=self.refresh).pack(side='right', padx=6)

        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill='x', padx=14, pady=(4, 0))
        frame, self.tree = kit.make_tree(
            wrap, [('n', '补丁'), ('s', '状态')], {'n': 560, 's': 260}, height=5)
        frame.pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>', self._on_sel)

        det = tk.Frame(self, bg=BG)
        det.pack(fill='both', expand=True, padx=14, pady=(8, 0))
        self.detail = tk.Text(det, height=8, bg=PANEL2, fg=FG, relief='flat',
                              wrap='word', font=FONT_SM, padx=10, pady=8,
                              insertbackground=FG)
        self.detail.pack(fill='both', expand=True)

        bf = tk.Frame(self, bg=BG)
        bf.pack(fill='x', padx=14, pady=(10, 12))
        ttk.Button(bf, text='应用选中补丁', style='Accent.TButton',
                   command=self.apply_selected).pack(side='left')
        ttk.Button(bf, text='卸载选中补丁', command=self.revert_selected).pack(
            side='left', padx=6)
        ttk.Button(bf, text='打开备份目录', command=self._open_backup).pack(side='left')
        tk.Label(bf, text='应用 / 卸载前都会自动备份 exe；只支持 1.0 版基底（各项限制见上方说明）',
                 bg=BG, fg=DIM, font=FONT_SM).pack(side='left', padx=10)
        self.msg = tk.Label(self, text='', bg=BG, fg=MUTED, font=FONT_SM, anchor='w')
        self.msg.pack(fill='x', padx=14, pady=(0, 8))

        self._patches = []
        self._states = {}
        self.refresh()

    # ------------------------------------------------------------ 数据
    def refresh(self):
        self.lbl_exe.configure(text='主程序：%s' % (self.exe or '（未找到）'))
        try:
            cur = int(self.tree.selection()[0])
        except Exception:
            cur = 0
        self._patches = patches.all_patches()
        self._states = {}
        self.tree.delete(*self.tree.get_children())
        for i, p in enumerate(self._patches):
            if self.exe:
                info = p.state(self.exe)
            else:
                info = {'state': 'unknown', 'why': '没有主程序 exe'}
            self._states[p.id] = info
            st = info.get('state')
            if st == 'patched':
                txt, col = '已应用', OK
            elif st == 'base':
                txt, col = '未应用（可应用）', FG
            else:
                txt, col = '不支持：%s' % (info.get('why') or '版本不符'), GOLD
            self.tree.insert('', 'end', iid=str(i), values=[p.name, txt],
                             tags=('odd' if i % 2 else 'even',))
            self.tree.tag_configure('even', foreground=col if st != 'base' else FG)
        if self.tree.get_children():
            cur = max(0, min(cur, len(self._patches) - 1))
            self.tree.selection_set(str(cur))
            self._on_sel()

    def _selected(self):
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            return self._patches[int(sel[0])]
        except Exception:
            return None

    def _on_sel(self, _e=None):
        p = self._selected()
        self.detail.delete('1.0', 'end')
        if p is None:
            return
        self.detail.insert('end', p.name + '\n')
        self.detail.insert('end', '=' * 60 + '\n')
        self.detail.insert('end', p.desc + '\n\n')
        if p.howto:
            self.detail.insert('end', '限制：' + p.howto + '\n')
        info = self._states.get(p.id, {})
        self.detail.insert('end', '\n当前状态：%s\n' % {
            'patched': '已应用', 'base': '未应用（可应用）'}.get(
            info.get('state'), '不支持：' + (info.get('why') or '')))

    def _open_backup(self):
        try:
            os.makedirs(self.backup.backup_dir, exist_ok=True)
            os.startfile(self.backup.backup_dir)
        except Exception:
            pass

    # ------------------------------------------------------------ 应用 / 卸载
    def _read_exe(self):
        if not self.exe or not os.path.isfile(self.exe):
            messagebox.showwarning('没有主程序', '没有找到要处理的 exe', parent=self)
            return None
        try:
            with open(self.exe, 'rb') as f:
                return f.read()
        except OSError as exc:
            messagebox.showerror('读取失败', str(exc), parent=self)
            return None

    def _game_dir(self):
        """exe 所在目录有 buginfos 就用它，否则退回编辑器的游戏目录。"""
        d = os.path.dirname(self.exe) if self.exe else ''
        if d and os.path.isdir(os.path.join(d, 'data', 'scripts', 'buginfos')):
            return d
        try:
            r = getattr(self.backup, 'root', '')
            if r and os.path.isdir(os.path.join(r, 'data', 'scripts', 'buginfos')):
                return r
        except Exception:
            pass
        return d

    def apply_selected(self):
        p = self._selected()
        if p is None:
            return
        data = self._read_exe()
        if data is None:
            return
        info = p.inspect_data(data)
        if info.get('state') == 'patched':
            messagebox.showinfo('已经应用', '这个补丁已经打过了', parent=self)
            return
        if info.get('state') != 'base':
            messagebox.showwarning('不支持', '这个 exe 不支持此补丁：\n%s'
                                   % (info.get('why') or '版本不符'), parent=self)
            return
        if not messagebox.askyesno('应用补丁',
                                   '给下面这个 exe 应用「%s」？\n\n%s\n\n应用前会自动备份 exe。'
                                   % (p.name, self.exe), parent=self):
            return
        try:
            new = p.patch_bytes(data, game_dir=self._game_dir())
            bak = self.backup.write(self.exe, new)
            p.install_assets(self._game_dir())
        except Exception as exc:
            messagebox.showerror('应用失败', str(exc), parent=self)
            self.msg.configure(text='应用失败：%s' % exc, fg=ERR)
            return
        self.msg.configure(text='已应用 %s（备份：%s）'
                                % (p.name, os.path.basename(bak) if bak else '无'),
                           fg=OK)
        self.refresh()

    def revert_selected(self):
        p = self._selected()
        if p is None:
            return
        data = self._read_exe()
        if data is None:
            return
        info = p.inspect_data(data)
        if info.get('state') != 'patched':
            messagebox.showinfo('没有补丁', '这个 exe 没有打这个补丁', parent=self)
            return
        if not messagebox.askyesno('卸载补丁',
                                   '把「%s」从下面这个 exe 卸载？\n\n%s\n\n卸载前会自动备份 exe。'
                                   % (p.name, self.exe), parent=self):
            return
        try:
            new = p.unpatch_bytes(data)
            bak = self.backup.write(self.exe, new)
            p.remove_assets(self._game_dir())
        except Exception as exc:
            messagebox.showerror('卸载失败', str(exc), parent=self)
            self.msg.configure(text='卸载失败：%s' % exc, fg=ERR)
            return
        self.msg.configure(text='已卸载 %s（备份：%s）'
                                % (p.name, os.path.basename(bak) if bak else '无'),
                           fg=OK)
        self.refresh()


def open_manager(master, backup, exe_path):
    for w in master.winfo_children():
        try:
            if isinstance(w, PatchManager) and w.winfo_exists():
                w.exe = exe_path or w.exe
                w.lift()
                w.refresh()
                return w
        except Exception:
            pass
    return PatchManager(master, backup, exe_path)

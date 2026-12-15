# -*- coding: utf-8 -*-
"""每页通用的『备份当前数据 / 还原备份…』工具条。

所有手动备份都进  _备份\\快照\\<时间>_<标签>\\ ；还原时可以挑任意一份快照。
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from core import gamepaths
from core.snapshots import SnapshotStore
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, FONT_SM


def _expand(items):
    out, seen = [], set()
    for it in items:
        if not it:
            continue
        if os.path.isdir(it):
            for dp, dn, fns in os.walk(it):
                for fn in sorted(fns):
                    p = os.path.join(dp, fn)
                    if os.path.isfile(p):
                        out.append(p)
        elif os.path.isfile(it):
            out.append(it)
    res = []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k in seen:
            continue
        seen.add(k)
        res.append(p)
    return res


def scope_for(page):
    """当前页面「可修改数据」的文件列表。"""
    P = page.paths
    if P is None:
        return []
    fn = getattr(page, 'backup_scope', None)
    if callable(fn):
        try:
            got = fn()
            if got:
                return _expand(got)
        except Exception:
            pass
    key = getattr(page, 'key', '') or ''
    cfg = gamepaths.config_path()
    profs = gamepaths.profile_paths(P.root)
    table = {
        'dashboard': [P.exe, cfg, P.scripts, P.worlds_script] + profs,
        'bugs': [P.scripts],
        'buginfo': [P.scripts],
        'levels': [P.scripts],
        'worlds': [P.scripts, P.worlds_script],
        'terrain': [P.models, P.scripts],
        'models': [P.models],
        'convert': [P.models],
        'textures': [P.textures],
        'audio': [P.audio],
        'text': [P.scripts, P.fonts],
        'save': list(profs) + [cfg],
        'cheats': [P.scripts] + profs,
        'combat': [P.scripts, P.exe],
        'aura': [P.exe, P.scripts],
        'tools': [P.scripts, P.worlds_script, cfg] + profs,
    }
    return _expand(table.get(key, [P.scripts]))


def backup_now(page):
    if page.paths is None:
        return
    files = scope_for(page)
    if not files:
        messagebox.showinfo('没有可备份的文件', '当前页面没有读到可备份的数据。')
        return
    size = 0
    for f in files:
        try:
            size += os.path.getsize(f)
        except OSError:
            pass
    store = SnapshotStore(page.backup)
    if not messagebox.askyesno(
            '备份当前数据',
            '将把 %d 个文件（%.1f MB）备份到：\n%s\n\n继续？'
            % (len(files), size / 1048576.0, store.root)):
        return
    page.status.info('正在备份 %d 个文件…' % len(files))
    page.update_idletasks()
    try:
        d = store.create(page.title or getattr(page, 'key', '') or '备份', files,
                         note='来自「%s」页' % (page.title or getattr(page, 'key', '')))
    except Exception as e:
        messagebox.showerror('备份失败', str(e))
        page.status.error('备份失败：%s' % e)
        return
    page.status.ok('已备份 %d 个文件 → %s' % (len(files), os.path.basename(d)))
    return d


def get_store(page):
    return SnapshotStore(page.backup)


# ------------------------------------------------------------------ 还原对话框
def restore_dialog(page):
    if page.paths is None:
        return
    store = get_store(page)
    root = page.winfo_toplevel()
    dlg = tk.Toplevel(page)
    dlg.title('还原备份 — 请选择一个备份')
    dlg.configure(bg=BG)
    dlg.geometry('960x620')
    dlg.transient(root)

    wrap = tk.Frame(dlg, bg=BG)
    wrap.pack(fill='both', expand=True, padx=12, pady=(12, 4))
    frame, tv = kit.make_tree(
        wrap, [('t', '时间'), ('n', '名称'), ('c', '文件数'), ('s', '大小')],
        {'t': 150, 'n': 360, 'c': 80, 's': 100}, height=12)
    frame.pack(fill='both', expand=True)

    det = tk.Text(dlg, height=9, bg=PANEL2, fg=FG, relief='flat',
                  font=('SimHei', 9), wrap='none', padx=8, pady=6)
    det.pack(fill='both', expand=True, padx=12, pady=(6, 4))

    lbl = tk.Label(dlg, text='快照目录：%s' % store.root, bg=BG, fg=DIM,
                   font=FONT_SM, anchor='w')
    lbl.pack(fill='x', padx=12, pady=(0, 2))

    st = {'list': []}

    def refresh():
        st['list'] = store.list()
        tv.delete(*tv.get_children())
        for i, inf in enumerate(st['list']):
            tv.insert('', 'end', iid=str(i), values=[
                inf['time'], inf['label'], inf['count'],
                '%.1f MB' % (inf['size'] / 1048576.0)],
                tags=('odd' if i % 2 else 'even',))
        det.delete('1.0', 'end')
        if not st['list']:
            det.insert('end', '还没有备份。请先点页面上的「备份当前数据」。')

    def on_sel(_e=None):
        sel = tv.selection()
        det.delete('1.0', 'end')
        if not sel:
            return
        inf = st['list'][int(sel[0])]
        det.insert('end', '备注：%s\n' % (inf['note'] or '-'))
        for e in inf['files'][:300]:
            det.insert('end', '%s\n' % (e.get('src') or e.get('rel', '')))
        if inf['count'] > 300:
            det.insert('end', '… 还有 %d 个文件\n' % (inf['count'] - 300))

    def do_restore():
        sel = tv.selection()
        if not sel:
            messagebox.showinfo('先选一个备份', '在上面的列表里点一个备份。', parent=dlg)
            return
        inf = st['list'][int(sel[0])]
        if not messagebox.askyesno(
                '还原备份',
                '用「%s」（%s）里的 %d 个文件覆盖当前数据？\n\n'
                '还原前会自动把当前状态再备份一次。'
                % (inf['label'], inf['time'], inf['count']), parent=dlg):
            return
        n = store.restore(inf)
        dlg.destroy()
        page.status.ok('已还原 %d 个文件' % n)
        messagebox.showinfo('还原完成', '已还原 %d 个文件。\n正在重新载入页面…' % n)
        try:
            page.app.reload_all()
        except Exception:
            pass

    def do_delete():
        sel = tv.selection()
        if not sel:
            return
        inf = st['list'][int(sel[0])]
        if not messagebox.askyesno('删除备份', '删除备份「%s」（%s）？'
                                   % (inf['label'], inf['time']), parent=dlg):
            return
        store.delete(inf)
        refresh()

    bf = tk.Frame(dlg, bg=BG)
    bf.pack(fill='x', padx=12, pady=(0, 12))
    ttk.Button(bf, text='还原选中', command=do_restore,
               style='Accent.TButton').pack(side='left')
    ttk.Button(bf, text='删除选中', command=do_delete).pack(side='left', padx=6)
    ttk.Button(bf, text='刷新', command=refresh).pack(side='left')
    ttk.Button(bf, text='打开快照文件夹', command=lambda: _open(store.root)).pack(
        side='left', padx=6)
    ttk.Button(bf, text='关闭', command=dlg.destroy).pack(side='right')

    tv.bind('<<TreeviewSelect>>', on_sel)
    refresh()
    dlg.update_idletasks()
    return dlg


def _open(d):
    try:
        os.makedirs(d, exist_ok=True)
        os.startfile(d)
    except Exception:
        pass


# ------------------------------------------------------------------ 工具条
def make_bar(page):
    bar = tk.Frame(page, bg=BG)
    bar.pack(side='top', fill='x', padx=22, pady=(10, 0))
    ttk.Button(bar, text='备份当前数据', command=lambda: backup_now(page),
               style='Accent.TButton').pack(side='left')
    ttk.Button(bar, text='还原备份…', command=lambda: restore_dialog(page)).pack(
        side='left', padx=6)
    lbl = tk.Label(bar, text='', bg=BG, fg=DIM, font=FONT_SM)
    lbl.pack(side='left', padx=8)
    try:
        n = len(SnapshotStore(page.backup).list())
        lbl.configure(text='（备份统一存在 _备份 文件夹；当前已有 %d 份快照）' % n)
    except Exception:
        pass
    return bar


def install(page):
    """在页面顶部插入备份工具条（每个页面只装一次）。"""
    if getattr(page, '_backup_bar', None) is not None:
        return
    page._backup_bar = make_bar(page)

# -*- coding: utf-8 -*-
"""工具页：备份管理、原版还原、资源引用检查、诊断报告。"""
import os
import time
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from core import vscdoc
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, FONT_UI_B, \
    FONT_SM


class ToolsPage(Page):
    def build(self):
        self.header()
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        ttk.Button(bar, text='扫描资源引用（参考）', command=self.check_refs,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bar, text='导出诊断报告', command=self.export_report).pack(
            side='left', padx=6)
        ttk.Button(bar, text='刷新备份列表', command=self.refresh_backups).pack(
            side='left', padx=6)
        ttk.Button(bar, text='打开备份目录', command=self.open_backup).pack(side='left')
        ttk.Button(bar, text='以管理员重启', command=self.app.restart_as_admin).pack(
            side='right', padx=6)
        ttk.Button(bar, text='还原字库', command=self.restore_fonts).pack(
            side='right', padx=6)
        ttk.Button(bar, text='重绘全部字形', command=self.rebuild_fonts).pack(
            side='right', padx=6)
        ttk.Button(bar, text='全部还原原版', command=self.restore_all,
                   style='Gold.TButton').pack(side='right')

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))
        self.body = body
        body.columnconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        c1 = kit.Card(body, '时间戳备份', '_备份\\*.bak')
        c1.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        tvf, self.tv_bak = kit.make_tree(
            c1.content, [('t', '时间'), ('n', '文件')], {'t': 168, 'n': 300}, height=16)
        tvf.pack(fill='both', expand=True)
        bf = tk.Frame(c1.content, bg=PANEL)
        bf.pack(fill='x', pady=(6, 0))
        ttk.Button(bf, text='还原选中', command=self.restore_selected).pack(side='left')
        ttk.Button(bf, text='删除选中', command=self.delete_selected).pack(side='left', padx=6)

        c2 = kit.Card(body, '原版文件', '_备份\\_orig')
        c2.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        tvf2, self.tv_orig = kit.make_tree(
            c2.content, [('n', '文件'), ('s', '大小')], {'n': 340, 's': 90}, height=16)
        tvf2.pack(fill='both', expand=True)
        bf2 = tk.Frame(c2.content, bg=PANEL)
        bf2.pack(fill='x', pady=(6, 0))
        ttk.Button(bf2, text='还原选中', command=self.restore_orig_selected).pack(side='left')
        tk.Label(bf2, text='原版只在第一次修改前写入，不会被覆盖',
                 bg=PANEL, fg=DIM, font=FONT_SM).pack(side='left', padx=10)

        from core.snapshots import SnapshotStore
        cs = kit.Card(body, '手动快照', '_备份\\快照\\<时间>_<标签>')
        cs.grid(row=1, column=0, columnspan=2, sticky='nsew', pady=(10, 0))
        tvf3, self.tv_snap = kit.make_tree(
            cs.content, [('t', '时间'), ('n', '名称'), ('c', '文件数')],
            {'t': 160, 'n': 420, 'c': 80}, height=7)
        tvf3.pack(fill='both', expand=True)
        bf3 = tk.Frame(cs.content, bg=PANEL)
        bf3.pack(fill='x', pady=(6, 0))
        ttk.Button(bf3, text='还原选中快照', command=self.restore_snapshot_selected,
                   style='Accent.TButton').pack(side='left')
        ttk.Button(bf3, text='删除选中快照',
                   command=self.delete_snapshot_selected).pack(side='left', padx=6)
        ttk.Button(bf3, text='刷新快照', command=self.refresh_snapshots).pack(side='left')
        tk.Label(bf3, text='每页顶部都有「备份当前数据 / 还原备份…」',
                 bg=PANEL, fg=DIM, font=FONT_SM).pack(side='left', padx=10)

        cp = kit.Card(body, '扩展补丁',
                      '给 exe 打二进制补丁（选虫界面翻页等）；可一键应用 / 卸载，'
                      '改动前自动备份 exe')
        cp.grid(row=2, column=0, columnspan=2, sticky='nsew', pady=(10, 0))
        self.lbl_patch = tk.Label(cp.content, text='', bg=PANEL, fg=FG,
                                  font=FONT_SM, anchor='w', justify='left')
        self.lbl_patch.pack(fill='x')
        bp = tk.Frame(cp.content, bg=PANEL)
        bp.pack(fill='x', pady=(8, 0))
        ttk.Button(bp, text='打开补丁管理器…', style='Accent.TButton',
                   command=self.open_patch_manager).pack(side='left')
        ttk.Button(bp, text='应用翻页补丁', command=self.apply_patch).pack(
            side='left', padx=(8, 0))
        ttk.Button(bp, text='卸载翻页补丁', command=self.remove_patch).pack(
            side='left', padx=6)
        ttk.Button(bp, text='刷新补丁状态', command=self.refresh_patch).pack(side='left')

        c3 = kit.Card(self, '检查结果')
        c3.pack(fill='both', expand=True, pady=(10, 0))
        self.txt = tk.Text(c3.content, bg=PANEL2, fg=FG, relief='flat', height=12,
                           font=('SimHei', 9), padx=8, pady=6, wrap='none',
                           insertbackground=FG)
        self.txt.pack(fill='both', expand=True)
        self.txt.insert('1.0', '点「扫描资源引用」开始：模型 / 动画 / 音效 / 贴图 / 语言键\n'
                              '（只是提示，不同改版的文件本来就可能不一样，不影响编辑和保存）')
        self.refresh_backups()
        self.refresh_patch()

    # ------------------------------------------------------------------
    # 选虫界面翻页补丁（外部改版 .bbmod）
    def _exe_path(self):
        try:
            p = self.paths.exe
        except Exception:
            p = ''
        return p if p and os.path.isfile(p) else ''

    def refresh_patch(self):
        try:
            from core import patches
        except Exception as exc:
            try:
                self.lbl_patch.configure(text='补丁模块不可用：%s' % exc, fg=ERR)
            except Exception:
                pass
            return
        exe = self._exe_path()
        if not exe:
            self.lbl_patch.configure(text='状态：没找到主程序 exe', fg=GOLD)
            return
        lines = ['主程序：%s' % exe]
        bad = False
        patched_n = 0
        all_patches = patches.all_patches()
        for p in all_patches:
            info = p.state(exe)
            st = info.get('state')
            if st == 'patched':
                txt = '已应用'
                patched_n += 1
            elif st == 'base':
                txt = '未应用（可应用）'
            else:
                txt = '不支持：%s' % (info.get('why') or '版本不符')
                bad = True
            lines.append('· %s：%s' % (p.name, txt))
        fg = OK if (patched_n and not bad) else (GOLD if bad else FG)
        if not all_patches:
            lines.append('（还没有注册任何补丁）')
        self.lbl_patch.configure(text='\n'.join(lines), fg=fg)

    def open_patch_manager(self):
        try:
            from ui import patch_manager
            patch_manager.open_manager(self, self.backup, self._exe_path())
        except Exception as exc:
            messagebox.showerror('补丁管理器', str(exc))

    def apply_patch(self):
        from core import paging
        exe = self._exe_path()
        if not exe:
            messagebox.showwarning('没有主程序', '没有找到要打补丁的 exe')
            return
        try:
            with open(exe, 'rb') as f:
                data = f.read()
        except OSError as exc:
            messagebox.showerror('读取失败', str(exc))
            return
        info = paging.inspect_data(data)
        if info.get('state') == 'patched':
            messagebox.showinfo('已经应用', '这个 exe 已经打过翻页补丁了')
            return
        if info.get('state') != 'base':
            messagebox.showwarning(
                '不支持这个 exe',
                '翻页补丁只支持 5,062,656 字节 / 9 段的 1.0 版 exe。\n\n原因：%s'
                % (info.get('why') or '版本不符'))
            return
        if not messagebox.askyesno(
                '应用翻页补丁',
                '给下面这个 exe 打上「选虫界面翻页」补丁？\n\n%s\n\n'
                '· 单位选择界面每页 19 格，最多 9 页（171 个单位）\n'
                '· 自带上一页 / 下一页按钮\n'
                '· 应用前会自动备份 exe 到 _备份 文件夹\n'
                '· 应用后需要重新启动游戏' % exe):
            return
        try:
            new = paging.patch_bytes(data)
            bak = self.backup.write(exe, new)
        except Exception as exc:
            messagebox.showerror('应用失败', str(exc))
            self.status.error('应用失败：%s' % exc)
            return
        self.status.ok('翻页补丁已应用（备份：%s）'
                       % (os.path.basename(bak) if bak else '无'))
        self.refresh_patch()

    def remove_patch(self):
        from core import paging
        exe = self._exe_path()
        if not exe:
            messagebox.showwarning('没有主程序', '没有找到要处理的 exe')
            return
        try:
            with open(exe, 'rb') as f:
                data = f.read()
        except OSError as exc:
            messagebox.showerror('读取失败', str(exc))
            return
        info = paging.inspect_data(data)
        if info.get('state') != 'patched':
            messagebox.showinfo('没有补丁', '这个 exe 没有翻页补丁')
            return
        if not messagebox.askyesno(
                '卸载翻页补丁',
                '把翻页补丁从下面这个 exe 卸载、恢复成 1.0 原版字节？\n\n%s\n\n'
                '卸载前会自动备份当前 exe' % exe):
            return
        try:
            new = paging.unpatch_bytes(data)
            bak = self.backup.write(exe, new)
        except Exception as exc:
            messagebox.showerror('卸载失败', str(exc))
            self.status.error('卸载失败：%s' % exc)
            return
        self.status.ok('翻页补丁已卸载（备份：%s）'
                       % (os.path.basename(bak) if bak else '无'))
        self.refresh_patch()

    # ------------------------------------------------------------------
    def refresh_backups(self):
        self.tv_bak.delete(*self.tv_bak.get_children())
        self._baks = self.backup.list_backups()
        for i, p in enumerate(self._baks):
            t = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(os.path.getmtime(p)))
            self.tv_bak.insert('', 'end', iid=str(i),
                               values=[t, os.path.basename(p)],
                               tags=('odd' if i % 2 else 'even',))
        self.tv_orig.delete(*self.tv_orig.get_children())
        self._origs = self.backup.list_originals()
        for i, p in enumerate(self._origs):
            rel = self.backup.orig_rel(p)
            self.tv_orig.insert('', 'end', iid=str(i),
                                values=[rel, '%.1f KB' % (os.path.getsize(p) / 1024.0)],
                                tags=('odd' if i % 2 else 'even',))
        self.refresh_snapshots()

    # ------------------------------------------------------------------
    def refresh_snapshots(self):
        try:
            from core.snapshots import SnapshotStore
            self._snaps = SnapshotStore(self.backup).list()
        except Exception:
            self._snaps = []
        self.tv_snap.delete(*self.tv_snap.get_children())
        for i, inf in enumerate(self._snaps):
            self.tv_snap.insert('', 'end', iid=str(i),
                                values=[inf['time'], inf['label'], inf['count']],
                                tags=('odd' if i % 2 else 'even',))

    def _sel_snap(self):
        s = self.tv_snap.selection()
        if not s:
            return None
        return self._snaps[int(s[0])]

    def restore_snapshot_selected(self):
        inf = self._sel_snap()
        if not inf:
            return
        if not messagebox.askyesno(
                '还原快照',
                '用快照「%s」（%s）里的 %d 个文件覆盖当前数据？\n\n'
                '还原前会自动把当前状态再备份一次。'
                % (inf['label'], inf['time'], inf['count'])):
            return
        from core.snapshots import SnapshotStore
        n = SnapshotStore(self.backup).restore(inf)
        self.refresh_backups()
        self.status.ok('已还原 %d 个文件' % n)

    def delete_snapshot_selected(self):
        inf = self._sel_snap()
        if not inf:
            return
        if not messagebox.askyesno('删除快照', '删除快照「%s」（%s）？'
                                   % (inf['label'], inf['time'])):
            return
        from core.snapshots import SnapshotStore
        SnapshotStore(self.backup).delete(inf)
        self.refresh_snapshots()

    def open_backup(self):
        os.makedirs(self.backup.backup_dir, exist_ok=True)
        os.startfile(self.backup.backup_dir)

    def _sel(self, tv, arr):
        s = tv.selection()
        if not s:
            return None
        return arr[int(s[0])]

    def restore_selected(self):
        p = self._sel(self.tv_bak, self._baks)
        if not p:
            return
        name = os.path.basename(p)
        target = self._guess_target(name)
        if not target:
            messagebox.showinfo('无法定位', '不知道这个备份该还原到哪：%s' % name)
            return
        if not messagebox.askyesno('还原', '用 %s 覆盖\n%s ？' % (name, target)):
            return
        import shutil
        self.backup.snapshot(target, tag='before_restore')
        shutil.copy2(p, target)
        self.status.ok('已还原 %s' % os.path.basename(target))

    def _guess_target(self, bak_name):
        base = bak_name.split('.')[0]
        ext = '.vsc'
        for d in (self.paths.bugs, self.paths.buginfos, self.paths.levels):
            p = os.path.join(d, base + ext)
            if os.path.isfile(p):
                return p
        for d, e in ((self.paths.textures, '.vtx'), (self.paths.model_worlds, '.v3d')):
            p = os.path.join(d, base + e)
            if os.path.isfile(p):
                return p
        return ''

    def delete_selected(self):
        p = self._sel(self.tv_bak, self._baks)
        if p and messagebox.askyesno('删除', '删除备份 %s？' % os.path.basename(p)):
            os.remove(p)
            self.refresh_backups()

    def restore_orig_selected(self):
        p = self._sel(self.tv_orig, self._origs)
        if not p:
            return
        target = self._target_of_orig(p)
        if not target:
            return
        if not messagebox.askyesno('还原原版', '把\n%s\n还原成原始版本？' % target):
            return
        self.backup.snapshot(target, tag='before_restore')
        import shutil
        shutil.copy2(p, target)
        self.status.ok('已还原 %s' % os.path.basename(target))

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
        if rel.startswith('_external'):
            return os.path.join(gamepaths.appdata_dir(),
                                os.path.basename(orig_path))
        return os.path.join(self.paths.root, rel)

    def restore_fonts(self):
        """把字体图集/.vfm 还原到某次字库改造之前（默认最近一次）。"""
        import glob
        dirs = []
        for bd in (self.backup.backup_dir, getattr(self.backup, 'legacy_dir', '')):
            if not bd or not os.path.isdir(bd):
                continue
            dirs += sorted(glob.glob(os.path.join(bd, 'font_heiti_*')))
            dirs += sorted(glob.glob(os.path.join(bd, 'font_20*')))
        if not dirs:
            messagebox.showinfo('没有字库备份', '还没有字库备份。')
            return
        d = sorted(dirs)[-1]
        names = ', '.join(sorted(os.path.basename(x) for x in
                                 glob.glob(os.path.join(d, '*'))))
        if not messagebox.askyesno(
                '还原字库',
                '用备份\n%s\n里的文件覆盖当前字库？\n\n包含：%s\n\n'
                '（还原后游戏内文字会回到改造前的样子）' % (os.path.basename(d), names)):
            return
        try:
            from core import fontbuild
            n = fontbuild.restore(d, self.paths, logger=lambda s: None)
        except Exception as e:
            messagebox.showerror('还原失败', str(e))
            return
        self.status.ok('已还原 %d 个字库文件' % n)

    def rebuild_fonts(self):
        """把当前游戏目录里所有已映射的字，按统一基线重绘成黑体。

        适合换了一个改版之后重新生成字库；会先备份，随时可用「还原字库」退回。
        """
        P = self.paths
        try:
            from core.lang import TextCodec
            n = len(TextCodec(P.lang_chars).g2u)
        except Exception:
            n = 0
        if not messagebox.askyesno(
                '重绘全部字形',
                '把当前目录里的 %d 个字全部重绘成黑体？\n\n'
                '· 统一基线，标点会落在正确高度\n'
                '· 4 倍超采样，边缘平滑\n'
                '· 会先备份到 _备份\\font_heiti_*\n\n'
                '大约需要 5~10 秒。' % n):
            return
        self.status.info('正在重绘 %d 个字形…' % n)
        self.update_idletasks()
        try:
            from core import fontbuild
            bdir = fontbuild.rebuild(P, backup=True, logger=lambda s: None)
            common.clear_lang_cache()
        except Exception as e:
            messagebox.showerror('重绘失败', str(e))
            return
        self.status.ok('字库已重绘（备份：%s）' % os.path.basename(bdir or ''))

    def restore_all(self):
        n = len(self._origs)
        if not n:
            messagebox.showinfo('没有原版', '还没有任何原版备份。')
            return
        if not messagebox.askyesno('全部还原', '把 %d 个文件全部还原成原始版本？\n'
                                   '（当前版本会先备份到 _备份）' % n):
            return
        ok = 0
        import shutil
        for p in self._origs:
            t = self._target_of_orig(p)
            try:
                if os.path.isfile(t):
                    self.backup.snapshot(t, tag='before_restore')
                os.makedirs(os.path.dirname(t), exist_ok=True)
                shutil.copy2(p, t)
                ok += 1
            except Exception as e:
                self.status.error('%s: %s' % (os.path.basename(t), e))
        self.refresh_backups()
        common.clear_lang_cache()
        self.status.ok('已还原 %d 个文件' % ok)

    # ------------------------------------------------------------------ 检查
    def check_refs(self):
        """只做提示性扫描：不同改版的文件清单可能不同，这里不判定对错。"""
        P = self.paths
        codec, vln = common.get_lang(P)
        have_lang = vln is not None
        lang_keys = set(k for k, _v in vln.pairs) if have_lang else set()
        out = []
        miss = {'model': [], 'anim': [], 'sfx': [], 'world': [], 'lang': [], 'tex': []}

        def has(d, name, ext):
            return os.path.isfile(os.path.join(d, name.replace('/', os.sep) + ext))

        for fn in sorted(os.listdir(P.bugs)):
            if not fn.endswith('.vsc'):
                continue
            doc = vscdoc.VscDoc.load(os.path.join(P.bugs, fn))
            bid = fn[:-4]
            for key in ('Model',):
                v = doc.get(key, '')
                if v and not has(P.models, v, '.v3d'):
                    miss['model'].append('%s: %s' % (bid, v))
            for key in ('AnimWalk', 'AnimIdle', 'AnimNormalAttack', 'AnimHurt',
                        'AnimSpecialAttack', 'AnimSpecialMove'):
                v = doc.get(key, '')
                if v and not has(P.models, v, '.van'):
                    miss['anim'].append('%s: %s' % (bid, v))
            for key in ('AttackSfx', 'AttackBSfx', 'ProjectileSfx'):
                v = doc.get(key, '')
                if v and not has(P.audio, v, '.ogg'):
                    miss['sfx'].append('%s: %s' % (bid, v))
            for key in ('BaseText', 'WinText'):
                v = doc.get(key, '')
                if have_lang and v and v not in lang_keys:
                    miss['lang'].append('%s %s=%s' % (bid, key, v))

        for fn in sorted(os.listdir(P.levels)):
            if not fn.endswith('.vsc'):
                continue
            doc = vscdoc.VscDoc.load(os.path.join(P.levels, fn))
            lid = fn[:-4]
            w = doc.get('World', '')
            if w and not os.path.isfile(os.path.join(P.worlds_script, w + '.vsc')):
                miss['world'].append('%s: %s' % (lid, w))
            m = doc.get('Music', '')
            if m and not os.path.isfile(os.path.join(P.music, m + '.ogg')):
                miss['sfx'].append('%s music: %s' % (lid, m))
            for key in ('NameText', 'Description', 'Objective', 'ObjectiveHint',
                        'WinText', 'LoseText'):
                v = doc.get(key, '')
                if have_lang and v and v != '_' and v not in lang_keys:
                    miss['lang'].append('%s %s=%s' % (lid, key, v))
            for ln in doc.commands('BugSetup'):
                if len(ln.tokens) > 2:
                    b = ln.tokens[2][0]
                    if b and not os.path.isfile(os.path.join(P.bugs, b + '.vsc')):
                        miss['model'].append('%s BugSetup 未知单位 %s' % (lid, b))
            for ln in doc.commands('UnlockLevel'):
                if len(ln.tokens) > 1:
                    t = ln.tokens[1][0]
                    if not os.path.isfile(os.path.join(P.levels, t + '.vsc')):
                        miss['world'].append('%s 解锁不存在的关卡 %s' % (lid, t))

        total = sum(len(v) for v in miss.values())
        out.append('扫描完成：有 %d 处引用的文件没找到' % total)
        out.append('（仅供参考：改版可能删掉了某些资源，或用了别的命名，'
                   '不影响编辑和保存）')
        names = {'model': '模型未找到', 'anim': '动画未找到', 'sfx': '音效未找到',
                 'world': '关卡/世界引用未找到', 'lang': '语言键未找到',
                 'tex': '贴图未找到'}
        for k, lst in miss.items():
            if not lst:
                continue
            out.append('')
            out.append('== %s（%d）==' % (names[k], len(lst)))
            for x in lst[:60]:
                out.append('  ' + x)
            if len(lst) > 60:
                out.append('  … 还有 %d 条' % (len(lst) - 60))
        self.txt.delete('1.0', 'end')
        self.txt.insert('1.0', '\n'.join(out))
        self.status.ok('扫描完成：%d 处未找到（参考信息）' % total)
        self._last_report = '\n'.join(out)

    def export_report(self):
        txt = getattr(self, '_last_report', None)
        if not txt:
            self.check_refs()
            txt = getattr(self, '_last_report', '')
        from tkinter import filedialog
        p = filedialog.asksaveasfilename(defaultextension='.txt',
                                         initialfile='BugBits诊断报告.txt',
                                         filetypes=[('文本', '*.txt')])
        if not p:
            return
        with open(p, 'w', encoding='utf-8') as f:
            f.write('BugBits 完全修改器 诊断报告\n')
            f.write('生成时间：%s\n游戏目录：%s\n\n'
                    % (time.strftime('%Y-%m-%d %H:%M:%S'), self.paths.root))
            f.write(txt)
        self.status.ok('报告已导出')

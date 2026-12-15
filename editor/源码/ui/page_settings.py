# -*- coding: utf-8 -*-
"""设置页（v2.00）：主题 / 全屏 / 色盲 / 字号 / 界面皮肤 / 备份文件管理。"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from core import gamepaths
from core.snapshots import SnapshotStore
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, \
    FONT_UI_B, FONT_SM, FONT_H2

SCALES = ['90%', '100%', '110%', '120%', '130%', '140%', '150%']
DEFAULTS = dict(theme='dark', skin='flat', colorblind=False, fullscreen=False,
                font_scale=1.0, rainbow=True)


def human(n):
    n = float(n or 0)
    for u in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or u == 'GB':
            return ('%d %s' % (n, u)) if u == 'B' else ('%.1f %s' % (n, u))
        n /= 1024.0


class SettingsPage(Page):
    key = 'settings'

    def build(self):
        self.header()
        self.sf, body = self.scroll_body()

        st = gamepaths.load_settings()
        self.v_theme = tk.StringVar(value=st.get('theme', 'dark'))
        self.v_skin = tk.StringVar(value=st.get('skin', 'flat'))
        self.v_cb = tk.BooleanVar(value=bool(st.get('colorblind')))
        self.v_full = tk.BooleanVar(value=bool(st.get('fullscreen')))
        self.v_rainbow = tk.BooleanVar(value=bool(st.get('rainbow', True)))
        try:
            fs = float(st.get('font_scale', 1.0) or 1.0)
        except Exception:
            fs = 1.0
        pct = '%d%%' % int(round(fs * 100))
        self.v_scale = tk.StringVar(value=pct if pct in SCALES else '100%')

        # ------------------------------------------------ 外观
        c = kit.Card(body, '外观', '修改后点「保存并重启编辑器」即可看到效果')
        c.pack(fill='x')
        grid = tk.Frame(c.content, bg=PANEL)
        grid.pack(fill='x')

        def row(r, label):
            tk.Label(grid, text=label, bg=PANEL, fg=FG, font=FONT_UI,
                     anchor='w', width=10).grid(row=r, column=0, sticky='w',
                                                pady=6)
            box = tk.Frame(grid, bg=PANEL)
            box.grid(row=r, column=1, sticky='w')
            return box

        b = row(0, '主题颜色')
        for txt, val in (('深色（默认）', 'dark'), ('浅色', 'light')):
            tk.Radiobutton(b, text=txt, variable=self.v_theme, value=val,
                           bg=PANEL, fg=FG, selectcolor=PANEL2,
                           activebackground=PANEL, activeforeground=GOLD,
                           font=FONT_UI).pack(side='left', padx=(0, 14))

        b = row(1, '界面风格')
        for txt, val in (('简洁（默认）', 'flat'),
                         ('虫虫大作战原版 UI（原版素材）', 'game')):
            tk.Radiobutton(b, text=txt, variable=self.v_skin, value=val,
                           bg=PANEL, fg=FG, selectcolor=PANEL2,
                           activebackground=PANEL, activeforeground=GOLD,
                           font=FONT_UI).pack(side='left', padx=(0, 14))

        b = row(2, '标题特效')
        tk.Checkbutton(b, text='标题特效开关（页面彩虹流光 / 顶栏金色火焰）', variable=self.v_rainbow,
                       bg=PANEL, fg=FG, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=GOLD,
                       font=FONT_UI).pack(side='left')
        tk.Label(b, text='  页面标题（如「设置」）：彩虹流光 + 金色描边；顶栏「BugBits 完全编辑器」：金色流光 + 火焰描边',
                 bg=PANEL, fg=DIM, font=FONT_SM).pack(side='left', padx=(10, 0))

        b = row(3, '色盲模式')
        tk.Checkbutton(b, text='开启色盲友好配色', variable=self.v_cb,
                       bg=PANEL, fg=FG, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=GOLD,
                       font=FONT_UI).pack(side='left')
        tk.Label(c.content, text=(
            '色盲模式做了什么：改用对红绿色弱更易区分的 Okabe-Ito 调色板（蓝 / 橙 / '
            '紫 / 青），并把「成功 = 蓝色、错误 = 橙色」；'
            '关卡地图上每种关卡类型同时换成不同形状（圆 / 方 / 三角 / 菱形 / 十字 / '
            '六边形 / 小点），不单靠颜色区分。'),
            bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w', justify='left',
            wraplength=980).pack(fill='x', pady=(0, 4))

        b = row(4, '文字大小')
        ttk.Combobox(b, textvariable=self.v_scale, values=SCALES, width=8,
                     state='readonly').pack(side='left')
        tk.Label(b, text='  字号过大可能导致一些字看不见', bg=PANEL, fg=GOLD,
                 font=FONT_SM).pack(side='left', padx=(10, 0))
        tk.Label(c.content, text='调整的是整个编辑器的文字大小（界面、弹窗都会跟着变）。'
                                 '调得太大时按钮/输入框可能挤不下，属于正常现象。',
                 bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w',
                 justify='left').pack(fill='x', pady=(0, 4))

        b = row(5, '启动窗口')
        tk.Checkbutton(b, text='每次打开编辑器时铺满全屏', variable=self.v_full,
                       bg=PANEL, fg=FG, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=GOLD,
                       font=FONT_UI).pack(side='left')
        tk.Label(b, text='  也可以随时按 F11 全屏/还原', bg=PANEL, fg=DIM,
                 font=FONT_SM).pack(side='left', padx=(10, 0))

        # 颜色示例
        prev = tk.Frame(c.content, bg=PANEL)
        prev.pack(fill='x', pady=(6, 0))
        tk.Label(prev, text='预览：', bg=PANEL, fg=MUTED, font=FONT_SM).pack(side='left')
        for txt, col in (('成功 / 就绪', OK), ('错误 / 危险', ERR),
                         ('强调 / 标题', GOLD), ('普通文字', FG), ('次要文字', MUTED)):
            tk.Label(prev, text=txt, bg=PANEL, fg=col, font=FONT_UI).pack(
                side='left', padx=(10, 0))

        bf = tk.Frame(c.content, bg=PANEL)
        bf.pack(fill='x', pady=(12, 0))
        ttk.Button(bf, text='保存设置', style='Accent.TButton',
                   command=self.save).pack(side='left')
        ttk.Button(bf, text='保存并重启编辑器',
                   command=self.save_restart).pack(side='left', padx=8)
        ttk.Button(bf, text='恢复默认外观', command=self.reset).pack(side='left')
        tk.Label(bf, text='  主题 / 界面风格 / 色盲 / 字号 需要重启编辑器生效',
                 bg=PANEL, fg=DIM, font=FONT_SM).pack(side='left', padx=(10, 0))

        # ------------------------------------------------ 备份文件管理
        bc = kit.Card(body, '备份文件管理',
                      '统一查看 / 还原 / 删除 快照、时间戳备份、原版文件')
        bc.pack(fill='x', pady=(12, 0))
        self.lbl_bak = tk.Label(bc.content, text='', bg=PANEL, fg=FG,
                                font=FONT_UI, anchor='w', justify='left')
        self.lbl_bak.pack(fill='x')
        self.lbl_bak_path = tk.Label(bc.content, text='', bg=PANEL, fg=DIM,
                                     font=FONT_SM, anchor='w')
        self.lbl_bak_path.pack(fill='x', pady=(2, 6))
        bb = tk.Frame(bc.content, bg=PANEL)
        bb.pack(fill='x')
        ttk.Button(bb, text='打开备份文件管理…', style='Accent.TButton',
                   command=self.open_manager).pack(side='left')
        ttk.Button(bb, text='打开 _备份 文件夹', command=self.open_dir).pack(
            side='left', padx=8)
        ttk.Button(bb, text='刷新统计', command=self.refresh_counts).pack(side='left')
        self.refresh_counts()

    # ---------------------------------------------------------------- 备份统计
    def refresh_counts(self):
        try:
            snaps = SnapshotStore(self.backup).list()
            baks = self.backup.list_backups()
            origs = self.backup.list_originals()
        except Exception:
            snaps, baks, origs = [], [], []
        snap_sz = sum(x.get('size') or 0 for x in snaps)
        bak_sz = sum(os.path.getsize(p) for p in baks if os.path.isfile(p))
        orig_sz = sum(os.path.getsize(p) for p in origs if os.path.isfile(p))
        try:
            self.lbl_bak.configure(
                text='手动快照 %d 个（%s）   时间戳备份 %d 个（%s）   原版文件 %d 个（%s）'
                     % (len(snaps), human(snap_sz), len(baks), human(bak_sz),
                        len(origs), human(orig_sz)))
            self.lbl_bak_path.configure(
                text='备份目录：%s    合计 %s'
                     % (self.backup.backup_dir,
                        human(snap_sz + bak_sz + orig_sz)))
        except Exception:
            pass

    def open_manager(self):
        try:
            from ui import backup_manager
            backup_manager.open_manager(self, self.backup)
        except Exception as e:
            messagebox.showerror('备份管理', str(e))

    def open_dir(self):
        try:
            os.makedirs(self.backup.backup_dir, exist_ok=True)
            os.startfile(self.backup.backup_dir)
        except Exception as e:
            messagebox.showerror('打开目录', str(e))

    # ---------------------------------------------------------------- 保存
    def collect(self):
        st = gamepaths.load_settings()
        st['theme'] = self.v_theme.get()
        st['skin'] = self.v_skin.get()
        st['colorblind'] = bool(self.v_cb.get())
        st['fullscreen'] = bool(self.v_full.get())
        st['rainbow'] = bool(self.v_rainbow.get())
        try:
            st['font_scale'] = float(self.v_scale.get().rstrip('%')) / 100.0
        except Exception:
            st['font_scale'] = 1.0
        return st

    def save(self):
        try:
            gamepaths.save_settings(self.collect())
        except Exception as e:
            messagebox.showerror('保存失败', str(e))
            return
        self.status.ok('设置已保存（主题 / 皮肤 / 色盲 / 字号 重启后生效）')

    def save_restart(self):
        self.save()
        if messagebox.askyesno('重启编辑器', '设置已保存。\n现在重启编辑器让设置生效吗？'):
            try:
                self.app.restart_editor()
            except Exception as e:
                messagebox.showerror('重启失败', str(e))

    def reset(self):
        if not messagebox.askyesno('恢复默认外观', '把主题、界面风格、色盲、字号、全屏恢复默认？'):
            return
        st = gamepaths.load_settings()
        st.update(DEFAULTS)
        gamepaths.save_settings(st)
        self.v_theme.set('dark')
        self.v_skin.set('flat')
        self.v_cb.set(False)
        self.v_full.set(False)
        self.v_scale.set('100%')
        self.v_rainbow.set(True)
        self.status.ok('已恢复默认（重启后生效）')

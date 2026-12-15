# -*- coding: utf-8 -*-
"""总览页：游戏信息、主程序选择、数据规模、快捷操作。

注意：本页**不做任何完整性判定**。各种改版的单位数、关卡数、文件名都可能
不同，所以这里只如实显示目录里有多少东西，不标红、不报错、不拦截。
"""
import os
import time
import tkinter as tk
from tkinter import ttk

from app import Page
from core import gamepaths
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, ACCENT, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM


class DashboardPage(Page):
    def build(self):
        self.header()
        sf, body = self.scroll_body()
        self.body = body
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self):
        for w in self.body.winfo_children():
            w.destroy()
        P = self.paths
        if P is None:
            tk.Label(self.body, text='请点右上角「切换目录」选择游戏根目录。',
                     bg=BG, fg=MUTED, font=FONT_UI).pack(anchor='w', pady=20)
            return

        counts = self.count_files(P)
        stats = self.read_stats(P)

        row = tk.Frame(self.body, bg=BG)
        row.pack(fill='x')
        row.columnconfigure(0, weight=3)
        row.columnconfigure(1, weight=2, minsize=390)

        # ---------------- 左：游戏信息
        left = tk.Frame(row, bg=BG)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 12))

        c = kit.Card(left, '游戏信息', 'Void Engine · Alder Games 2010')
        g = c.content
        info = [
            ('安装目录', P.root, None),
            ('主程序', self.exe_info(P), 'switch'),
            ('脚本格式', '纯文本 .vsc（可安全编辑）', None),
            ('模型 / 贴图', '.v3d / .vtx（二进制，已解析）', None),
        ]
        for i, (k, v, extra) in enumerate(info):
            tk.Label(g, text=k, bg=PANEL, fg=MUTED, font=FONT_SM, width=11,
                     anchor='w').grid(row=i, column=0, sticky='w', pady=2)
            tk.Label(g, text=v, bg=PANEL, fg=FG, font=FONT_UI, anchor='w',
                     wraplength=600, justify='left').grid(row=i, column=1,
                                                          sticky='w', pady=2)
            if extra == 'switch':
                ttk.Button(g, text='换…', width=4,
                           command=self.app.choose_exe).grid(row=i, column=2,
                                                             sticky='w', padx=(8, 0))
        g.columnconfigure(2, weight=1)
        c.pack(fill='x')

        # 数据规模
        c2 = kit.Card(left, '数据规模', '按目录实际内容统计，不同改版数量会不一样')
        grid = tk.Frame(c2.content, bg=PANEL)
        grid.pack(fill='x')
        tiles = [
            ('单位', counts['bugs'], '种'),
            ('图鉴', counts['buginfos'], '条'),
            ('关卡', counts['levels'], '个'),
            ('世界', counts['worlds'], '张'),
            ('模型', counts['v3d'], '个'),
            ('贴图', counts['vtx'], '张'),
            ('音频', counts['audio'], '个'),
            ('文本键', stats.get('lang_keys', 0), '条'),
        ]
        for i, (name, val, unit) in enumerate(tiles):
            t = tk.Frame(grid, bg=PANEL2, padx=14, pady=10)
            t.grid(row=i // 4, column=i % 4, padx=4, pady=4, sticky='nsew')
            tk.Label(t, text=str(val), bg=PANEL2, fg=GOLD,
                     font=('SimHei', 18, 'bold')).pack(anchor='w')
            tk.Label(t, text='%s（%s）' % (name, unit), bg=PANEL2, fg=MUTED,
                     font=FONT_SM).pack(anchor='w')
        for i in range(4):
            grid.columnconfigure(i, weight=1)
        c2.pack(fill='x', pady=(12, 0))

        # ---------------- 右：状态
        right = tk.Frame(row, bg=BG)
        right.grid(row=0, column=1, sticky='nsew')

        c4 = kit.Card(right, '快捷操作')
        b = c4.content
        btns = [
            ('备份全部脚本', self.backup_all, 'TButton'),
            ('打开游戏目录', lambda: os.startfile(P.root), 'TButton'),
            ('打开备份目录', lambda: (os.makedirs(P.backup, exist_ok=True),
                                 os.startfile(P.backup)), 'TButton'),
            ('启动游戏', self.app.launch_game, 'Accent.TButton'),
            ('选择主程序', self.app.choose_exe, 'TButton'),
            ('刷新信息', self.refresh, 'TButton'),
        ]
        bf = tk.Frame(b, bg=PANEL)
        bf.pack(fill='x')
        for i, (t, cmd, st) in enumerate(btns):
            ttk.Button(bf, text=t, command=cmd, style=st).grid(
                row=i // 2, column=i % 2, sticky='ew', padx=3, pady=3)
        bf.columnconfigure(0, weight=1)
        bf.columnconfigure(1, weight=1)
        c4.pack(fill='x')

        # 最近备份
        c5 = kit.Card(right, '最近备份')
        lb = tk.Listbox(c5.content, bg=PANEL2, fg=MUTED, font=FONT_SM, height=6,
                        relief='flat', highlightthickness=0, bd=0)
        lb.pack(fill='x')
        for p in self.backup.list_backups()[:8]:
            lb.insert('end', '%s   %s' % (time.strftime('%m-%d %H:%M',
                                                        time.localtime(os.path.getmtime(p))),
                                          os.path.basename(p)))
        if lb.size() == 0:
            lb.insert('end', '（还没有备份）')
        c5.pack(fill='x', pady=(12, 0))

        # 兼容说明（不是检查，只是说明）
        c7 = kit.Card(right, '关于各种改版')
        txt = c7.content
        notes = [
            '不检查文件完整性和数量，任何改版都能直接打开。',
            '主程序不要求固定文件名：目录里有 .exe 就行，多个时你自己选。',
            '单位、关卡、世界、贴图的数量与名字都从目录里读，改版多了少了都正常。',
            '所有保存都会先把原文件备份到 _备份，随时可以还原。',
        ]
        for s in notes:
            line = tk.Frame(txt, bg=PANEL)
            line.pack(fill='x', pady=1)
            tk.Label(line, text='·', bg=PANEL, fg=ACCENT, font=FONT_UI).pack(side='left')
            tk.Label(line, text=s, bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w',
                     justify='left', wraplength=330).pack(side='left', padx=(6, 0))
        c7.pack(fill='x', pady=(12, 0))

        # 能力说明
        c6 = kit.Card(self.body, '这个编辑器能改什么')
        txt = c6.content
        items = [
            ('单位', '虫子的生命、伤害、射程、速度、体型、动画、音效、模型路径，可批量倍率'),
            ('图鉴', '商店价格、解锁顺位、冷却时间、名称/简介文本、按钮图片'),
            ('关卡', '关卡的初始虫、地图坐标、蜜露目标、剧本命令、解锁指引，可新建关卡'),
            ('世界', '地图的路径点与连线、出生点、道具、雾、相机、环境音效'),
            ('地形', '地表高度雕刻（抬升/压低/平整/平滑），顶点法线自动重算'),
            ('模型', 'v3d 预览与导出、整体缩放/旋转/平移、换贴图'),
            ('贴图', 'vtx 浏览、导出 PNG、导入替换（尺寸自动适配）'),
            ('音频', 'ogg 音乐/音效试听与替换'),
            ('文本', 'lang4.vln 全量编辑，新字自动生成字形写入字库（%s）' % self.cap_text(P)),
            ('存档', '解锁全部关卡/单位、改蜜露与胜场'),
        ]
        for k, v in items:
            line = tk.Frame(txt, bg=PANEL)
            line.pack(fill='x', pady=1)
            tk.Label(line, text=k, bg=PANEL, fg=ACCENT, font=FONT_UI_B, width=6,
                     anchor='w').pack(side='left')
            tk.Label(line, text=v, bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w',
                     justify='left').pack(side='left', fill='x', expand=True)
        c6.pack(fill='x', pady=(12, 0))

    # ------------------------------------------------------------------
    def cap_text(self, P):
        """字库还能再加多少个字（容量 - 已映射）。"""
        try:
            from core.font import FontSet
            fs = FontSet(P.root)
            cap = fs.capacity()[2]
            free = len(fs.free_slots())
            return '容量 %d 字，空闲 %d 格' % (cap, free)
        except Exception:
            return '容量未知'

    def count_files(self, P):
        def n(d, ext):
            try:
                return sum(1 for f in os.listdir(d) if f.lower().endswith(ext))
            except OSError:
                return 0

        def walk(d, ext):
            c = 0
            for dp, dn, fns in os.walk(d):
                c += sum(1 for f in fns if f.lower().endswith(ext))
            return c

        return dict(bugs=n(P.bugs, '.vsc'), buginfos=n(P.buginfos, '.vsc'),
                    levels=n(P.levels, '.vsc'), worlds=n(P.worlds_script, '.vsc'),
                    v3d=walk(P.models, '.v3d'), vtx=walk(P.textures, '.vtx'),
                    audio=walk(P.audio, '.ogg'))

    def read_stats(self, P):
        try:
            from core.lang import TextCodec, VlnFile
            codec = TextCodec(P.lang_chars)
            vln = VlnFile(P.lang_vln, codec)
            return dict(lang_keys=len(vln.pairs))
        except Exception:
            return {}

    def exe_info(self, P):
        e = P.exe
        if not e:
            return '未找到 .exe（可用「启动游戏」前先选目录）'
        try:
            mb = os.path.getsize(e) / 1048576.0
            t = time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(e)))
        except OSError:
            mb, t = 0.0, ''
        n = len(P.exes)
        s = '%s · %.1f MB · %s' % (os.path.basename(e), mb, t)
        if n > 1:
            s += '（%d 个 exe 可选）' % n
        return s

    def backup_all(self):
        P = self.paths
        n = 0
        for d in (P.bugs, P.buginfos, P.levels, P.worlds_script):
            if not os.path.isdir(d):
                continue
            for f in os.listdir(d):
                if f.lower().endswith('.vsc'):
                    p = os.path.join(d, f)
                    self.backup.ensure_original(p)
                    n += 1
        self.status.ok('已备份 %d 个脚本的原始版本到 _备份\\_orig' % n)
        self.refresh()

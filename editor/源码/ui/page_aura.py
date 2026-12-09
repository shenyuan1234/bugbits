# -*- coding: utf-8 -*-
"""光圈页：原版 4 风格 + 4 个自定义风格 + 单位分配。"""
import os
import struct
import tkinter as tk
from tkinter import colorchooser, messagebox, ttk

from app import Page
from core import aura, inline
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, \
    FONT_UI_B, FONT_SM

SLOT_LABEL = ['槽位1 原「野生黄蜂！」', '槽位2 原「大胡蜂攻击！」',
              '槽位3 原「炸弹！」', '槽位4 原「强大的敌人！」']
KEY_NAME = aura.KEY_NAME
VANILLA_NAME = {1: '原版1 棕', 2: '原版2 黄', 3: '原版3 橙', 4: '原版4 紫'}
CUSTOM_NAME = {i + 1: '自定%d' % (i + 1) for i in range(aura.NB)}


class AuraPage(Page):
    def build(self):
        self.header()
        self.exe = self._exe()
        sf, body = self.scroll_body()

        c0 = kit.Card(body, '主程序', '安装扩展后才能自定义风格')
        c0.pack(fill='x', pady=(0, 8))
        tk.Label(c0.content, text=self.exe or '未找到主程序', bg=PANEL, fg=MUTED,
                 font=FONT_SM, anchor='w').pack(fill='x')
        row = tk.Frame(c0.content, bg=PANEL)
        row.pack(fill='x', pady=(8, 0))
        ttk.Button(row, text='安装扩展', command=self.install).pack(side='left')
        ttk.Button(row, text='从备份还原', command=self.restore).pack(side='left', padx=8)
        self.lbl_state = tk.Label(row, text='', bg=PANEL, fg=MUTED, font=FONT_SM)
        self.lbl_state.pack(side='left', padx=10)

        # 原版 4 槽位
        c1 = kit.Card(body, '原版 4 个公告', '改单位名/文本/颜色')
        c1.pack(fill='x', pady=(0, 8))
        self.slots = []
        data = aura._read(self.exe) if self.exe else None
        for i in range(4):
            r = tk.Frame(c1.content, bg=PANEL)
            r.pack(fill='x', pady=2)
            tk.Label(r, text=SLOT_LABEL[i], bg=PANEL, fg=FG, font=FONT_SM,
                     width=24, anchor='w').pack(side='left')
            name = ''
            color = 0
            if data:
                o = aura._va2off(self.exe, aura.SLOTS[i][1])
                if o is not None:
                    name = data[o:o + aura.SLOTS[i][2]].split(b'\x00')[0].decode(
                        'latin-1', 'replace')
                oc = aura._va2off(self.exe, aura.SLOTS[i][4])
                if oc is not None:
                    color = struct.unpack_from('<I', data, oc + aura.COLOR_IMM_OFF)[0]
            v = tk.StringVar(value=name)
            tk.Entry(r, textvariable=v, bg=PANEL2, fg=FG, insertbackground=FG,
                     relief='flat', font=FONT_SM, width=16).pack(side='left', ipady=2)
            tv = tk.StringVar(value=inline.get_text(self.paths, aura.SLOTS[i][3]))
            tk.Entry(r, textvariable=tv, bg=PANEL2, fg=FG, insertbackground=FG,
                     relief='flat', font=FONT_SM, width=26).pack(side='left', padx=6, ipady=2)
            btn = tk.Button(r, text='  %06X  ' % color, bg='#%06x' % (color & 0xFFFFFF),
                            fg='#fff', relief='flat', font=FONT_SM)
            btn.pack(side='left', padx=4)
            btn.configure(command=lambda i=i, b=btn: self._pick(i, b, 'slot'))
            self.slots.append({'name': v, 'text': tv, 'btn': btn, 'color': color})

        # 自定义风格
        c2 = kit.Card(body, '自定义风格', '每个风格有自己的文本和颜色，可无限组合给单位')
        c2.pack(fill='x', pady=(0, 8))
        self.styles = []
        colors = aura.read_styles(self.exe) if self.exe else [0] * aura.NB
        for i in range(aura.NB):
            r = tk.Frame(c2.content, bg=PANEL)
            r.pack(fill='x', pady=2)
            tk.Label(r, text=CUSTOM_NAME[i + 1], bg=PANEL, fg=FG, font=FONT_SM,
                     width=8, anchor='w').pack(side='left')
            tv = tk.StringVar(value=inline.get_text(self.paths, KEY_NAME[i]))
            tk.Entry(r, textvariable=tv, bg=PANEL2, fg=FG, insertbackground=FG,
                     relief='flat', font=FONT_SM, width=26).pack(side='left', ipady=2)
            btn = tk.Button(r, text='  %06X  ' % colors[i],
                            bg='#%06x' % (colors[i] & 0xFFFFFF), fg='#fff',
                            relief='flat', font=FONT_SM)
            btn.pack(side='left', padx=6)
            btn.configure(command=lambda i=i, b=btn: self._pick(i, b, 'style'))
            self.styles.append({'text': tv, 'btn': btn, 'color': colors[i]})

        ttk.Button(c2.content, text='保存文本与颜色', command=self.save_styles,
                   style='Accent.TButton').pack(anchor='w', pady=(10, 0))

        # 单位分配
        c3 = kit.Card(body, '单位光圈分配', '选单位名 + 风格，然后写入')
        c3.pack(fill='x', pady=(0, 8))
        r = tk.Frame(c3.content, bg=PANEL)
        r.pack(fill='x')
        tk.Label(r, text='单位', bg=PANEL, fg=MUTED, font=FONT_SM).pack(side='left')
        self.v_unit = tk.StringVar()
        ttk.Combobox(r, textvariable=self.v_unit, width=18).pack(side='left', padx=4)
        tk.Label(r, text='风格', bg=PANEL, fg=MUTED, font=FONT_SM).pack(side='left', padx=(8, 0))
        self.v_style = tk.StringVar(value=CUSTOM_NAME[1])
        ttk.Combobox(r, textvariable=self.v_style, width=16, state='readonly',
                     values=[CUSTOM_NAME[i + 1] for i in range(aura.NB)]).pack(side='left', padx=4)
        ttk.Button(r, text='添加/更新', command=self.add_unit).pack(side='left', padx=6)
        ttk.Button(r, text='删除选中', command=self.del_unit).pack(side='left')

        tvf, tv = kit.make_tree(c3.content, [('n', '单位'), ('s', '风格')],
                                {'n': 220, 's': 200}, height=8)
        tvf.pack(fill='both', expand=True, pady=(6, 0))
        self.tree = tv
        self.units = []
        self._load_units()

        bf = tk.Frame(c3.content, bg=PANEL)
        bf.pack(fill='x', pady=(10, 0))
        ttk.Button(bf, text='写入光圈分配', command=self.apply_units,
                   style='Accent.TButton').pack(side='left')

        self._refresh_state()

    # ------------------------------------------------------------------
    def _exe(self):
        p = getattr(self.paths, 'exe', None)
        if p and os.path.isfile(p):
            return p
        from core import gamepaths
        exes = gamepaths.find_exes(self.paths.root)
        return exes[0] if exes else ''

    def _pick(self, idx, btn, kind):
        obj = self.slots[idx] if kind == 'slot' else self.styles[idx]
        rgb, hexs = colorchooser.askcolor(color='#%06x' % (obj['color'] & 0xFFFFFF))
        if not hexs:
            return
        obj['color'] = int(hexs[1:], 16)
        btn.configure(text='  %06X  ' % obj['color'], bg=hexs)

    def _refresh_state(self):
        ok = self.exe and aura.is_installed(self.exe)
        self.lbl_state.configure(text='扩展已安装 ✓' if ok else '扩展未安装',
                                 fg=OK if ok else GOLD)

    def install(self):
        if not self.exe:
            return
        if aura.is_installed(self.exe):
            miss = aura.styles_missing(self.exe)
            if not miss:
                messagebox.showinfo('已安装', '这个主程序已经装过扩展了，代码块完整。')
                return
            if not messagebox.askyesno(
                    '需要修复',
                    '扩展已安装，但风格 %s 的代码块缺失（用了会崩溃）。\n\n要修复吗？'
                    '（会先备份主程序）' % ', '.join(str(x) for x in miss)):
                return
        if not messagebox.askyesno('安装扩展', '会修改主程序（自动备份），继续？'):
            return
        try:
            aura.install_style_ext(self.exe, os.path.join(self.paths.root, '_backup', 'exe'))
        except Exception as e:
            messagebox.showerror('安装失败', str(e))
            return
        self._refresh_state()
        self.status.ok('扩展已安装')

    def restore(self):
        d = os.path.join(self.paths.root, '_backup', 'exe')
        if not os.path.isdir(d):
            messagebox.showinfo('没有备份', '还没有备份。')
            return
        cands = sorted(f for f in os.listdir(d) if f.startswith(os.path.basename(self.exe)))
        if not cands or not messagebox.askyesno('还原', '用最早的备份还原？\n' + cands[0]):
            return
        import shutil
        shutil.copy2(os.path.join(d, cands[0]), self.exe)
        self.status.ok('已还原 %s' % cands[0])
        self._refresh_state()

    def save_styles(self):
        if not self.exe:
            return
        colors = [s['color'] for s in self.styles]
        aura.write_styles(self.exe, colors, None)
        for i in range(aura.NB):
            text = self.styles[i]['text'].get()
            try:
                if inline.missing_chars(self.paths, text):
                    inline.add_glyphs(self.paths, text)
                inline.set_text(self.paths, self.backup, KEY_NAME[i], text)
            except Exception as e:
                messagebox.showerror('文本写入失败', str(e))
                return
        self.status.ok('自定义风格的文本与颜色已保存')

    def _load_units(self):
        try:
            self.units = aura.read_custom_units(self.exe) if self.exe else []
        except Exception:
            self.units = []
        self._render_units()

    def _render_units(self):
        self.tree.delete(*self.tree.get_children())
        for name, style in self.units:
            self.tree.insert('', 'end', values=[name, CUSTOM_NAME.get(style, '?')])

    def add_unit(self):
        name = self.v_unit.get().strip()
        if not name:
            return
        if len(name) > aura.NAME_SIZE - 1:
            messagebox.showerror('名字太长', '最多 %d 字符' % (aura.NAME_SIZE - 1))
            return
        style = next((k for k, v in CUSTOM_NAME.items() if v == self.v_style.get()), 1)
        self.units = [(n, s) for n, s in self.units if n != name]
        self.units.append((name, style))
        self._render_units()

    def del_unit(self):
        sel = self.tree.selection()
        if not sel:
            return
        idx = self.tree.index(sel[0])
        if 0 <= idx < len(self.units):
            self.units.pop(idx)
        self._render_units()

    def apply_units(self):
        if not self.exe:
            return
        # 写单位前先确保所有风格的代码块都在，否则用到就崩
        try:
            miss = aura.styles_missing(self.exe)
            if miss:
                aura.install_style_ext(
                    self.exe, os.path.join(self.paths.root, '_backup', 'exe'))
                self._refresh_state()
                self.status.ok('已补写风格 %s 的代码块'
                               % ', '.join(str(x) for x in miss))
        except Exception as e:
            messagebox.showerror('补写代码块失败', str(e))
            return
        try:
            aura.write_custom_units(self.exe, self.units,
                                    os.path.join(self.paths.root, '_backup', 'exe'))
        except Exception as e:
            messagebox.showerror('写入失败', str(e))
            return
        self.status.ok('已写入 %d 个单位' % len(self.units))

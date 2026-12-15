# -*- coding: utf-8 -*-
"""战斗属性页：给每个单位配置暴击 / 吸血 / 光环（写入 data/scripts/bug_extras.vsc）。

这份数据由 d3d9.dll（Hook 框架 v2.7+）在游戏启动时读取，
也可以按次修改后在游戏里输入 reload 立即生效。
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, GOLD, DIM, OK, ERR, FONT_UI, FONT_SM, FONT_UI_B

AURA_TYPES = {
    1: '① 治疗友军（每秒回血）',
    2: '② 友军伤害加成',
    3: '③ 友军受伤减免',
    4: '④ 伤害敌军（每秒灼烧）',
    5: '⑤ 削弱敌军伤害',
}
AURA_HEADER = """# 光环配置（每行一条，一个单位可以有多条，可叠加）
# 格式： <单位> <类型1-5> <半径> <数值> [%|flat]
#   1 = 每秒治疗友军        （flat: 每秒回 x 血）
#   2 = 友军伤害加成        （%: +x% ；flat: +x 伤害）
#   3 = 友军受伤减免        （%: -x% ；flat: -x 伤害）
#   4 = 每秒对敌军造成伤害  （flat: 每秒 x 伤害）
#   5 = 敌军伤害削弱        （%: -x% ；flat: -x 伤害）
# 半径单位 = 游戏世界单位（虫子体长 1~3，建议 4~12）

"""

COLS = [
    ('name', '单位类型', 170),
    ('crit', '暴击%', 70),
    ('critmult', '暴击倍率', 80),
    ('lifesteal', '吸血%', 70),
    ('aura', '光环数', 80),
]

HEADER = """# BugBits 单位战斗属性表
# 由「Bugbits 完全编辑器」生成，游戏内 d3d9.dll 在启动时读取
# 格式：类型名 key=value ...
#   crit      暴击概率 %
#   critmult  暴击倍率（>=1）
#   lifesteal 吸血 %（按造成伤害的比例治疗自己）
#   aura      光环伤害（预留）

"""


class CombatPage(Page):
    key = 'combat'
    title = '战斗属性'
    subtitle = '按单位类型配置暴击 / 吸血 / 光环，写入 data/scripts/bug_extras.vsc'

    # ---------------------------------------------------------------- 数据
    def _extras_path(self):
        return os.path.join(self.paths.root, 'data', 'scripts', 'bug_extras.vsc')

    def _bug_types(self):
        names = []
        try:
            for fn in sorted(os.listdir(self.paths.bugs)):
                if fn.lower().endswith('.vsc'):
                    names.append(os.path.splitext(fn)[0])
        except OSError:
            pass
        return names

    def _auras_path(self):
        return os.path.join(self.paths.root, 'data', 'scripts', 'bug_auras.vsc')

    def _read_auras(self):
        """返回 [[单位, 类型, 半径, 数值, '%'|'flat'], ...]"""
        out = []
        path = self._auras_path()
        if not os.path.exists(path):
            return out
        try:
            with open(path, encoding='utf-8', errors='replace') as f:
                for line in f:
                    line = line.strip()
                    if not line or line[0] in '#;':
                        continue
                    parts = line.split()
                    if len(parts) < 4:
                        continue
                    try:
                        typ = int(parts[1])
                        radius = float(parts[2])
                        value = float(parts[3])
                    except ValueError:
                        continue
                    mode = '%' if (len(parts) >= 5 and parts[4].startswith('%')) else 'flat'
                    out.append([parts[0], typ, radius, value, mode])
        except OSError:
            pass
        return out

    def _write_auras(self, rows):
        path = self._auras_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = [AURA_HEADER]
        for unit, typ, radius, value, mode in rows:
            lines.append('%-16s %d %-7g %-8g %s\n' % (unit, typ, radius, value, mode))
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.writelines(lines)
        return path

    def _read_extras(self):
        """返回 {类型名: [crit, critmult, lifesteal, aura]}"""
        data = {}
        path = self._extras_path()
        if not os.path.exists(path):
            return data
        try:
            with open(path, encoding='utf-8', errors='replace') as f:
                for line in f:
                    line = line.strip()
                    if not line or line[0] in '#;':
                        continue
                    parts = line.split()
                    name = parts[0]
                    vals = {'crit': 0.0, 'critmult': 2.0, 'lifesteal': 0.0, 'aura': 0.0}
                    for tok in parts[1:]:
                        if '=' not in tok:
                            continue
                        k, v = tok.split('=', 1)
                        k = k.strip().lower()
                        if k in vals:
                            try:
                                vals[k] = float(v)
                            except ValueError:
                                pass
                    data[name] = [vals['crit'], vals['critmult'],
                                  vals['lifesteal'], vals['aura']]
        except OSError:
            pass
        return data

    def _write_extras(self, data):
        path = self._extras_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = [HEADER]
        for name in sorted(data):
            crit, cm, ls, aura = data[name]
            if crit <= 0 and ls <= 0 and aura <= 0:
                continue
            lines.append('%s crit=%g critmult=%g lifesteal=%g aura=%g\n'
                         % (name, crit, cm, ls, aura))
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            f.writelines(lines)
        return path

    # ---------------------------------------------------------------- 界面
    def build(self):
        self.header()
        self.data = self._read_extras()
        self.types = self._bug_types()

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))

        # 左侧：表格
        left = tk.Frame(body, bg=BG)
        left.pack(side='left', fill='both', expand=True)

        style = ttk.Style()
        style.configure('Combat.Treeview', background=PANEL, fieldbackground=PANEL,
                        foreground=FG, rowheight=26, borderwidth=0)
        style.configure('Combat.Treeview.Heading', background=PANEL, foreground=GOLD)
        style.map('Combat.Treeview', background=[('selected', kit.SEL)],
                  foreground=[('selected', FG)])

        self.tree = ttk.Treeview(left, columns=[c[0] for c in COLS],
                                 show='headings', height=14, style='Combat.Treeview')
        for key, label, width in COLS:
            self.tree.heading(key, text=label)
            self.tree.column(key, width=width, anchor='center')
        self.tree.pack(fill='x')
        self.tree.bind('<<TreeviewSelect>>', self._on_select)

        # ---------- 光环编辑区 ----------
        acard = tk.Frame(left, bg=PANEL, height=280)
        acard.pack(fill='x', pady=(10, 0))
        acard.pack_propagate(False)
        head = tk.Frame(acard, bg=PANEL)
        head.pack(fill='x', padx=10, pady=(8, 2))
        tk.Label(head, text='光环（可叠加，一个单位可有多条）', bg=PANEL, fg=GOLD,
                 font=FONT_UI_B).pack(side='left')
        tk.Label(head, text='① 治疗 ② 增伤 ③ 减伤 ④ 灼烧 ⑤ 削弱',
                 bg=PANEL, fg=MUTED, font=FONT_SM).pack(side='left', padx=10)

        self.aura_rows = self._read_auras()
        acols = [('unit', '单位', 130), ('type', '类型', 190),
                 ('radius', '半径', 70), ('value', '数值', 70), ('mode', '方式', 60)]
        self.aura_tree = ttk.Treeview(acard, columns=[c[0] for c in acols],
                                      show='headings', height=5,
                                      style='Combat.Treeview')
        for key, label, width in acols:
            self.aura_tree.heading(key, text=label)
            self.aura_tree.column(key, width=width, anchor='center')
        self.aura_tree.pack(fill='both', expand=True, padx=10)

        abf = tk.Frame(acard, bg=PANEL)
        abf.pack(fill='x', padx=10, pady=6)
        ttk.Button(abf, text='添加光环', command=lambda: self._edit_aura(-1)).pack(side='left')
        ttk.Button(abf, text='修改', command=lambda: self._edit_aura(
            self.aura_tree.index(self.aura_tree.selection()[0])
            if self.aura_tree.selection() else -1)).pack(side='left', padx=6)
        ttk.Button(abf, text='删除', command=self._del_aura).pack(side='left')
        ttk.Button(abf, text='保存光环', command=self._save_auras,
                   style='Accent.TButton').pack(side='right')
        self._fill_aura_tree()

        # 右侧：编辑
        right = tk.Frame(body, bg=PANEL, width=300)
        right.pack(side='right', fill='y', padx=(16, 0))
        right.pack_propagate(False)

        tk.Label(right, text='编辑选中单位', bg=PANEL, fg=GOLD,
                 font=FONT_UI_B).pack(anchor='w', padx=16, pady=(14, 0))
        tk.Label(right, text='选中表格行后修改数值', bg=PANEL, fg=MUTED,
                 font=FONT_SM).pack(anchor='w', padx=16, pady=(2, 4))

        self.var_name = tk.StringVar()
        self.fields = {}
        rows = [('crit', '暴击概率 %'), ('critmult', '暴击倍率'),
                ('lifesteal', '吸血 %'), ('aura', '光环伤害')]
        for i, (k, label) in enumerate(rows):
            tk.Label(right, text=label, bg=PANEL, fg=MUTED, font=FONT_SM,
                     anchor='w').pack(fill='x', padx=16, pady=(8 if i == 0 else 2, 0))
            var = tk.StringVar()
            ent = tk.Entry(right, textvariable=var, bg=kit.INPUT_BG, fg=FG,
                           insertbackground=FG, relief='flat', font=FONT_UI)
            ent.pack(fill='x', padx=16, ipady=4)
            self.fields[k] = var

        tk.Label(right, text='单位类型', bg=PANEL, fg=MUTED, font=FONT_SM,
                 anchor='w').pack(fill='x', padx=16, pady=(12, 0))
        tk.Entry(right, textvariable=self.var_name, bg=kit.INPUT_BG, fg=FG,
                 insertbackground=FG, relief='flat', font=FONT_UI).pack(
            fill='x', padx=16, ipady=4)

        btns = tk.Frame(right, bg=PANEL)
        btns.pack(fill='x', padx=16, pady=14)
        ttk.Button(btns, text='应用到选中',
                   command=self._apply_selected).pack(fill='x', pady=2)
        ttk.Button(btns, text='新增单位',
                   command=self._add_row).pack(fill='x', pady=2)
        ttk.Button(btns, text='删除选中',
                   command=self._del_row).pack(fill='x', pady=2)
        ttk.Button(btns, text='全部归零', command=self._zero_all,
                   style='Gold.TButton').pack(fill='x', pady=(10, 2))
        ttk.Button(btns, text='保存到文件',
                   command=self._save).pack(fill='x', pady=2)
        ttk.Button(btns, text='重新载入',
                   command=self._reload).pack(fill='x', pady=2)

        tip = ('保存后在游戏里按 F4 输入 reload 即可生效，无需重启游戏。\n'
               '暴击/吸血由 d3d9.dll 的伤害钩子实现。')
        tk.Label(right, text=tip, bg=PANEL, fg=DIM,
                 font=FONT_SM, justify='left', wraplength=260).pack(
            fill='x', padx=16, pady=(0, 12))

        self._fill_tree()

    # ---------------------------------------------------------------- 光环
    def _fill_aura_tree(self):
        tv = getattr(self, 'aura_tree', None)
        if tv is None:
            return
        tv.delete(*tv.get_children())
        for i, (unit, typ, radius, value, mode) in enumerate(self.aura_rows):
            tv.insert('', 'end', iid=str(i), values=(
                unit, AURA_TYPES.get(typ, '?'), '%g' % radius, '%g' % value, mode))

    def _edit_aura(self, idx):
        import tkinter as tk2
        rows = self.aura_rows
        cur = rows[idx] if 0 <= idx < len(rows) else [self.types[0] if self.types else 'ant',
                                                     1, 8.0, 10.0, 'flat']
        dlg = tk2.Toplevel(self)
        dlg.title('光环设置')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        dlg.geometry('430x320')
        dlg.resizable(False, False)

        tk2.Label(dlg, text='单位', bg=BG, fg=FG).grid(row=0, column=0, padx=10, pady=8, sticky='e')
        v_unit = tk2.StringVar(value=cur[0])
        ttk.Combobox(dlg, textvariable=v_unit, values=self.types, width=24,
                     state='readonly').grid(row=0, column=1, sticky='w')

        tk2.Label(dlg, text='效果类型', bg=BG, fg=FG).grid(row=1, column=0, padx=10, pady=8, sticky='e')
        labels = ['%d %s' % (k, v) for k, v in sorted(AURA_TYPES.items())]
        v_type = tk2.StringVar(value=labels[max(0, cur[1] - 1)])
        ttk.Combobox(dlg, textvariable=v_type, values=labels, width=24,
                     state='readonly').grid(row=1, column=1, sticky='w')

        tk2.Label(dlg, text='半径', bg=BG, fg=FG).grid(row=2, column=0, padx=10, pady=8, sticky='e')
        v_rad = tk2.StringVar(value='%g' % cur[2])
        tk2.Entry(dlg, textvariable=v_rad, bg=PANEL2, fg=FG, width=12,
                  insertbackground=FG, relief='flat').grid(row=2, column=1, sticky='w', ipady=3)

        tk2.Label(dlg, text='数值', bg=BG, fg=FG).grid(row=3, column=0, padx=10, pady=8, sticky='e')
        v_val = tk2.StringVar(value='%g' % cur[3])
        tk2.Entry(dlg, textvariable=v_val, bg=PANEL2, fg=FG, width=12,
                  insertbackground=FG, relief='flat').grid(row=3, column=1, sticky='w', ipady=3)

        tk2.Label(dlg, text='方式', bg=BG, fg=FG).grid(row=4, column=0, padx=10, pady=8, sticky='e')
        v_mode = tk2.StringVar(value=cur[4])
        ttk.Combobox(dlg, textvariable=v_mode, values=['flat', '%'], width=10,
                     state='readonly').grid(row=4, column=1, sticky='w')

        tk2.Label(dlg, text='半径用游戏单位（虫子约 1~3，建议 4~12）；\n'
                            '“%”=百分比，“flat”=固定值',
                  bg=BG, fg=DIM, font=FONT_SM, justify='left').grid(
            row=5, column=0, columnspan=2, padx=10, pady=(4, 0), sticky='w')

        def ok():
            try:
                typ = int(v_type.get().split()[0])
                radius = float(v_rad.get())
                value = float(v_val.get())
            except ValueError:
                self.status.warn('数值格式不对')
                return
            if radius <= 0:
                self.status.warn('半径必须大于 0')
                return
            row = [v_unit.get().strip(), typ, radius, value, v_mode.get()]
            if 0 <= idx < len(rows):
                rows[idx] = row
            else:
                rows.append(row)
            dlg.destroy()
            self._fill_aura_tree()
            self.status.info('光环已修改（记得点「保存光环」）')

        bf = tk2.Frame(dlg, bg=BG)
        bf.grid(row=6, column=0, columnspan=2, pady=10)
        ttk.Button(bf, text='确定', command=ok, style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    def _del_aura(self):
        sel = self.aura_tree.selection()
        if not sel:
            return
        i = self.aura_tree.index(sel[0])
        if 0 <= i < len(self.aura_rows):
            self.aura_rows.pop(i)
            self._fill_aura_tree()
            self.status.info('已删除该光环（记得保存）')

    def _save_auras(self):
        try:
            path = self._write_auras(self.aura_rows)
        except OSError as exc:
            self.status.error('保存失败：%s' % exc)
            return
        self.status.ok('已保存 %d 条光环 → %s' % (len(self.aura_rows), os.path.basename(path)))

    # ---------------------------------------------------------------- 表格
    def _fill_tree(self):
        self.tree.delete(*self.tree.get_children())
        counts = {}
        for r in getattr(self, 'aura_rows', []):
            counts[r[0]] = counts.get(r[0], 0) + 1
        for name in self.types:
            vals = self.data.get(name, [0.0, 2.0, 0.0, 0.0])
            self.tree.insert('', 'end', iid=name, values=(
                name, '%g' % vals[0], '%g' % vals[1], '%g' % vals[2],
                counts.get(name, 0)))

    def _on_select(self, _evt=None):
        sel = self.tree.selection()
        if not sel:
            return
        name = sel[0]
        vals = self.data.get(name, [0.0, 2.0, 0.0, 0.0])
        self.var_name.set(name)
        for k, v in zip(('crit', 'critmult', 'lifesteal', 'aura'), vals):
            self.fields[k].set('%g' % v)

    def _current_name(self):
        sel = self.tree.selection()
        return sel[0] if sel else self.var_name.get().strip()

    def _apply_selected(self):
        name = self._current_name()
        if not name:
            self.status.warn('先选中一个单位')
            return
        try:
            vals = [float(self.fields[k].get() or 0) for k in
                    ('crit', 'critmult', 'lifesteal', 'aura')]
        except ValueError:
            self.status.warn('数值格式不对')
            return
        if vals[1] < 1.0:
            vals[1] = 1.0
        self.data[name] = vals
        self.types = self._bug_types()
        self._fill_tree()
        if name in self.tree.get_children():
            self.tree.selection_set(name)
        self.status.info('%s：暴击 %g%% x%g，吸血 %g%%' % (name, vals[0], vals[1], vals[2]))

    def _add_row(self):
        name = self.var_name.get().strip()
        if not name:
            self.status.warn('先填写单位类型名')
            return
        if name not in self.data:
            self.data[name] = [0.0, 2.0, 0.0, 0.0]
        if name not in self.types:
            self.types.append(name)
            self.types.sort()
        self._fill_tree()
        self.status.info('已添加 %s（记得保存）' % name)

    def _del_row(self):
        name = self._current_name()
        if not name:
            return
        self.data.pop(name, None)
        if name in self.types:
            self.types.remove(name)
        self._fill_tree()
        self.status.info('已移除 %s' % name)

    def _zero_all(self):
        """把所有单位的暴击/吸血归零，可选同时清空光环。"""
        r = messagebox.askyesnocancel(
            '全部归零',
            '把所有单位的暴击 / 吸血归零？\n\n'
            '「是」= 同时清空所有光环\n'
            '「否」= 只归零数值，保留光环\n'
            '「取消」= 什么都不做')
        if r is None:
            return
        for name in list(self.data):
            self.data[name] = [0.0, 2.0, 0.0, 0.0]
        cleared = 0
        if r:
            cleared = len(getattr(self, 'aura_rows', []))
            try:
                self.aura_rows.clear()
            except Exception:
                self.aura_rows = []
        self._fill_tree()
        self._fill_aura_tree()
        msg = '全部归零完成'
        if cleared:
            msg += '（清空了 %d 条光环）' % cleared
        self.status.info(msg + '，记得点「保存到文件」和「保存光环」')

    def _save(self):
        try:
            path = self._write_extras(self.data)
        except OSError as exc:
            self.status.error('保存失败：%s' % exc)
            return
        n = sum(1 for v in self.data.values() if v[0] or v[2] or v[3])
        self.status.ok('已保存 %d 个单位的属性 → %s' % (n, os.path.basename(path)))

    def _reload(self):
        self.data = self._read_extras()
        self.types = self._bug_types()
        self._fill_tree()
        self.status.info('已重新读取属性表')

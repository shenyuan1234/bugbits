# -*- coding: utf-8 -*-
"""单位页：30 种虫子的全部数值、动画、音效、模型路径。"""
import os
import re
import shutil
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from core import vscdoc, inline
from core import aura
AURA_STYLES = {1: '原版1 棕', 2: '原版2 黄', 3: '原版3 橙', 4: '原版4 紫'}
AURA_CUSTOM = {i + 1: '自定%d' % (i + 1) for i in range(aura.NB)}
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, \
    FONT_UI, FONT_UI_B, FONT_SM

# (key, 中文名, 类型, 提示)
GROUPS = [
    ('基本', [
        ('Model', '模型路径', 'text', 'Bugs/xxx'),
        ('ScaleFactor', '体型缩放', 'float', '1.0=原大'),
        ('Radius', '碰撞半径', 'float', ''),
        ('Mass', '质量', 'float', '影响推挤'),
        ('Material0', '材质', 'text', ''),
    ]),
    ('生命与攻击', [
        ('InitialHealth', '初始生命', 'float', ''),
        ('MeleeDamage', '近战伤害', 'float', ''),
        ('MeleeDistance', '近战距离', 'float', ''),
        ('AirDistance', '对空距离', 'float', '0=不能对空'),
        ('RangedDamage', '远程伤害', 'float', ''),
        ('RangedDistance', '远程射程', 'float', ''),
        ('RangedRange', '远程范围', 'float', ''),
        ('Reload', '装填时间', 'float', '秒'),
        ('HiveDamage', '对巢伤害', 'float', ''),
        ('SpecialDamage', '特殊伤害', 'float', ''),
    ]),
    ('攻击节奏', [
        ('AttackSpeed', '攻击速度', 'float', ''),
        ('AttackWaitMin', '攻击后摇最小', 'float', ''),
        ('AttackWaitMax', '攻击后摇最大', 'float', ''),
        ('AttackHitFrame', '命中帧', 'text', '空格分隔'),
        ('AnimRatio', '动画比例', 'float', ''),
        ('AnimBaseSpeed', '动画基准速度', 'float', ''),
    ]),
    ('移动与行为', [
        ('Speed', '移动速度', 'float', ''),
        ('Acceleration', '加速度', 'float', ''),
        ('DirectionFactor', '转向系数', 'float', '越大越灵活'),
        ('CanFly', '可飞行', 'bool', ''),
        ('CanGather', '可采集', 'bool', ''),
        ('WaveAmplitude', '飞行波动', 'float', ''),
    ]),
    ('动画', [
        ('AnimWalk', '行走', 'text', ''),
        ('AnimIdle', '待机', 'text', ''),
        ('AnimNormalAttack', '普通攻击', 'text', ''),
        ('AnimSpecialAttack', '特殊攻击', 'text', ''),
        ('AnimSpecialMove', '特殊移动', 'text', ''),
        ('AnimHurt', '受击', 'text', ''),
    ]),
    ('音效', [
        ('AttackSfx', '攻击音效', 'text', ''),
        ('AttackBSfx', '第二音效', 'text', ''),
        ('ProjectileSfx', '弹体音效', 'text', ''),
        ('AttackPitch', '音调', 'float', ''),
    ]),
    ('台词文本', [
        ('BaseText', '基础台词键', 'text', ''),
        ('WinText', '胜利台词键', 'text', ''),
    ]),
]

ALL_KEYS = [k for _, fs in GROUPS for (k, _, _, _) in fs]


class BugsPage(Page):
    def build(self):
        self.header()
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        tk.Label(bar, text='搜索', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left')
        self.q = tk.StringVar()
        e = tk.Entry(bar, textvariable=self.q, bg=PANEL2, fg=FG, insertbackground=FG,
                     relief='flat', width=16, font=FONT_UI)
        e.pack(side='left', padx=6, ipady=4)
        self.q.trace_add('write', lambda *a: self.fill_list())
        ttk.Button(bar, text='批量倍率', command=self.batch_multiply,
                   style='Gold.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='全部保存', command=self.save_all).pack(side='right', padx=3)
        ttk.Button(bar, text='还原本篇', command=self.restore_current).pack(
            side='right', padx=3)
        ttk.Button(bar, text='去文件中编辑', command=self.open_in_editor).pack(
            side='right', padx=3)
        ttk.Button(bar, text='保存本篇', command=self.save_current,
                   style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='新建单位', command=self.new_unit,
                   style='Gold.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='删除单位', command=self.delete_unit).pack(
            side='right', padx=3)
        ttk.Button(bar, text='复制特殊攻击', command=self.copy_special).pack(
            side='right', padx=3)

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))

        left = tk.Frame(body, bg=PANEL, width=258)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        tk.Label(left, text='单位列表', bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=10, pady=(8, 4))
        self.lst = tk.Listbox(left, bg=PANEL, fg=FG, font=FONT_UI, relief='flat',
                              highlightthickness=0, bd=0, width=26,
                              selectbackground=kit.SEL, selectforeground=GOLD,
                              activestyle='none')
        self.lst.pack(fill='both', expand=True, padx=4, pady=4)
        self.lst.bind('<<ListboxSelect>>', lambda e: self.on_pick())

        self.right = tk.Frame(body, bg=BG)
        self.right.pack(side='left', fill='both', expand=True, padx=(12, 0))
        self.sf = kit.ScrollFrame(self.right, bg=BG)
        self.sf.pack(fill='both', expand=True)
        self.holder = tk.Frame(self.sf.inner, bg=BG)
        self.holder.pack(fill='both', expand=True, padx=2, pady=2)

        self.docs = {}
        self.dirty = set()
        self.ids = []
        self.cur = None
        self.fields = {}
        self.titles = {}
        self._view = []
        self.load_all()

    # ------------------------------------------------------------------
    def load_all(self):
        P = self.paths
        self.ids = sorted(os.path.splitext(f)[0] for f in os.listdir(P.bugs)
                          if f.lower().endswith('.vsc'))
        self.titles = common.bug_titles(P, self.ids)
        self.docs = {}
        for bid in self.ids:
            p = os.path.join(P.bugs, bid + '.vsc')
            self.docs[bid] = vscdoc.VscDoc.load(p)
        self.dirty = set()
        self.fields = {}
        self.cur = None
        self.fill_list()

    def fill_list(self):
        q = self.q.get().strip().lower()
        self.lst.delete(0, 'end')
        self._view = []
        for bid in self.ids:
            title = self.titles.get(bid, bid)
            if q and q not in bid.lower() and q not in title.lower():
                continue
            mark = '*' if bid in self.dirty else ''
            text = '%s · %s%s' % (title, bid, mark)
            if len(text) > 26:
                text = text[:25] + '…'
            self.lst.insert('end', text)
            self._view.append(bid)
        if self._view:
            idx = self._view.index(self.cur) if self.cur in self._view else 0
            self.lst.selection_clear(0, 'end')
            self.lst.selection_set(idx)
            self.lst.activate(idx)
            self.lst.see(idx)
            if not self.fields:
                self.show(self._view[idx])
        else:
            self.clear_right()

    def clear_right(self):
        for w in self.holder.winfo_children():
            w.destroy()
        self.fields = {}

    def on_pick(self):
        sel = self.lst.curselection()
        if not sel:
            return
        self.show(self._view[sel[0]])

    def show(self, bid):
        if bid == self.cur and self.fields:
            return
        self.cur = bid
        self.clear_right()
        doc = self.docs[bid]
        title = self.titles.get(bid, bid)

        head = tk.Frame(self.holder, bg=BG)
        head.pack(fill='x', pady=(0, 8))
        tk.Label(head, text=title, bg=BG, fg=FG,
                 font=('SimHei', 17, 'bold')).pack(side='left')
        tk.Label(head, text=bid + '.vsc', bg=BG, fg=DIM, font=FONT_SM).pack(
            side='left', padx=(10, 0), pady=(6, 0))
        desc = common.lang_text(self.paths, doc.get('BaseText', ''), '')
        if desc:
            tk.Label(head, text='“%s”' % common.pretty(desc, 40), bg=BG, fg=MUTED,
                     font=FONT_SM).pack(side='left', padx=(16, 0), pady=(6, 0))

        cols = tk.Frame(self.holder, bg=BG)
        cols.pack(fill='both', expand=True)
        cols.columnconfigure(0, weight=1, uniform='c')
        cols.columnconfigure(1, weight=1, uniform='c')
        order = [0, 3, 5, 1, 2, 4, 6]
        for i, gi in enumerate(order):
            if gi >= len(GROUPS):
                continue
            name, fields = GROUPS[gi]
            card = kit.Card(cols, name)
            card.grid(row=i // 2, column=i % 2, sticky='new',
                      padx=(0, 6) if i % 2 == 0 else (6, 0), pady=5)
            form = kit.Form(card.content, label_width=11)
            for (k, label, kind, hint) in fields:
                f = form.add(k, label, kind=kind, hint=hint, width=15)
                f.set(doc.get(k, ''))
                self.fields[k] = f
            if name == '台词文本':
                tk.Label(card.content, text='直接改文本（回车/失焦生效；单位名来自 buginfos）',
                         bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w',
                         wraplength=360, justify='left').pack(fill='x', pady=(2, 0))
                rows = [('NameText', '单位名'), ('BaseText', '基础台词'),
                        ('WinText', '胜利台词')]
                if not hasattr(self, '_row_keys'):
                    self._row_keys = {}
                if not hasattr(self, '_row_key_labels'):
                    self._row_key_labels = {}
                for k, lab in rows:
                    lk = (self._lang_key(doc, k) or '').strip()
                    self._row_keys[k] = lk
                    row = tk.Frame(card.content, bg=PANEL)
                    row.pack(fill='x', pady=1)
                    tk.Label(row, text=lab, bg=PANEL, fg=MUTED, font=FONT_SM,
                             width=6, anchor='w').pack(side='left')
                    sv = tk.StringVar(value=common.lang_text(self.paths, lk, ''))
                    ent = tk.Entry(row, textvariable=sv, bg=PANEL2, fg=FG,
                                   insertbackground=FG, relief='flat', font=FONT_SM)
                    ent.pack(side='left', fill='x', expand=True, ipady=2)
                    ent.bind('<Return>',
                             lambda e, ff=k, vv=sv: self._commit_row_text(ff, vv))
                    kl = tk.Label(row, text=(lk or '（无键）'), bg=PANEL, fg=DIM,
                                  font=FONT_SM)
                    kl.pack(side='left', padx=(6, 2))
                    self._row_key_labels[k] = kl
                    ttk.Button(row, text='＋台词键', width=8,
                               command=lambda ff=k, vv=sv: self._new_row_key(ff, vv)
                               ).pack(side='left', padx=(2, 0))
                tk.Frame(card.content, bg=PANEL, height=6).pack(fill='x')
                arow = tk.Frame(card.content, bg=PANEL)
                arow.pack(fill='x', pady=(2, 0))
                tk.Label(arow, text='出场光圈', bg=PANEL, fg=MUTED, font=FONT_SM,
                         width=6, anchor='w').pack(side='left')
                self.v_aura = tk.StringVar(value=self._aura_value(bid))
                cbx = ttk.Combobox(arow, textvariable=self.v_aura, width=18,
                                   state='readonly',
                                   values=['无'] + list(AURA_STYLES.values()) + list(AURA_CUSTOM.values()))
                cbx.pack(side='left')
                cbx.bind('<<ComboboxSelected>>',
                         lambda e: self._set_aura(bid))
                self.lbl_aura = tk.Label(arow, text='', bg=PANEL, fg=DIM,
                                         font=FONT_SM)
                self.lbl_aura.pack(side='left', padx=8)

        warns = self.check_unit(doc)
        if warns:
            box = tk.Frame(self.holder, bg='#3a1d22', padx=10, pady=6)
            box.pack(fill='x', pady=(8, 0))
            for w in warns:
                tk.Label(box, text='! ' + w, bg='#3a1d22', fg='#ffb3ba',
                         font=FONT_SM, anchor='w').pack(fill='x')

    def check_unit(self, doc):
        out = []
        for k in ('Speed', 'InitialHealth'):
            try:
                if float(doc.get(k, '0')) <= 0:
                    out.append('%s 为 0 或负数，虫子会站桩/立刻死亡' % k)
            except ValueError:
                out.append('%s 不是数字' % k)
        model = doc.get('Model', '')
        if model and not os.path.isfile(os.path.join(self.paths.models, model + '.v3d')):
            out.append('模型文件缺失：%s' % model)
        for k in ('AttackSfx', 'AttackBSfx', 'ProjectileSfx'):
            v = doc.get(k, '')
            if v and not os.path.isfile(os.path.join(self.paths.audio, v + '.ogg')):
                out.append('音效缺失：%s' % v)
        return out

    # ------------------------------------------------------------------
    def collect(self):
        return {k: f.get().strip() for k, f in self.fields.items()}

    def apply_to_doc(self):
        if not self.cur:
            return 0
        doc = self.docs[self.cur]
        n = common.apply_values(doc, self.collect())
        if n:
            self.dirty.add(self.cur)
        return n

    def save_current(self):
        if not self.cur:
            return
        n = self.apply_to_doc()
        if not n:
            self.status.info('没有改动')
            return
        try:
            self.backup.write(self.docs[self.cur].path, self.docs[self.cur].to_bytes())
        except Exception as e:
            self.status.error('保存失败：%s' % e)
            return
        self.dirty.discard(self.cur)
        common.clear_lang_cache()
        self.fill_list()
        self.status.ok('%s 已保存（%d 个字段）' % (self.cur, n))

    def save_all(self):
        self.apply_to_doc()
        total = 0
        for bid in list(self.dirty):
            try:
                self.backup.write(self.docs[bid].path, self.docs[bid].to_bytes())
                total += 1
            except Exception as e:
                self.status.error('%s 保存失败：%s' % (bid, e))
        self.dirty.clear()
        common.clear_lang_cache()
        self.fill_list()
        if total:
            self.status.ok('已保存 %d 个单位文件' % total)
        else:
            self.status.info('没有需要保存的改动')

    def restore_current(self):
        if not self.cur:
            return
        p = os.path.join(self.paths.bugs, self.cur + '.vsc')
        if not self.backup.has_original(p):
            messagebox.showinfo('没有原版', '这个文件还没有备份过原始版本。')
            return
        if not messagebox.askyesno('还原', '把 %s 还原成原始版本？' % self.cur):
            return
        self.backup.restore_original(p)
        self.docs[self.cur] = vscdoc.VscDoc.load(p)
        self.dirty.discard(self.cur)
        self.fields = {}
        self.show(self.cur)
        self.fill_list()
        self.status.ok('%s 已还原' % self.cur)

    # ------------------------------------------------------------------ 出场光圈
    def _aura_exe(self):
        p = getattr(self.paths, 'exe', None)
        if p and os.path.isfile(p):
            return p
        from core import gamepaths
        exes = gamepaths.find_exes(self.paths.root)
        return exes[0] if exes else ''

    def _aura_value(self, bid):
        exe = self._aura_exe()
        if not exe:
            return '无'
        try:
            for name, style in aura.read_custom_units(exe):
                if name == bid:
                    return AURA_CUSTOM.get(style, '无')
        except Exception:
            pass
        try:
            for name, style in aura.read_entries(exe):
                if name == bid:
                    return AURA_STYLES.get(style, '无')
        except Exception:
            pass
        return '无'

    def _set_aura(self, bid):
        exe = self._aura_exe()
        if not exe:
            return
        if not aura.is_installed(exe):
            messagebox.showinfo('先安装扩展',
                                '主程序还没安装光圈扩展，\n请先到「光圈」页点「安装扩展」。')
            self.v_aura.set('无')
            return
        want = self.v_aura.get()
        vstyle = next((k for k, v in AURA_STYLES.items() if v == want), 0)
        cstyle = next((k for k, v in AURA_CUSTOM.items() if v == want), 0)
        bak = os.path.join(self.paths.root, '_backup', 'exe')
        try:
            # 先从两个表里都移除
            old_v = [e for e in aura.read_entries(exe) if e[0] != bid]
            old_c = [e for e in aura.read_custom_units(exe) if e[0] != bid]
            if cstyle:
                old_c.append((bid, cstyle))
            elif vstyle:
                old_v.append((bid, vstyle))
            aura.write_entries(exe, old_v, bak)
            if aura.is_installed(exe):
                aura.write_custom_units(exe, old_c, bak)
        except Exception as e:
            messagebox.showerror('写入失败', str(e))
            return
        if style:
            self.status.ok('%s 的出场光圈已设为「%s」' % (bid, want))
        else:
            self.status.ok('%s 已取消出场光圈' % bid)

    # ------------------------------------------------------------------ 内联文本
    def _buginfo(self, bid):
        p = os.path.join(self.paths.buginfos, bid + '.vsc')
        if not os.path.isfile(p):
            return None
        try:
            return vscdoc.VscDoc.load(p)
        except Exception:
            return None

    def _lang_key(self, doc, field):
        if field == 'NameText':
            bi = self._buginfo(self.cur or '')
            return bi.get('NameText', '') if bi else ''
        return doc.get(field, '')


    PREFIX = {'NameText': 'BUGNAME',
              'BaseText': 'BUGCHAT_BASE', 'WinText': 'BUGCHAT_WIN'}

    def _make_lang_key(self, base, page_tag):
        pre = self.PREFIX.get(base, 'BUG_%s' % (base or 'TXT').upper())
        who = (self.cur or page_tag).upper().replace('-', '_')
        n = 1
        while True:
            k = '%s_%s_%d' % (pre, who, n)
            if not inline.get_text(self.paths, k) and not inline.key_exists(self.paths, k):
                return k
            n += 1

    def open_in_editor(self):
        """用系统默认程序打开当前单位的 bug 脚本。"""
        if not self.cur:
            return
        p = os.path.join(self.paths.bugs, self.cur + '.vsc')
        if not os.path.isfile(p):
            self.status.error('文件不存在：%s' % p)
            return
        try:
            os.startfile(p)
            self.status.info('已打开：%s' % os.path.basename(p))
        except Exception as e:
            self.status.error('打开失败：%s' % e)

    def _commit_inline(self, field, var, key):
        """就地修改文本键内容（不存在则新建这个键）。"""
        text = var.get()
        old = inline.get_text(self.paths, key) if key else ''
        if text == old:
            return
        if not key:
            key = self._lang_key(self.docs[self.cur], field)
        if not key:
            # 没有键就自动建一个，并写回单位文件
            key = self._make_lang_key(field, 'BUG')
            doc = self.docs[self.cur]
            if field == 'NameText':
                bi = self._buginfo(self.cur)
                if bi is not None:
                    bi.set('NameText', key)
                    self.backup.write(bi.path, bi.to_bytes())
            else:
                doc.set(field, key)
                self.backup.write(doc.path, doc.to_bytes())
        if not messagebox.askyesno('确认修改',
                                   '把文本键 %s 的内容改成：\n\n%s\n\n继续？' % (key, text)):
            var.set(old)
            return
        miss = inline.missing_chars(self.paths, text)
        if miss:
            if not messagebox.askyesno('需要补充字形',
                                       '这些字不在字库里：%s\n要渲染进去吗？' % ''.join(miss)):
                var.set(old)
                return
            try:
                inline.add_glyphs(self.paths, text)
            except Exception as e:
                messagebox.showerror('补充字形失败', str(e))
                var.set(old)
                return
        try:
            inline.set_text(self.paths, self.backup, key, text)
        except Exception as e:
            messagebox.showerror('写入失败', str(e))
            var.set(old)
            return
        var.set(text)
        # 立刻刷新标题与列表，避免看起来“没改成功”
        try:
            from ui import common as _c
            _c.clear_lang_cache()
        except Exception:
            pass
        try:
            self.titles = common.bug_titles(self.paths, self.ids)
            self.fill_list()
        except Exception:
            pass
        self.status.ok('%s 已更新（%s → %s）' % (field, key, text))

    # ---------------------------------------------------------------- 台词键（固定式）
    def _row_key(self, field):
        """当前字段正在使用的台词键（固定式：新建后一直用它）"""
        return (getattr(self, '_row_keys', {}).get(field) or '').strip()

    def _set_row_key_label(self, field):
        lbl = getattr(self, '_row_key_labels', {}).get(field)
        if lbl is not None:
            k = self._row_key(field)
            try:
                lbl.configure(text=(k or '（无键）'))
            except Exception:
                pass

    def _bind_field_key(self, field, key):
        """把字段（buginfos 的 NameText 或 bugs 的 BaseText/WinText）指向 key"""
        if field == 'NameText':
            bi = self._buginfo(self.cur or '')
            if bi is None:
                raise ValueError('这个单位没有 buginfos 条目，无法设置显示名键')
            bi.set('NameText', key)
            self.backup.write(bi.path, bi.to_bytes())
        else:
            doc = self.docs.get(self.cur)
            if doc is None:
                raise ValueError('单位脚本未加载')
            doc.set(field, key)
            self.backup.write(doc.path, doc.to_bytes())
            self.dirty.discard(self.cur)
        if hasattr(self, 'fields') and field in self.fields:
            self.fields[field].set(key)

    def _new_row_key(self, field, var):
        """新建一个台词键，之后该字段的文本都写进它，直到再新建下一个"""
        if not self.cur:
            messagebox.showinfo('先选单位', '先选一个单位。')
            return
        key = self._make_lang_key(field, 'BUG')
        try:
            inline.set_text(self.paths, self.backup, key, '*')
        except Exception as e:
            messagebox.showerror('新建台词键失败', str(e))
            return
        try:
            self._bind_field_key(field, key)
        except Exception as e:
            messagebox.showerror('绑定到字段失败', str(e))
            return
        self._row_keys[field] = key
        self._set_row_key_label(field)
        var.set('')
        try:
            common.clear_lang_cache()
        except Exception:
            pass
        self.status.ok('已新建台词键 %s —— 之后「%s」的文本都会写进它'
                       % (key, field))

    def _commit_row_text(self, field, var):
        """把输入框里的文本写进"当前台词键"（不新建键）"""
        if not self.cur:
            return
        key = self._row_key(field)
        if not key:
            self._new_row_key(field, var)
            key = self._row_key(field)
            if not key:
                return
        text = var.get()
        old = inline.get_text(self.paths, key)
        if text == old:
            return
        if not messagebox.askyesno(
                '确认修改',
                '台词键：%s\n\n原文：%s\n新文：%s\n\n继续？'
                % (key, (old[:30] + '…') if len(old) > 30 else old,
                   (text[:30] + '…') if len(text) > 30 else text)):
            var.set(old)
            return
        miss = inline.missing_chars(self.paths, text)
        if miss:
            if not messagebox.askyesno(
                    '需要补充字形',
                    '这些字不在字库里：%s\n要渲染进去吗？' % ''.join(miss)):
                var.set(old)
                return
            try:
                inline.add_glyphs(self.paths, text)
            except Exception as e:
                messagebox.showerror('补充字形失败', str(e))
                var.set(old)
                return
        try:
            inline.set_text(self.paths, self.backup, key, text)
        except Exception as e:
            messagebox.showerror('写入失败', str(e))
            var.set(old)
            return
        var.set(text)
        try:
            common.clear_lang_cache()
            self.titles = common.bug_titles(self.paths, self.ids)
            self.fill_list()
        except Exception:
            pass
        self.status.ok('%s 已写入 %s' % (field, key))

    def _add_dialog_text(self, row, field, key_var):
        """在台词键后面加一个“文本”输入框，按回车直接把文本写进这个键。"""
        tk.Label(row, text='文本', bg=PANEL, fg=MUTED, font=FONT_SM,
                 width=4, anchor='e').pack(side='left', padx=(8, 2))
        tv = tk.StringVar(value=inline.get_text(self.paths, key_var.get().strip()))
        ent = tk.Entry(row, textvariable=tv, bg=PANEL2, fg=GOLD,
                       insertbackground=FG, relief='flat', font=FONT_SM, width=30)
        ent.pack(side='left', fill='x', expand=True, ipady=2)

        def commit(_e=None):
            key = key_var.get().strip()
            if not key:
                messagebox.showinfo('先填文本键', '这个字段还没有文本键，请先填键名。')
                return
            txt = tv.get()
            if txt == inline.get_text(self.paths, key):
                return
            if not messagebox.askyesno('确认修改台词',
                                       '把文本键 %s 的内容改成：\n\n%s\n\n继续？' % (key, txt)):
                tv.set(inline.get_text(self.paths, key))
                return
            miss = inline.missing_chars(self.paths, txt)
            if miss:
                if not messagebox.askyesno('需要补充字形',
                                           '这些字不在字库里：%s\n要渲染进去吗？' % ''.join(miss)):
                    tv.set(inline.get_text(self.paths, key))
                    return
                try:
                    inline.add_glyphs(self.paths, txt)
                except Exception as e:
                    messagebox.showerror('补充字形失败', str(e))
                    tv.set(inline.get_text(self.paths, key))
                    return
            try:
                inline.set_text(self.paths, self.backup, key, txt)
            except Exception as e:
                messagebox.showerror('写入失败', str(e))
                return
            self.status.ok('%s 的台词已更新' % field)

        ent.bind('<Return>', commit)
        ent.bind('<FocusOut>', lambda e: None)

    def _commit_text(self, field, var, page_tag):
        """输入框修改 -> 确认 -> 新建文本键 -> 写文本 -> 应用到字段 -> 保存。"""
        text = var.get()
        doc = self.docs.get(self.cur)
        if not doc:
            return
        old_key = doc.get(field, '') if field != 'NameText' else (lambda b: b.get('NameText', '') if b else '')(self._buginfo(self.cur))
        old_key = (old_key or '').strip()
        old_text = inline.get_text(self.paths, old_key)
        if text == old_text:
            return
        if field == 'NameText' and not old_key:
            new_key = 'BUGNAME_' + (self.cur or '').upper()
        else:
            new_key = self._make_lang_key(field, page_tag)
        if not messagebox.askyesno(
                '确认修改文本',
                '字段：%s\n新文本：%s\n\n'
                '将新建文本键  %s\n并把该字段指向这个新键（原键 %s 保留不动）。\n\n继续？'
                % (field, (text[:40] + '…') if len(text) > 40 else text,
                   new_key, old_key or '(空)')):
            var.set(old_text)
            return
        miss = inline.missing_chars(self.paths, text)
        if miss:
            if not messagebox.askyesno(
                    '需要补充字形',
                    '这些字不在游戏字库里：%s\n\n要把它们渲染进字库吗？\n（会自动备份字库，槽位不够会失败）'
                    % ''.join(miss)):
                var.set(old_text)
                return
            try:
                inline.add_glyphs(self.paths, text)
            except Exception as e:
                messagebox.showerror('补充字形失败', str(e))
                var.set(old_text)
                return
        try:
            inline.set_text(self.paths, self.backup, new_key, text)
        except ValueError as e:
            messagebox.showerror('写入失败', str(e))
            var.set(old_text)
            return
        if field == 'NameText':
            bi = self._buginfo(self.cur)
            if bi is None:
                messagebox.showerror('缺少商店条目',
                                     '这个单位没有 buginfos 条目，无法改成显示名。')
                var.set(old_text)
                return
            bi.set('NameText', new_key)
            self.backup.write(bi.path, bi.to_bytes())
        else:
            doc.set(field, new_key)
            self.dirty.add(self.cur)
        if hasattr(self, 'fields') and field in self.fields:
            self.fields[field].set(new_key)
        try:
            if field == 'NameText':
                pass          # 已经写进 buginfos
            else:
                self.backup.write(doc.path, doc.to_bytes())
                self.dirty.discard(self.cur)
        except Exception as e:
            messagebox.showerror('保存失败', str(e))
            return
        self.titles = common.bug_titles(self.paths, self.ids)
        self.fill_list()
        self.show(self.cur)
        self.status.ok('已新建 %s 并应用' % new_key)

    def _save_lang(self, key, var):
        if not key:
            return
        text = var.get()
        try:
            inline.set_text(self.paths, self.backup, key, text)
        except ValueError as e:
            self.status.error('%s：%s' % (key, e))
            return
        self.status.ok('%s 已更新' % key)
        self.titles = common.bug_titles(self.paths, self.ids)
        self.fill_list()

    # ------------------------------------------------------------------ 删除单位
    def delete_unit(self):
        if not self.cur:
            messagebox.showinfo('先选单位', '先在左边选一个单位。')
            return
        if not messagebox.askyesno(
                '删除单位',
                '要删除单位 %s 吗？\n\n'
                '会删除 bugs/%s.vsc 和 buginfos/%s.vsc，\n'
                '文件先备份到 _backup\\deleted\\。' % (self.cur, self.cur, self.cur)):
            return
        P = self.paths
        targets = [os.path.join(P.bugs, self.cur + '.vsc'),
                   os.path.join(P.buginfos, self.cur + '.vsc')]
        done = []
        for p in targets:
            if os.path.isfile(p):
                self._backup_deleted(p)
                try:
                    os.remove(p)
                    done.append(os.path.basename(p))
                except OSError as e:
                    self.status.error('删除失败：%s' % e)
                    return
        self.docs.pop(self.cur, None)
        self.cur = None
        self.load_all()
        self.status.ok('已删除单位 %s（%d 个文件）' % (self.cur or '', len(done)))

    def _backup_deleted(self, path):
        import time as _t
        d = os.path.join(self.paths.root, '_backup', 'deleted')
        os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, '%s.%s.bak' % (
            os.path.basename(path), _t.strftime('%Y%m%d_%H%M%S')))
        with open(path, 'rb') as f:
            data = f.read()
        with open(dst, 'wb') as f:
            f.write(data)
        return dst

    # ------------------------------------------------------------------ 新建单位
    def new_unit(self):
        dlg = tk.Toplevel(self)
        dlg.title('新建单位')
        dlg.configure(bg=BG)
        dlg.geometry('520x330')
        dlg.transient(self)

        tk.Label(dlg, text='内部名（英文/数字，作为文件名）', bg=BG, fg=MUTED,
                 font=FONT_SM).grid(row=0, column=0, sticky='w', padx=12, pady=(14, 0))
        v_key = tk.StringVar(value='newbug')
        ttk.Entry(dlg, textvariable=v_key, width=28).grid(row=0, column=1, padx=8, pady=(14, 0))

        tk.Label(dlg, text='显示名（游戏里看到的名字）', bg=BG, fg=MUTED,
                 font=FONT_SM).grid(row=1, column=0, sticky='w', padx=12, pady=6)
        v_name = tk.StringVar(value='New Bug')
        ttk.Entry(dlg, textvariable=v_name, width=28).grid(row=1, column=1, padx=8, pady=6)

        tk.Label(dlg, text='复制模板', bg=BG, fg=MUTED,
                 font=FONT_SM).grid(row=2, column=0, sticky='w', padx=12, pady=6)
        v_tpl = tk.StringVar(value=self.cur or (self.ids[0] if self.ids else ''))
        ttk.Combobox(dlg, textvariable=v_tpl, values=self.ids, width=26,
                     state='readonly').grid(row=2, column=1, padx=8, pady=6)

        # ★ 新增：单位名字文本键
        tk.Label(dlg, text='单位名字文本键', bg=BG, fg=MUTED,
                 font=FONT_SM).grid(row=3, column=0, sticky='w', padx=12, pady=6)
        v_nk = tk.StringVar(value='BUGNAME_NEWBUG')
        ttk.Entry(dlg, textvariable=v_nk, width=28).grid(row=3, column=1, padx=8, pady=6)

        # 内部名变化时自动更新默认文本键（用户手动改过就不再覆盖）
        st = {'auto': True}

        def _on_key(*_a):
            if not st['auto']:
                return
            k = (v_key.get() or '').strip().upper()
            v_nk.set('BUGNAME_' + k if k else '')

        def _on_nk(*_a):
            st['auto'] = (v_nk.get() == 'BUGNAME_' + (v_key.get() or '').strip().upper())

        v_key.trace_add('write', _on_key)
        v_nk.trace_add('write', _on_nk)

        lbl = tk.Label(
            dlg, text='会新建：bugs/、buginfos/ 各一个文件；\n'
                      '并把模板的模型 + 行走/死亡/攻击/待机动作复制成新名字（如 newbug.v3d、newbug_walk.van、newbug_die.van、newbug_attack.van）。',
            bg=BG, fg=DIM, font=FONT_SM, wraplength=470, justify='left')
        lbl.grid(row=4, column=0, columnspan=2, padx=12, pady=6)

        def ok():
            try:
                key = self._create_unit(v_key.get().strip(), v_name.get().strip(),
                                        v_tpl.get(), v_nk.get().strip())
            except Exception as e:
                lbl.configure(text='失败：%s' % e, fg=ERR)
                return
            dlg.destroy()
            self.status.ok('已新建单位 %s（记得在关卡里 BugSetup 使用它）' % key)

        bf = tk.Frame(dlg, bg=BG)
        bf.grid(row=5, column=0, columnspan=2, pady=12)
        ttk.Button(bf, text='创建', command=ok, style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    def _create_unit(self, key, name, template, name_key=None):
        if not re.match(r'^[A-Za-z][A-Za-z0-9_]{1,23}$', key or ''):
            raise ValueError('内部名只能英文字母开头，字母/数字/下划线，2~24 位')
        if key in self.ids:
            raise ValueError('内部名已存在：%s' % key)
        if not template:
            raise ValueError('请选择模板单位')
        P = self.paths
        src = os.path.join(P.bugs, template + '.vsc')
        dst = os.path.join(P.bugs, key + '.vsc')
        if not os.path.isfile(src):
            raise ValueError('模板不存在：%s' % template)
        with open(src, 'rb') as f:
            raw = f.read()
        with open(dst, 'wb') as f:
            f.write(raw)
        # buginfo
        bi_src = os.path.join(P.buginfos, template + '.vsc')
        bi_dst = os.path.join(P.buginfos, key + '.vsc')
        lk = (name_key or '').strip() or ('BUGNAME_' + key.upper())
        if not re.match(r'^[A-Za-z0-9_]{2,48}$', lk):
            raise ValueError('名字文本键只能字母/数字/下划线，2~48 位')
        if os.path.isfile(bi_src):
            t = open(bi_src, 'rb').read().decode('latin-1')
            t2 = re.sub(r'(?m)^(\s*sp\s+NameText\s+)\S+', r'\g<1>' + lk, t)
            with open(bi_dst, 'wb') as f:
                f.write(t2.encode('latin-1'))
        # 复制模型与动作（改成新名字）
        try:
            copied = self._clone_assets(key, template)
        except Exception as e:
            raise ValueError('模型/动作复制失败：%s' % e)
        # 文本键
        if name:
            self._add_lang_key(lk, name)
        # 存档解锁
        try:
            self._unlock_in_profile(key)
        except Exception:
            pass
        if copied:
            self.status.info('已复制 %d 个模型/动作文件' % len(copied))
        self.load_all()
        if key in self.ids:
            self.lst.selection_clear(0, 'end')
            try:
                idx = self._view.index(key)
                self.lst.selection_set(idx)
                self.lst.see(idx)
                self.on_pick()
            except ValueError:
                pass
        return key

    # ---------------------------------------------------------------- 复制模型与动作
    # (字段名, 扩展名, 目标后缀)  后缀 None = 保留源文件的后缀部分
    ANIM_FIELDS = [
        ('Model', '.v3d', ''),
        ('AnimWalk', '.van', '_walk'),
        ('AnimHurt', '.van', '_die'),
        ('AnimNormalAttack', '.van', '_attack'),
        ('AnimIdle', '.van', '_idle'),
        ('AnimSpecialAttack', '.van', None),
        ('AnimSpecialMove', '.van', None),
    ]

    def _clone_assets(self, key, template):
        """把模板的模型/动作复制成以 key 命名的新文件，并改写新单位的脚本路径。"""
        P = self.paths
        vsc = os.path.join(P.bugs, key + '.vsc')
        if not os.path.isfile(vsc):
            return []
        text = open(vsc, 'rb').read().decode('latin-1')
        copied = []

        for field, ext, suffix in self.ANIM_FIELDS:
            m = re.search(r'(?m)^(\s*sp\s+%s\s+)(\S+)' % field, text)
            if not m:
                continue
            src_ref = m.group(2)                       # 例: Bugs/ant_walk
            src_file = os.path.join(P.models, src_ref.replace('/', os.sep) + ext)
            if not os.path.isfile(src_file):
                continue
            base = os.path.basename(src_ref)
            if suffix is None:
                # 保留源后缀：ant_attack1 -> <key>_attack1
                tail = base[len(template):] if base.startswith(template) else ('_' + base)
                new_base = key + tail
            else:
                new_base = key + suffix
            head = src_ref.rsplit('/', 1)[0] if '/' in src_ref else ''
            new_ref = (head + '/' + new_base) if head else new_base
            dst_file = os.path.join(P.models, new_ref.replace('/', os.sep) + ext)

            if os.path.abspath(dst_file) == os.path.abspath(src_file):
                continue
            os.makedirs(os.path.dirname(dst_file), exist_ok=True)
            shutil.copyfile(src_file, dst_file)
            text = text[:m.start(2)] + new_ref + text[m.end(2):]
            copied.append('%s%s' % (new_base, ext))

        with open(vsc, 'wb') as f:
            f.write(text.encode('latin-1'))
        return copied

    def _add_lang_key(self, key, text):
        from core.lang import TextCodec, VlnFile
        P = self.paths
        codec = TextCodec(P.lang_chars)
        vln = VlnFile(P.lang_vln, codec)
        if vln.get(key, None) is not None:
            return
        try:
            vln.set(key, text)
        except Exception as e:
            raise ValueError('文本键写入失败（字库里可能没有这些字）：%s' % e)
        self.backup.ensure_original(P.lang_vln)
        self.backup.snapshot(P.lang_vln, 'bug')
        self.backup.write(P.lang_vln, vln.to_bytes())
        common.clear_lang_cache()

    def _unlock_in_profile(self, key):
        from core import gamepaths
        ps = gamepaths.profile_paths()
        if not ps:
            return
        p = ps[0]
        lines = open(p, 'r', encoding='latin-1').read().splitlines()
        want = 'UnlockBug "%s"' % key
        if want in (l.strip() for l in lines):
            return
        lines.append(want)
        self.backup.ensure_original(p)
        self.backup.snapshot(p, 'bug')
        self.backup.write(p, ('\r\n'.join(lines) + '\r\n').encode('latin-1'))

    # ------------------------------------------------------------------ 特殊攻击
    def copy_special(self):
        if not self.cur:
            messagebox.showinfo('先选单位', '先在左边选一个单位。')
            return
        others = [x for x in self.ids if x != self.cur]
        if not others:
            return
        dlg = tk.Toplevel(self)
        dlg.title('复制特殊攻击')
        dlg.configure(bg=BG)
        dlg.geometry('380x180')
        dlg.transient(self)
        tk.Label(dlg, text='从哪个单位复制到 %s？' % self.cur, bg=BG, fg=MUTED,
                 font=FONT_SM).pack(anchor='w', padx=12, pady=(14, 6))
        v = tk.StringVar(value=others[0])
        ttk.Combobox(dlg, textvariable=v, values=others, width=24,
                     state='readonly').pack(anchor='w', padx=12)
        tk.Label(dlg, text='会复制：特殊伤害 / 装填时间 / 特殊攻击动画 / 特殊移动动画',
                 bg=BG, fg=DIM, font=FONT_SM).pack(anchor='w', padx=12, pady=8)

        def ok():
            src = v.get()
            doc_s = self.docs.get(src)
            doc_d = self.docs.get(self.cur)
            if not doc_s or not doc_d:
                return
            for k in ('SpecialDamage', 'Reload', 'AnimSpecialAttack', 'AnimSpecialMove'):
                val = doc_s.get(k, '')
                if val == '':
                    continue
                doc_d.set(k, val)
            self.dirty.add(self.cur)
            dlg.destroy()
            self.fields = {}
            self.show(self.cur)
            self.status.ok('已从 %s 复制特殊攻击参数（记得保存）' % src)

        bf = tk.Frame(dlg, bg=BG)
        bf.pack(pady=8)
        ttk.Button(bf, text='复制', command=ok, style='Accent.TButton').pack(side='left')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='left', padx=8)

    # ------------------------------------------------------------------
    def batch_multiply(self):
        dlg = tk.Toplevel(self)
        dlg.title('批量倍率')
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        dlg.geometry('560x600')
        tk.Label(dlg, text='把选中的数值字段乘以一个系数（作用于全部 %d 个单位）'
                 % len(self.docs),
                 bg=BG, fg=MUTED, font=FONT_SM).pack(anchor='w', padx=16, pady=(14, 4))
        tk.Label(dlg, text='缩放系数', bg=BG, fg=FG, font=FONT_UI).pack(anchor='w', padx=16)
        var = tk.StringVar(value='1.5')
        tk.Entry(dlg, textvariable=var, bg=PANEL2, fg=FG, insertbackground=FG,
                 relief='flat', width=12, font=('SimHei', 12)).pack(
            anchor='w', padx=16, pady=(2, 10), ipady=4)
        box = tk.Frame(dlg, bg=BG)
        box.pack(fill='both', expand=True, padx=16)
        checks = {}
        numeric = [(k, lab) for _, fs in GROUPS for (k, lab, kind, _h) in fs
                   if kind in ('float', 'int')]
        for i, (k, lab) in enumerate(numeric):
            v = tk.BooleanVar(value=k in ('InitialHealth', 'MeleeDamage', 'RangedDamage',
                                          'Speed'))
            tk.Checkbutton(box, text='%s（%s）' % (lab, k), variable=v, bg=BG,
                           fg=FG, selectcolor=PANEL2, activebackground=BG,
                           activeforeground=GOLD, font=FONT_SM, anchor='w').grid(
                row=i // 3, column=i % 3, sticky='w', padx=2, pady=1)
            checks[k] = v

        def run():
            try:
                f = float(var.get())
            except ValueError:
                messagebox.showerror('错误', '系数必须是数字')
                return
            keys = [k for k, v in checks.items() if v.get()]
            if not keys:
                return
            if not messagebox.askyesno('确认', '将 %d 个字段 x%g，影响 %d 个单位，继续？'
                                       % (len(keys), f, len(self.docs))):
                return
            cnt = 0
            changed = []
            for bid, doc in self.docs.items():
                touched = False
                for k in keys:
                    try:
                        val = float(doc.get(k, ''))
                    except ValueError:
                        continue
                    doc.set(k, common.fmt_num(val * f))
                    cnt += 1
                    touched = True
                if touched:
                    changed.append(bid)
                    try:
                        self.backup.write(doc.path, doc.to_bytes())
                    except Exception:
                        pass
            self.dirty.clear()
            dlg.destroy()
            self.fields = {}
            self.show(self.cur)
            self.fill_list()
            self.status.ok('已调整 %d 处数值（%d 个文件）' % (cnt, len(changed)))

        bf = tk.Frame(dlg, bg=BG)
        bf.pack(fill='x', pady=12, padx=16)
        ttk.Button(bf, text='应用', command=run, style='Accent.TButton').pack(side='right')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='right', padx=6)

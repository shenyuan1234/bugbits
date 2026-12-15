# -*- coding: utf-8 -*-
"""模型转换页（v1.98 重做）：OBJ → V3D、V3D → OBJ、模型替换。"""
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from app import Page
from core import v3dconv
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, GOLD, OK, ERR, FONT_SM, FONT_UI, \
    FONT_UI_B


class ConvertPage(Page):
    key = 'convert'
    title = '模型转换'
    subtitle = 'OBJ ⇄ V3D 互转 + 模型替换：把 Blender 模型导进游戏，或把游戏模型导出来看'

    def build(self):
        self.header()
        self.donors = []
        try:
            self.donors = v3dconv.donors(self.paths.model_bugs)
        except Exception:
            self.donors = []
        try:
            ttk.Style().configure('TCombobox', padding=4)
        except Exception:
            pass

        sf, body = self.scroll_body()
        self._sf = sf
        self._body = body
        body.columnconfigure(0, weight=1)

        self.v_obj = tk.StringVar()
        self.v_out = tk.StringVar()
        self.v_tex = tk.StringVar()
        self.v_mode = tk.StringVar(value='safe')
        self.v_fit = tk.BooleanVar(value=True)
        self.v_flip = tk.BooleanVar(value=True)
        self.v_target = tk.StringVar(value='1500')
        self.v_src = tk.StringVar()
        self.v_objout = tk.StringVar()
        self.v_rep_target = tk.StringVar()
        self.v_rep_src = tk.StringVar()

        self._build_import(self._body)
        self._build_export(self._body)
        self._build_replace(self._body)
        self._build_log()

    # ------------------------------------------------------------ 通用小件
    @staticmethod
    def _card(parent, title, hint=''):
        card = tk.Frame(parent, bg=PANEL, highlightbackground=kit.BORDER,
                        highlightthickness=1)
        card.pack(fill='x', padx=0, pady=(0, 12))
        tk.Label(card, text=title, bg=PANEL, fg=GOLD, font=FONT_UI_B,
                 anchor='w').pack(fill='x', padx=12, pady=(10, 2))
        if hint:
            tk.Label(card, text=hint, bg=PANEL, fg=MUTED, font=FONT_SM,
                     anchor='w').pack(fill='x', padx=12, pady=(0, 4))
        inner = tk.Frame(card, bg=PANEL)
        inner.pack(fill='x', padx=12, pady=(2, 10))
        inner.columnconfigure(1, weight=1)
        return inner

    @staticmethod
    def _rowsep(parent, row, label, var, btn_text, cmd):
        tk.Label(parent, text=label, bg=PANEL, fg=FG, anchor='w',
                 font=FONT_UI).grid(row=row, column=0, sticky='w', pady=5)
        tk.Entry(parent, textvariable=var, bg=kit.INPUT_BG, fg=FG,
                 insertbackground=FG, relief='flat').grid(
            row=row, column=1, sticky='ew', padx=(8, 8), ipady=4)
        ttk.Button(parent, text=btn_text, command=cmd).grid(
            row=row, column=2, padx=(0, 0))

    # ------------------------------------------------------------ OBJ→V3D
    def _build_import(self, parent):
        f = self._card(parent, 'OBJ → V3D',
                       '选择 OBJ → 转换成 V3D 并保存到你选的位置')
        self._rowsep(f, 0, '选择OBJ文件...', self.v_obj, '选择文件',
                     self._pick_obj)
        self._rowsep(f, 1, '转换成V3D并保存到...', self.v_out, '选择保存位置',
                     self._pick_out)

        adv = tk.Frame(f, bg=PANEL)
        adv.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(8, 0))
        adv.columnconfigure(1, weight=1)
        tk.Label(adv, text='高级选项（通常不用改）', bg=PANEL, fg=MUTED,
                 font=FONT_SM, anchor='w').grid(
            row=0, column=0, columnspan=6, sticky='w', pady=(0, 2))
        tk.Label(adv, text='模板', bg=PANEL, fg=MUTED, font=FONT_SM).grid(
            row=1, column=0, sticky='e')
        self.cb_donor = ttk.Combobox(adv, state='readonly')
        self.cb_donor['values'] = ['%s    顶点 %d / 索引 %d' % (n, vc, ic)
                                   for n, vc, ic in self.donors]
        if self.donors:
            self.cb_donor.current(0)
        self.cb_donor.grid(row=1, column=1, sticky='ew', padx=6, pady=2)
        tk.Label(adv, text='贴图名', bg=PANEL, fg=MUTED, font=FONT_SM).grid(
            row=1, column=2, sticky='e')
        tk.Entry(adv, textvariable=self.v_tex, bg=kit.INPUT_BG, fg=FG,
                 insertbackground=FG, relief='flat', width=16).grid(
            row=1, column=3, sticky='w', padx=(0, 6), pady=2, ipady=2)
        tk.Label(adv, text='目标顶点', bg=PANEL, fg=MUTED, font=FONT_SM).grid(
            row=1, column=4, sticky='e')
        tk.Entry(adv, textvariable=self.v_target, bg=kit.INPUT_BG, fg=FG,
                 insertbackground=FG, relief='flat', width=8).grid(
            row=1, column=5, sticky='w', padx=(0, 6), pady=2, ipady=2)

        af = tk.Frame(adv, bg=PANEL)
        af.grid(row=2, column=0, columnspan=6, sticky='w', pady=(4, 0))
        for txt, val in (('安全（容量内）', 'safe'), ('扩展（实验）', 'expand'),
                         ('独立文件（不用模板）', 'solo')):
            tk.Radiobutton(af, text=txt, variable=self.v_mode, value=val,
                           bg=PANEL, fg=FG, selectcolor=PANEL2,
                           activebackground=PANEL,
                           command=self._toggle_mode).pack(side='left', padx=(0, 6))
        tk.Checkbutton(af, text='自动缩放到模板尺寸', variable=self.v_fit,
                       bg=PANEL, fg=FG, selectcolor=PANEL2,
                       activebackground=PANEL).pack(side='left', padx=(8, 0))
        tk.Checkbutton(af, text='翻转 V 坐标', variable=self.v_flip,
                       bg=PANEL, fg=FG, selectcolor=PANEL2,
                       activebackground=PANEL).pack(side='left', padx=(6, 0))

        ttk.Button(f, text='转换成V3D', style='Accent.TButton',
                   command=self.do_import).grid(
            row=3, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        self._toggle_mode()

    # ------------------------------------------------------------ V3D→OBJ
    def _build_export(self, parent):
        f = self._card(parent, 'V3D → OBJ',
                       '选择 V3D → 转换成 OBJ 并保存到你选的位置（同时生成同名 .mtl）')
        self._rowsep(f, 0, '选择V3D文件...', self.v_src, '选择文件',
                     self._pick_v3d)
        self._rowsep(f, 1, '转换成OBJ并保存到...', self.v_objout, '选择保存位置',
                     self._pick_objout)
        ttk.Button(f, text='转换成OBJ', style='Accent.TButton',
                   command=self.do_export).grid(
            row=2, column=0, columnspan=3, sticky='ew', pady=(10, 0))

    # ------------------------------------------------------------ 模型替换
    def _all_models(self):
        out = []
        base = self.paths.models
        if not os.path.isdir(base):
            return out
        for dp, dn, fns in os.walk(base):
            for fn in sorted(fns):
                if fn.lower().endswith('.v3d'):
                    p = os.path.join(dp, fn)
                    rel = os.path.relpath(p, base).replace('\\', '/')
                    out.append(rel)
        return sorted(out)

    def _build_replace(self, parent):
        f = self._card(parent, '模型替换',
                       '选一个现有的 V3D 模型，用你的 OBJ / V3D 文件替换它（原模型自动备份）')
        tk.Label(f, text='选择一个V3D模型', bg=PANEL, fg=FG, anchor='w',
                 font=FONT_UI).grid(row=0, column=0, sticky='w', pady=5)
        self.cb_model = ttk.Combobox(f, textvariable=self.v_rep_target, state='readonly')
        self.cb_model['values'] = self._all_models()
        self.cb_model.grid(row=0, column=1, sticky='ew', padx=(8, 8), pady=5)
        ttk.Button(f, text='刷新', command=self._refresh_models).grid(
            row=0, column=2)

        self._rowsep(f, 1, '将其替换为', self.v_rep_src, '选择文件',
                     self._pick_rep_src)
        ttk.Button(f, text='执行替换', style='Accent.TButton',
                   command=self.do_replace).grid(
            row=2, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        tk.Label(f, text='支持 .obj（自动用目标模型当模板转换）或 .v3d（直接替换）',
                 bg=PANEL, fg=MUTED, font=FONT_SM, anchor='w').grid(
            row=3, column=0, columnspan=3, sticky='w', pady=(6, 0))

    def _refresh_models(self):
        vals = self._all_models()
        self.cb_model['values'] = vals
        cur = self.v_rep_target.get()
        if cur and cur not in vals:
            self.v_rep_target.set('')
        self.status.info('已列出 %d 个模型' % len(vals))

    # ------------------------------------------------------------ 日志
    def _build_log(self):
        wrap = tk.Frame(self, bg=BG)
        wrap.pack(fill='x', padx=22, pady=(0, 14))
        self.log = tk.Text(wrap, height=7, bg=kit.LOG_BG, fg=kit.LOG_FG,
                           insertbackground=FG, relief='flat', wrap='word')
        self.log.pack(fill='x')

    def say(self, msg):
        self.log.insert('end', msg + '\n')
        self.log.see('end')
        self.update_idletasks()

    # ------------------------------------------------------------ 事件
    def _toggle_mode(self):
        solo = (self.v_mode.get() == 'solo')
        try:
            self.cb_donor.configure(state='disabled' if solo else 'readonly')
        except Exception:
            pass

    def _pick_obj(self):
        p = filedialog.askopenfilename(
            title='选择 OBJ 模型',
            filetypes=[('Wavefront OBJ', '*.obj'), ('所有文件', '*.*')])
        if p:
            self.v_obj.set(p)
            if not self.v_out.get():
                self.v_out.set(os.path.splitext(p)[0] + '.v3d')

    def _pick_out(self):
        p = filedialog.asksaveasfilename(defaultextension='.v3d',
                                         title='选择 V3D 保存位置',
                                         filetypes=[('v3d', '*.v3d')])
        if p:
            self.v_out.set(p)

    def _pick_v3d(self):
        p = filedialog.askopenfilename(
            title='选择 v3d 模型', initialdir=self.paths.models,
            filetypes=[('v3d 模型', '*.v3d'), ('所有文件', '*.*')])
        if p:
            self.v_src.set(p)
            if not self.v_objout.get():
                self.v_objout.set(os.path.splitext(p)[0] + '.obj')

    def _pick_objout(self):
        p = filedialog.asksaveasfilename(defaultextension='.obj',
                                         title='选择 OBJ 保存位置',
                                         filetypes=[('Wavefront OBJ', '*.obj')])
        if p:
            self.v_objout.set(p)

    def _pick_rep_src(self):
        p = filedialog.askopenfilename(
            title='选择要替换进去的模型文件',
            filetypes=[('模型文件', '*.obj *.v3d'), ('Wavefront OBJ', '*.obj'),
                       ('v3d 模型', '*.v3d'), ('所有文件', '*.*')])
        if p:
            self.v_rep_src.set(p)

    def _donor_path(self):
        label = self.cb_donor.get().strip()
        if not label:
            raise ValueError('先选一个模板（或改用“独立文件”）')
        name = label.split()[0]
        return os.path.join(self.paths.model_bugs, name + '.v3d'), name

    # ------------------------------------------------------------ 转换
    def do_import(self):
        obj = self.v_obj.get().strip()
        if not obj or not os.path.isfile(obj):
            messagebox.showwarning('缺少输入', '先选一个 OBJ 文件')
            return
        out = self.v_out.get().strip()
        try:
            target = int(self.v_target.get().strip() or '0')
        except ValueError:
            target = 0
        kw = dict(tex=self.v_tex.get().strip() or None,
                  fit=self.v_fit.get(), flip_v=self.v_flip.get(),
                  target=(target if target > 0 else None))
        mode = self.v_mode.get()
        try:
            if mode == 'solo':
                if not out:
                    messagebox.showwarning('缺少输出', '请选择 V3D 保存位置')
                    return
                stat = v3dconv.obj_to_standalone(
                    obj, out, tex=self.v_tex.get().strip() or None,
                    target=(target if target > 0 else None),
                    flip_v=self.v_flip.get())
                self.say('已生成独立 v3d：%s' % out)
                self.say('  %d 顶点 / %d 三角面，贴图 %r，%d 字节'
                         % (stat['verts'], stat['tris'], stat['tex'], stat['size']))
                self.status.ok('独立 v3d 已生成')
                return
            if not out:
                messagebox.showwarning('缺少输出', '请选择 V3D 保存位置')
                return
            donor_path, donor_name = self._donor_path()
            blob, stat = v3dconv.obj_to_bytes(obj, donor_path, mode=mode, **kw)
            self.backup.write(out, blob, make_backup=True)
            self.say('已写入 %s' % out)
            self.say('  %d 顶点 / %d 三角面，缩放 %.3f，贴图 %r'
                     % (stat['verts'], stat['tris'], stat['scale'], stat['tex']))
            if stat.get('decimated'):
                self.say('  已自动减面（网格 %d）' % stat.get('grid', 0))
            self.say('  模板容量 顶点 %d / 索引 %d，输出 %d 字节'
                     % (stat['donor_cap'][0], stat['donor_cap'][1], stat['size']))
            self.status.ok('模型转换完成')
        except MemoryError:
            msg = '模型太大，内存不够。请把「目标顶点」调小（如 1500）再试。'
            self.say('失败：' + msg)
            self.status.error(msg)
            messagebox.showerror('内存不足', msg)
        except Exception as e:
            self.say('转换失败：%s' % e)
            self.status.error(str(e))
            messagebox.showerror('转换失败', str(e))

    def do_export(self):
        src = self.v_src.get().strip()
        if not src or not os.path.isfile(src):
            messagebox.showwarning('缺少输入', '先选一个 V3D 文件')
            return
        out = self.v_objout.get().strip()
        if not out:
            out = os.path.splitext(src)[0] + '.obj'
            self.v_objout.set(out)
        try:
            st = v3dconv.v3d_to_obj(src, out)
            self.say('已导出 %s' % out)
            self.say('  %d 顶点 / %d 三角面，贴图 %r' % (st['verts'], st['tris'], st['tex']))
            self.say('  同时生成同名 .mtl')
            self.status.ok('OBJ 导出完成')
        except Exception as e:
            self.say('转换失败：%s' % e)
            self.status.error(str(e))
            messagebox.showerror('转换失败', str(e))

    def do_replace(self):
        rel = self.v_rep_target.get().strip()
        if not rel:
            messagebox.showwarning('先选模型', '请先在上面选一个要替换的 V3D 模型')
            return
        target = os.path.join(self.paths.models, rel.replace('/', os.sep))
        if not os.path.isfile(target):
            messagebox.showwarning('模型不存在', target)
            return
        src = self.v_rep_src.get().strip()
        if not src or not os.path.isfile(src):
            messagebox.showwarning('先选文件', '请选择要替换进去的 OBJ 或 V3D 文件')
            return
        if not messagebox.askyesno(
                '替换模型',
                '用\n%s\n替换\n%s\n？\n\n原模型会先自动备份到 _备份。'
                % (src, target)):
            return
        try:
            if src.lower().endswith('.v3d'):
                with open(src, 'rb') as f:
                    blob = f.read()
                self.backup.write(target, blob, make_backup=True)
                self.say('已用 V3D 文件替换：%s' % target)
                self.status.ok('模型替换完成')
            else:
                blob, stat = v3dconv.obj_to_bytes(src, target, mode='safe',
                                                  fit=True, flip_v=True)
                self.backup.write(target, blob, make_backup=True)
                self.say('已用 OBJ 转换并替换：%s' % target)
                self.say('  %d 顶点 / %d 三角面，贴图 %r'
                         % (stat['verts'], stat['tris'], stat['tex']))
                self.status.ok('模型替换完成（已自动转换）')
        except Exception as e:
            self.say('替换失败：%s' % e)
            self.status.error(str(e))
            messagebox.showerror('替换失败', str(e))

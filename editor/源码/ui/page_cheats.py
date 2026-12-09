# -*- coding: utf-8 -*-
"""作弊页：连接游戏 + 原生内存补丁开关 + 变速器 + 离线作弊（写存档）。"""
import os
import re
import struct
import tkinter as tk
from tkinter import ttk, messagebox

from app import Page
from core import gamepaths, memscan
from ui import kit
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, \
    FONT_UI_B, FONT_SM

# 从巅峰修改器 3.3 抓出来的内存补丁：(地址, 原字节, 生效字节)
NATIVE_SWITCHES = [
    ('worlimit', '昆虫不受限制', [(0x48842C, 0xFF, 0x02)]),
    ('nohoney', '花蜜不减', [(0x486CB1, 0x01, 0x02)]),
    ('nohp', '自己巢穴血量不减', [(0x49ADC2, 0xD9, 0x02)]),
]

# 变速器：同时钩 GetTickCount（兜底）和 QueryPerformanceCounter（主时钟）
SPEED_IAT = 0x4CB0D8
SPEED_QPC_IAT = 0x4CB124
SPEED_SLEEP_IAT = 0x4CB154
# GetTickCount 钩子（基址 0x10000000 汇编）
SPEED_STUB = bytes.fromhex(
    'ff15500000108b0d5400001085c9742789c229c88915540000108b0d5c000010'
    '0fafc199b964000000f7f9010558000010a158000010c3a354000010a158000010c3')
SPEED_PH = [(0x10000050, 0x50), (0x10000054, 0x54),
            (0x10000058, 0x58), (0x1000005C, 0x5C)]
# QPC 钩子（基址 0x20000000 汇编，用位移实现倍率）
QPC_STUB = bytes.fromhex(
    '5589e5535152568b750856ff15500000208b5e048b168a0d5400002084c974070fa5d3'
    'd3e2eb0f8a0d5800002084c974050faddad3eb8916895e045e5a595b5dc20400')
QPC_PH = [(0x20000050, 0x60), (0x20000054, 0x64), (0x20000058, 0x68)]
# Sleep 钩子（基址 0x30000000 汇编）
SLEEP_STUB = bytes.fromhex(
    '8b4424046bc06431d28b0d5400003085c97505b964000000f7f150ff1550000030c20400')
SLEEP_PH = [(0x30000050, 0x6C), (0x30000054, 0x5C)]
# (名字, GetTickCount 百分比, QPC 左移位数, QPC 右移位数)
SPEED_FACTORS = [('0.25x', 25, 0, 2), ('0.5x', 50, 0, 1), ('1x', 100, 0, 0),
                 ('2x', 200, 1, 0), ('4x', 400, 2, 0)]


class CheatsPage(Page):
    def build(self):
        self.header()
        self.proc = memscan.Process()
        self._timer = None
        self._speed = None
        self._speed_blocks = []
        self._game_seen = bool(self.proc.find_game()[0])
        sf, body = self.scroll_body()
        self.body = body

        # ---------------- 游戏进程 ----------------
        c0 = kit.Card(body, '游戏进程', '实时改内存必须让游戏先跑起来')
        c0.pack(fill='x', pady=(0, 8))
        row = tk.Frame(c0.content, bg=PANEL)
        row.pack(fill='x')
        self.lbl_state = tk.Label(row, text='未连接', bg=PANEL, fg=MUTED,
                                  font=FONT_UI_B, anchor='w')
        self.lbl_state.pack(side='left')
        self.lbl_pid = tk.Label(row, text='', bg=PANEL, fg=DIM, font=FONT_SM)
        self.lbl_pid.pack(side='left', padx=10)
        ttk.Button(row, text='连接游戏', command=self.attach,
                   style='Accent.TButton').pack(side='right')
        ttk.Button(row, text='断开', command=self.detach).pack(side='right', padx=6)
        ttk.Button(row, text='全部重置', command=self.reset_all,
                   style='Gold.TButton').pack(side='right', padx=6)
        tk.Label(c0.content, text='重新连接时，所有作弊开关会自动回到关闭状态。',
                 bg=PANEL, fg=DIM, font=FONT_SM, anchor='w').pack(fill='x', pady=(6, 0))

        # ---------------- 原生作弊 · 开关 ----------------
        c1 = kit.Card(body, '原生作弊 · 开关', '直接写游戏内存，勾上生效、取消还原')
        c1.pack(fill='x', pady=(0, 8))
        self.chk = {}
        for key, label, patches in NATIVE_SWITCHES:
            v = tk.BooleanVar(value=False)
            cb = tk.Checkbutton(c1.content, text=label, variable=v, bg=PANEL,
                                fg=FG, font=FONT_UI, selectcolor=PANEL,
                                activebackground=PANEL,
                                command=lambda k=key: self.toggle_native(k))
            cb.pack(anchor='w', pady=1)
            self.chk[key] = (v, cb)
        self.v_noreload = tk.BooleanVar(value=False)
        ttk.Checkbutton(c1.content, text='消除冷却（ReloadTime → 0，重开关卡生效）',
                        variable=self.v_noreload,
                        command=self.toggle_noreload).pack(anchor='w', pady=1)
        self.lbl_native = tk.Label(c1.content, text='', bg=PANEL, fg=DIM,
                                   font=FONT_SM, anchor='w')
        self.lbl_native.pack(fill='x', pady=(4, 0))

        # ---------------- 变速器 ----------------
        c3 = kit.Card(body, '变速器', '调整游戏时间流速（QPC + GetTickCount 钩子）')
        c3.pack(fill='x', pady=(0, 8))
        r3 = tk.Frame(c3.content, bg=PANEL)
        r3.pack(fill='x')
        self.v_speed = tk.BooleanVar(value=False)
        ttk.Checkbutton(r3, text='启用变速', variable=self.v_speed,
                        command=self.toggle_speed).pack(side='left')
        tk.Label(r3, text='倍率', bg=PANEL, fg=MUTED, font=FONT_SM).pack(
            side='left', padx=(16, 4))
        self.v_factor = tk.StringVar(value='1x')
        cb = ttk.Combobox(r3, textvariable=self.v_factor, width=6, state='readonly',
                          values=[f[0] for f in SPEED_FACTORS])
        cb.pack(side='left')
        cb.bind('<<ComboboxSelected>>', lambda e: self.apply_factor())
        self.lbl_speed = tk.Label(c3.content, text='', bg=PANEL, fg=DIM,
                                  font=FONT_SM, anchor='w')
        self.lbl_speed.pack(fill='x', pady=(6, 0))

        # ---------------- 离线作弊 ----------------
        c2 = kit.Card(body, '离线作弊（写存档）', '先把游戏关掉，免得退出时被覆盖')
        c2.pack(fill='x', pady=(0, 8))
        r = tk.Frame(c2.content, bg=PANEL)
        r.pack(fill='x')
        ttk.Button(r, text='一键全解锁（关卡 + 单位）',
                   command=self.unlock_all).pack(side='left')
        tk.Label(r, text='蜜露（精华）', bg=PANEL, fg=MUTED, font=FONT_SM).pack(
            side='left', padx=(16, 4))
        self.v_essence = tk.StringVar(value='999999')
        ttk.Entry(r, textvariable=self.v_essence, width=10).pack(side='left')
        ttk.Button(r, text='写入存档', command=self.set_essence).pack(
            side='left', padx=6)
        self.lbl_off = tk.Label(c2.content, text='', bg=PANEL, fg=DIM,
                                font=FONT_SM, anchor='w')
        self.lbl_off.pack(fill='x', pady=(6, 0))

        self._restore_leftover_noreload()
        self.refresh_state()
        self._tick()

    # ------------------------------------------------------------ 进程
    def _tick(self):
        self.refresh_state()
        # 独立检测游戏进程是否存在（不依赖“已连接”）
        hwnd, pid = self.proc.find_game()
        running = bool(hwnd)
        if getattr(self, '_game_seen', False) and not running:
            self._restore_file_cheats()
        self._game_seen = running
        self._timer = self.after(2000, self._tick)

    def _restore_leftover_noreload(self):
        """上次退出时没还原的「消除冷却」：把 ReloadTime 改回原值。"""
        import re as _re
        d = self.paths.buginfos
        fixed = 0
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith('.vsc'):
                continue
            p = os.path.join(d, fn)
            if not self.backup.has_original(p):
                continue
            try:
                cur = open(p, 'rb').read().decode('latin-1')
                orig = open(self.backup.orig_path(p), 'rb').read().decode('latin-1')
            except Exception:
                continue
            m_cur = _re.search(r'(?m)^\s*sp\s+ReloadTime\s+([-\d.]+)', cur)
            m_org = _re.search(r'(?m)^\s*sp\s+ReloadTime\s+([-\d.]+)', orig)
            if not (m_cur and m_org):
                continue
            try:
                if float(m_cur.group(1)) == 0 and float(m_org.group(1)) != 0:
                    self.backup.restore_original(p)
                    fixed += 1
            except ValueError:
                continue
        if fixed:
            self.status.info('已自动还原 %d 个单位的冷却时间（上次残留）' % fixed)

    def _restore_file_cheats(self):
        """游戏关闭时：无条件把所有冷却改动还原（不依赖勾选状态）。"""
        try:
            if getattr(self, 'v_noreload', None) and self.v_noreload.get():
                self.v_noreload.set(False)
                self.toggle_noreload()
        except Exception:
            pass
        try:
            self._restore_leftover_noreload()
        except Exception:
            pass
        self._reset_cheats()

    def destroy(self):
        if self._timer:
            try:
                self.after_cancel(self._timer)
            except Exception:
                pass
        self._reset_cheats()
        self.proc.detach()
        Page.destroy(self)

    def refresh_state(self):
        if self.proc.ok:
            self.lbl_state.configure(text='● 已连接游戏', fg=OK)
            self.lbl_pid.configure(text='PID %d' % self.proc.pid)
            return
        hwnd, pid = self.proc.find_game()
        if hwnd:
            self.lbl_state.configure(text='○ 游戏在运行，点「连接游戏」', fg=GOLD)
            self.lbl_pid.configure(text='PID %d' % pid)
        else:
            self.lbl_state.configure(text='○ 没有检测到游戏', fg=MUTED)
            self.lbl_pid.configure(text='先启动游戏')

    def attach(self):
        if self.proc.attach():
            self.status.ok('已连接游戏 PID %d（作弊项已重置）' % self.proc.pid)
            self._reset_cheats()
        else:
            messagebox.showwarning('连接失败', '没找到游戏窗口（VoidEngine）。\n'
                                               '请先启动游戏再试。')
        self.refresh_state()

    def detach(self):
        self._reset_cheats()
        self.proc.detach()
        self.refresh_state()

    def reset_all(self):
        """把所有作弊项恢复到原状：原生补丁还原、变速关闭、消除冷却改回。"""
        if not messagebox.askyesno(
                '全部重置',
                '把所有作弊项恢复原状？\n\n'
                '· 三个原生补丁 → 还原原始字节\n'
                '· 变速器 → 关闭并回到 1x\n'
                '· 消除冷却 → 文件里的 ReloadTime 改回原值'):
            return

        acted = []

        # 原生补丁
        if self.proc.ok:
            for key in list(self.chk.keys()):
                v, _cb = self.chk[key]
                if v.get():
                    v.set(False)
                    try:
                        self.toggle_native(key)
                        acted.append(key)
                    except Exception:
                        pass
        else:
            for key in self.chk:
                self.chk[key][0].set(False)

        # 变速器
        try:
            if self._speed:
                self.v_speed.set(False)
                self._speed_off()
                acted.append('speed')
            else:
                self.v_speed.set(False)
            self.v_factor.set('1x')
        except Exception:
            pass

        # 消除冷却（会改脚本文件，必须还原）
        try:
            if self.v_noreload.get():
                self.v_noreload.set(False)
                self.toggle_noreload()
                acted.append('noreload')
        except Exception:
            pass

        # 兜底：把所有勾选状态清空
        self._reset_cheats()
        try:
            self.lbl_native.configure(text='已全部重置', fg=OK)
            self.lbl_speed.configure(text='')
        except Exception:
            pass
        self.refresh_state()
        self.status.ok('全部重置完成' + ('：%s' % '、'.join(acted) if acted else '（本来都是关的）'))

    def _reset_cheats(self):
        """把所有作弊项恢复到初始（关闭）状态。"""
        if self.proc.ok:
            for key, (v, cb) in self.chk.items():
                if v.get():
                    v.set(False)
                    self.toggle_native(key)
            if self._speed:
                self._speed_off()
        for key, (v, cb) in self.chk.items():
            v.set(False)
        self.v_noreload.set(False)
        self.v_speed.set(False)
        try:
            self.lbl_speed.configure(text='')
        except Exception:
            pass

    # ------------------------------------------------------------ 开关
    def toggle_native(self, key):
        spec = dict((k, (lab, patches)) for k, lab, patches in NATIVE_SWITCHES)
        if key not in spec:
            return
        label, patches = spec[key]
        if not self.proc.ok:
            self.chk[key][0].set(False)
            self.status.error('先连接游戏')
            return
        on = self.chk[key][0].get()
        ok = 0
        for addr, orig, patched in patches:
            if self.proc.write(addr, bytes([patched if on else orig])):
                ok += 1
        if ok:
            self.lbl_native.configure(
                text='%s：%s' % (label, '已生效' if on else '已还原'))
            self.status.ok('%s %s' % (label, '已生效' if on else '已还原'))
        else:
            self.chk[key][0].set(False)
            self.status.error('%s 写入失败（主程序版本可能不一样）' % label)

    # ------------------------------------------------------------ 变速
    def _factor(self):
        for item in SPEED_FACTORS:
            if item[0] == self.v_factor.get():
                return item
        return SPEED_FACTORS[2]

    def _factor_value(self):
        return self._factor()[1]

    def toggle_speed(self):
        if not self.proc.ok:
            self.v_speed.set(False)
            self.status.error('先连接游戏')
            return
        if self.v_speed.get():
            self._speed_on()
        else:
            self._speed_off()

    @staticmethod
    def _relocate(code, pairs, base):
        code = bytearray(code)
        for ph, off in pairs:
            pat = struct.pack('<I', ph)
            rep = struct.pack('<I', base + off)
            i = code.find(pat)
            while i >= 0:
                code[i:i + 4] = rep
                i = code.find(pat, i + 4)
        return code

    def _speed_on(self):
        blk = self.proc.alloc(0x1000)
        if not blk:
            self.v_speed.set(False)
            self.status.error('分配内存失败')
            return
        real_tick = self.proc.value(SPEED_IAT, 'uint')
        real_qpc = self.proc.value(SPEED_QPC_IAT, 'uint')
        if not real_tick or not real_qpc:
            self.proc.free(blk)
            self.v_speed.set(False)
            self.status.error('读不到计时函数地址')
            return

        # GetTickCount 钩子放在 blk，QPC 钩子放在 blk+0x80
        tick = self._relocate(SPEED_STUB, SPEED_PH, blk)
        self.proc.write(blk, bytes(tick))
        self.proc.write(blk + 0x50, struct.pack('<I', real_tick))
        self.proc.write(blk + 0x54, b'\x00' * 4)
        self.proc.write(blk + 0x58, b'\x00' * 4)
        self.proc.write(blk + 0x5C, struct.pack('<I', self._factor()[1]))

        qpc = self._relocate(QPC_STUB, QPC_PH, blk)
        self.proc.write(blk + 0x80, bytes(qpc))
        self.proc.write(blk + 0x60, struct.pack('<I', real_qpc))
        self.proc.write(blk + 0x64, bytes([self._factor()[2]]))
        self.proc.write(blk + 0x68, bytes([self._factor()[3]]))

        real_sleep = self.proc.value(SPEED_SLEEP_IAT, 'uint')
        slp = self._relocate(SLEEP_STUB, SLEEP_PH, blk)
        self.proc.write(blk + 0x100, bytes(slp))
        self.proc.write(blk + 0x6C, struct.pack('<I', real_sleep))
        ok1, old1 = self.proc.protect(SPEED_IAT, 4, 0x04)
        ok2, old2 = self.proc.protect(SPEED_QPC_IAT, 4, 0x04)
        ok3, old3 = self.proc.protect(SPEED_SLEEP_IAT, 4, 0x04)
        if not (ok1 and ok2 and ok3):
            self.proc.free(blk)
            self.v_speed.set(False)
            self.status.error('改 IAT 失败')
            return
        self.proc.write(SPEED_IAT, struct.pack('<I', blk))
        self.proc.write(SPEED_QPC_IAT, struct.pack('<I', blk + 0x80))
        self.proc.write(SPEED_SLEEP_IAT, struct.pack('<I', blk + 0x100))
        self._speed = {'blk': blk, 'real_tick': real_tick, 'real_qpc': real_qpc,
                       'real_sleep': real_sleep, 'old1': old1, 'old2': old2,
                       'old3': old3}
        self.lbl_speed.configure(text='已启用：%s（QPC + GetTickCount 钩子）'
                                      % self.v_factor.get())
        self.status.ok('变速已启用 %s' % self.v_factor.get())

    def _speed_off(self):
        if not self._speed:
            return
        s = self._speed
        self._speed = None
        # 先把倍率恢复成 1x，避免正在执行的钩子算出异常时间
        try:
            self.proc.write(s['blk'] + 0x5C, struct.pack('<I', 100))
            self.proc.write(s['blk'] + 0x64, b'\x00')
            self.proc.write(s['blk'] + 0x68, b'\x00')
        except Exception:
            pass
        import time as _t
        _t.sleep(0.15)          # 给游戏线程一点时间走出钩子
        self.proc.write(SPEED_IAT, struct.pack('<I', s['real_tick']))
        self.proc.write(SPEED_QPC_IAT, struct.pack('<I', s['real_qpc']))
        self.proc.write(SPEED_SLEEP_IAT, struct.pack('<I', s['real_sleep']))
        self.proc.protect(SPEED_IAT, 4, s['old1'] or 0x02)
        self.proc.protect(SPEED_QPC_IAT, 4, s['old2'] or 0x02)
        self.proc.protect(SPEED_SLEEP_IAT, 4, s['old3'] or 0x02)
        # 注意：不释放 blk —— 游戏可能仍有线程在里面执行，释放会崩
        self._speed_blocks.append(s['blk'])
        self.lbl_speed.configure(text='已关闭')
        self.status.ok('变速已关闭')

    def apply_factor(self):
        if not self._speed:
            return
        _, per100, shl, shr = self._factor()
        blk = self._speed['blk']
        self.proc.write(blk + 0x5C, struct.pack('<I', per100))
        self.proc.write(blk + 0x64, bytes([shl]))
        self.proc.write(blk + 0x68, bytes([shr]))
        self.lbl_speed.configure(text='已启用：%s（QPC + GetTickCount 钩子）'
                                      % self.v_factor.get())

    # ------------------------------------------------------------ 冷却
    def toggle_noreload(self):
        on = self.v_noreload.get()
        n = 0
        d = self.paths.buginfos
        for fn in sorted(os.listdir(d)):
            if not fn.lower().endswith('.vsc'):
                continue
            p = os.path.join(d, fn)
            if on:
                try:
                    raw = open(p, 'rb').read().decode('latin-1')
                except OSError:
                    continue
                new, cnt = re.subn(r'(?m)^(\s*sp\s+ReloadTime\s+)[^\r\n]*',
                                   r'\g<1>0', raw)
                if cnt:
                    self.backup.ensure_original(p)
                    self.backup.snapshot(p, 'cheat')
                    self.backup.write(p, new.encode('latin-1'))
                    n += cnt
            else:
                if self.backup.has_original(p):
                    self.backup.restore_original(p)
                    n += 1
        if on:
            self.status.ok('已把 %d 个单位的 ReloadTime 设为 0（重开关卡生效）' % n)
        else:
            self.status.ok('已还原 %d 个单位的 ReloadTime' % n)

    # ------------------------------------------------------------ 存档
    def _profile(self):
        ps = gamepaths.profile_paths()
        return ps[0] if ps else ''

    def _edit_profile(self, fn):
        p = self._profile()
        if not p:
            messagebox.showerror('没有存档', '没找到存档目录。')
            return
        lines = open(p, 'r', encoding='latin-1').read().splitlines()
        lines = fn(lines)
        self.backup.ensure_original(p)
        self.backup.snapshot(p, 'cheat')
        self.backup.write(p, ('\r\n'.join(lines) + '\r\n').encode('latin-1'))

    def unlock_all(self):
        lv = sorted(os.path.splitext(f)[0] for f in os.listdir(self.paths.levels)
                    if f.lower().endswith('.vsc'))
        bugs = sorted(os.path.splitext(f)[0] for f in os.listdir(self.paths.bugs)
                      if f.lower().endswith('.vsc'))

        def fn(lines):
            have = set(l.strip() for l in lines)
            add = ['UnlockLevel "%s"' % x for x in lv
                   if 'UnlockLevel "%s"' % x not in have]
            add += ['UnlockBug "%s"' % x for x in bugs
                    if 'UnlockBug "%s"' % x not in have]
            return lines + add

        self._edit_profile(fn)
        self.lbl_off.configure(text='已全解锁：%d 关 · %d 单位'
                                    % (len(lv), len(bugs)))
        self.status.ok('已写入全解锁')

    def set_essence(self):
        try:
            num = '%.6f' % float(self.v_essence.get())
        except ValueError:
            return

        def fn(lines):
            out, hit = [], False
            for ln in lines:
                if ln.strip().startswith('sp "TotalEssence"'):
                    out.append('sp "TotalEssence" %s' % num)
                    hit = True
                else:
                    out.append(ln)
            if not hit:
                out.append('sp "TotalEssence" %s' % num)
            return out

        self._edit_profile(fn)
        self.lbl_off.configure(text='精华已设为 %s' % num)
        self.status.ok('精华已写入存档')

# -*- coding: utf-8 -*-
"""音频页：音乐 / 音效试听与替换。"""
import os
import struct
import subprocess
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from app import Page
from core import vscdoc
from ui import kit, common
from ui.kit import BG, PANEL, PANEL2, FG, MUTED, DIM, GOLD, OK, ERR, FONT_UI, FONT_UI_B, \
    FONT_SM


def ogg_info(path):
    """解析 Ogg Vorbis 头 + 末尾 granule，返回 (时长秒, 采样率, 声道)。"""
    try:
        with open(path, 'rb') as f:
            data = f.read()
    except OSError:
        return None
    rate, ch = 0, 0
    i = data.find(b'\x01vorbis')
    if i > 0 and i + 16 < len(data):
        ch = data[i + 11]
        rate = struct.unpack_from('<I', data, i + 12)[0]
    # 最后一个 OggS 页的 granule position
    pos = data.rfind(b'OggS')
    dur = None
    if pos >= 0 and rate:
        g = struct.unpack_from('<q', data, pos + 6)[0]
        if g > 0:
            dur = g / float(rate)
    return dur, rate, ch


def fmt_dur(s):
    if not s:
        return '--'
    m, sec = divmod(int(round(s)), 60)
    return '%d:%02d' % (m, sec)


class AudioPage(Page):
    def build(self):
        self.header()
        self.items = []
        self.cur = None
        bar = tk.Frame(self, bg=BG)
        bar.pack(fill='x', padx=22, pady=(0, 8))
        self.v_grp = tk.StringVar(value='全部')
        cb = ttk.Combobox(bar, textvariable=self.v_grp, width=8, state='readonly',
                          values=['全部', '音乐', '音效'])
        cb.pack(side='left')
        cb.bind('<<ComboboxSelected>>', lambda e: self.fill())
        self.q = tk.StringVar()
        tk.Label(bar, text='搜索', bg=BG, fg=MUTED, font=FONT_SM).pack(side='left', padx=(14, 4))
        tk.Entry(bar, textvariable=self.q, bg=PANEL2, fg=FG, insertbackground=FG,
                 relief='flat', width=18).pack(side='left', ipady=4)
        self.q.trace_add('write', lambda *a: self.fill())
        self.lbl_cnt = tk.Label(bar, text='', bg=BG, fg=MUTED, font=FONT_SM)
        self.lbl_cnt.pack(side='left', padx=10)
        ttk.Button(bar, text='导入音频（自动转OGG）',
                   command=self._import_audio, style='Accent.TButton').pack(side='right', padx=3)
        ttk.Button(bar, text='转换目录里的非OGG',
                   command=self._convert_dir).pack(side='right', padx=3)
        ttk.Button(bar, text='打开音乐目录',
                   command=lambda: os.startfile(self.paths.music)).pack(side='right', padx=3)
        ttk.Button(bar, text='打开音效目录',
                   command=lambda: os.startfile(self.paths.sfx)).pack(side='right', padx=3)

        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True, padx=22, pady=(0, 16))
        left = tk.Frame(body, bg=PANEL)
        left.pack(side='left', fill='both', expand=True)
        tvf, self.tv = kit.make_tree(
            left, [('n', '文件'), ('t', '分组'), ('d', '时长'), ('s', '大小')],
            {'n': 230, 't': 70, 'd': 80, 's': 100}, height=18)
        tvf.pack(fill='both', expand=True, padx=2, pady=2)
        self.tv.bind('<<TreeviewSelect>>', lambda e: self.on_pick())
        self.tv.bind('<Double-1>', lambda e: self.play())

        right = tk.Frame(body, bg=BG, width=330)
        right.pack(side='left', fill='y', padx=(12, 0))
        right.pack_propagate(False)
        card = kit.Card(right, '选中文件')
        card.pack(fill='x')
        self.info = tk.Label(card.content, text='（在左侧选一个文件）', bg=PANEL,
                             fg=MUTED, font=FONT_SM, anchor='w', justify='left')
        self.info.pack(fill='x')
        bf = tk.Frame(card.content, bg=PANEL)
        bf.pack(fill='x', pady=(8, 0))
        ttk.Button(bf, text='播放', command=self.play,
                   style='Accent.TButton').pack(fill='x', pady=2)
        ttk.Button(bf, text='替换…', command=self.replace).pack(fill='x', pady=2)
        ttk.Button(bf, text='还原原版', command=self.restore).pack(fill='x', pady=2)
        ttk.Button(bf, text='在资源管理器中显示', command=self.reveal).pack(fill='x', pady=2)

        card2 = kit.Card(right, '关卡音乐使用情况')
        card2.pack(fill='both', expand=True, pady=(10, 0))
        self.usage = tk.Text(card2.content, bg=PANEL2, fg=MUTED, relief='flat',
                             font=FONT_SM, height=12, wrap='word', padx=8, pady=6)
        self.usage.pack(fill='both', expand=True)

        self.scan()
        self.fill()
        self.build_usage()

    # ------------------------------------------------------------------
    def scan(self):
        self.items = []
        for kind, d in (('音乐', self.paths.music), ('音效', self.paths.sfx)):
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                if not fn.lower().endswith('.ogg'):
                    continue
                p = os.path.join(d, fn)
                st = os.stat(p)
                self.items.append(dict(path=p, name=fn[:-4], kind=kind,
                                       size=st.st_size,
                                       mtime=st.st_mtime))

    def fill(self):
        grp = self.v_grp.get()
        q = self.q.get().strip().lower()
        self.tv.delete(*self.tv.get_children())
        self._view = []
        for it in self.items:
            if grp != '全部' and it['kind'] != grp:
                continue
            if q and q not in it['name'].lower():
                continue
            self._view.append(it)
        for i, it in enumerate(self._view):
            if 'dur' not in it:
                it['dur'], it['rate'], it['ch'] = ogg_info(it['path'])
            self.tv.insert('', 'end', iid=str(i),
                           values=[it['name'], it['kind'], fmt_dur(it.get('dur')),
                                   '%.0f KB' % (it['size'] / 1024.0)],
                           tags=('odd' if i % 2 else 'even',))
        self.lbl_cnt.configure(text='%d 个文件' % len(self._view))

    def on_pick(self):
        sel = self.tv.selection()
        if not sel:
            return
        it = self._view[int(sel[0])]
        self.cur = it
        dur, rate, ch = it.get('dur'), it.get('rate'), it.get('ch')
        self.info.configure(
            text='%s\n%s\n\n时长：%s\n采样率：%s Hz\n声道：%s\n大小：%.1f KB\n\n%s'
                 % (it['name'], it['kind'],
                    fmt_dur(dur), rate or '?', ch or '?',
                    it['size'] / 1024.0,
                    os.path.basename(it['path'])))
        self.status.info('已选中 %s' % it['name'])

    # ---------------------------------------------------------- 任意格式导入
    AUDIO_EXT = ('.ogg', '.wav', '.flac', '.mp3', '.aiff', '.aif', '.au',
                 '.caf', '.w64', '.rf64', '.opus', '.m4a', '.aac', '.wma')

    def _to_ogg(self, src, dst):
        """用 libsndfile 流式转成 OGG/Vorbis（分块读写，长音频也不会爆内存）。"""
        import soundfile as sf
        import numpy as np
        with sf.SoundFile(src, 'r') as fin:
            rate = int(fin.samplerate)
            ch = fin.channels
            out_ch = 2 if ch != 1 else 2
            total = 0
            with sf.SoundFile(dst, 'w', rate, out_ch,
                              format='OGG', subtype='VORBIS') as fout:
                while True:
                    buf = fin.read(44100, dtype='float32', always_2d=True)
                    if buf.size == 0:
                        break
                    if buf.shape[1] == 1:
                        buf = np.repeat(buf, 2, axis=1)
                    elif buf.shape[1] > 2:
                        buf = buf[:, :2]
                    fout.write(buf)
                    total += buf.shape[0]
        if total == 0:
            raise ValueError('读到的音频是空的')
        return rate, 2, total / float(rate)

    def _pick_target_dir(self):
        from tkinter import simpledialog
        d = tk.Toplevel(self)
        d.title('放到哪里')
        d.configure(bg=BG)
        d.transient(self)
        d.grab_set()
        d.geometry('320x150')
        tk.Label(d, text='把音频放在哪个目录？', bg=BG, fg=FG, font=FONT_SM).pack(pady=12)
        res = {'v': None}

        def pick(v):
            res['v'] = v
            d.destroy()

        f = tk.Frame(d, bg=BG)
        f.pack()
        ttk.Button(f, text='音乐 music', command=lambda: pick(self.paths.music),
                   style='Accent.TButton').pack(side='left', padx=6)
        ttk.Button(f, text='音效 sfx', command=lambda: pick(self.paths.sfx)).pack(side='left', padx=6)
        self.wait_window(d)
        return res['v']

    def _import_audio(self):
        src = filedialog.askopenfilename(
            title='选择音频文件（任意格式，会自动转成 OGG）',
            filetypes=[('音频文件', '*.ogg *.wav *.flac *.mp3 *.aiff *.aif *.au *.caf *.opus *.m4a *.aac'),
                       ('所有文件', '*.*')])
        if not src:
            return
        target = self._pick_target_dir()
        if not target:
            return
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = os.path.join(target, stem + '.ogg')
        if os.path.exists(dst):
            if not messagebox.askyesno('已存在', '%s 已存在，覆盖吗？' % os.path.basename(dst)):
                return
        try:
            rate, ch, dur = self._to_ogg(src, dst)
        except Exception as e:
            messagebox.showerror(
                '转换失败',
                '%s\n\n可能是这个格式 libsndfile 读不了（比如 m4a/aac/wma）。\n'
                '支持的：OGG / WAV / FLAC / MP3 / AIFF / AU / OPUS 等。' % e)
            return
        self.scan()
        self.fill()
        self.status.ok('已转换：%s → %s（%d Hz / %d 声道 / %.0f 秒）'
                       % (os.path.basename(src), os.path.basename(dst), rate, ch, dur))

    def _convert_dir(self):
        """把音乐/音效目录里不是 .ogg 的音频批量转成 .ogg（保留原文件）。"""
        targets = []
        for d in (self.paths.music, self.paths.sfx):
            if not os.path.isdir(d):
                continue
            for fn in sorted(os.listdir(d)):
                low = fn.lower()
                if low.endswith('.ogg'):
                    continue
                if not low.endswith(self.AUDIO_EXT):
                    continue
                targets.append(os.path.join(d, fn))
        if not targets:
            messagebox.showinfo('没有需要转换的', '音乐/音效目录里都是 .ogg。')
            return
        if not messagebox.askyesno(
                '批量转换',
                '发现 %d 个非 OGG 音频：\n%s\n\n要全部转成同名 .ogg 吗？（原文件保留）'
                % (len(targets), '\n'.join(os.path.basename(t) for t in targets[:8]))):
            return
        ok, fail = 0, []
        for src in targets:
            dst = os.path.splitext(src)[0] + '.ogg'
            try:
                self._to_ogg(src, dst)
                ok += 1
            except Exception as e:
                fail.append('%s：%s' % (os.path.basename(src), e))
        self.scan()
        self.fill()
        if fail:
            messagebox.showwarning('部分失败', '成功 %d 个，失败 %d 个：\n%s'
                                   % (ok, len(fail), '\n'.join(fail[:6])))
        else:
            self.status.ok('已转换 %d 个音频为 OGG' % ok)

    def play(self):
        if not self.cur:
            return
        try:
            os.startfile(self.cur['path'])
            self.status.info('已用系统播放器打开 %s' % self.cur['name'])
        except OSError as e:
            self.status.error('播放失败：%s' % e)

    def reveal(self):
        if not self.cur:
            return
        subprocess.Popen(['explorer', '/select,', self.cur['path']])

    def replace(self):
        if not self.cur:
            return
        p = filedialog.askopenfilename(title='选择要替换成的 .ogg（或 .wav/.mp3，但游戏只认 ogg）',
                                       filetypes=[('音频', '*.ogg *.wav *.mp3'), ('全部', '*.*')])
        if not p:
            return
        if not p.lower().endswith('.ogg'):
            if not messagebox.askyesno('不是 ogg',
                                       '游戏只读取 .ogg。仍然用这个文件覆盖吗？'):
                return
        if not messagebox.askyesno('替换', '用\n%s\n覆盖\n%s ？' % (os.path.basename(p),
                                                              self.cur['path'])):
            return
        with open(p, 'rb') as f:
            data = f.read()
        try:
            self.backup.write(self.cur['path'], data)
        except Exception as e:
            self.status.error('替换失败：%s' % e)
            return
        self.status.ok('%s 已替换（旧文件已备份）' % self.cur['name'])
        self.cur = None
        self.scan()
        self.fill()

    def restore(self):
        if not self.cur:
            return
        if not self.backup.has_original(self.cur['path']):
            messagebox.showinfo('没有原版', '这个音频还没有备份过。')
            return
        if not messagebox.askyesno('还原', '还原 %s 的原始音频？' % self.cur['name']):
            return
        self.backup.restore_original(self.cur['path'])
        self.status.ok('已还原')
        self.scan()
        self.fill()

    # ------------------------------------------------------------------
    def build_usage(self):
        used = {}
        for fn in sorted(os.listdir(self.paths.levels)):
            if not fn.endswith('.vsc'):
                continue
            doc = vscdoc.VscDoc.load(os.path.join(self.paths.levels, fn))
            m = doc.get('Music', '')
            if m:
                used.setdefault(m, []).append(fn[:-4])
        have = {it['name'] for it in self.items if it['kind'] == '音乐'}
        lines = ['关卡 sp Music <名字>  →  data/audio/music/<名字>.ogg', '']
        for m in sorted(used):
            mark = 'OK ' if m in have else '缺失'
            lines.append('%s %-10s %d 关：%s' % (mark, m, len(used[m]),
                                                 ', '.join(used[m][:6])))
        unused = sorted(have - set(used))
        if unused:
            lines.append('')
            lines.append('没有被任何关卡引用：' + ', '.join(unused))
        others = [it['name'] for it in self.items
                  if it['kind'] == '音乐' and not it['name'].lower().endswith('')]
        self.usage.delete('1.0', 'end')
        self.usage.insert('1.0', '\n'.join(lines))

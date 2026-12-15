# -*- coding: utf-8 -*-
"""BugBits 完全修改器 —— 主窗口。"""
import os
import sys
import time
import traceback
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

if __name__ == '__main__' and not getattr(sys, 'frozen', False):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import gamepaths
from ui import kit

# v2.00：先按设置切好主题 / 色盲 / 皮肤，再导入颜色名——页面模块之后 import
# ui.kit 时拿到的就是当前主题的颜色。
try:
    _ui_set = gamepaths.load_settings()
    kit.configure(theme=_ui_set.get('theme', 'dark'),
                  colorblind=bool(_ui_set.get('colorblind')),
                  skin=_ui_set.get('skin', 'flat'),
                  rainbow=_ui_set.get('rainbow', True))
except Exception:
    kit.configure('dark')

from ui import backup_ui
from ui.kit import BG, NAV, PANEL, PANEL2, BORDER, FG, MUTED, DIM, ACCENT, GOLD, \
    OK, ERR, FONT_UI, FONT_UI_B, FONT_SM, FONT_TITLE

# 1.98-2：所有弹出窗口统一放大一倍、并出现在呼出按钮（鼠标）附近
tk.Toplevel = kit.BigToplevel

APP_TITLE = 'Bugbits 完全编辑器'
APP_VER = 'v2.00'
APP_AUTHOR = 'Mz_梦泽&蓝色大肥鱼🐳_DSH'


def enable_dpi():
    """让 Tk 使用物理像素，避免 125%/150% 缩放下界面被放大截断。"""
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


enable_dpi()

PAGES = [
    ('dashboard', '总览', '游戏信息 / 主程序 / 一键备份', 'ui.page_dashboard', 'DashboardPage'),
    ('bugs', '单位', '虫子数值、动画、音效、模型', 'ui.page_bugs', 'BugsPage'),
    ('buginfo', '图鉴', '商店价格、解锁顺位、按键图片', 'ui.page_buginfo', 'BugInfoPage'),
    ('levels', '关卡', '关卡配置、地图位置可视化、前置关卡', 'ui.page_levels', 'LevelsPage'),
    ('worlds', '世界', '地图路径、出生点、道具、雾与相机', 'ui.page_worlds', 'WorldsPage'),
    ('terrain', '地形', '地表高度雕刻（画笔抬升 / 压低 / 平整）', 'ui.page_terrain', 'TerrainPage'),
    ('models', '模型', 'v3d 模型预览、导出 OBJ、整体变换', 'ui.page_models', 'ModelsPage'),
    ('convert', '模型转换', 'OBJ ⇄ V3D 互转 + 模型替换', 'ui.page_convert', 'ConvertPage'),
    ('textures', '贴图', '贴图的浏览、导出与替换', 'ui.page_textures', 'TexturesPage'),
    ('audio', '音频', '音乐与音效的试听与替换', 'ui.page_audio', 'AudioPage'),
    ('text', '文本', '语言文本批量编辑 + 新字自动入字库', 'ui.page_text', 'TextPage'),
    ('save', '存档', '存档选择 / 一键通关 / 成就·香精', 'ui.page_save', 'SavePage'),
    ('cheats', '作弊', '检测游戏 / 关卡数值 / 一键解锁', 'ui.page_cheats', 'CheatsPage'),
    ('combat', '战斗属性', '单位暴击 / 吸血 / 光环（需 d3d9.dll）', 'ui.page_combat', 'CombatPage'),
    ('aura', '光圈', '单位出场光圈、公告文本与颜色', 'ui.page_aura', 'AuraPage'),
    ('tools', '工具', '备份管理、一键还原、引用检查', 'ui.page_tools', 'ToolsPage'),
    ('settings', '设置', '主题 / 字号 / 色盲 / 备份管理', 'ui.page_settings', 'SettingsPage'),
]


def preload_pages():
    """静态 import 一次，保证 PyInstaller 能把页面模块打进 exe。"""
    from ui import (page_dashboard, page_bugs, page_buginfo, page_levels,  # noqa: F401
                    page_worlds, page_terrain, page_models, page_convert, page_aura,
                    page_textures, page_audio, page_text, page_save, page_tools,
                    page_cheats, page_combat, page_settings)


class Page(tk.Frame):
    key = ''
    title = ''
    subtitle = ''

    def __init__(self, app):
        tk.Frame.__init__(self, app.content, bg=BG)
        self.app = app
        self.paths = app.paths
        self.backup = app.backup
        self.status = app.status          # 状态栏对象（覆盖下面的同名方法）
        self._built = False

    # 子类实现
    def build(self):
        pass

    def on_show(self):
        pass

    def ensure(self):
        if not self._built:
            self._built = True
            try:
                backup_ui.install(self)
            except Exception:
                pass
            self.build()
            self.on_show()

    # 便捷
    def header(self, parent=None):
        parent = parent or self
        box = tk.Frame(parent, bg=BG)
        box.pack(fill='x', padx=22, pady=(18, 6))
        if kit.RAINBOW:
            try:
                if kit.SKIN == 'game':
                    ww = self.winfo_toplevel().winfo_width()
                    w = max(700, min(1800, (ww or 1600) - 214 - 60))
                    hh = max(64, int(kit.font_px(20) * 3.0))
                    lab = kit.RainbowLabel(box, self.title, pt=20, bg=BG,
                                           strip='top.png', width=w, height=hh,
                                           subtitle=self.subtitle, sub_pt=9)
                else:
                    lab = kit.RainbowLabel(box, self.title, pt=20, bg=BG,
                                           subtitle=self.subtitle, sub_pt=9)
                lab.pack(anchor='w')
                return box
            except Exception:
                pass
        if kit.SKIN == 'game':
            try:
                from PIL import ImageTk
                ww = self.winfo_toplevel().winfo_width()
                w = max(700, min(1800, (ww or 1600) - 214 - 60))
                im = kit.banner_image(self.title, self.subtitle, width=w, height=64)
                self._hdr_photo = ImageTk.PhotoImage(im)
                tk.Label(box, image=self._hdr_photo, bg=BG, bd=0).pack(anchor='w')
                return box
            except Exception:
                pass
        tk.Label(box, text=self.title, bg=BG, fg=FG, font=FONT_TITLE,
                 anchor='w').pack(anchor='w')
        if self.subtitle:
            tk.Label(box, text=self.subtitle, bg=BG, fg=MUTED, font=FONT_SM,
                     anchor='w').pack(anchor='w', pady=(2, 0))
        return box

    def scroll_body(self, pad=22):
        sf = kit.ScrollFrame(self, bg=BG)
        sf.pack(fill='both', expand=True)
        holder = tk.Frame(sf.inner, bg=BG)
        holder.pack(fill='both', expand=True, padx=pad, pady=(0, pad))
        return sf, holder

    def status(self):
        return self.app.status


class App(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        try:
            self._ui = gamepaths.load_settings()
        except Exception:
            self._ui = {}
        # 总体字号：换算成 Tk 的 point→pixel 缩放，全局（含硬编码字号）一起变
        try:
            fs = float(self._ui.get('font_scale', 1.0) or 1.0)
            fs = max(0.7, min(1.6, fs))
            if abs(fs - 1.0) > 0.01:
                base = float(self.tk.call('tk', 'scaling'))
                self.tk.call('tk', 'scaling', base * fs)
        except Exception:
            pass
        self.title('%s %s  ·  作者 %s' % (APP_TITLE, APP_VER, APP_AUTHOR))
        self.geometry('1340x860')
        self.minsize(1100, 720)
        self.configure(bg=BG)
        kit.init_style(self)

        self.paths = None
        self.backup = None
        self.pages = {}
        self.current = None

        self._build_top()
        body = tk.Frame(self, bg=BG)
        body.pack(fill='both', expand=True)
        self.nav = tk.Frame(body, bg=NAV, width=214)
        self.nav.pack(side='left', fill='y')
        self.nav.pack_propagate(False)
        self.content = tk.Frame(body, bg=BG)
        self.content.pack(side='left', fill='both', expand=True)
        self.status = kit.StatusBar(self)
        self.status.pack(fill='x', side='bottom')

        self.nav_buttons = {}
        self._build_nav()

        self.bind('<F11>', lambda e: self.toggle_fullscreen())
        self.after(80, self._boot)

    # ---------------------------------------------------------------- 顶栏
    def _build_top(self):
        top = tk.Frame(self, bg=NAV, height=54)
        top.pack(fill='x', side='top')
        top.pack_propagate(False)
        top.columnconfigure(2, weight=1)
        left = tk.Frame(top, bg=NAV)
        left.grid(row=0, column=0, sticky='w', padx=(16, 0), pady=8)
        badge = None
        if kit.SKIN == 'game':
            try:
                from PIL import ImageTk
                im = kit.skin_asset('logo.png')
                if im is not None:
                    nh = 46
                    nw = max(1, int(im.width * nh / float(im.height)))
                    self._top_badge = ImageTk.PhotoImage(im.resize((nw, nh)))
                    badge = tk.Label(left, image=self._top_badge, bg=NAV, bd=0)
                    badge.pack(side='left', padx=(0, 8))
            except Exception:
                badge = None
        if badge is None:
            tk.Label(left, text='🐞', bg=NAV, fg=GOLD,
                     font=('Segoe UI Emoji', 15)).pack(side='left')
        ttl = None
        if kit.RAINBOW:
            try:
                ttl = kit.RainbowLabel(left, APP_TITLE, pt=13, bg=NAV,
                                       mode='flame')
                ttl.pack(side='left', padx=(8, 6))
            except Exception:
                ttl = None
        if ttl is None:
            tk.Label(left, text=APP_TITLE, bg=NAV, fg=FG,
                     font=('SimHei', 13, 'bold')).pack(side='left', padx=(8, 6))
        tk.Label(left, text=APP_VER, bg=NAV, fg=DIM, font=FONT_SM).pack(
            side='left', pady=(4, 0))
        tk.Label(left, text='作者', bg=NAV, fg=DIM, font=FONT_SM).pack(
            side='left', padx=(14, 4), pady=(4, 0))
        tk.Label(left, text='Mz_梦泽&蓝色大肥鱼', bg=NAV, fg=GOLD,
                 font=FONT_SM).pack(side='left', pady=(4, 0))
        tk.Label(left, text='🐳', bg=NAV, fg=GOLD,
                 font=('Segoe UI Emoji', 9)).pack(side='left', pady=(4, 0))
        tk.Label(left, text='_DSH', bg=NAV, fg=GOLD, font=FONT_SM).pack(
            side='left', pady=(4, 0))

        self.lbl_game = tk.Label(top, text='未找到游戏目录', bg=NAV, fg=MUTED,
                                 font=FONT_SM, anchor='e', width=52)
        self.lbl_game.grid(row=0, column=1, sticky='e', padx=10)

        bf = tk.Frame(top, bg=NAV)
        bf.grid(row=0, column=3, sticky='e', padx=(0, 12), pady=9)
        ttk.Button(bf, text='切换目录', command=self.pick_game_dir).pack(
            side='left', padx=4)
        ttk.Button(bf, text='选主程序', command=self.choose_exe).pack(
            side='left', padx=4)
        ttk.Button(bf, text='启动游戏', command=self.launch_game).pack(
            side='left', padx=4)
        ttk.Button(bf, text='重新载入', command=self.reload_all).pack(
            side='left', padx=4)
        ttk.Button(bf, text='设置', command=lambda: self.show_page('settings')).pack(
            side='left', padx=4)

    def _build_nav(self):
        if kit.SKIN == 'game':
            try:
                from PIL import ImageTk
                im = kit.skin_asset('logo.png')
                if im is not None:
                    nw = 190
                    nh = max(1, int(im.height * nw / float(im.width)))
                    self._nav_logo = ImageTk.PhotoImage(im.resize((nw, nh)))
                    tk.Label(self.nav, image=self._nav_logo, bg=NAV).pack(
                        pady=(10, 0))
            except Exception:
                pass
        tk.Label(self.nav, text=' 功能分类', bg=NAV, fg=DIM, font=FONT_SM,
                 anchor='w').pack(fill='x', pady=(14, 6), padx=10)
        for key, label, sub, mod, cls in PAGES:
            b = tk.Frame(self.nav, bg=NAV, cursor='hand2')
            b.pack(fill='x')
            stripe = tk.Frame(b, bg=NAV, width=3)
            stripe.pack(side='left', fill='y')
            inner = tk.Frame(b, bg=NAV)
            inner.pack(side='left', fill='x', expand=True)
            t1 = tk.Label(inner, text=label, bg=NAV, fg=MUTED, font=FONT_UI,
                          anchor='w')
            t1.pack(fill='x', padx=12, pady=(7, 0))
            short = sub if len(sub) <= 12 else sub[:11] + '…'
            t2 = tk.Label(inner, text=short, bg=NAV, fg=kit.NAV_SUB,
                          font=('SimHei', 8), anchor='w')
            t2.pack(fill='x', padx=12, pady=(0, 7))
            self.nav_buttons[key] = dict(frame=b, stripe=stripe, inner=inner,
                                         t1=t1, t2=t2)
            for w in (b, inner, t1, t2):
                w.bind('<Button-1>', lambda e, k=key: self.show_page(k))
                w.bind('<Enter>', lambda e, k=key: self._nav_hover(k, True))
                w.bind('<Leave>', lambda e, k=key: self._nav_hover(k, False))

    def _nav_hover(self, key, on):
        if key == self.current:
            return
        nb = self.nav_buttons[key]
        nb['inner'].configure(bg=PANEL if on else NAV)
        for w in (nb['t1'], nb['t2']):
            w.configure(bg=PANEL if on else NAV)

    def _nav_select(self, key):
        for k, nb in self.nav_buttons.items():
            sel = (k == key)
            bg = PANEL2 if sel else NAV
            nb['frame'].configure(bg=bg)
            nb['inner'].configure(bg=bg)
            nb['t1'].configure(bg=bg, fg=GOLD if sel else MUTED)
            nb['t2'].configure(bg=bg, fg=kit.NAV_SUB_SEL if sel else kit.NAV_SUB)
            nb['stripe'].configure(bg=GOLD if sel else bg)

    # ---------------------------------------------------------------- 生命周期
    def _boot(self):
        self._apply_geometry()
        st = gamepaths.load_settings()
        if st.get('fullscreen'):
            self._fullscreen = True
            try:
                self.state('zoomed')
            except Exception:
                try:
                    self.attributes('-fullscreen', True)
                except Exception:
                    pass
        root, exe = '', ''
        last = st.get('last_root') or ''
        if last and os.path.isdir(last) and gamepaths.Paths(last).exists():
            root, exe = last, st.get('last_exe') or ''
        if not root:
            root = gamepaths.discover_game_dir()
            if root:
                exe = st.get('last_exe') or ''
        if root:
            self.set_game_dir(root, exe)
            self.after(300, self._maybe_ask_exe)
        else:
            self.status.warn('未自动找到游戏目录，请点右上角「切换目录」')
        self.show_page('dashboard')
        # 某些系统会在窗口映射后按 DPI 改写尺寸，这里再校正两次
        self.after(350, self._apply_geometry)
        self.after(900, self._apply_geometry)

    def _maybe_ask_exe(self):
        """目录里有多个 exe 时，让使用者挑一个主程序。"""
        if not self.paths:
            return
        exes = self.paths.exes
        if len(exes) <= 1:
            return
        if self.paths._exe and os.path.isfile(self.paths._exe):
            return                      # 之前已经选过
        self.choose_exe(silent=True)

    def _phys_size(self):
        try:
            import ctypes
            import ctypes.wintypes as wt
            hwnd = int(self.frame(), 16)
            r = wt.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
            return (r.right - r.left, r.bottom - r.top)
        except Exception:
            return None

    def _apply_geometry(self):
        """只负责把窗口放到屏幕左上偏中的位置；尺寸用 Tk 的设计尺寸。"""
        try:
            if getattr(self, '_geom_done', False):
                return
            if getattr(self, '_fullscreen', False):
                self._geom_done = True
                return
            self._geom_done = True
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            w = max(1400, min(2062, sw - 30))
            h = max(880, min(1300, sh - 70))
            self.geometry('%dx%d+20+16' % (w, h))
            self.update_idletasks()
        except Exception:
            pass

    def toggle_fullscreen(self):
        """F11：全屏 / 还原。"""
        try:
            if self.state() == 'zoomed':
                self.state('normal')
                self._geom_done = False
                self._apply_geometry()
            else:
                self.state('zoomed')
        except Exception:
            try:
                self.attributes('-fullscreen',
                                not bool(self.attributes('-fullscreen')))
            except Exception:
                pass

    def restart_editor(self):
        """保存设置后重启编辑器（主题 / 字号等需要重启生效）。"""
        import subprocess
        try:
            if getattr(sys, 'frozen', False):
                args = [sys.executable] + sys.argv[1:]
            else:
                args = [sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:]
            cwd = os.path.dirname(os.path.abspath(sys.argv[0]))
            subprocess.Popen(args, cwd=cwd, close_fds=True)
            self.destroy()
        except Exception as e:
            messagebox.showerror('重启失败', str(e))

    def set_game_dir(self, root, exe=''):
        self.paths = gamepaths.Paths(root, exe)
        self.backup = gamepaths.Backup(root)
        self.lbl_game.configure(text=root, fg=OK)
        msg = '已连接：%s' % root
        if self.paths.exe:
            msg += '  主程序：%s' % os.path.basename(self.paths.exe)
        self.status.ok(msg)
        st = gamepaths.load_settings()
        st['last_root'] = root
        if self.paths._exe:
            st['last_exe'] = self.paths._exe
        gamepaths.save_settings(st)
        for key, p in list(self.pages.items()):
            p.destroy()
        self.pages = {}
        self.current = None

    def pick_game_dir(self):
        d = filedialog.askdirectory(
            title='选择游戏目录（里面有主程序 exe 的那一层，任意改版都可以）')
        if not d:
            return
        P = gamepaths.Paths(d)
        if not P.exists():
            messagebox.showerror(
                '目录不对',
                '这个目录里既没有 .exe，也没有 data\\scripts。\n\n'
                '请选择游戏根目录（主程序和 data 文件夹所在的那一层）。')
            return
        if not P.exe:
            messagebox.showwarning(
                '没找到主程序',
                '这个目录里没有 .exe，编辑功能可以用，\n但「启动游戏」会不可用。')
        elif not P.has_data():
            if not messagebox.askyesno(
                    '结构不同',
                    '这个目录里有主程序，但没有 data\\scripts 文件夹。\n\n'
                    '可能选错了层级（有的改版多套了一层文件夹）。\n'
                    '仍然使用这个目录吗？'):
                return
        self.set_game_dir(d)
        self.show_page('dashboard')
        self._maybe_ask_exe()

    # ---------------------------------------------------------------- 主程序
    def choose_exe(self, silent=False):
        """在目录内的多个 exe 里选主程序；只有一个时直接用它。"""
        if not self.paths:
            return
        exes = self.paths.exes
        if not exes:
            if not silent:
                messagebox.showinfo('没有主程序', '这个目录里没有找到 .exe 文件。')
            return
        if len(exes) == 1:
            self.paths.set_exe(exes[0])
            self._remember_exe()
            self.status.ok('主程序：%s' % os.path.basename(exes[0]))
            return
        cur = self.paths.exe
        picked = self._ask_exe(exes, cur)
        if not picked:
            return
        self.paths.set_exe(picked)
        self._remember_exe()
        self.status.ok('主程序已设为：%s' % os.path.basename(picked))
        if self.current == 'dashboard' and 'dashboard' in self.pages:
            self.pages['dashboard'].refresh()

    def _remember_exe(self):
        st = gamepaths.load_settings()
        st['last_root'] = self.paths.root
        st['last_exe'] = self.paths._exe
        gamepaths.save_settings(st)

    def _ask_exe(self, exes, cur=''):
        """弹窗让使用者选主程序，返回选中路径（取消返回 ''）。"""
        dlg = tk.Toplevel(self)
        dlg.title('选择主程序')
        self._exe_dlg = dlg
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.grab_set()
        dlg.resizable(False, False)
        tk.Label(dlg, text='这个目录里有 %d 个可执行文件，请选择启动游戏用哪一个：'
                 % len(exes), bg=BG, fg=FG, font=FONT_UI,
                 anchor='w').pack(anchor='w', padx=18, pady=(16, 8))
        box = tk.Frame(dlg, bg=PANEL2)
        box.pack(fill='both', expand=True, padx=18)
        lb = tk.Listbox(box, bg=PANEL2, fg=FG, font=FONT_UI, relief='flat',
                        highlightthickness=0, bd=0, width=62, height=min(10, len(exes)),
                        selectbackground=kit.SEL, selectforeground=GOLD,
                        activestyle='none')
        lb.pack(fill='both', expand=True, padx=6, pady=6)
        idx0 = 0
        for i, p in enumerate(exes):
            try:
                mb = os.path.getsize(p) / 1048576.0
                t = time.strftime('%Y-%m-%d', time.localtime(os.path.getmtime(p)))
            except OSError:
                mb, t = 0.0, ''
            lb.insert('end', '%s   %.1f MB   %s' % (os.path.basename(p), mb, t))
            if cur and os.path.normcase(p) == os.path.normcase(cur):
                idx0 = i
        lb.selection_set(idx0)
        lb.activate(idx0)
        lb.see(idx0)
        result = {'p': ''}

        def ok(*_a):
            s = lb.curselection()
            if s:
                result['p'] = exes[s[0]]
            dlg.destroy()

        bf = tk.Frame(dlg, bg=BG)
        bf.pack(fill='x', padx=18, pady=14)
        ttk.Button(bf, text='用这个', command=ok,
                   style='Accent.TButton').pack(side='right')
        ttk.Button(bf, text='取消', command=dlg.destroy).pack(side='right', padx=8)
        lb.bind('<Double-Button-1>', ok)
        dlg.bind('<Return>', ok)
        dlg.bind('<Escape>', lambda e: dlg.destroy())
        dlg.update_idletasks()
        try:
            x = self.winfo_rootx() + 120
            y = self.winfo_rooty() + 120
            dlg.geometry('+%d+%d' % (x, y))
        except Exception:
            pass
        self.wait_window(dlg)
        return result['p']

    def reload_all(self):
        if not self.paths:
            return
        for key, p in list(self.pages.items()):
            p.destroy()
        self.pages = {}
        cur = self.current
        self.current = None
        self.show_page(cur or 'dashboard')
        self.status.ok('已重新载入全部数据')

    def restart_as_admin(self):
        """以管理员身份重新启动自己（只在写盘被拒绝时才需要）。"""
        import ctypes
        try:
            exe = sys.executable
            if getattr(sys, 'frozen', False):
                exe = sys.executable
            args = ' '.join('"%s"' % a for a in sys.argv[1:])
            rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args,
                                                     os.path.dirname(exe), 1)
            if rc > 32:
                self.destroy()
                return True
            self.status.error('提权失败（%s），请手动右键“以管理员身份运行”' % rc)
        except Exception as e:
            self.status.error('提权失败：%s' % e)
        return False

    def launch_game(self):
        if not self.paths:
            return
        exe = self.paths.exe
        if not exe:
            if messagebox.askyesno('没有主程序',
                                   '这个目录里没有找到 .exe。\n要重新选择游戏目录吗？'):
                self.pick_game_dir()
            return
        if self.paths.exe_multi and not self.paths._exe:
            self.choose_exe()
            if not self.paths._exe:
                return                      # 没选就不启动
            exe = self.paths.exe
        try:
            import subprocess
            # 关键：工作目录必须是游戏目录，否则引擎用相对路径找不到 data\ 会直接崩
            subprocess.Popen([exe], cwd=os.path.dirname(exe), close_fds=True)
            self.status.info('已启动游戏：%s（工作目录：%s）'
                             % (os.path.basename(exe), os.path.dirname(exe)))
        except Exception as e:
            self.status.error('启动失败：%s' % e)

    # ---------------------------------------------------------------- 页面
    def show_page(self, key):
        if not self.paths:
            if key != 'dashboard':
                self.status.warn('先设置游戏目录')
                key = 'dashboard'
        if self.current == key and key in self.pages:
            return
        for p in self.pages.values():
            p.pack_forget()
        page = self.pages.get(key)
        if page is None:
            page = self._create_page(key)
            if page is None:
                return
            self.pages[key] = page
        page.pack(fill='both', expand=True)
        self.current = key
        self._nav_select(key)
        try:
            page.ensure()
            page.on_show()
        except Exception as e:
            traceback.print_exc()
            self.status.error('页面出错：%s' % e)

    def _create_page(self, key):
        spec = [p for p in PAGES if p[0] == key][0]
        mod_name, cls_name = spec[3], spec[4]
        try:
            mod = __import__(mod_name, fromlist=[cls_name])
            cls = getattr(mod, cls_name)
            page = cls(self)
            page.key = key
            page.title = spec[1]
            page.subtitle = spec[2]
            return page
        except Exception as e:
            traceback.print_exc()
            f = tk.Frame(self.content, bg=BG)
            tk.Label(f, text='页面加载失败：%s' % spec[1], bg=BG, fg=ERR,
                     font=kit.FONT_H2).pack(pady=(60, 8))
            tk.Label(f, text='%s' % e, bg=BG, fg=MUTED, font=FONT_SM,
                     wraplength=800, justify='left').pack(padx=40)
            tk.Label(f, text=traceback.format_exc(), bg=BG, fg=DIM,
                     font=('SimHei', 8), justify='left', anchor='w').pack(
                padx=40, pady=10)
            return f


def _log_path():
    base = os.path.dirname(os.path.abspath(sys.argv[0]))
    return os.path.join(base, '启动错误.log')


def install_excepthook():
    """打包成无控制台 exe 后，崩溃信息写到 exe 同目录的日志里。"""
    import traceback as tb

    def hook(exc_type, exc, tbk):
        try:
            with open(_log_path(), 'a', encoding='utf-8') as f:
                f.write('\n===== %s =====\n' % time.strftime('%Y-%m-%d %H:%M:%S'))
                f.write(''.join(tb.format_exception(exc_type, exc, tbk)))
        except Exception:
            pass
    sys.excepthook = hook


def main():
    install_excepthook()
    if '--geom' in sys.argv:
        import ctypes
        import ctypes.wintypes as wt

        def phys(win):
            hwnd = int(win.frame(), 16)
            r = wt.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
            return (r.right - r.left, r.bottom - r.top)

        r = tk.Tk()
        lines = []
        for w in (600, 900, 1200, 1600):
            r.geometry('%dx600' % w)
            r.update()
            time.sleep(0.35)
            r.update()
            lines.append('req_w=%d winfo=%d phys=%s' % (w, r.winfo_width(), phys(r)))
        lines.append('screen=%sx%s scaling=%s' % (r.winfo_screenwidth(),
                                                  r.winfo_screenheight(),
                                                  r.tk.call('tk', 'scaling')))
        r.destroy()
        with open(_log_path(), 'a', encoding='utf-8') as f:
            f.write('\n'.join(lines) + '\n')
        return
    try:
        preload_pages()
    except Exception:
        import traceback
        with open(_log_path(), 'a', encoding='utf-8') as f:
            f.write('\n===== 载入页面失败 =====\n')
            f.write(traceback.format_exc())
        raise
    app = App()
    app.mainloop()


if __name__ == '__main__':
    main()

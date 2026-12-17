# -*- coding: utf-8 -*-
"""BugBits 完全编辑器 —— 路径发现、备份与安全写盘。

所有写操作都遵守三条规则：
  1. 写前把**原始版本**（首次修改时）存到 _备份\\_orig\\<相对路径>；
  2. 写前把**当前版本**存到 _备份\\<文件名>.<时间戳>.bak；
  3. 先写 .tmp 再 os.replace，避免半截文件把游戏搞坏。

1.98 起所有备份都统一放在游戏根目录的 **_备份** 文件夹里（旧的 _backup 仍然兼容读取，
新写入一律进 _备份）。手动「备份当前数据」的快照放在 _备份\\快照\\<时间>_<标签>\\。

兼容原则：**不假定任何固定文件名 / 固定文件数量**。
目录里只要有 .exe 就认为是游戏目录，主程序由使用者选择。
"""
import json
import os
import shutil
import time
import hashlib

BACKUP_DIRNAME = '_备份'
LEGACY_BACKUP_DIRNAME = '_backup'
ORIG_DIRNAME = '_orig'

#: 认定的可执行文件扩展名（.exe 优先；个别改版把主程序做成 .bin，作为后备）
_EXE_EXTS = ('.exe', '.bin')

#: 只是"排序靠前"的参考名，不再作为必需条件
_KNOWN_EXES = ('bubinst.exe', 'bugbits.exe', 'bugbits.bin', 'game.exe',
               'launcher.exe')

# 常见安装位置（只用于加速，找不到会继续扫盘）
_CANDIDATES = [
    r'E:\bubinst',
    r'D:\bubinst',
    r'C:\bubinst',
    r'E:\BugBits',
    r'D:\BugBits',
    r'C:\BugBits',
    r'C:\Program Files (x86)\BugBits',
    r'C:\Program Files\BugBits',
]

#: 目录名里出现这些词时优先当作游戏目录
_HINT_WORDS = ('bugbits', 'bug bits', 'bubinst', '虫虫', '虫子', 'bugs')


def find_exes(root):
    """返回目录内的可执行文件（不限定文件名），按"最可能是主程序"排序。

    只认 .exe；只有当目录里一个 .exe 都没有时，才退回 .bin（个别改版的做法）。
    排序依据：已知名 → 体积大 → 名称。
    """
    out, bins = [], []
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for n in names:
        p = os.path.join(root, n)
        low = n.lower()
        if not low.endswith(_EXE_EXTS):
            continue
        try:
            if not os.path.isfile(p) or os.path.getsize(p) < 20480:
                continue
        except OSError:
            continue
        (out if low.endswith('.exe') else bins).append(p)
    if not out:
        out = bins

    def rank(p):
        n = os.path.basename(p).lower()
        known = 0 if n in _KNOWN_EXES else 1
        try:
            size = -os.path.getsize(p)
        except OSError:
            size = 0
        return (known, size, n)

    out.sort(key=rank)
    return out


def _has_exe(p):
    return bool(find_exes(p))


def _looks_like_game(p):
    """有主程序（任意 .exe）就认作游戏目录；不要求 data 结构完全一致。"""
    return os.path.isdir(p) and _has_exe(p)


def _score(p):
    """越大越像游戏根目录。只用于自动探测时的排序，不作硬性门槛。"""
    s = 0
    if os.path.isdir(os.path.join(p, 'data', 'scripts')):
        s += 100
    if os.path.isdir(os.path.join(p, 'data')):
        s += 20
    for n in _KNOWN_EXES:
        if os.path.isfile(os.path.join(p, n)):
            s += 40
            break
    low = os.path.basename(p).lower()
    if any(w in low for w in _HINT_WORDS):
        s += 10
    return s


def discover_candidates(hint=''):
    """列出所有像游戏目录的路径（按可能性排序，已去重）。

    hint 里给出的目录永远排最前——使用者亲手指定的目录优先于自动扫描。
    """
    seen, out, pri = set(), [], {}

    def add(p, deep=True, hint_item=False):
        p = os.path.abspath(p)
        k = p.lower()
        if k in seen or not _looks_like_game(p):
            return
        seen.add(k)
        out.append(p)
        pri[k] = 0 if hint_item else 1
        if deep:
            # 有些改版多套了一层，如 bubinst\<版本目录>
            try:
                for n in os.listdir(p):
                    q = os.path.join(p, n)
                    if os.path.isdir(q) and _looks_like_game(q):
                        qa = os.path.abspath(q)
                        if qa.lower() not in seen:
                            seen.add(qa.lower())
                            out.append(qa)
                            pri[qa.lower()] = 0 if hint_item else 1
            except OSError:
                pass

    if hint:
        if os.path.isdir(hint):
            add(hint, hint_item=True)
        # 允许用户直接选到上一级
        for n in ('BugBits', 'bubinst'):
            add(os.path.join(hint, n), hint_item=True)

    for p in _CANDIDATES:
        if os.path.isdir(p):
            add(p)

    for drive in ('C:', 'D:', 'E:', 'F:', 'G:'):
        base = drive + '\\bubinst'
        try:
            if os.path.isdir(base):
                for name in os.listdir(base):
                    add(os.path.join(base, name))
        except OSError:
            pass
        # 盘根下名字里带 bug/bubinst 的目录
        try:
            for name in os.listdir(drive + '\\'):
                low = name.lower()
                if any(w in low for w in _HINT_WORDS):
                    add(os.path.join(drive + '\\', name))
        except OSError:
            pass

    out.sort(key=lambda p: (pri.get(p.lower(), 1), -_score(p), p.lower()))
    return out


def discover_game_dir(hint=''):
    """返回最可能的游戏根目录；找不到返回 ''。给了 hint 且合法时直接用 hint。"""
    if hint and _looks_like_game(hint):
        return os.path.abspath(hint)
    c = discover_candidates(hint)
    return c[0] if c else ''


# ---------------------------------------------------------------- 记住上次选择
def _settings_path():
    base = (os.environ.get('LOCALAPPDATA') or os.environ.get('APPDATA')
            or os.path.expanduser('~'))
    return os.path.join(base, 'BugBits完全编辑器', 'settings.json')


def load_settings():
    try:
        with open(_settings_path(), 'r', encoding='utf-8') as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_settings(d):
    try:
        p = _settings_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(d, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


class Paths:
    """游戏目录内的所有位置。"""

    def __init__(self, root, exe=None):
        self.root = root
        self._exe = ''
        if exe:
            try:
                if (os.path.normcase(os.path.abspath(os.path.dirname(exe)))
                        == os.path.normcase(os.path.abspath(root))):
                    self._exe = exe
            except OSError:
                pass

    # ---- 目录 ----
    @property
    def data(self): return os.path.join(self.root, 'data')
    @property
    def scripts(self): return os.path.join(self.data, 'scripts')
    @property
    def bugs(self): return os.path.join(self.scripts, 'bugs')
    @property
    def buginfos(self): return os.path.join(self.scripts, 'buginfos')
    @property
    def levels(self): return os.path.join(self.scripts, 'levels')
    @property
    def worlds_script(self): return os.path.join(self.data, 'worlds')
    @property
    def models(self): return os.path.join(self.data, 'models')
    @property
    def model_bugs(self): return os.path.join(self.models, 'bugs')
    @property
    def model_props(self): return os.path.join(self.models, 'props')
    @property
    def model_worlds(self): return os.path.join(self.models, 'worlds')
    @property
    def textures(self): return os.path.join(self.data, 'textures')
    @property
    def fonts(self): return os.path.join(self.textures, 'fonts')
    @property
    def audio(self): return os.path.join(self.data, 'audio')
    @property
    def music(self): return os.path.join(self.audio, 'music')
    @property
    def sfx(self): return os.path.join(self.audio, 'sfx')
    @property
    def fontmetrics(self): return os.path.join(self.data, 'fontmetrics')
    @property
    def backup(self): return os.path.join(self.root, BACKUP_DIRNAME)

    # ---- 单文件 ----
    @property
    def lang_vln(self): return os.path.join(self.scripts, 'lang4.vln')
    @property
    def lang_chars(self): return os.path.join(self.scripts, 'lang4_chars.vsc')
    # ---- 主程序 ----
    @property
    def exes(self):
        """目录内所有可执行文件（任意名字）。"""
        return find_exes(self.root)

    @property
    def exe(self):
        """当前选定的主程序；没选定就用排序第一个。"""
        if self._exe and os.path.isfile(self._exe):
            # 只认本目录里的 exe（防止上一次选择的目录留下的旧路径）
            try:
                if (os.path.normcase(os.path.abspath(os.path.dirname(self._exe)))
                        == os.path.normcase(os.path.abspath(self.root))):
                    return self._exe
            except OSError:
                pass
        e = self.exes
        return e[0] if e else ''

    def set_exe(self, path):
        self._exe = path or ''

    @property
    def exe_multi(self):
        return len(self.exes) > 1

    def exists(self):
        """有主程序、或有 data\\scripts 就算可用目录（兼容各种改版）。"""
        return bool(self.exe) or os.path.isdir(self.scripts)

    def has_data(self):
        return os.path.isdir(self.scripts)


def appdata_dir():
    base = os.environ.get('APPDATA') or os.path.expanduser('~')
    return os.path.join(base, 'AlderGames', 'BugBits')


_PROFILE_MARKERS = (
    b'PlayerName', b'TotalEssence', b'MissionInProgress',
)


def is_profile_file(path):
    """粗判一个 .vsc 是不是存档：含有存档专属键名即可。"""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) > 8 * 1024 * 1024:
            return False
        with open(path, 'rb') as f:
            head = f.read(256 * 1024)
    except OSError:
        return False
    return any(m in head for m in _PROFILE_MARKERS)


def _scan_profiles_in(d, deep=False):
    out = []
    if not os.path.isdir(d):
        return out
    try:
        names = os.listdir(d)
    except OSError:
        return out
    for n in names:
        p = os.path.join(d, n)
        if os.path.isfile(p) and n.lower().endswith('.vsc'):
            if is_profile_file(p):
                out.append(p)
        elif deep and os.path.isdir(p):
            out += _scan_profiles_in(p, deep=False)
    return out


def profile_dirs(game_dir=None):
    """所有可能放存档的目录（去重，存在的才算）。"""
    dirs = []
    app = os.environ.get('APPDATA') or ''
    loc = os.environ.get('LOCALAPPDATA') or ''
    for base in (app, loc):
        if base:
            d = os.path.join(base, 'AlderGames', 'BugBits')
            if d not in dirs:
                dirs.append(d)
            # 有些改版把存档放进 AlderGames 下的其它子目录
            ag = os.path.join(base, 'AlderGames')
            if os.path.isdir(ag):
                try:
                    for n in os.listdir(ag):
                        q = os.path.join(ag, n)
                        if os.path.isdir(q) and q not in dirs:
                            dirs.append(q)
                except OSError:
                    pass
    # ProgramData（游戏用 CSIDL_COMMON_APPDATA 时）
    prog = os.environ.get('ProgramData') or os.environ.get('ALLUSERSPROFILE') or ''
    # 32 位程序在非管理员下写 ProgramData 会被 UAC 虚拟化到这里
    virt = os.path.join(loc, 'VirtualStore', 'ProgramData') if loc else ''
    for base in (prog, virt):
        if not base:
            continue
        ag = os.path.join(base, 'AlderGames')
        if ag not in dirs:
            dirs.append(ag)
        if os.path.isdir(ag):
            try:
                for n in os.listdir(ag):
                    q = os.path.join(ag, n)
                    if os.path.isdir(q) and q not in dirs:
                        dirs.append(q)
            except OSError:
                pass
    if game_dir:
        for sub in ('', 'saves', 'save', 'data', 'data\\saves'):
            q = os.path.join(game_dir, sub) if sub else game_dir
            if os.path.isdir(q) and q not in dirs:
                dirs.append(q)
    return [d for d in dirs if os.path.isdir(d)]


def profile_dir_tag(path):
    """给存档列表用的位置标签。"""
    p = os.path.normcase(os.path.abspath(path))
    if 'virtualstore' in p:
        return 'VirtualStore'
    if '\\programdata\\' in p:
        return 'ProgramData'
    if '\\appdata\\roaming\\' in p:
        return 'Roaming'
    if '\\appdata\\local\\' in p:
        return 'Local'
    return '游戏目录'


def profile_paths(game_dir=None):
    """找出所有存档文件。

    1.98 起做了更宽的扫描：APPDATA / LOCALAPPDATA 下 AlderGames 的所有子目录，
    以及游戏目录下的若干常见位置；文件名不再限定 profile*，只要内容像存档就收。
    """
    seen = set()
    out = []
    for d in profile_dirs(game_dir):
        for p in _scan_profiles_in(d):
            k = os.path.normcase(os.path.abspath(p))
            if k in seen:
                continue
            seen.add(k)
            out.append(p)
    out.sort(key=lambda x: (os.path.normcase(os.path.dirname(x)),
                            os.path.basename(x).lower()))
    return out


def profile_nickname(path, root=None):
    """从存档里取 PlayerName（取不到就返回空串）。

    中文昵称是游戏自己的字符表编码（不是 GBK/UTF-8），带 root 时用
    data\\scripts\\lang4_chars.vsc 解码；解码失败再退回 latin-1。
    """
    try:
        with open(path, 'rb') as f:
            raw = f.read(2 * 1024 * 1024)
    except OSError:
        return ''
    import re as _re
    m = _re.search(rb'(?im)^\s*sp\s+"PlayerName"\s+"([^"\r\n]*)"', raw)
    if m:
        b = m.group(1)
    else:
        m = _re.search(rb'(?im)^\s*sp\s+PlayerName\s+(\S+)', raw)
        if not m:
            return ''
        b = m.group(1).strip(b'"')
    if root:
        try:
            chars = os.path.join(root, 'data', 'scripts', 'lang4_chars.vsc')
            if os.path.isfile(chars):
                from core.lang import TextCodec
                text = TextCodec(chars).decode(b)
                if text and '\ufffd' not in text:
                    return text
        except Exception:
            pass
    return b.decode('latin-1', 'ignore')


def config_path():
    return os.path.join(appdata_dir(), 'config.vsc')


def rel_to(root, path):
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return os.path.basename(path)


class Backup:
    """备份 / 原始副本 / 安全写入 / 还原。"""

    def __init__(self, root):
        self.root = root
        self.backup_dir = os.path.join(root, BACKUP_DIRNAME)
        self.orig_dir = os.path.join(self.backup_dir, ORIG_DIRNAME)
        self.legacy_dir = os.path.join(root, LEGACY_BACKUP_DIRNAME)
        self.legacy_orig_dir = os.path.join(self.legacy_dir, ORIG_DIRNAME)

    def _ensure(self, d):
        os.makedirs(d, exist_ok=True)
        return d

    def orig_path(self, path):
        ap = os.path.abspath(path)
        root = os.path.abspath(self.root)
        try:
            inside = os.path.commonpath([ap, root]).lower() == root.lower()
        except ValueError:
            inside = False
        if not inside:
            # 游戏目录外的文件（存档、配置）单独放，并记一份来源清单
            return os.path.join(self.orig_dir, '_external', os.path.basename(ap))
        return os.path.join(self.orig_dir, rel_to(root, ap))

    def ensure_original(self, path):
        """首次修改前留一份原始文件，之后不再覆盖。"""
        if not os.path.isfile(path):
            return None
        dst = self.orig_path(path)
        if os.path.isfile(dst):
            return dst
        self._ensure(os.path.dirname(dst))
        shutil.copy2(path, dst)
        if '_external' in dst:
            try:
                with open(dst + '.src', 'w', encoding='utf-8') as f:
                    f.write(os.path.abspath(path))
            except OSError:
                pass
        return dst

    def snapshot(self, path, tag=None):
        """给当前文件打时间戳备份。"""
        if not os.path.isfile(path):
            return None
        self._ensure(self.backup_dir)
        base = tag or os.path.splitext(os.path.basename(path))[0]
        stamp = time.strftime('%Y%m%d_%H%M%S')
        dst = os.path.join(self.backup_dir, '%s.%s.bak' % (base, stamp))
        i = 1
        while os.path.exists(dst):
            dst = os.path.join(self.backup_dir, '%s.%s_%d.bak' % (base, stamp, i))
            i += 1
        shutil.copy2(path, dst)
        return dst

    def write(self, path, data, make_backup=True):
        """安全写入 bytes。返回备份文件路径。"""
        if isinstance(data, str):
            data = data.encode('latin-1')
        bak = None
        if make_backup and os.path.isfile(path):
            bak = self.snapshot(path)
            self.ensure_original(path)
        tmp = path + '.tmp'
        try:
            with open(tmp, 'wb') as f:
                f.write(data)
            os.replace(tmp, path)
        except PermissionError:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            raise PermissionError(
                '没有写入权限：%s\n\n'
                '解决办法（任选其一）：\n'
                '  1. 右键修改器 → “以管理员身份运行”\n'
                '  2. 双击发布包里的“修复游戏目录写权限.cmd”\n'
                '  3. 把游戏目录换个位置（不要放在 Program Files 之类受保护目录）'
                % path)
        return bak

    def has_original(self, path):
        return os.path.isfile(self.orig_path(path))

    def restore_original(self, path):
        src = self.orig_path(path)
        if not os.path.isfile(src):
            return False
        self.snapshot(path, tag=os.path.splitext(os.path.basename(path))[0] + '.before_restore')
        shutil.copy2(src, path)
        return True

    def list_backups(self):
        out = []
        for d in (self.backup_dir, self.legacy_dir):
            if not os.path.isdir(d):
                continue
            try:
                names = os.listdir(d)
            except OSError:
                continue
            for n in names:
                p = os.path.join(d, n)
                if os.path.isfile(p) and n.lower().endswith('.bak'):
                    out.append((os.path.getmtime(p), p))
        out.sort(reverse=True)
        return [p for _, p in out]

    def list_originals(self):
        out = []
        for d in (self.orig_dir, self.legacy_orig_dir):
            if not os.path.isdir(d):
                continue
            for dp, dn, fns in os.walk(d):
                for fn in fns:
                    out.append(os.path.join(dp, fn))
        return sorted(out)

    def orig_rel(self, orig_file):
        """orig 文件相对它所属的 _orig 目录的路径（兼容旧 _backup）。"""
        for d in (self.orig_dir, self.legacy_orig_dir):
            try:
                inside = os.path.commonpath(
                    [os.path.abspath(orig_file), os.path.abspath(d)]).lower() \
                    == os.path.abspath(d).lower()
            except ValueError:
                inside = False
            if inside:
                return os.path.relpath(orig_file, d)
        return os.path.basename(orig_file)


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest().upper()


def human_size(n):
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return ('%.1f %s' % (n, unit)) if unit != 'B' else ('%d B' % n)
        n /= 1024.0
    return '%d B' % n

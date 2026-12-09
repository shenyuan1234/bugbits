# -*- coding: utf-8 -*-
"""`.vsc` 脚本文件的行级文档模型（Void Engine 脚本）。

设计原则：**只改要改的那几个字符**。
  * 保留每行原始缩进（tab/空格）、引号风格、小数位数、行尾（CRLF/LF）；
  * 修改值时只替换值的文本跨度，其余字节原样保留；
  * 增删行时模仿同文件的书写风格。

文件里出现的行类型：
    sp <Key> <Value>              键值（bug/level 文件里 Key 不带引号）
    sp "<Key>" "<Value>"          键值（world 文件里带引号）
    > "BlockName"                 块开始（world 场景图 / 材质树）
    <                             块结束
    Script "命令 参数..."          关卡剧本
    BugSetup  0 ant 40            关卡初始虫
    SetLanes  0 1                 关卡车道
    UnlockLevel level_02          解锁
    setlight ... / menumode 1     其它全局命令
"""
import re

_QUOTED_KEY = re.compile(r'^sp\s+"((?:[^"\\]|\\.)*)"\s*(.*)$')
_PLAIN_KEY = re.compile(r'^sp\s+([^\s"]+)\s*(.*)$')
_EOL = re.compile(r'\r\n|\n|\r')
_FLOAT = re.compile(r'^-?\d+\.\d+$')
_INT = re.compile(r'^-?\d+$')


def split_tokens(s):
    """按空格切分，尊重双引号；返回 [(token, start, end, quoted)]。"""
    out = []
    i, n = 0, len(s)
    while i < n:
        while i < n and s[i] in ' \t':
            i += 1
        if i >= n:
            break
        if s[i] == '"':
            j = i + 1
            buf = []
            while j < n and s[j] != '"':
                if s[j] == '\\' and j + 1 < n:
                    buf.append(s[j + 1])
                    j += 2
                    continue
                buf.append(s[j])
                j += 1
            out.append((''.join(buf), i, min(j + 1, n), True))
            i = j + 1
        else:
            j = i
            while j < n and s[j] not in ' \t':
                j += 1
            out.append((s[i:j], i, j, False))
            i = j
    return out


def fmt_like(old, new):
    """按原值的书写风格格式化新值（保留小数位数）。"""
    old = (old or '').strip()
    if isinstance(new, float):
        if _FLOAT.match(old):
            dec = len(old.split('.')[1])
            return ('%.' + str(dec) + 'f') % new
        if _INT.match(old) and abs(new - round(new)) < 1e-9:
            return '%d' % int(round(new))
        return repr(float(new))
    if isinstance(new, int):
        return '%d' % new
    return str(new)


class SLine(object):
    """一行脚本。raw 不含行尾。"""

    __slots__ = ('raw', 'eol', 'indent', 'kind', 'key', 'value', 'val_q',
                 'vspan', 'name', 'tokens', 'depth')

    def __init__(self, raw, eol='\r\n'):
        self.raw = raw
        self.eol = eol
        self.indent = raw[:len(raw) - len(raw.lstrip(' \t'))]
        self.kind = 'other'
        self.key = ''
        self.value = ''
        self.val_q = False
        self.vspan = (0, 0)
        self.name = ''
        self.tokens = []
        self.depth = 0
        self._parse()

    def _parse(self):
        body = self.raw.strip()
        if not body:
            self.kind = 'blank'
            return
        if body == '<':
            self.kind = 'close'
            return
        if body.startswith('>'):
            self.kind = 'open'
            t = split_tokens(body[1:])
            self.name = t[0][0] if t else ''
            return
        base = len(self.indent)          # body 在 raw 中的起点
        m = _QUOTED_KEY.match(body) or _PLAIN_KEY.match(body)
        if m:
            self.kind = 'sp'
            self.key = m.group(1)
            self._set_value_part(base + m.start(2), m.group(2))
            return
        self.kind = 'cmd'
        self.tokens = split_tokens(body)

    def _set_value_part(self, abs_start, rest):
        """abs_start: rest 在 raw 中的起始偏移。"""
        lead = len(rest) - len(rest.lstrip(' \t'))
        idx = abs_start + lead
        txt = self.raw[idx:]
        if txt.startswith('"'):
            endq = txt.rfind('"')
            if endq > 0:
                self.value = txt[1:endq]
                self.val_q = True
                self.vspan = (idx, idx + endq + 1)
                return
        self.value = txt
        self.val_q = False
        self.vspan = (idx, len(self.raw))

    # ---- 修改 ----
    def set_value(self, new):
        if self.kind != 'sp':
            raise TypeError('not an sp line')
        txt = fmt_like(self.value, new)
        if self.val_q:
            txt = '"%s"' % txt
        a, b = self.vspan
        seg = self.raw[a:b]
        if seg.strip() == '':
            # 原来是空值（有的行只留一个空格当值），要补回分隔空格
            b = a + len(seg)
            txt = ' ' + txt
        self.raw = self.raw[:a] + txt + self.raw[b:]
        self.value = txt[1:] if txt.startswith(' ') and not self.val_q else txt
        self.vspan = (a, a + len(txt))

    def clone(self):
        ln = SLine(self.raw, self.eol)
        ln.depth = self.depth
        return ln


class VscDoc(object):
    """通用脚本文件。"""

    def __init__(self, path, text):
        self.path = path
        self.lines = []
        self.bom = ''
        if text.startswith('\ufeff'):
            self.bom = '\ufeff'
            text = text[1:]
        parts = re.split(r'(\r\n|\n|\r)', text)
        i = 0
        while i < len(text):
            m = _EOL.search(text, i)
            if not m:
                self.lines.append(SLine(text[i:], ''))
                break
            self.lines.append(SLine(text[i:m.start()], m.group()))
            i = m.end()
        self._reindex()

    # ---- 读入 / 写出 ----
    @classmethod
    def load(cls, path):
        with open(path, 'rb') as f:
            data = f.read()
        return cls(path, data.decode('latin-1'))

    def _reindex(self):
        depth = 0
        for ln in self.lines:
            if ln.kind == 'open':
                ln.depth = depth
                depth += 1
            elif ln.kind == 'close':
                depth = max(0, depth - 1)
                ln.depth = depth
            else:
                ln.depth = depth
        self.depth = depth

    def to_text(self):
        return self.bom + ''.join(ln.raw + ln.eol for ln in self.lines)

    def to_bytes(self):
        return self.to_text().encode('latin-1')

    def changed(self, orig_bytes):
        return self.to_bytes() != orig_bytes

    # ---- 查询 ----
    def find(self, key):
        return [ln for ln in self.lines if ln.kind == 'sp' and ln.key == key]

    def get(self, key, default=''):
        for ln in self.lines:
            if ln.kind == 'sp' and ln.key == key:
                return ln.value
        return default

    def has(self, key):
        return any(ln.kind == 'sp' and ln.key == key for ln in self.lines)

    def set(self, key, value):
        hits = self.find(key)
        if hits:
            hits[0].set_value(value)
            # 重复键一起改，避免游戏读到旧值
            for ln in hits[1:]:
                ln.set_value(value)
            return True
        return False

    def add_sp(self, key, value, quoted_key=False):
        style = self._sp_style()
        txt = style['indent'] + 'sp ' + (('"%s"' % key) if quoted_key or style['qkey'] else key)
        if value is None or value == '':
            txt += ' '
        else:
            txt += ' ' + (('"%s"' % value) if style['qval'] and not _is_number(value) else str(value))
        self.lines.append(SLine(txt, style['eol']))
        self._reindex()
        return self.lines[-1]

    def _sp_style(self):
        qkey = qval = False
        indent = ''
        eol = '\r\n'
        for ln in self.lines:
            if ln.kind == 'sp':
                qkey = ln.raw[len(ln.indent):].startswith('sp "')
                qval = ln.val_q
                indent = ln.indent
                eol = ln.eol
                break
        return dict(qkey=qkey, qval=qval, indent=indent, eol=eol)

    # ---- 结构 ----
    def commands(self, name=None):
        out = [ln for ln in self.lines if ln.kind == 'cmd']
        if name:
            out = [ln for ln in out if ln.tokens and ln.tokens[0][0].lower() == name.lower()]
        return out

    def blocks(self, depth=None):
        """返回 [(line, name, start_idx, end_idx)]。"""
        out = []
        stack = []
        for i, ln in enumerate(self.lines):
            if ln.kind == 'open':
                stack.append((i, ln))
            elif ln.kind == 'close' and stack:
                si, sl = stack.pop()
                if depth is None or sl.depth == depth:
                    out.append((sl, sl.name, si, i))
        out.sort(key=lambda x: x[2])
        return out

    def block_lines(self, start_idx, end_idx):
        return self.lines[start_idx + 1:end_idx]

    def insert_line(self, idx, ln):
        self.lines.insert(idx, ln)
        self._reindex()

    def delete_line(self, ln):
        if ln in self.lines:
            self.lines.remove(ln)
            self._reindex()

    def ensure_eof_newline(self):
        for ln in reversed(self.lines):
            if ln.raw or ln.kind != 'blank':
                if not ln.eol:
                    ln.eol = '\r\n'
                return


def _is_number(s):
    return bool(_FLOAT.match(s) or _INT.match(s))


def load_text_any(path):
    """读文本，优先 UTF-8(带/不带 BOM)，退回 latin-1。返回 (text, encoding)。"""
    with open(path, 'rb') as f:
        b = f.read()
    if b.startswith(b'\xef\xbb\xbf'):
        return b[3:].decode('utf-8', 'replace'), 'utf-8-sig'
    try:
        return b.decode('utf-8'), 'utf-8'
    except UnicodeDecodeError:
        return b.decode('latin-1'), 'latin-1'

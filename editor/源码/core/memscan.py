# -*- coding: utf-8 -*-
"""实时内存读写 / 扫描（作弊页用）。

只做四件事：
  * 按窗口类名找到游戏进程并附加
  * 读一块内存、写一段值
  * 扫描（首次扫描 / 再次扫描）——用于自己定位数值地址
  * 冻结：后台线程定时把值写回去
"""
import ctypes
import struct
import threading
import time
from ctypes import wintypes

kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
user32 = ctypes.WinDLL('user32', use_last_error=True)

PROCESS_ALL = 0x1F0FFF
MEM_COMMIT = 0x1000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01
READABLE = (0x02, 0x04, 0x06, 0x08, 0x20, 0x40, 0x80)

TYPES = {
    'float': ('<f', 4),
    'double': ('<d', 8),
    'int': ('<i', 4),
    'uint': ('<I', 4),
    'short': ('<h', 2),
    'byte': ('<B', 1),
}


class MEMORY_BASIC_INFORMATION(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p),
                ('AllocationBase', ctypes.c_void_p),
                ('AllocationProtect', wintypes.DWORD),
                ('RegionSize', ctypes.c_size_t),
                ('State', wintypes.DWORD),
                ('Protect', wintypes.DWORD),
                ('Type', wintypes.DWORD)]


class Process(object):
    def __init__(self):
        self.hwnd = 0
        self.pid = 0
        self.handle = None
        self.name = ''
        self._lock = threading.Lock()
        self._freeze = {}
        self._thread = None
        self._stop = False

    # ------------------------------------------------------------ 附加
    def find_game(self, class_name='VoidEngine'):
        found = []

        @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
        def cb(hwnd, _lp):
            buf = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, buf, 64)
            if buf.value == class_name:
                p = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
                found.append((hwnd, p.value))
                return False
            return True

        user32.EnumWindows(cb, 0)
        return found[0] if found else (0, 0)

    def attach(self, pid=None, class_name='VoidEngine'):
        self.detach()
        if not pid:
            hwnd, pid = self.find_game(class_name)
            self.hwnd = hwnd
        if not pid:
            return False
        self.pid = pid
        self.handle = kernel32.OpenProcess(PROCESS_ALL, False, pid)
        if not self.handle:
            self.handle = None
            return False
        self.name = "pid %d" % pid
        return True

    def detach(self):
        self.stop_freeze()
        if self.handle:
            try:
                kernel32.CloseHandle(self.handle)
            except Exception:
                pass
        self.handle = None
        self.pid = 0
        self.hwnd = 0

    @property
    def ok(self):
        return bool(self.handle)

    # ------------------------------------------------------------ 读写
    def write(self, addr, data):
        if not self.handle:
            return False
        n = ctypes.c_size_t(0)
        ok = kernel32.WriteProcessMemory(self.handle, ctypes.c_void_p(int(addr)),
                                         data, len(data), ctypes.byref(n))
        return bool(ok) and n.value == len(data)

    def read(self, addr, size):
        if not self.handle:
            return None
        buf = ctypes.create_string_buffer(size)
        n = ctypes.c_size_t(0)
        ok = kernel32.ReadProcessMemory(self.handle, ctypes.c_void_p(int(addr)),
                                        buf, size, ctypes.byref(n))
        if not ok or n.value != size:
            return None
        return buf.raw

    def value(self, addr, kind='float'):
        fmt, size = TYPES[kind]
        raw = self.read(addr, size)
        return None if raw is None else struct.unpack(fmt, raw)[0]

    def set_value(self, addr, kind='float', val=0.0):
        fmt, size = TYPES[kind]
        return self.write(addr, struct.pack(fmt, val))

    # ------------------------------------------------------------ 区域
    def regions(self):
        """枚举可读写内存块：[(base, size), ...]"""
        out = []
        if not self.handle:
            return out
        mbi = MEMORY_BASIC_INFORMATION()
        addr = 0
        while addr < 0x7FFF0000:
            got = kernel32.VirtualQueryEx(self.handle, ctypes.c_void_p(addr),
                                          ctypes.byref(mbi), ctypes.sizeof(mbi))
            if not got:
                break
            base = int(mbi.BaseAddress or 0)
            size = int(mbi.RegionSize or 0)
            if size <= 0:
                break
            prot = mbi.Protect & 0xFF
            if (mbi.State == MEM_COMMIT and not (mbi.Protect & PAGE_GUARD)
                    and prot in READABLE):
                out.append((base, size))
            addr = base + size
        return out

    # ------------------------------------------------------------ 扫描
    def scan(self, kind='float', targets=None, region_limit=(0x10000000, 0x40000000)):
        """首次扫描：targets 是一组值，返回匹配地址列表（numpy 加速）。"""
        import numpy as np
        fmt, size = TYPES[kind]
        np_dtype = {'float': np.float32, 'double': np.float64, 'int': np.int32,
                    'uint': np.uint32, 'short': np.int16, 'byte': np.uint8}[kind]
        targets = [float(t) for t in (targets or [])]
        res = []
        lo, hi = region_limit
        for base, size_r in self.regions():
            if base < lo or base >= hi:
                continue
            raw = self.read(base, size_r)
            if not raw:
                continue
            chunk = (len(raw) // size) * size
            arr = np.frombuffer(raw[:chunk], dtype=np_dtype)
            for t in targets:
                tol = max(1e-6, abs(t) * 1e-5)
                idx = np.nonzero(np.abs(arr.astype(np.float64) - t) <= tol)[0]
                if idx.size:
                    res.extend((base + idx.astype(np.uint64) * size).tolist())
        return sorted(set(res))

    def rescan(self, addrs, kind='float', value=None, mode='eq'):
        fmt, size = TYPES[kind]
        out = []
        for a in addrs:
            v = self.value(a, kind)
            if v is None:
                continue
            if value is None or abs(v - value) <= max(1e-6, abs(value) * 1e-5):
                out.append(a)
        return out


    # ------------------------------------------------------------ 内存分配
    def alloc(self, size=0x1000, protect=0x40):
        kernel32.VirtualAllocEx.restype = ctypes.c_void_p
        kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p,
                                            ctypes.c_size_t, wintypes.DWORD,
                                            wintypes.DWORD]
        addr = kernel32.VirtualAllocEx(self.handle, None, size, 0x3000, protect)
        return int(addr or 0)

    def free(self, addr):
        if not addr:
            return False
        return bool(kernel32.VirtualFreeEx(self.handle, ctypes.c_void_p(int(addr)),
                                           0, 0x8000))

    def protect(self, addr, size, prot=0x40):
        old = wintypes.DWORD()
        ok = kernel32.VirtualProtectEx(self.handle, ctypes.c_void_p(int(addr)),
                                       size, prot, ctypes.byref(old))
        return bool(ok), old.value

    # ------------------------------------------------------------ 冻结
    def set_freeze(self, addr, kind, value):
        with self._lock:
            self._freeze[int(addr)] = (kind, value)
        self._ensure_thread()

    def clear_freeze(self, addr=None):
        with self._lock:
            if addr is None:
                self._freeze.clear()
            else:
                self._freeze.pop(int(addr), None)

    def frozen(self):
        with self._lock:
            return dict(self._freeze)

    def _ensure_thread(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop = False
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self):
        while not self._stop:
            with self._lock:
                items = list(self._freeze.items())
            for addr, (kind, val) in items:
                try:
                    self.set_value(addr, kind, val)
                except Exception:
                    pass
            time.sleep(0.15)

    def stop_freeze(self):
        self._stop = True
        self._freeze.clear()

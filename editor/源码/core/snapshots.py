# -*- coding: utf-8 -*-
"""手动备份 / 还原快照。

每次点「备份当前数据」就在  _备份\\快照\\<时间>_<标签>\\  下建一个快照目录，
里面按原相对路径保存文件的副本，并写一份 manifest.json（记录原始绝对路径，
方便还原）。还原时可从快照列表里挑任意一个，还原前会先把当前状态自动再备份一次。
"""
import json
import os
import shutil
import time

SNAP_DIRNAME = '快照'


class SnapshotStore(object):
    def __init__(self, backup):
        self.backup = backup
        self.root = os.path.join(backup.backup_dir, SNAP_DIRNAME)

    # ---------------------------------------------------------------- 路径
    def _store_key(self, path):
        root = os.path.abspath(self.backup.root)
        ap = os.path.abspath(path)
        try:
            inside = os.path.commonpath([ap, root]).lower() == root.lower()
        except ValueError:
            inside = False
        if inside:
            return os.path.relpath(ap, root)
        return os.path.join('_external', os.path.basename(ap))

    @staticmethod
    def _clean_label(label):
        s = ''.join(ch if ch not in '<>:"/\\|?*' else '_' for ch in (label or '')).strip()
        return s or '备份'

    # ---------------------------------------------------------------- 新建
    def create(self, label, files, note=''):
        """把 files（文件绝对路径列表）存成一个快照，返回快照目录。"""
        files = [os.path.abspath(p) for p in files if os.path.isfile(p)]
        if not files:
            raise ValueError('没有可备份的文件')
        os.makedirs(self.root, exist_ok=True)
        stamp = time.strftime('%Y%m%d_%H%M%S')
        name = '%s_%s' % (stamp, self._clean_label(label))
        d = os.path.join(self.root, name)
        i = 1
        while os.path.exists(d):
            d = os.path.join(self.root, '%s_%d' % (name, i))
            i += 1
        os.makedirs(d, exist_ok=True)
        entries = []
        for p in files:
            key = self._store_key(p)
            dst = os.path.join(d, key)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst)
            entries.append({'src': p, 'rel': key,
                            'size': os.path.getsize(dst),
                            'mtime': os.path.getmtime(dst)})
        meta = {
            'label': label,
            'note': note,
            'time': time.strftime('%Y-%m-%d %H:%M:%S'),
            'created': time.time(),
            'files': entries,
        }
        try:
            with open(os.path.join(d, 'manifest.json'), 'w', encoding='utf-8') as f:
                json.dump(meta, f, ensure_ascii=False, indent=1)
        except OSError:
            pass
        return d

    # ---------------------------------------------------------------- 列表
    def list(self):
        out = []
        if not os.path.isdir(self.root):
            return out
        for n in sorted(os.listdir(self.root)):
            d = os.path.join(self.root, n)
            if not os.path.isdir(d):
                continue
            info = {'dir': d, 'name': n, 'label': n, 'note': '', 'time': '',
                    'created': 0.0, 'files': [], 'size': 0, 'count': 0}
            mf = os.path.join(d, 'manifest.json')
            entries = None
            try:
                with open(mf, 'r', encoding='utf-8') as f:
                    meta = json.load(f)
                info['label'] = meta.get('label') or n
                info['note'] = meta.get('note') or ''
                info['time'] = meta.get('time') or ''
                info['created'] = float(meta.get('created') or 0)
                entries = meta.get('files') or []
            except Exception:
                entries = None
            if entries is None:
                entries = []
                for dp, dn, fns in os.walk(d):
                    for fn in fns:
                        if fn == 'manifest.json':
                            continue
                        p = os.path.join(dp, fn)
                        rel = os.path.relpath(p, d)
                        entries.append({'src': '', 'rel': rel,
                                        'size': os.path.getsize(p)})
            info['files'] = entries
            info['count'] = len(entries)
            info['size'] = sum(int(e.get('size') or 0) for e in entries)
            if not info['created']:
                try:
                    info['created'] = os.path.getmtime(d)
                except OSError:
                    pass
            if not info['time']:
                try:
                    info['time'] = time.strftime(
                        '%Y-%m-%d %H:%M:%S', time.localtime(info['created']))
                except Exception:
                    info['time'] = n
            out.append(info)
        out.sort(key=lambda x: x.get('created') or 0, reverse=True)
        return out

    # ---------------------------------------------------------------- 还原
    def restore(self, info, safety=True):
        """把某个快照里的文件拷回原位置。返回成功文件数。"""
        files = [e.get('src') for e in info.get('files', [])
                 if e.get('src') and os.path.isfile(e.get('src', ''))]
        if safety and files:
            try:
                self.create('还原前自动备份', files, note='还原前自动备份')
            except Exception:
                pass
        n = 0
        for e in info.get('files', []):
            src = os.path.join(info['dir'], e.get('rel', ''))
            dst = e.get('src') or ''
            if not dst or not os.path.isfile(src):
                continue
            try:
                parent = os.path.dirname(dst)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                shutil.copy2(src, dst)
                n += 1
            except OSError:
                pass
        return n

    def delete(self, info):
        shutil.rmtree(info.get('dir', ''), ignore_errors=True)

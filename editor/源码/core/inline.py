# -*- coding: utf-8 -*-
"""就地编辑语言文本：读/写 lang4.vln（带备份与编码校验）。"""
import os

from core.lang import TextCodec, VlnFile


def _codec_vln(paths):
    codec = TextCodec(paths.lang_chars)
    vln = VlnFile(paths.lang_vln, codec)
    return codec, vln


def get_text(paths, key):
    """读取语言键对应的文本；键为空或不存在返回 ''。"""
    if not key:
        return ''
    try:
        codec, vln = _codec_vln(paths)
        return vln.get(key, '')
    except Exception:
        return ''


def set_text(paths, backup, key, text):
    """把文本写回 lang4.vln；无法编码的字符会抛 ValueError。"""
    if not key:
        raise ValueError('这个字段还没有语言键，先填键名')
    codec, vln = _codec_vln(paths)
    try:
        raw = codec.encode(text)
        if codec.decode(raw) != text:
            raise ValueError('字库里缺少字符，请到「文本」页添加后再改')
    except ValueError:
        raise
    except Exception as e:
        raise ValueError('编码失败：%s' % e)
    before = len(vln.pairs)
    vln.set(key, text)
    if getattr(vln, 'tail', b'') and len(vln.tail) > 0:
        raise ValueError('语言文件结构异常（尾部有 %d 字节未解析），已阻止写入以免丢文本'
                         % len(vln.tail))
    if len(vln.pairs) < before:
        raise ValueError('写入会导致文本条目减少（%d -> %d），已阻止'
                         % (before, len(vln.pairs)))
    backup.ensure_original(paths.lang_vln)
    backup.snapshot(paths.lang_vln, 'inline')
    backup.write(paths.lang_vln, vln.to_bytes())
    for mod in ('ui.common', 'core.common'):
        try:
            __import__(mod, fromlist=['clear_lang_cache']).clear_lang_cache()
            break
        except Exception:
            continue
    return True


def key_exists(paths, key):
    if not key:
        return False
    try:
        codec, vln = _codec_vln(paths)
        return any(k == key for k, _ in vln.pairs)
    except Exception:
        return False


def missing_chars(paths, text):
    """返回 text 里字库中没有、需要新做字形的字符。"""
    try:
        codec, _ = _codec_vln(paths)
        return codec.unsafe_chars(text)
    except Exception:
        return []


def add_glyphs(paths, text):
    """把 text 里缺的字符渲染进字库，返回新增的字。"""
    from core.font import FontSet
    chars = missing_chars(paths, text)
    if not chars:
        return []
    fonts = FontSet(paths.root)
    free = fonts.free_slots()
    if len(chars) > len(free):
        # 只回收「任何文本里都没出现」的字形，绝不会牺牲正在用的字
        from core.font import collect_used_chars
        used = set(collect_used_chars(paths).keys())
        fonts.recycle(used, backup=True)
        fonts = FontSet(paths.root)
        free = fonts.free_slots()
        if len(chars) > len(free):
            raise ValueError(
                '字库已满：需要 %d 个新字形，回收未用字形后只剩 %d 个。\n'
                '游戏字库固定 1024 格（图集扩容引擎不支持），请改用更短的文字，'
                '或在工具页手动释放不用的字。' % (len(chars), len(free)))
    added = fonts.add_chars(chars)
    fonts.flush(backup=True)
    fonts.append_map(added)
    return chars

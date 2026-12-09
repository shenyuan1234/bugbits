# -*- coding: utf-8 -*-
"""`.vtx` 贴图容器（Void Engine）。

格式::

    u32 width
    u32 height
    u32 field2          # 多为 width，个别文件是"内容宽度"/垃圾值 —— 原样保留
    u32 field3          # 同上
    u8  pixels[w*h*4]   # BGRA，**上下翻转**存储
    [可选尾部 26 字节 TGA 页脚]

工具约定：读写都保留 16 字节头与尾部（不重新计算 field2/field3），
因此未修改的贴图 byte-for-byte 还原；替换像素时尺寸强制不变。
"""
import os
import struct

import numpy as np
from PIL import Image


class VtxError(Exception):
    pass


class Vtx(object):
    def __init__(self, path=''):
        self.path = path
        self.width = 0
        self.height = 0
        self.header = b''
        self.footer = b''
        self.missing = 0
        self.image = None

    @classmethod
    def load(cls, path):
        with open(path, 'rb') as f:
            data = f.read()
        if len(data) < 16:
            raise VtxError('文件太小')
        v = cls(path)
        v.width, v.height = struct.unpack_from('<2I', data, 0)
        if not (0 < v.width <= 8192 and 0 < v.height <= 8192):
            raise VtxError('尺寸异常：%d x %d' % (v.width, v.height))
        need = v.width * v.height * 4
        v.header = data[:16]
        body = data[16:16 + need]
        v.missing = max(0, need - len(body))      # 少数文件被截断，补 0 保住可读性
        if v.missing:
            body = body + b'\x00' * v.missing
        v.footer = data[16 + need:]
        # 引擎采样方向：文件里的像素是「左右镜像」存的，这里还原成游戏里看到的样子
        arr = np.frombuffer(body, dtype=np.uint8, count=need).reshape(
            v.height, v.width, 4)
        v.image = Image.fromarray(np.ascontiguousarray(arr[:, :, [2, 1, 0, 3]]), 'RGBA')
        return v

    # ---- 保存 ----
    def to_bytes(self):
        img = self.image.convert('RGBA')
        if img.size != (self.width, self.height):
            raise VtxError('尺寸被改变：%s -> %s' % ((self.width, self.height), img.size))
        arr = np.array(img)
        bgra = arr[:, :, [2, 1, 0, 3]]
        body = np.ascontiguousarray(bgra).tobytes()
        if self.missing:
            body = body[:len(body) - self.missing]
        return self.header + body + self.footer

    def save(self, path=None, backup=None):
        path = path or self.path
        data = self.to_bytes()
        if backup is not None:
            backup.write(path, data)
        else:
            with open(path + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(path + '.tmp', path)
        return path

    def set_image(self, img):
        """换成同尺寸的新图（自动等比适配 + 居中）。"""
        self.image = fit_image(img, self.width, self.height)

    def thumbnail(self, size=(160, 160), bg=(30, 32, 38)):
        img = self.image.copy()
        img.thumbnail(size, Image.LANCZOS)
        canvas = Image.new('RGBA', size, bg + (255,))
        canvas.alpha_composite(img, ((size[0] - img.width) // 2,
                                     (size[1] - img.height) // 2))
        return canvas.convert('RGB')

    def average_color(self):
        a = np.array(self.image, dtype=np.float64)
        mask = a[:, :, 3] > 8
        if not mask.any():
            return (160, 160, 160)
        rgb = a[:, :, :3][mask]
        return tuple(int(x) for x in rgb.mean(axis=0))


def fit_image(img, w, h):
    src = img.convert('RGBA')
    if src.size == (w, h):
        return src
    scale = min(w / float(src.width), h / float(src.height))
    nw = max(1, int(src.width * scale))
    nh = max(1, int(src.height * scale))
    src = src.resize((nw, nh), Image.LANCZOS)
    canvas = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    canvas.alpha_composite(src, ((w - nw) // 2, (h - nh) // 2))
    return canvas


# ---- 便捷函数 ----
def load(path):
    return Vtx.load(path)


def load_image(path):
    return Vtx.load(path).image


def save_image(path, img):
    v = Vtx.load(path)
    v.set_image(img)
    return v.save()


def thumbnail(path, size=(160, 160)):
    return Vtx.load(path).thumbnail(size)


def average_color(path):
    return Vtx.load(path).average_color()


def info(path):
    v = Vtx.load(path)
    return dict(width=v.width, height=v.height, size=os.path.getsize(path),
                footer=len(v.footer))

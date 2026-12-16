# -*- coding: utf-8 -*-
"""选虫界面「翻页」补丁（兼容旧接口）。

真正的实现和注册表在 core.patches（v2.00 通用补丁框架）里，
这里保留原来的函数名，方便旧代码 / 脚本继续调用。
"""
from core import patches

PATCH = patches.by_id('paging')
SECT_NAME = PATCH.sect_name
SECT_SIZE = PATCH.sect_size
EXPECT_NUM_SECTIONS = PATCH.base['nsec']
EXPECT_FILE_SIZE = PATCH.base['file_size']
EXPECT_NEW_RVA = PATCH.sect_rva
SITES = PATCH.sites


def bbmod_bytes():
    return PATCH.sect_data()


def inspect_data(data):
    return PATCH.inspect_data(data)


def patch_bytes(data, bbmod=None):
    return PATCH.patch_bytes(data, sect_data=bbmod)


def unpatch_bytes(data):
    return PATCH.unpatch_bytes(data)


def state(path):
    return PATCH.state(path)

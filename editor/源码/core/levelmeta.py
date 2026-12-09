# -*- coding: utf-8 -*-
"""BugBits / Void Engine —— 关卡元数据读取库（只读，纯 stdlib）。

用途
----
给 BugBits 的“完全修改器”提供精确的关卡元数据：
  * 71 个 data/scripts/levels/*.vsc 的全字段解析（sp 属性 / BugSetup / SetLanes /
    UnlockLevel / Script 命令 / 顶层命令）
  * 关卡解锁关系（前置关系与反向索引）、战役顺序推断、断链与环检测
  * Bug 单位定义（data/scripts/bugs/*.vsc）与 BugInfo（data/scripts/buginfos/*.vsc）
  * lang4.vln 语言键表（含私有字形编码解码）与文本键覆盖审计

设计原则
--------
* 纯标准库，Python 3.8+
* 不改动游戏目录中的任何文件（只读）
* 所有解析器对畸形输入宽容（本项目里有空虫名、多余引号、缺字段等），
  并把异常记录在返回值的 ``warnings`` 里
* ``load_all_levels()`` 返回可直接 json.dumps 的 dict 列表，GUI 可直接用

用法
----
    from core.levelmeta import load_all_levels, load_lang, audit_lang_keys
    levels = load_all_levels(r'E:\\bubinst\\BugBits魔改版v1.06')
    for lv in levels:
        print(lv['id'], lv['type'], lv['text']['name'], lv['unlocks'])
"""

from __future__ import annotations

import os
import re
import json

__all__ = [
    'DEFAULT_GAME_DIR',
    'LEVEL_TYPES',
    'LEVEL_PROPERTIES',
    'CONDITIONAL_PROPERTIES',
    'SAVE_PROPERTIES',
    'parse_vsc',
    'parse_command',
    'load_level',
    'load_all_levels',
    'load_all_bugs',
    'load_all_buginfos',
    'load_world_slots',
    'LangFile',
    'CharsTable',
    'load_lang',
    'audit_lang_keys',
    'unlock_graph',
    'campaign_order',
    'levels_by_id',
    'to_json',
]

DEFAULT_GAME_DIR = r'E:\bubinst\BugBits魔改版v1.06'

#: 关卡 Type 取值（从 71 个 .vsc 实测 + exe 字符串 0x000dac84.. 的枚举串表）
LEVEL_TYPES = ('battle', 'challenge', 'defense', 'gather',
               'menu', 'multibattle', 'multirandom', 'rescue')

#: 交互模式（多人）类型
MULTI_TYPES = ('multibattle', 'multirandom')

#: cLevel 的属性注册表，顺序 = exe .rdata 中 0x000dc2c4..0x000dc3c4 的字符串顺序
LEVEL_PROPERTIES = [
    'World', 'NameText', 'Objective', 'IsReversed', 'MapX', 'MapY', 'Type',
    'GoalNectar', 'RescueBug', 'DefenseTime', 'PlayerBaseSize', 'EnemyBaseSize',
    'InitialNectar', 'NectarOnPaths', 'AirDefenseLevel', 'TravelDistance',
    'ObjectiveHint', 'Description', 'WinText', 'LoseText', 'Music', 'OriginalName',
]

#: 只在进行中的存档里出现（cLevel 的 Save_* 字段），不会出现在原始关卡文件里
SAVE_PROPERTIES = [
    'Save_CurrentEnemyHP', 'Save_PlayerNectar', 'Save_PlayerEssence', 'Save_PlayerHP',
    'Save_TotalGatheredNectar', 'Save_TotalBattlesWon', 'Save_AirBattlesWon',
    'Save_Bombed', 'Save_WinsInRow', 'Save_ReachedWithoutBattle', 'Save_BugsCreated',
    'Save_BugsLost', 'Save_Bug0', 'Save_Bug1', 'Save_Bug2', 'Save_Bug3', 'Save_Bug4',
    'Save_Bug5', 'Save_Bug6', 'Save_Bug7', 'Save_BugTime0', 'Save_BugTime1',
    'Save_BugTime2', 'Save_BugTime3', 'Save_BugTime4', 'Save_BugTime5',
    'Save_BugTime6', 'Save_BugTime7', 'Save_MedalState',
]

#: 按 Type 才需要的属性（值 = 该类型下缺失时会有什么后果）
CONDITIONAL_PROPERTIES = {
    'gather': {'GoalNectar': '没有胜利目标，关卡无法结束（GoalNectar 默认 0 => 立即达成）'},
    'defense': {'DefenseTime': '没有存活时长，DefenseTime=0 => 开局即判定'},
    'rescue': {'RescueBug': '救援目标为空，关卡无法完成（且无法 UnlockBug）',
               'TravelDistance': '护送距离为 0'},
    'battle': {},
    'challenge': {},
    'multibattle': {},
    'multirandom': {},
    'menu': {},
}

#: 关卡文件里出现过的所有 sp 键（含未注册进 cLevel 的，正常情况下应为空集）
KNOWN_EXTRA_PROPERTIES = ('OriginalName',)

#: 特殊“虫名”，不是 bugs/*.vsc 里的单位而是地图物件
SPECIAL_BUGS = ('nectarbonus', 'trapped')

_NUM_RE = re.compile(r'^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$')


# --------------------------------------------------------------------------
# 基础工具
# --------------------------------------------------------------------------
def _read_text(path):
    """读文本：去 BOM，优先 utf-8，失败退回 gbk/latin-1。返回 (text, encoding)。"""
    with open(path, 'rb') as f:
        raw = f.read()
    if raw.startswith(b'\xef\xbb\xbf'):
        return raw[3:].decode('utf-8', 'replace'), 'utf-8-sig'
    for enc in ('utf-8', 'gbk'):
        try:
            return raw.decode(enc), enc
        except UnicodeDecodeError:
            continue
    return raw.decode('latin-1'), 'latin-1'


def is_number(s):
    return bool(_NUM_RE.match(s or ''))


def as_number(s, default=None):
    try:
        return float(s)
    except (TypeError, ValueError):
        return default


def as_int(s, default=None):
    v = as_number(s)
    return default if v is None else int(v)


def split_script_command(body):
    """把 ``Script "..."`` 里的命令串拆成 (cmd, args)。

    Void 的脚本行就是“命令 + 空格分隔参数”，参数里不会出现空格（对话键/提示键
    都是单个 token），因此用空白切分即可。会顺手清理脚本行里常见的多余引号。
    """
    body = (body or '').strip()
    if body.startswith('"'):
        body = body[1:]
    body = body.strip()
    while body.endswith('"'):
        body = body[:-1].rstrip()
    toks = body.split()
    if not toks:
        return '', []
    return toks[0], toks[1:]


def parse_command(text):
    """解析一条命令串（``sendenemy ant 0 null 9``）为 dict。"""
    cmd, args = split_script_command(text)
    d = {'cmd': cmd, 'args': args, 'raw': text}
    if cmd in ('sendenemy', 'sendplayer'):
        # 方言：漏写虫名时 token 会整体左移（本项目 level_31 有这种情况）
        bug = lane = dialog = count = None
        if len(args) >= 4:
            bug, lane, dialog, count = args[0], args[1], args[2], args[3]
        elif len(args) == 3:
            if is_number(args[0]):
                bug, lane, dialog = '', args[0], args[1]
                count = args[2]
            else:
                bug, lane, dialog = args[0], args[1], args[2]
        elif len(args) == 2:
            bug, lane = args[0], args[1]
        elif len(args) == 1:
            bug = args[0]
        d.update(bug=bug, lane=as_int(lane), dialog=dialog,
                 count=as_number(count), missing_bug=(bug == ''))
        d['slot'] = None
    elif cmd == 'addhint':
        d.update(hint=args[0] if args else None,
                 extra=args[1] if len(args) > 1 else None)
    elif cmd == 'removehint':
        d.update(hint=args[0] if args else None)
    elif cmd == 'sethintfreq':
        d.update(seconds=as_number(args[0]) if args else None)
    elif cmd == 'wait':
        d.update(seconds=as_number(args[0]) if args else None)
    elif cmd == 'waituntilnectar':
        d.update(nectar=as_number(args[0]) if args else None)
    elif cmd == 'setflow':
        # 实测：组号 / 每波数量 / 间隔秒 / 首波延迟秒（全 0 = 关闭）
        g = as_int(args[0]) if len(args) > 0 else None
        nums = [as_int(a) for a in args[1:4]]
        d.update(group=g, lane=g, flow=nums,
                 count=nums[0] if len(nums) > 0 else None,
                 interval=nums[1] if len(nums) > 1 else None,
                 delay=nums[2] if len(nums) > 2 else None,
                 disabled=(g is not None and all(n == 0 for n in nums)))
    elif cmd == 'setlight':
        d.update(light=parse_setlight(args))
    elif cmd == 'sp':
        d.update(prop=args[0] if args else None,
                 value=args[1] if len(args) > 1 else None)
    elif cmd == 'menumode':
        d.update(mode=as_int(args[0]) if args else None)
    return d


def parse_setlight(args):
    """``setlight <过渡秒> <diffuse> <ambient> <specular> <强度> <a> <b> <c> <d>``。

    前 4 个参数在 exe 的编辑器默认模板里固定为
    ``setlight 0 ff000000 80808080 ffffffff 1 60 0 30 0``（0x000dcb44），说明
    参数表恰好是 9 个；颜色是 8 位十六进制 AARRGGBB。
    """
    if len(args) < 9:
        return {'raw_args': args, 'valid': False}
    a = list(args) + [''] * (9 - len(args))
    return {
        'fade': as_number(a[0]),
        'diffuse': a[1],
        'ambient': a[2],
        'specular': a[3],
        'intensity': as_number(a[4]),
        'arg5': as_number(a[5]),
        'arg6': as_number(a[6]),
        'arg7': as_number(a[7]),
        'arg8': as_number(a[8]),
        'valid': len(args) == 9,
        'raw_args': args,
    }


# --------------------------------------------------------------------------
# .vsc 通用解析
# --------------------------------------------------------------------------
def parse_vsc(text):
    """解析一个关卡 .vsc（也适用于 bugs/buginfos；worlds 是缩进树，另有解析器）。

    返回 dict：
        props        {name: raw_value_str}  按出现顺序
        prop_order   [name, ...]
        prop_flags   {name: {'empty': bool, 'trailing_space': bool, 'quoted': bool}}
        commands     [ {'cmd','args','raw','offset'} ]  顶层命令（含 Script 展开）
        script_raw   [命令串]  仅 Script "..." 内的
        toplevel_raw [命令串]  仅文件顶层、非 sp 的行
        bug_setup    [ {'slot','bug','count','raw'} ]
        lanes        [ [slot, lane] ]
        unlocks      [level_id]
        warnings     [str]
    """
    props, prop_order, prop_flags = {}, [], {}
    commands, script_raw, toplevel_raw = [], [], []
    bug_setup, lanes, unlocks, warnings = [], [], [], []

    for lineno, raw_line in enumerate((text or '').splitlines(), 1):
        if not raw_line.strip():
            continue
        line = raw_line.rstrip('\r')
        stripped = line.strip()
        low = stripped.lower()

        # ---- sp <key> <value>  （worlds 里是 sp "Key" "Value"）----
        if low == 'sp' or low.startswith('sp ') or low.startswith('sp\t'):
            rest = stripped[2:]
            has_trailing = rest != rest.rstrip()
            rest = rest.strip()
            if not rest:
                warnings.append('line %d: 空的 sp 行' % lineno)
                continue
            m = re.match(r'^"([^"]*)"\s*(.*)$', rest)
            if m:
                key, val = m.group(1), m.group(2)
            else:
                parts = rest.split(None, 1)
                key = parts[0]
                val = parts[1] if len(parts) > 1 else ''
            quoted = val.strip().startswith('"')
            if quoted:
                val = val.strip().strip('"')
            val_stripped = val.strip()
            props[key] = val_stripped
            prop_order.append(key)
            prop_flags[key] = {
                'empty': val_stripped == '',
                'trailing_space': has_trailing or (val != val_stripped),
                'quoted': quoted,
            }
            continue

        # ---- Script "command" ----
        if low.startswith('script'):
            body = stripped[len('script'):].strip()
            if body.count('"') > 2 or (body.endswith('"') and body.count('"') > 2):
                warnings.append('line %d: Script 行引号数量异常 %r' % (lineno, stripped))
            cmd_str = body
            if cmd_str.startswith('"'):
                cmd_str = cmd_str[1:]
            while cmd_str.endswith('"'):
                cmd_str = cmd_str[:-1].rstrip()
            script_raw.append(cmd_str)
            c = parse_command(cmd_str)
            c['offset'] = lineno
            c['source'] = 'script'
            commands.append(c)
            continue

        # ---- 顶层命令 ----
        toks = stripped.split()
        head = toks[0]
        args = toks[1:]
        toplevel_raw.append(stripped)
        if head == 'BugSetup':
            slot = as_int(args[0]) if args else None
            bug = args[1] if len(args) > 1 else ''
            cnt = as_number(args[2]) if len(args) > 2 else None
            if len(args) == 2 and is_number(args[1]):
                # 形如 "BugSetup 0  50"：虫名缺失，数量被写在了虫名位置
                bug, cnt = '', as_number(args[1])
                warnings.append('line %d: BugSetup 虫名为空 %r' % (lineno, stripped))
            elif bug == '':
                warnings.append('line %d: BugSetup 虫名为空 %r' % (lineno, stripped))
            bug_setup.append({'slot': slot, 'bug': bug, 'count': cnt,
                              'raw': stripped, 'line': lineno})
        elif head == 'SetLanes':
            lanes.append([as_int(args[0]) if args else None,
                          as_int(args[1]) if len(args) > 1 else None])
            if len(args) != 2:
                warnings.append('line %d: SetLanes 参数个数 %d' % (lineno, len(args)))
        elif head == 'UnlockLevel':
            name = args[0].strip('"') if args else ''
            unlocks.append(name)
            if len(args) != 1:
                warnings.append('line %d: UnlockLevel 参数个数 %d' % (lineno, len(args)))
        else:
            c = parse_command(stripped)
            c['offset'] = lineno
            c['source'] = 'toplevel'
            commands.append(c)
    return {
        'props': props,
        'prop_order': prop_order,
        'prop_flags': prop_flags,
        'commands': commands,
        'script_raw': script_raw,
        'toplevel_raw': toplevel_raw,
        'bug_setup': bug_setup,
        'lanes': lanes,
        'unlocks': unlocks,
        'warnings': warnings,
    }


# --------------------------------------------------------------------------
# 关卡对象
# --------------------------------------------------------------------------
_TEXT_FIELDS = [
    ('NameText', 'name'),
    ('Objective', 'objective'),
    ('ObjectiveHint', 'objective_hint'),
    ('Description', 'description'),
    ('WinText', 'win'),
    ('LoseText', 'lose'),
]

_PROPS_FOR_TYPE = {
    'gather': ['GoalNectar', 'PlayerBaseSize', 'EnemyBaseSize', 'InitialNectar', 'NectarOnPaths'],
    'defense': ['DefenseTime', 'PlayerBaseSize', 'EnemyBaseSize', 'InitialNectar', 'NectarOnPaths'],
    'battle': ['PlayerBaseSize', 'EnemyBaseSize', 'InitialNectar', 'NectarOnPaths'],
    'rescue': ['RescueBug', 'TravelDistance', 'DefenseTime', 'PlayerBaseSize', 'EnemyBaseSize',
               'InitialNectar', 'NectarOnPaths'],
    'challenge': ['PlayerBaseSize', 'EnemyBaseSize', 'InitialNectar', 'NectarOnPaths'],
    'multibattle': ['DefenseTime', 'PlayerBaseSize', 'EnemyBaseSize', 'InitialNectar', 'NectarOnPaths'],
    'multirandom': ['DefenseTime', 'PlayerBaseSize', 'EnemyBaseSize', 'InitialNectar', 'NectarOnPaths'],
    'menu': [],
}


def _grid_of(x, y):
    """地图坐标 -> (col, row)：战役网格按 100px 一格（见 research/levels_table.md）。"""
    if x is None or y is None:
        return None
    return [int(x) // 100, int(y) // 100]


def load_level(path, game_dir=None, bug_names=None, world_slots=None):
    """解析单个关卡文件，返回结构化 dict（字段见模块文档 / research/levels_table.md）。"""
    text, enc = _read_text(path)
    parsed = parse_vsc(text)
    props = parsed['props']
    warnings = list(parsed['warnings'])
    info = []
    lid = os.path.splitext(os.path.basename(path))[0]

    ltype = props.get('Type', '')
    playable = ltype not in ('menu',)
    if ltype and ltype not in LEVEL_TYPES:
        warnings.append('未知 Type %r（合法值：%s）' % (ltype, ', '.join(LEVEL_TYPES)))
    if not ltype:
        warnings.append('缺少 Type（不能判断玩法）')

    world = props.get('World', '')
    if not world:
        warnings.append('缺少 World（无法加载 3D 场景）')
    elif game_dir:
        wp = os.path.join(game_dir, 'data', 'worlds', world + '.vsc')
        if not os.path.isfile(wp):
            warnings.append('World %r 在 data/worlds 下不存在' % world)

    map_x = as_int(props.get('MapX'))
    map_y = as_int(props.get('MapY'))
    if map_x is None or map_y is None:
        msg = '缺少 MapX/MapY（地图上不会有按钮，或落在 (0,0)）'
        (warnings if playable else info).append(msg)

    text_keys = {}
    for prop, key in _TEXT_FIELDS:
        v = props.get(prop)
        text_keys[key] = v if v else ''
        if prop == 'NameText' and not v:
            (warnings if playable else info).append(
                'NameText 为空（地图按钮/任务名会显示空或键名）')

    bug_setup = parsed['bug_setup']
    if not bug_setup:
        msg = '没有 BugSetup（双方初始虫群为空，只能靠脚本发兵）'
        (warnings if ltype in ('battle', 'gather', 'defense', 'rescue', 'challenge')
         else info).append(msg)
    for b in bug_setup:
        if b['bug'] in ('', None):
            continue
        if bug_names is not None and b['bug'] not in bug_names and b['bug'] not in SPECIAL_BUGS:
            warnings.append('BugSetup 引用了不存在的虫 %r（该行会被忽略）' % b['bug'])
        if b['count'] is None:
            warnings.append('BugSetup %s 缺少数量' % b['bug'])

    lanes = [tuple(x) for x in parsed['lanes']]
    slot_set = sorted({s for s, _ in lanes if s is not None})
    for s, lane in lanes:
        if s is None or lane is None:
            continue
        if s > 3 or lane > 3:
            warnings.append('SetLanes %r 超出 0..3 取值范围' % ((s, lane),))
    if not lanes:
        msg = '没有 SetLanes（没有任何可用通道）'
        (warnings if ltype in ('battle', 'gather', 'defense', 'rescue', 'challenge')
         else info).append(msg)

    # 通道数 vs 世界 START 槽位
    if world_slots and world in world_slots:
        info = world_slots[world]
        per_side = info.get('lanes_per_side')
        maxlane = max((l for _, l in lanes if l is not None), default=None)
        if per_side is not None and maxlane is not None and maxlane >= per_side:
            warnings.append('lane %d 超出世界 %s 的通道数 %d（该世界每侧只有 %d 个 START）'
                            % (maxlane, world, per_side, per_side))

    script = [c for c in parsed['commands'] if c['cmd'] != '' and c.get('source') == 'script']
    top_cmds = [c for c in parsed['commands'] if c['cmd'] != '' and c.get('source') == 'toplevel']
    counts = {}
    for c in script:
        counts[c['cmd']] = counts.get(c['cmd'], 0) + 1
    for c in script:
        if c['cmd'] in ('sendenemy', 'sendplayer'):
            if c.get('missing_bug'):
                warnings.append('脚本 sendenemy/sendplayer 缺虫名 %r' % c['raw'])
            elif bug_names is not None and c['bug'] not in bug_names and c['bug'] not in SPECIAL_BUGS:
                warnings.append('脚本引用不存在的虫 %r（%s）' % (c['bug'], c['raw']))
            if c.get('lane') is not None and c['lane'] > 3:
                warnings.append('脚本 lane %d 超出 0..3（%s）' % (c['lane'], c['raw']))
    air = [c for c in script if c['cmd'] == 'sp' and c.get('prop') == 'AirDefenseLevel']
    air_level = as_int(air[-1]['value']) if air else as_int(props.get('AirDefenseLevel'))

    def num(key):
        return as_number(props.get(key))

    level = {
        'id': lid,
        'file': os.path.basename(path),
        'path': os.path.abspath(path),
        'encoding': enc,
        'type': ltype,
        'is_multi': ltype in MULTI_TYPES,
        'world': world,
        'is_reversed': bool(as_int(props.get('IsReversed'), 0)),
        'map': {'x': map_x, 'y': map_y, 'grid': _grid_of(map_x, map_y)},
        'text': text_keys,
        'music': props.get('Music', ''),
        'bug_setup': bug_setup,
        'bugs_by_slot': {},
        'lanes': lanes,
        'lane_slots': slot_set,
        'unlocks': parsed['unlocks'],
        'unlocked_by': [],
        'script': script,
        'script_raw': parsed['script_raw'],
        'script_count': len(script),
        'command_counts': counts,
        'air_defense_level': air_level,
        'initial_nectar': num('InitialNectar'),
        'goal_nectar': num('GoalNectar'),
        'nectar_on_paths': num('NectarOnPaths'),
        'player_base_size': num('PlayerBaseSize'),
        'enemy_base_size': num('EnemyBaseSize'),
        'defense_time': num('DefenseTime'),
        'rescue_bug': props.get('RescueBug') or None,
        'travel_distance': num('TravelDistance'),
        'toplevel_commands': top_cmds,
        'props': props,
        'prop_order': parsed['prop_order'],
        'prop_flags': parsed['prop_flags'],
        'warnings': warnings,
        'info': info,
        'has_save_state': any(k.startswith('Save_') for k in props),
    }
    by_slot = {}
    for b in bug_setup:
        by_slot.setdefault(b['slot'], []).append({'bug': b['bug'], 'count': b['count']})
    level['bugs_by_slot'] = {str(k): v for k, v in sorted(by_slot.items(), key=lambda kv: (kv[0] is None, kv[0]))}

    if level['has_save_state']:
        warnings.append('文件含 Save_* 字段：这是一份“任务进行中”的存档型关卡文件，不是原始关卡')

    # 缺字段（按 Type 判断）
    for prop, why in CONDITIONAL_PROPERTIES.get(ltype, {}).items():
        if props.get(prop, '') == '':
            warnings.append('缺少/为空 %s：%s' % (prop, why))
    if ltype in ('gather',) and not props.get('GoalNectar'):
        warnings.append('gather 关卡缺少 GoalNectar')
    if ltype == 'menu' and 'menumode' not in parsed['toplevel_raw'][0:1] and not any(
            c['cmd'] == 'menumode' for c in parsed['commands']):
        warnings.append('menu 关卡缺少 menumode')
    return level


def load_all_levels(game_dir=DEFAULT_GAME_DIR, with_lang=False, strict=False):
    """读入 ``data/scripts/levels/*.vsc`` 全部关卡，返回按文件名排序的列表。

    每项包含：id/type/world/map/text/bug_setup/lanes/unlocks/unlocked_by/script/
    command_counts/数值字段/props/warnings 等（见 load_level）。

    另外会自动补齐：
      * ``unlocked_by``：哪些关卡把这个关卡列为前置（即打赢那些关卡后本关才出现）
      * ``campaign_rank``：按前置关系推算的战役层号（root=0）
    """
    lv_dir = os.path.join(game_dir, 'data', 'scripts', 'levels')
    if not os.path.isdir(lv_dir):
        raise FileNotFoundError('找不到关卡目录：%s' % lv_dir)
    bugs = load_all_bugs(game_dir)
    bug_names = {b['id'] for b in bugs}
    slots = load_world_slots(game_dir)
    levels = []
    for fn in sorted(os.listdir(lv_dir)):
        if not fn.lower().endswith('.vsc'):
            continue
        levels.append(load_level(os.path.join(lv_dir, fn), game_dir,
                                 bug_names=bug_names, world_slots=slots))
    index = {lv['id']: lv for lv in levels}
    for lv in levels:
        for pre in lv['unlocks']:
            if pre in index:
                index[pre]['unlocked_by'].append(lv['id'])
            else:
                lv['warnings'].append('UnlockLevel 指向不存在的关卡 %r' % pre)
    for lv in levels:
        lv['unlocked_by'].sort()
    ranks = campaign_ranks(levels)
    for lv in levels:
        lv['campaign_rank'] = ranks.get(lv['id'])
    if with_lang:
        lang = load_lang(game_dir)
        for lv in levels:
            lv['text_values'] = {k: lang.get(v) if v else ''
                                 for k, v in lv['text'].items()}
    if strict:
        bad = [lv for lv in levels if lv['warnings']]
        if bad:
            raise ValueError('%d 个关卡有警告' % len(bad))
    return levels


# --------------------------------------------------------------------------
# 解锁关系
# --------------------------------------------------------------------------
def unlock_graph(levels):
    """构建解锁图。

    语义（依据 profile0.vsc + exe 字符串 ``UnlockLevel "`` / ``CompleteLevel "``）：
    关卡文件里的 ``UnlockLevel X`` 表示 **本关的前置关卡是 X**（X 必须先解锁/通关）。
    因此 ``X -> 本关`` 是“解锁方向”的边。
    """
    index = {lv['id']: lv for lv in levels}
    edges = []          # (prereq, level)
    for lv in levels:
        for pre in lv['unlocks']:
            edges.append((pre, lv['id']))
    roots = [lv['id'] for lv in levels if not lv['unlocks']]
    terminal = [lv['id'] for lv in levels if not lv['unlocked_by']]
    missing = sorted({pre for pre, _ in edges if pre not in index})
    # 环检测（DFS）
    adj = {}
    for a, b in edges:
        adj.setdefault(a, []).append(b)
    color = {}
    cycles = []

    def dfs(u, stack):
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            if color.get(v, 0) == 0:
                dfs(v, stack)
            elif color.get(v) == 1:
                i = stack.index(v)
                cycles.append(stack[i:] + [v])
        stack.pop()
        color[u] = 2

    for n in index:
        if color.get(n, 0) == 0:
            dfs(n, [])
    # 不可达（从 roots 出发沿解锁方向走不到）
    seen = set(roots)
    stack = list(roots)
    while stack:
        u = stack.pop()
        for v in adj.get(u, []):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    unreachable = sorted(set(index) - seen)
    return {
        'edges': edges,
        'roots': sorted(roots),
        'terminal': sorted(terminal),
        'missing_targets': missing,
        'cycles': cycles,
        'unreachable': unreachable,
        'adjacency': {k: sorted(v) for k, v in sorted(adj.items())},
    }


def campaign_ranks(levels):
    """按前置关系算层号：root=0，其余 = max(前置层号)+1；有环时给 None。"""
    index = {lv['id']: lv for lv in levels}
    memo = {}

    def rank(nid, stack):
        if nid in memo:
            return memo[nid]
        if nid in stack:
            return None
        lv = index.get(nid)
        if lv is None:
            return None
        pres = [p for p in lv['unlocks'] if p in index]
        if not pres:
            memo[nid] = 0
            return 0
        vals = [rank(p, stack | {nid}) for p in pres]
        vals = [v for v in vals if v is not None]
        r = (max(vals) + 1) if vals else 0
        memo[nid] = r
        return r

    for nid in index:
        rank(nid, set())
    return memo


def campaign_order(levels):
    """按 (campaign_rank, type 顺序, id) 给出建议的战役顺序（level_01..level_31 连成链）。"""
    torder = {'battle': 0, 'gather': 0, 'defense': 0, 'rescue': 1,
              'challenge': 2, 'multibattle': 3, 'multirandom': 3, 'menu': 4}

    def key(lv):
        return (lv.get('campaign_rank') if lv.get('campaign_rank') is not None else 999,
                torder.get(lv['type'], 9), lv['id'])
    return [lv['id'] for lv in sorted(levels, key=key)]


def levels_by_id(levels):
    return {lv['id']: lv for lv in levels}


# --------------------------------------------------------------------------
# 虫 / BugInfo
# --------------------------------------------------------------------------
def _load_dir_of_vsc(game_dir, sub, with_id=True):
    d = os.path.join(game_dir, 'data', 'scripts', sub)
    out = []
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.lower().endswith('.vsc'):
            continue
        p = os.path.join(d, fn)
        text, enc = _read_text(p)
        parsed = parse_vsc(text)
        rec = {
            'id': os.path.splitext(fn)[0],
            'file': fn,
            'path': os.path.abspath(p),
            'size': os.path.getsize(p),
            'encoding': enc,
            'props': parsed['props'],
            'prop_order': parsed['prop_order'],
            'warnings': parsed['warnings'],
        }
        out.append(rec)
    return out


def load_all_bugs(game_dir=DEFAULT_GAME_DIR):
    """``data/scripts/bugs/*.vsc`` —— 单位数值与动作资源。"""
    return _load_dir_of_vsc(game_dir, 'bugs')


def load_all_buginfos(game_dir=DEFAULT_GAME_DIR):
    """``data/scripts/buginfos/*.vsc`` —— 建造按钮元数据（Price/Priority/ReloadTime/文本键）。"""
    recs = _load_dir_of_vsc(game_dir, 'buginfos')
    for r in recs:
        p = r['props']
        r.update({
            'name_key': p.get('NameText', ''),
            'stat_key': p.get('StatText', ''),
            'desc_key': p.get('DescText', ''),
            'button_image': p.get('ButtonImage', ''),
            'price': as_number(p.get('Price')),
            'priority': as_number(p.get('Priority')),
            'reload_time': as_number(p.get('ReloadTime')),
            'is_buildable': bool(p.get('Price') is not None and p.get('ReloadTime') is not None),
        })
        if r['size'] == 0:
            r['warnings'].append('空文件（0 字节）：该虫不会出现在建造栏')
    return recs


def load_world_slots(game_dir=DEFAULT_GAME_DIR):
    """读 ``data/worlds/*.vsc`` 的 START 槽位，用于校验 SetLanes 的 lane 上限。

    返回 ``{world_id: {'sides': [...], 'lanes_per_side': n, 'starts': [...]}}``。
    """
    d = os.path.join(game_dir, 'data', 'worlds')
    out = {}
    if not os.path.isdir(d):
        return out
    for fn in sorted(os.listdir(d)):
        if not fn.lower().endswith('.vsc'):
            continue
        wid = os.path.splitext(fn)[0]
        text, _ = _read_text(os.path.join(d, fn))
        types = {}
        for raw in text.splitlines():
            m = re.match(r'^SpawnEntity\s+"([^"]+)"\s+"([^"]+)"', raw.strip())
            if m:
                types[m.group(1)] = m.group(2)
        starts, cur = [], None
        for raw in text.splitlines():
            if not raw.strip():
                continue
            stripped = raw.lstrip('\t ')
            m = re.match(r'^>\s+"([^"]+)"', stripped)
            if m:
                cur = {'name': m.group(1), 'props': {}}
                continue
            m = re.match(r'^sp\s+"?([^"\s]+)"?\s*(.*)$', stripped)
            if m and cur is not None:
                cur['props'][m.group(1)] = m.group(2).strip().strip('"')
                if m.group(1) == 'SideID':
                    starts.append(cur)
        slots, sides, max_idx = [], set(), {}
        for s in starts:
            if types.get(s['name']) != 'START':
                continue
            side = as_int(s['props'].get('SideID'))
            idx = as_int(s['props'].get('Index'))
            if side is None or idx is None:
                continue
            slots.append({'name': s['name'], 'side': side, 'index': idx,
                          'connect_to': s['props'].get('ConnectTo', '')})
            sides.add(side)
            max_idx[side] = max(max_idx.get(side, -1), idx)
        per_side = {k: v + 1 for k, v in max_idx.items()}
        out[wid] = {
            'sides': sorted(sides),
            'lanes_per_side': max(per_side.values()) if per_side else 0,
            'lanes_per_side_map': per_side,
            'starts': slots,
        }
    return out


# --------------------------------------------------------------------------
# 语言文件
# --------------------------------------------------------------------------
class CharsTable(object):
    """``lang4_chars.vsc``：``char <HEX 码点> <gid>``，码点 -> 字形号。"""

    def __init__(self, path=None):
        self.by_gid = {}
        self.by_cp = {}
        if path and os.path.isfile(path):
            self.load(path)

    def load(self, path):
        text, _ = _read_text(path)
        for line in text.splitlines():
            t = line.split()
            if len(t) == 3 and t[0] == 'char':
                try:
                    cp = int(t[1], 16)
                    gid = int(t[2])
                except ValueError:
                    continue
                self.by_gid[gid] = cp
                self.by_cp[cp] = gid

    def __len__(self):
        return len(self.by_gid)

    def decode(self, data):
        """lang4.vln 私有编码 -> str。

        规则（与社区工具 bugs_text_tool/bugs_text.py 一致，已字节级往返验证）：
          * ASCII (<0x80)         -> 1 字节原样
          * gid 0x80..0xFE        -> 1 字节
          * gid >= 0xFF           -> 0xFF, 0x81+((gid-128)>>7), 0x80+((gid-128)&0x7F)
        """
        out, i, n = [], 0, len(data)
        while i < n:
            c = data[i]
            if c == 0xFF and i + 2 < n:
                gid = 128 + (data[i + 1] - 0x81) * 128 + (data[i + 2] - 0x80)
                i += 3
                cp = self.by_gid.get(gid)
                out.append(chr(cp) if cp else '\ufffd')
            elif c >= 0x80:
                i += 1
                cp = self.by_gid.get(c)
                out.append(chr(cp) if cp else '\ufffd')
            else:
                i += 1
                out.append(chr(c))
        return ''.join(out)


class LangFile(object):
    """``lang4.vln``：``key\\0value\\0`` 成对，值使用私有字形编码。"""

    def __init__(self, path=None, chars_path=None):
        self.path = path
        self.chars = CharsTable(chars_path) if chars_path else CharsTable()
        self.pairs = []          # [(key, raw_bytes)]
        self.order = []
        self.tail = b''
        self.duplicates = []
        if path and os.path.isfile(path):
            self.load(path)

    def load(self, path):
        self.path = path
        raw = open(path, 'rb').read()
        pairs, i, n = [], 0, len(raw)
        seen = set()
        while i < n:
            e = raw.find(b'\x00', i)
            if e < 0:
                break
            key = raw[i:e].decode('latin-1')
            if not key:
                break
            vs = e + 1
            ve = raw.find(b'\x00', vs)
            if ve < 0:
                break
            if key in seen:
                self.duplicates.append(key)
            seen.add(key)
            pairs.append((key, raw[vs:ve]))
            i = ve + 1
        self.pairs = pairs
        self.order = [k for k, _ in pairs]
        self.tail = raw[i:]

    def __contains__(self, key):
        return any(k == key for k, _ in self.pairs)

    def __len__(self):
        return len(self.pairs)

    def keys(self):
        return list(self.order)

    def raw(self, key):
        for k, v in self.pairs:
            if k == key:
                return v
        return None

    def get(self, key, default=''):
        v = self.raw(key)
        return default if v is None else self.chars.decode(v)


def load_lang(game_dir=DEFAULT_GAME_DIR):
    sp = os.path.join(game_dir, 'data', 'scripts')
    return LangFile(os.path.join(sp, 'lang4.vln'),
                    os.path.join(sp, 'lang4_chars.vsc'))


# --------------------------------------------------------------------------
# 文本键覆盖审计
# --------------------------------------------------------------------------
_TEXT_FIELD_CATEGORY = {
    'NameText': 'level.name',
    'Objective': 'level.objective',
    'ObjectiveHint': 'level.objective_hint',
    'Description': 'level.description',
    'WinText': 'level.win',
    'LoseText': 'level.lose',
    'Music': None,
}
_KEYLIKE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]{2,}$')


def audit_lang_keys(game_dir=DEFAULT_GAME_DIR, levels=None, lang=None, extras=True):
    """把所有被引用的文本键与 lang4.vln 对照。

    引用来源：
      * 关卡 sp：NameText / Objective / ObjectiveHint / Description / WinText / LoseText
      * 关卡脚本：sendenemy/sendplayer 的 dialog 键、addhint/removehint 的提示键
      * bugs/*.vsc：WinText、BaseText
      * buginfos/*.vsc：NameText、StatText、DescText
    返回 dict：keys（键 -> 详情）、missing、unreferenced、summary。
    """
    if levels is None:
        levels = load_all_levels(game_dir)
    if lang is None:
        lang = load_lang(game_dir)

    keys = {}

    def add(key, category, ref):
        if not key:
            return
        rec = keys.setdefault(key, {'key': key, 'exists': False, 'categories': [],
                                    'refs': []})
        if category not in rec['categories']:
            rec['categories'].append(category)
        rec['refs'].append(ref)

    for lv in levels:
        for field, prop, cat in (('name', 'NameText', 'level.name'),
                                 ('objective', 'Objective', 'level.objective'),
                                 ('objective_hint', 'ObjectiveHint', 'level.objective_hint'),
                                 ('description', 'Description', 'level.description'),
                                 ('win', 'WinText', 'level.win'),
                                 ('lose', 'LoseText', 'level.lose')):
            v = lv['text'].get(field, '')
            if v:
                add(v, cat, {'file': lv['file'], 'field': prop, 'level': lv['id']})
        for c in lv['script']:
            if c['cmd'] in ('sendenemy', 'sendplayer') and c.get('dialog'):
                if c['dialog'] not in ('null', ''):
                    add(c['dialog'], 'script.dialog',
                        {'file': lv['file'], 'field': 'Script', 'level': lv['id']})
            if c['cmd'] in ('addhint', 'removehint') and c.get('hint'):
                if c['hint'] != 'null':
                    add(c['hint'], 'script.hint',
                        {'file': lv['file'], 'field': 'Script', 'level': lv['id']})

    if extras:
        for b in load_all_bugs(game_dir):
            for prop, cat in (('WinText', 'bug.win'), ('BaseText', 'bug.base')):
                if b['props'].get(prop):
                    add(b['props'][prop], cat, {'file': 'bugs/' + b['file'],
                                                'field': prop, 'level': None})
        for bi in load_all_buginfos(game_dir):
            for prop, cat in (('NameText', 'buginfo.name'),
                              ('StatText', 'buginfo.stat'),
                              ('DescText', 'buginfo.desc')):
                if bi['props'].get(prop):
                    add(bi['props'][prop], cat, {'file': 'buginfos/' + bi['file'],
                                                 'field': prop, 'level': None})

    for k, rec in keys.items():
        rec['exists'] = k in lang
        rec['value'] = lang.get(k) if rec['exists'] else ''
        rec['ref_count'] = len(rec['refs'])

    missing = sorted(k for k, r in keys.items() if not r['exists'])
    empty_valued = sorted(k for k, r in keys.items()
                          if r['exists'] and not (r.get('value') or '').strip())
    lang_keys = set(lang.keys())
    referenced = set(keys)
    unreferenced = sorted(lang_keys - referenced)
    return {
        'game_dir': os.path.abspath(game_dir),
        'lang_file': lang.path,
        'n_lang_keys': len(lang_keys),
        'n_referenced_keys': len(referenced),
        'n_missing': len(missing),
        'n_unreferenced': len(unreferenced),
        'n_empty_valued': len(empty_valued),
        'keys': {k: keys[k] for k in sorted(keys)},
        'missing': missing,
        'empty_valued': empty_valued,
        'unreferenced': unreferenced,
        'duplicates_in_lang': lang.duplicates,
        'summary': {
            'by_category': _category_counts(keys),
            'missing_by_category': _category_counts(keys, only_missing=True),
        },
    }


def _category_counts(keys, only_missing=False):
    out = {}
    for k, rec in keys.items():
        if only_missing and rec['exists']:
            continue
        for cat in rec['categories']:
            out[cat] = out.get(cat, 0) + 1
    return dict(sorted(out.items()))


# --------------------------------------------------------------------------
# 导出
# --------------------------------------------------------------------------
def to_json(levels, **kw):
    kw.setdefault('ensure_ascii', False)
    kw.setdefault('indent', 1)
    return json.dumps(levels, **kw)


if __name__ == '__main__':  # 自检：python -m core.levelmeta
    import sys
    gd = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_GAME_DIR
    lv = load_all_levels(gd)
    print('%d levels, %d warnings' % (len(lv), sum(len(x['warnings']) for x in lv)))
    g = unlock_graph(lv)
    print('roots:', g['roots'])
    print('cycles:', g['cycles'])
    print('unreachable:', g['unreachable'])
    lang = load_lang(gd)
    print('lang keys:', len(lang), 'chars:', len(lang.chars))
    aud = audit_lang_keys(gd, lv, lang)
    print('missing keys:', aud['n_missing'], 'unreferenced:', aud['n_unreferenced'])

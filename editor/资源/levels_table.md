# BugBits（虫虫大作战 / Alder Games / Void Engine）关卡系统分析

- 生成时间：2026-11-20
- 游戏目录：`E:\bubinst\BugBits魔改版v1.06`
- 数据源：`data/scripts/levels/*.vsc`（71）、`data/scripts/bugs/*.vsc`（30）、`data/scripts/buginfos/*.vsc`（29）、`data/scripts/lang4.vln`（541 键）、`data/scripts/lang4_chars.vsc`（921 字形）、`data/worlds/*.vsc`（9）、exe 字符串表
- 代码：`core/levelmeta.py`（纯 stdlib）；本文件由 `research/gen_reports.py` 生成

## 0. 摘要

| 指标 | 值 |
|---|---|
| 关卡文件 | 71 |
| Type 分布 | rescue 16、battle 13、defense 12、multibattle 9、multirandom 9、gather 6、challenge 5、menu 1 |
| World 分布 | (空) 1、world_01 7、world_02 9、world_03 6、world_04 8、world_05 8、world_06 7、world_07 7、world_08 8、world_09 10 |
| Script 命令行总数 | 835 |
| BugSetup 行数 | 287 |
| SetLanes 行数 | 305 |
| sp 属性行数 | 1092 |
| UnlockLevel 行数（解锁边） | 98 |
| 数据警告 | 13（见 §7） |
| SetLanes 超出世界通道数 | 0 个关卡 |
| 语言键缺失 | **7** / 被引用 359 |

## 1. 关卡总表

### 1.1 基本字段（sp 属性）

| # | 文件 | Type | World | MapX | MapY | 网格 | NameText | 中文名 | Objective | Music | Script 行数 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `challenge_01.vsc` | challenge | world_02 | 600 | 100 | 6,1 | `LEVELNAME_C01` | 甲虫任务 | `LEVELOBJ_SURVIVELONG` | ggg | 43 |
| 2 | `challenge_02.vsc` | challenge | world_04 | 600 | 200 | 6,2 | `LEVELNAME_C02` | 剧毒虫任务 | `LEVELOBJ_SURVIVELONG` | ss | 31 |
| 3 | `challenge_03.vsc` | challenge | world_08 | 600 | 300 | 6,3 | `LEVELNAME_C03` | 水上任务 | `LEVELOBJ_SURVIVELONG` | mg | 39 |
| 4 | `challenge_04.vsc` | challenge | world_09 | 600 | 400 | 6,4 | `LEVELNAME_C04` | 飞行任务 | `LEVELOBJ_SURVIVELONG` | mg | 28 |
| 5 | `challenge_05.vsc` | challenge | world_05 | 600 | 500 | 6,5 | `LEVELNAME_C05` | 战术任务 | `LEVELOBJ_SURVIVELONG` | ss | 29 |
| 6 | `level_01.vsc` | gather | world_01 | 100 | 100 | 1,1 | `LEVELNAME_01` | 勤劳的工蚁 | `LEVELOBJ_GATHER120` | ggg | 28 |
| 7 | `level_02.vsc` | battle | world_02 | 100 | 200 | 1,2 | `LEVELNAME_02` | 新的战场！ | `LEVELOBJ_DESTROY` | ggg | 23 |
| 8 | `level_03.vsc` | battle | world_04 | 100 | 300 | 1,3 | `LEVELNAME_03` | 一些恶臭的玩意儿 | `LEVELOBJ_DESTROY` | ss | 15 |
| 9 | `level_04.vsc` | defense | world_01 | 100 | 400 | 1,4 | `LEVELNAME_04` | 敌袭！ | `LEVELOBJ_SURVIVELONG` | ggg | 12 |
| 10 | `level_05.vsc` | battle | world_09 | 100 | 500 | 1,5 | `LEVELNAME_05` | 蘑菇云下的阴影 | `LEVELOBJ_DESTROY` | mg | 11 |
| 11 | `level_06.vsc` | gather | world_02 | 200 | 100 | 2,1 | `LEVELNAME_06` | 不被打扰的采集？ | `LEVELOBJ_GATHER100` | ggg | 9 |
| 12 | `level_07.vsc` | defense | world_03 | 200 | 200 | 2,2 | `LEVELNAME_07` | 越雷池几步？ | `LEVELOBJ_SURVIVE6` | ggg | 19 |
| 13 | `level_08.vsc` | battle | world_04 | 200 | 300 | 2,3 | `LEVELNAME_08` | 贫瘠之地 | `LEVELOBJ_DESTROY` | ss | 11 |
| 14 | `level_09.vsc` | battle | world_03 | 200 | 400 | 2,4 | `LEVELNAME_09` | 湖上之战 | `LEVELOBJ_DESTROY` | ggg | 13 |
| 15 | `level_10.vsc` | defense | world_09 | 200 | 500 | 2,5 | `LEVELNAME_10` | 逝者如斯 | `LEVELOBJ_SURVIVE6` | mg | 14 |
| 16 | `level_11.vsc` | battle | world_01 | 300 | 100 | 3,1 | `LEVELNAME_11` | 注意防守！ | `LEVELOBJ_DESTROY` | hard | 12 |
| 17 | `level_12.vsc` | defense | world_02 | 300 | 200 | 3,2 | `LEVELNAME_12` | 扼制快攻 | `LEVELOBJ_SURVIVE6` | ggg | 15 |
| 18 | `level_13.vsc` | gather | world_08 | 300 | 300 | 3,3 | `LEVELNAME_13` | 准备 | `LEVELOBJ_GATHER100` | mg | 12 |
| 19 | `level_14.vsc` | gather | world_03 | 300 | 400 | 3,4 | `LEVELNAME_14` | 需要更多的食物！ | `LEVELOBJ_GATHER60B` | ggg | 16 |
| 20 | `level_15.vsc` | defense | world_04 | 300 | 500 | 3,5 | `LEVELNAME_15` | 敌人进攻了！ | `LEVELOBJ_SURVIVE5` | ss | 8 |
| 21 | `level_16.vsc` | defense | world_06 | 400 | 100 | 4,1 | `LEVELNAME_16` | 蜘蛛的地盘 | `LEVELOBJ_SURVIVE7` | ss | 16 |
| 22 | `level_17.vsc` | defense | world_05 | 400 | 200 | 4,2 | `LEVELNAME_17` | 越过沙漠 | `LEVELOBJ_SURVIVE7` | ss | 13 |
| 23 | `level_18.vsc` | battle | world_06 | 400 | 300 | 4,3 | `LEVELNAME_18` | 线索的尽头 | `LEVELOBJ_DESTROY` | hard | 13 |
| 24 | `level_19.vsc` | defense | world_08 | 400 | 400 | 4,4 | `LEVELNAME_19` | 湿地 | `LEVELOBJ_SURVIVE10` | mg | 17 |
| 25 | `level_20.vsc` | battle | world_05 | 400 | 500 | 4,5 | `LEVELNAME_20` | 沙漠里的战斗 | `LEVELOBJ_DESTROY` | ss | 10 |
| 26 | `level_21.vsc` | gather | world_09 | 500 | 100 | 5,1 | `LEVELNAME_21` | 注意，没东西吃了！ | `LEVELOBJ_GATHER100` | mg | 13 |
| 27 | `level_22.vsc` | defense | world_07 | 500 | 200 | 5,2 | `LEVELNAME_22` | 叶子的离去 | `LEVELOBJ_SURVIVE12` | mg | 17 |
| 28 | `level_23.vsc` | battle | world_08 | 500 | 300 | 5,3 | `LEVELNAME_23` | 泥甲虫 | `LEVELOBJ_DESTROY` | mg | 15 |
| 29 | `level_24.vsc` | battle | world_07 | 500 | 400 | 5,4 | `LEVELNAME_24` | 矛与盾 | `LEVELOBJ_DESTROY` | hard | 23 |
| 30 | `level_25.vsc` | battle | world_08 | 500 | 500 | 5,5 | `LEVELNAME_25` | 决战 | `LEVELOBJ_TICK` | end | 19 |
| 31 | `level_26.vsc` | defense | world_07 | 100 | 600 | 1,6 | `BUGCHAT_WIN_TOXICHEROTICK` | 看毒！ | `LEVELOBJ_SURVIVELONG` | mg | 24 |
| 32 | `level_27.vsc` | battle | world_09 | 100 | 700 | 1,7 | `BUGCHAT_WIN_BOMBERBEE` | 爆炸！ | `LEVELOBJ_DESTROY` | mg | 21 |
| 33 | `level_28.vsc` | gather | world_02 | 100 | 800 | 1,8 | `BUGCHAT_WIN_BIGBANGBUG` | 为了蚂蚁！ | `LEVELLOSE_05` | hard | 46 |
| 34 | `level_29.vsc` | defense | world_06 | 100 | 900 | 1,9 | `LEVELWIN_12` | 你以为你的水甲虫很快？有我的快吗！ | `LEVELOBJ_SURVIVELONG` | ss | 57 |
| 35 | `level_30.vsc` | battle | world_03 | 1000 | 100 | 10,1 | `GUI_POWERFUL` | 强大的敌人！ | `LEVELOBJ_DESTROY` | jy | 5 |
| 36 | `level_31.vsc` | defense | world_05 | 200 | 600 | 2,6 | `—` | — | `LEVELOBJ_SURVIVELONG` | ss | 37 |
| 37 | `mainmenu_01.vsc` | menu | world_09 | — | — | — | `—` | — | `—` | title | 0 |
| 38 | `multi_01.vsc` | multibattle | world_01 | 207 | 790 | 2,7 | `LEVELNAME_M01` | 鲜花牧场 | `LEVELOBJ_DESTROY` | grass | 0 |
| 39 | `multi_02.vsc` | multibattle | world_02 | 472 | 550 | 4,5 | `LEVELNAME_M02` | 辽阔的原野 | `LEVELOBJ_DESTROY` | grass | 0 |
| 40 | `multi_03.vsc` | multibattle | world_03 | 316 | 164 | 3,1 | `LEVELNAME_M03` | 越雷池几步？ | `LEVELOBJ_DESTROY` | grass | 0 |
| 41 | `multi_04.vsc` | multibattle | world_04 | 722 | 70 | 7,0 | `LEVELNAME_M04` | 贫瘠之地 | `LEVELOBJ_DESTROY` | desert | 0 |
| 42 | `multi_05.vsc` | multibattle | world_05 | 1012 | 454 | 10,4 | `LEVELNAME_M05` | 沙漠 | `LEVELOBJ_DESTROY` | desert | 0 |
| 43 | `multi_06.vsc` | multibattle | world_06 | 1232 | 174 | 12,1 | `LEVELNAME_M06` | 绿洲 | `LEVELOBJ_DESTROY` | desert | 0 |
| 44 | `multi_07.vsc` | multibattle | world_09 | 882 | 725 | 8,7 | `LEVELNAME_M07` | 蘑菇云下的阴影 | `LEVELOBJ_DESTROY` | mushrooms | 0 |
| 45 | `multi_08.vsc` | multibattle | world_08 | 1384 | 506 | 13,5 | `LEVELNAME_M08` | 湿地 | `LEVELOBJ_DESTROY` | mushrooms | 0 |
| 46 | `multi_09.vsc` | multibattle | world_07 | 1340 | 871 | 13,8 | `LEVELNAME_M09` | 叶子的离去 | `LEVELOBJ_DESTROY` | mushrooms | 0 |
| 47 | `multir_01.vsc` | multirandom | world_01 | 303 | 790 | 3,7 | `LEVELNAME_M01` | 鲜花牧场 | `LEVELOBJ_DESTROY` | grass | 0 |
| 48 | `multir_02.vsc` | multirandom | world_02 | 568 | 550 | 5,5 | `LEVELNAME_M02` | 辽阔的原野 | `LEVELOBJ_DESTROY` | grass | 0 |
| 49 | `multir_03.vsc` | multirandom | world_03 | 412 | 164 | 4,1 | `LEVELNAME_M03` | 越雷池几步？ | `LEVELOBJ_DESTROY` | grass | 0 |
| 50 | `multir_04.vsc` | multirandom | world_04 | 818 | 70 | 8,0 | `LEVELNAME_M04` | 贫瘠之地 | `LEVELOBJ_DESTROY` | desert | 0 |
| 51 | `multir_05.vsc` | multirandom | world_05 | 1108 | 454 | 11,4 | `LEVELNAME_M05` | 沙漠 | `LEVELOBJ_DESTROY` | desert | 0 |
| 52 | `multir_06.vsc` | multirandom | world_06 | 1328 | 174 | 13,1 | `LEVELNAME_M06` | 绿洲 | `LEVELOBJ_DESTROY` | desert | 0 |
| 53 | `multir_07.vsc` | multirandom | world_09 | 978 | 725 | 9,7 | `LEVELNAME_M07` | 蘑菇云下的阴影 | `LEVELOBJ_DESTROY` | mushrooms | 0 |
| 54 | `multir_08.vsc` | multirandom | world_08 | 1480 | 506 | 14,5 | `LEVELNAME_M08` | 湿地 | `LEVELOBJ_DESTROY` | mushrooms | 0 |
| 55 | `multir_09.vsc` | multirandom | world_07 | 1436 | 871 | 14,8 | `LEVELNAME_M09` | 叶子的离去 | `LEVELOBJ_DESTROY` | mushrooms | 0 |
| 56 | `rescue_01.vsc` | rescue | world_01 | 700 | 100 | 7,1 | `LEVELNAME_R01` | 营救：小蚂蚁 | `LEVELOBJ_R01` | RR | 11 |
| 57 | `rescue_02.vsc` | rescue | world_04 | 700 | 200 | 7,2 | `LEVELNAME_R02` | 营救：臭虫 | `LEVELOBJ_R02` | RR | 9 |
| 58 | `rescue_03.vsc` | rescue | world_02 | 700 | 300 | 7,3 | `LEVELNAME_R03` | 营救：野生黄蜂 | `LEVELOBJ_R03` | RR | 9 |
| 59 | `rescue_04.vsc` | rescue | world_09 | 700 | 400 | 7,4 | `LEVELNAME_R04` | 营救：犀角甲虫 | `LEVELOBJ_R04` | RR | 6 |
| 60 | `rescue_05.vsc` | rescue | world_04 | 700 | 500 | 7,5 | `LEVELNAME_R05` | 营救：水甲虫 | `LEVELOBJ_R05` | RR | 6 |
| 61 | `rescue_06.vsc` | rescue | world_05 | 800 | 100 | 8,1 | `LEVELNAME_R06` | 营救：胡蜂 | `LEVELOBJ_R06` | RR | 6 |
| 62 | `rescue_07.vsc` | rescue | world_01 | 800 | 200 | 8,2 | `LEVELNAME_R07` | 营救：毛虫 | `LEVELOBJ_R07` | RR | 6 |
| 63 | `rescue_08.vsc` | rescue | world_09 | 800 | 300 | 8,3 | `LEVELNAME_R08` | 营救：锹形甲虫 | `LEVELOBJ_R08` | RR | 6 |
| 64 | `rescue_09.vsc` | rescue | world_02 | 800 | 400 | 8,4 | `LEVELNAME_R09` | 营救：炸弹蜜蜂 | `LEVELOBJ_R09` | RR | 6 |
| 65 | `rescue_10.vsc` | rescue | world_06 | 800 | 500 | 8,5 | `LEVELNAME_R10` | 营救：巨型水甲虫 | `LEVELOBJ_R10` | RR | 6 |
| 66 | `rescue_11.vsc` | rescue | world_06 | 900 | 100 | 9,1 | `LEVELNAME_R11` | 营救：爆破虫 | `LEVELOBJ_R11` | RR | 6 |
| 67 | `rescue_12.vsc` | rescue | world_05 | 900 | 200 | 9,2 | `LEVELNAME_R12` | 营救：蜘蛛 | `LEVELOBJ_R12` | RR | 6 |
| 68 | `rescue_13.vsc` | rescue | world_07 | 900 | 300 | 9,3 | `LEVELNAME_R13` | 营救：剧毒虫 | `LEVELOBJ_R13` | RR | 6 |
| 69 | `rescue_14.vsc` | rescue | world_07 | 900 | 400 | 9,4 | `LEVELNAME_R14` | 营救：剧毒柱状虫 | `LEVELOBJ_R14` | RR | 6 |
| 70 | `rescue_15.vsc` | rescue | — | 0 | 0 | 0,0 | `—` | — | `—` | ccc | 0 |
| 71 | `rescue_16.vsc` | rescue | world_08 | 900 | 500 | 9,5 | `—` | — | `—` | RR | 6 |

### 1.2 文本键（Description / Win / Lose / ObjectiveHint）

| 文件 | Description | WinText | LoseText | ObjectiveHint |
|---|---|---|---|---|
| `challenge_01.vsc` | `LEVELDESC_C01` | `—` | `—` | `—` |
| `challenge_02.vsc` | `LEVELDESC_C02` | `—` | `—` | `—` |
| `challenge_03.vsc` | `LEVELDESC_C03` | `—` | `—` | `—` |
| `challenge_04.vsc` | `LEVELDESC_C04` | `—` | `—` | `—` |
| `challenge_05.vsc` | `LEVELDESC_C05` | `—` | `—` | `—` |
| `level_01.vsc` | `LEVELDESC_01` | `LEVELWIN_01` | `LEVELLOSE_01` | `—` |
| `level_02.vsc` | `LEVELDESC_02` | `LEVELWIN_02` | `LEVELLOSE_02` | `—` |
| `level_03.vsc` | `LEVELDESC_03` | `LEVELWIN_03` | `LEVELLOSE_03` | `—` |
| `level_04.vsc` | `LEVELDESC_04` | `LEVELWIN_04` | `LEVELLOSE_04` | `—` |
| `level_05.vsc` | `LEVELDESC_05` | `LEVELWIN_05` | `LEVELLOSE_05` | `—` |
| `level_06.vsc` | `LEVELDESC_06` | `LEVELWIN_06` | `LEVELLOSE_06` | `—` |
| `level_07.vsc` | `LEVELDESC_07` | `LEVELWIN_07` | `LEVELLOSE_07` | `—` |
| `level_08.vsc` | `LEVELDESC_08` | `LEVELWIN_08` | `LEVELLOSE_08` | `—` |
| `level_09.vsc` | `LEVELDESC_09` | `LEVELWIN_09` | `LEVELLOSE_09` | `—` |
| `level_10.vsc` | `LEVELDESC_10` | `LEVELWIN_10` | `LEVELLOSE_10` | `—` |
| `level_11.vsc` | `LEVELDESC_11` | `LEVELWIN_11` | `LEVELLOSE_11` | `—` |
| `level_12.vsc` | `LEVELDESC_12` | `LEVELWIN_12` | `LEVELLOSE_12` | `—` |
| `level_13.vsc` | `LEVELDESC_13` | `LEVELWIN_13` | `LEVELLOSE_13` | `—` |
| `level_14.vsc` | `LEVELDESC_14` | `LEVELWIN_14` | `LEVELLOSE_14` | `—` |
| `level_15.vsc` | `LEVELDESC_15` | `LEVELWIN_15` | `LEVELLOSE_15` | `—` |
| `level_16.vsc` | `LEVELDESC_16` | `LEVELWIN_16` | `LEVELLOSE_16` | `—` |
| `level_17.vsc` | `LEVELDESC_17` | `LEVELWIN_17` | `LEVELLOSE_17` | `—` |
| `level_18.vsc` | `LEVELDESC_18` | `LEVELWIN_18` | `LEVELLOSE_18` | `—` |
| `level_19.vsc` | `LEVELDESC_19` | `LEVELWIN_19` | `LEVELLOSE_19` | `—` |
| `level_20.vsc` | `LEVELDESC_20` | `LEVELWIN_20` | `LEVELLOSE_20` | `—` |
| `level_21.vsc` | `LEVELDESC_21` | `LEVELWIN_21` | `LEVELLOSE_21` | `—` |
| `level_22.vsc` | `LEVELDESC_22` | `LEVELWIN_22` | `LEVELLOSE_22` | `—` |
| `level_23.vsc` | `LEVELDESC_23` | `LEVELWIN_23` | `LEVELLOSE_23` | `—` |
| `level_24.vsc` | `LEVELDESC_24` | `LEVELWIN_24` | `LEVELLOSE_24` | `—` |
| `level_25.vsc` | `LEVELDESC_25` | `LEVELWIN_25` | `LEVELLOSE_25` | `—` |
| `level_26.vsc` | `LEVELOBJ_R14B` | `LEVELWIN_22` | `LEVELLOSE_04` | `—` |
| `level_27.vsc` | `BUGCHAT_WIN_WASPHEROTICK` | `BUGCHAT_WIN_GIANTWATERBEETLE` | `_BUGCHAT_WIN_CATERPILLAR` | `—` |
| `level_28.vsc` | `LEVELLOSE_13` | `LEVELWIN_06` | `LEVELLOSE_15` | `—` |
| `level_29.vsc` | `—` | `—` | `_` | `—` |
| `level_30.vsc` | `—` | `—` | `_` | `—` |
| `level_31.vsc` | `—` | `—` | `_` | `—` |
| `mainmenu_01.vsc` | `—` | `—` | `—` | `—` |
| `multi_01.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_02.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_03.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_04.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_05.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_06.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_07.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_08.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multi_09.vsc` | `LEVELDESC_M` | `—` | `—` | `—` |
| `multir_01.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_02.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_03.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_04.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_05.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_06.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_07.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_08.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `multir_09.vsc` | `LEVELDESC_MR` | `—` | `—` | `—` |
| `rescue_01.vsc` | `LEVELDESC_R01` | `LEVELWIN_R01` | `LEVELLOSE_R01` | `LEVELOBJ_R01B` |
| `rescue_02.vsc` | `LEVELDESC_R02` | `LEVELWIN_R02` | `LEVELLOSE_R02` | `LEVELOBJ_R02B` |
| `rescue_03.vsc` | `LEVELDESC_R03` | `LEVELWIN_R03` | `LEVELLOSE_R03` | `LEVELOBJ_R03B` |
| `rescue_04.vsc` | `LEVELDESC_R04` | `LEVELWIN_R04` | `LEVELLOSE_R04` | `LEVELOBJ_R04B` |
| `rescue_05.vsc` | `LEVELDESC_R05` | `LEVELWIN_R05` | `LEVELLOSE_R05` | `LEVELOBJ_R05B` |
| `rescue_06.vsc` | `LEVELDESC_R06` | `LEVELWIN_R06` | `LEVELLOSE_R06` | `LEVELOBJ_R06B` |
| `rescue_07.vsc` | `LEVELDESC_R07` | `LEVELWIN_R07` | `LEVELLOSE_R07` | `LEVELOBJ_R07B` |
| `rescue_08.vsc` | `LEVELDESC_R08` | `LEVELWIN_R08` | `LEVELLOSE_R08` | `LEVELOBJ_R08B` |
| `rescue_09.vsc` | `LEVELDESC_R09` | `LEVELWIN_R09` | `LEVELLOSE_R09` | `LEVELOBJ_R09B` |
| `rescue_10.vsc` | `LEVELDESC_R10` | `LEVELWIN_R10` | `LEVELLOSE_R10` | `LEVELOBJ_R10B` |
| `rescue_11.vsc` | `LEVELDESC_R11` | `LEVELWIN_R11` | `LEVELLOSE_R11` | `LEVELOBJ_R11B` |
| `rescue_12.vsc` | `LEVELDESC_R12` | `LEVELWIN_R12` | `LEVELLOSE_R12` | `LEVELOBJ_R12B` |
| `rescue_13.vsc` | `LEVELDESC_R13` | `LEVELWIN_R13` | `LEVELLOSE_R13` | `LEVELOBJ_R13B` |
| `rescue_14.vsc` | `LEVELDESC_R14` | `LEVELWIN_R14` | `LEVELLOSE_R14` | `LEVELOBJ_R14B` |
| `rescue_15.vsc` | `—` | `—` | `—` | `—` |
| `rescue_16.vsc` | `—` | `—` | `—` | `LEVELOBJ_R04B` |

### 1.3 数值、初始蜜露与目标

| 文件 | InitialNectar | GoalNectar | NectarOnPaths | PlayerBaseSize | EnemyBaseSize | DefenseTime | RescueBug | TravelDistance | AirDefenseLevel |
|---|---|---|---|---|---|---|---|---|---|
| `challenge_01.vsc` | 50 | — | 25 | 10 | 100 | — | — | — | 7 |
| `challenge_02.vsc` | 75 | — | 25 | 100000 | 100 | — | — | — | 7 |
| `challenge_03.vsc` | 75 | — | 0 | 10 | 100 | — | — | — | 7 |
| `challenge_04.vsc` | 50 | — | 25 | 10 | 100 | — | — | — | 0 |
| `challenge_05.vsc` | 50 | — | 25 | 10 | 100 | — | — | — | 7 |
| `level_01.vsc` | 0 | 60 | 0 | 10 | 100 | — | — | — | — |
| `level_02.vsc` | 0 | — | 4 | 1 | 3 | — | — | — | — |
| `level_03.vsc` | 5 | — | 0 | 5 | 10 | — | — | — | 2 |
| `level_04.vsc` | 15 | — | 0 | 10 | 100 | 200 | — | — | — |
| `level_05.vsc` | 5 | — | 10 | 10 | 10 | — | — | — | — |
| `level_06.vsc` | 0 | 100 | 0 | 10 | 100 | — | — | — | — |
| `level_07.vsc` | 12 | — | 0 | 2 | 100 | 360 | — | — | 2 |
| `level_08.vsc` | 12 | — | 0 | 10 | 10 | — | — | — | 2 |
| `level_09.vsc` | 10 | — | 0 | 10 | 10 | — | — | — | 2 |
| `level_10.vsc` | 25 | — | 15 | 12.5 | 100 | 360 | — | — | 2 |
| `level_11.vsc` | 10 | — | 10 | 10 | 10 | — | — | — | 3 |
| `level_12.vsc` | 20 | — | 16 | 10 | 100 | 300 | — | — | 3 |
| `level_13.vsc` | 5 | 180 | 0 | 10 | 100 | — | — | — | 3 |
| `level_14.vsc` | 5 | 120 | 0 | 10 | 100 | — | — | — | 3 |
| `level_15.vsc` | 10 | — | 0 | 10 | 100 | 300 | — | — | 2 |
| `level_16.vsc` | 20 | — | 0 | 10 | 100 | 420 | — | — | 3 |
| `level_17.vsc` | 15 | — | 0 | 10 | 100 | 420 | — | — | 3 |
| `level_18.vsc` | 15 | — | 0 | 10 | 10 | — | — | — | 4 |
| `level_19.vsc` | 30 | — | 0 | 10 | 100 | 480 | — | — | 3 |
| `level_20.vsc` | 10 | — | 0 | 10 | 10 | — | — | — | 4 |
| `level_21.vsc` | 0 | 200 | 10 | 10 | 100 | — | — | — | 3 |
| `level_22.vsc` | 50 | — | 20 | 10 | 100 | 480 | — | — | 7 |
| `level_23.vsc` | 30 | — | 0 | 10 | 10 | — | — | — | 6 |
| `level_24.vsc` | 40 | — | 0 | 10 | 10 | — | — | — | 7 |
| `level_25.vsc` | 80 | — | 0 | 10 | 100 | — | — | — | — |
| `level_26.vsc` | 40 | — | 0 | 10 | 100 | 480 | — | — | 7 |
| `level_27.vsc` | 0 | — | 0 | 10 | 10 | — | — | — | 7 |
| `level_28.vsc` | 5 | 120 | 0 | 1 | 100 | — | — | — | 7 |
| `level_29.vsc` | 10 | — | 0 | 0.0001 | 100 | 420 | — | — | 7 |
| `level_30.vsc` | 0 | — | 0 | 10 | 1 | — | — | — | — |
| `level_31.vsc` | 10 | — | 0 | 10 | 100 | 420 | — | — | 2 |
| `mainmenu_01.vsc` | 0 | — | 0 | 10 | 10 | — | — | — | — |
| `multi_01.vsc` | 10 | — | 8 | 10 | 10 | 600 | — | — | — |
| `multi_02.vsc` | 20 | — | 8 | 10 | 10 | 600 | — | — | — |
| `multi_03.vsc` | 20 | — | 0 | 10 | 10 | 600 | — | — | — |
| `multi_04.vsc` | 30 | — | 10 | 10 | 10 | 600 | — | — | — |
| `multi_05.vsc` | 30 | — | 10 | 10 | 10 | 600 | — | — | — |
| `multi_06.vsc` | 30 | — | 0 | 10 | 10 | 600 | — | — | — |
| `multi_07.vsc` | 30 | — | 10 | 10 | 10 | 600 | — | — | — |
| `multi_08.vsc` | 30 | — | 0 | 10 | 10 | 600 | — | — | — |
| `multi_09.vsc` | 50 | — | 20 | 10 | 10 | 900 | — | — | — |
| `multir_01.vsc` | 10 | — | 8 | 10 | 10 | 600 | — | — | — |
| `multir_02.vsc` | 20 | — | 8 | 10 | 10 | 600 | — | — | — |
| `multir_03.vsc` | 20 | — | 0 | 10 | 10 | 600 | — | — | — |
| `multir_04.vsc` | 30 | — | 10 | 10 | 10 | 600 | — | — | — |
| `multir_05.vsc` | 30 | — | 10 | 10 | 10 | 600 | — | — | — |
| `multir_06.vsc` | 30 | — | 0 | 10 | 10 | 600 | — | — | — |
| `multir_07.vsc` | 30 | — | 10 | 10 | 10 | 600 | — | — | — |
| `multir_08.vsc` | 30 | — | 0 | 10 | 10 | 600 | — | — | — |
| `multir_09.vsc` | 50 | — | 20 | 10 | 10 | 900 | — | — | — |
| `rescue_01.vsc` | 12 | — | 8 | 10 | 100 | 600 | militant | 16 | — |
| `rescue_02.vsc` | 12 | — | 12 | 10 | 100 | 480 | stinkbug | 20 | — |
| `rescue_03.vsc` | 16 | — | 12 | 10 | 100 | 480 | wildbee | 20 | — |
| `rescue_04.vsc` | 16 | — | 12 | 10 | 100 | 480 | rhinobeetle | 17 | — |
| `rescue_05.vsc` | 16 | — | 12 | 10 | 100 | 480 | waterbeetle | 20 | — |
| `rescue_06.vsc` | 20 | — | 12 | 10 | 100 | 360 | wasp | 16 | — |
| `rescue_07.vsc` | 20 | — | 8 | 10 | 100 | 300 | caterpillar | 14 | — |
| `rescue_08.vsc` | 20 | — | 8 | 10 | 100 | 360 | stagbeetle | 20 | — |
| `rescue_09.vsc` | 30 | — | 24 | 10 | 100 | 360 | bomberbee | 20 | — |
| `rescue_10.vsc` | 30 | — | 16 | 10 | 100 | 360 | giantwaterbeetle | 16 | — |
| `rescue_11.vsc` | 30 | — | 16 | 10 | 100 | 480 | bigbangbug | 16 | — |
| `rescue_12.vsc` | 30 | — | 16 | 10 | 100 | 360 | spider | 20 | — |
| `rescue_13.vsc` | 40 | — | 20 | 10 | 100 | 480 | toxicbug | 25 | — |
| `rescue_14.vsc` | 50 | — | 30 | 10 | 100 | 600 | poisonpillar | 25 | — |
| `rescue_15.vsc` | -9999999999999999 | — | — | — | — | — | — | — | — |
| `rescue_16.vsc` | 30 | — | 20 | 20 | 100 | 300 | tick | 25 | — |

### 1.4 初始虫（BugSetup：槽位 / 虫×数量）

| 文件 | slot 0（玩家） | slot 1（敌方 1） | slot 2 | slot 3 |
|---|---|---|---|---|
| `challenge_01.vsc` | littlebeetle×100 | rhinobeetle×100 | stagbeetle×100 | beetlehero×100 |
| `challenge_02.vsc` | stinkbug×100 | toxicbug×100 | toxichero×100 | — |
| `challenge_03.vsc` | waterbeetle×100 | giantwaterbeetle×100 | beetlehero×100 | — |
| `challenge_04.vsc` | wasp×50<br>caterpillar×50 | bomberbee×100 | poisonpillar×100 | wasphero×100 |
| `challenge_05.vsc` | bigbangbug×100 | spider×100 | — | — |
| `level_01.vsc` | ant×40<br>littlebeetle×50<br>stinkbug×10<br>bee×10<br>wildbee×1 | — | — | — |
| `level_02.vsc` | ant×100<br>stinkbug×30<br>rhinobeetle×10 | littlebeetle×90<br>bee×10<br>wildbee×2 | — | — |
| `level_03.vsc` | rhinobeetle×50<br>wildbee×10 | stinkbug×60<br>littlebeetle×50 | — | — |
| `level_04.vsc` | littlebeetle×50<br>stinkbug×40<br>rhinobeetle×40<br>wildbee×5 | — | — | — |
| `level_05.vsc` | caterpillar×20 | littlebeetle×20<br>rhinobeetle×60<br>stinkbug×60 | wildbee×100 | — |
| `level_06.vsc` | stinkbug×80<br>rhinobeetle×50 | stagbeetle×30<br>toxicbug×30<br>caterpillar×30 | — | — |
| `level_07.vsc` | waterbeetle×90<br>wildbee×10 | stagbeetle×20<br>rhinobeetle×25<br>caterpillar×25<br>toxicbug×20 | — | — |
| `level_08.vsc` | wasp×30<br>stinkbug×40 | stagbeetle×20<br>caterpillar×20<br>waterbeetle×50 | — | — |
| `level_09.vsc` | waterbeetle×60<br>giantwaterbeetle×40 | wasp×40<br>toxicbug×30<br>rhinobeetle×20 | — | — |
| `level_10.vsc` | rhinobeetle×60<br>wasp×50 | stagbeetle×10<br>giantwaterbeetle×30<br>toxicbug×10<br>stinkbug×40 | wildbee×100 | — |
| `level_11.vsc` | ant×10<br>militant×40<br>stinkbug×10<br>littlebeetle×40 | stagbeetle×25<br>wasp×20<br>caterpillar×10<br>rhinobeetle×30<br>giantwaterbeetle×15 | — | — |
| `level_12.vsc` | — | waterbeetle×100 | stagbeetle×50<br>wasp×20 | — |
| `level_13.vsc` | militant×10<br>caterpillar×40<br>wasp×50 | waterbeetle×10<br>stinkbug×30<br>caterpillar×30<br>stagbeetle×30 | — | — |
| `level_14.vsc` | wasp×30<br>caterpillar×30<br>wildbee×40 | stinkbug×40<br>caterpillar×30<br>stagbeetle×30 | waterbeetle×60<br>giantwaterbeetle×40 | — |
| `level_15.vsc` | militant×40<br>giantwaterbeetle×30<br>militant×30 | stinkbug×70<br>toxicbug×30 | — | — |
| `level_16.vsc` | wildbee×50<br>militant×50 | waterbeetle×10<br>stagbeetle×30<br>toxicbug×30<br>giantwaterbeetle×15<br>spider×15 | — | — |
| `level_17.vsc` | wildbee×10<br>militant×90 | rhinobeetle×30<br>toxicbug×20<br>stagbeetle×25<br>wasp×10<br>spider×15 | — | — |
| `level_18.vsc` | wildbee×50<br>wasp×50 | stagbeetle×20<br>stinkbug×30<br>toxicbug×30<br>toxichero×20 | — | — |
| `level_19.vsc` | wildbee×20<br>bee×70<br>wasp×10 | giantwaterbeetle×30<br>waterbeetle×10<br>bomberbee×10<br>stagbeetle×40 | — | — |
| `level_20.vsc` | wildbee×20<br>militant×80 | bigbangbug×15<br>caterpillar×15<br>rhinobeetle×20<br>bomberbee×10<br>stagbeetle×15<br>toxicbug×10<br>spider×15 | — | — |
| `level_21.vsc` | militant×40<br>bee×35<br>wildbee×20<br>wasp×5 | toxicbug×75<br>poisonpillar×25 | stagbeetle×30<br>rhinobeetle×10<br>spider×20<br>bigbangbug×20<br>giantwaterbeetle×20 | — |
| `level_22.vsc` | — | stagbeetle×25<br>poisonpillar×25<br>toxicbug×20<br>beetlehero×20<br>toxichero×10 | — | — |
| `level_23.vsc` | bee×10<br>wildbee×20<br>militant×70 | bigbangbug×10<br>caterpillar×10<br>poisonpillar×10<br>giantwaterbeetle×20<br>spider×10<br>toxicbug×20<br>stagbeetle×20 | — | — |
| `level_24.vsc` | — | bigbangbug×10<br>spider×10<br>stagbeetle×20<br>beetlehero×20<br>wasphero×20<br>toxichero×20 | — | — |
| `level_25.vsc` | — | caterpillar×30<br>poisonpillar×20<br>bomberbee×30<br>wasp×20 | — | — |
| `level_26.vsc` | toxichero×10<br>poisonpillar×30<br>toxicbug×60 | wasp×20<br>stinkbug×65<br>toxichero×15 | — | — |
| `level_27.vsc` | bingbangbug×20<br>shuaipao0×80 | shuaipao1×100<br>wasp×60 | — | — |
| `level_28.vsc` | wasp×60<br>bee×20<br>wildbee×20 | poisonpillar×40<br>bigbangbug×10<br>beetlehero×5<br>stagbeetle×20<br>spider×10<br>toxicbug×15<br>waterbeetle×20 | — | — |
| `level_29.vsc` | wildbee×20<br>wasp×40<br>militant×10<br>bomberbee×10<br>waterbeetle×20 | poisonpillar×40<br>giantwaterbeetle×40<br>spider×20 | — | — |
| `level_30.vsc` | — | — | — | — |
| `level_31.vsc` | (空)×50<br>wasp×50 | toxicbug×40<br>toxichero×5<br>poisonpillar×30<br>spider×25 | — | — |
| `mainmenu_01.vsc` | — | — | — | — |
| `multi_01.vsc` | — | — | — | — |
| `multi_02.vsc` | — | — | — | — |
| `multi_03.vsc` | — | — | — | — |
| `multi_04.vsc` | — | — | — | — |
| `multi_05.vsc` | — | — | — | — |
| `multi_06.vsc` | — | — | — | — |
| `multi_07.vsc` | — | — | — | — |
| `multi_08.vsc` | — | — | — | — |
| `multi_09.vsc` | — | — | — | — |
| `multir_01.vsc` | — | — | — | — |
| `multir_02.vsc` | — | — | — | — |
| `multir_03.vsc` | — | — | — | — |
| `multir_04.vsc` | — | — | — | — |
| `multir_05.vsc` | — | — | — | — |
| `multir_06.vsc` | — | — | — | — |
| `multir_07.vsc` | — | — | — | — |
| `multir_08.vsc` | — | — | — | — |
| `multir_09.vsc` | — | — | — | — |
| `rescue_01.vsc` | ant×8 | littlebeetle×6 | nectarbonus×6 | trapped×1 |
| `rescue_02.vsc` | militant×10 | militant×5<br>trapped×1 | nectarbonus×9 | — |
| `rescue_03.vsc` | stinkbug×10 | stinkbug×5<br>trapped×1 | nectarbonus×18 | — |
| `rescue_04.vsc` | stinkbug×6<br>littlebeetle×6 | rhinobeetle×5<br>trapped×1 | nectarbonus×6 | — |
| `rescue_05.vsc` | rhinobeetle×10 | stinkbug×5<br>trapped×1 | nectarbonus×15 | — |
| `rescue_06.vsc` | rhinobeetle×8 | bigbangbug×1<br>stinkbug×5<br>trapped×1 | nectarbonus×16 | — |
| `rescue_07.vsc` | stinkbug×8 | rhinobeetle×5<br>caterpillar×1<br>trapped×1 | nectarbonus×16 | — |
| `rescue_08.vsc` | rhinobeetle×6 | stagbeetle×4<br>trapped×1 | nectarbonus×10 | — |
| `rescue_09.vsc` | bomberbee×1<br>stagbeetle×8 | caterpillar×1<br>stinkbug×5<br>trapped×1 | nectarbonus×24 | — |
| `rescue_10.vsc` | bomberbee×2<br>waterbeetle×8<br>caterpillar×2<br>stagbeetle×2 | trapped×1 | nectarbonus×15 | — |
| `rescue_11.vsc` | wasp×4<br>waterbeetle×6<br>caterpillar×2<br>bigbangbug×4<br>stagbeetle×2 | giantwaterbeetle×4<br>trapped×1 | nectarbonus×15 | — |
| `rescue_12.vsc` | caterpillar×1<br>spider×6<br>wasp×5 | spider×2<br>trapped×1 | nectarbonus×20 | — |
| `rescue_13.vsc` | caterpillar×4<br>stagbeetle×8 | toxicbug×6<br>trapped×1 | nectarbonus×30 | — |
| `rescue_14.vsc` | poisonpillar×4<br>spider×8<br>bomberbee×2 | beetlehero×1<br>trapped×1 | nectarbonus×30 | — |
| `rescue_15.vsc` | — | — | — | — |
| `rescue_16.vsc` | wasphero×1<br>wasp×4<br>spider×4<br>poisonpillar×3<br>toxicbug×5 | toxichero×1<br>trapped×1 | nectarbonus×30 | — |

### 1.5 通道（SetLanes）与解锁（UnlockLevel）

| 文件 | SetLanes (slot,lane) | 世界通道数/侧 | UnlockLevel（=前置关卡） | 被谁前置（解锁后出现的关） |
|---|---|---|---|---|
| `challenge_01.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 1,1, 1,2, 1,3, 2,0, 2,1, 2,2, 2,3, 3,0, 3,1, 3,2, 3,3 | 4 | `level_06` | — |
| `challenge_02.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 1,1, 1,2, 1,3, 2,0, 2,1, 2,2, 2,3 | 4 | `level_14` | — |
| `challenge_03.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2, 2,0, 2,1, 2,2 | 3 | `level_13` | — |
| `challenge_04.vsc` | 0,0, 0,1, 1,0, 1,1, 2,0, 2,1, 3,0, 3,1 | 2 | `level_21` | — |
| `challenge_05.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_20` | — |
| `level_01.vsc` | 0,0, 0,1, 0,2 | 3 | — | `level_02`, `rescue_01` |
| `level_02.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 1,1, 1,2, 1,3 | 4 | `level_01` | `level_03`, `multi_02`, `multir_02`, `rescue_02` |
| `level_03.vsc` | 0,0, 0,1, 1,0, 1,1, 1,2, 1,3 | 4 | `level_02`, `rescue_01` | `level_04`, `multi_04`, `multir_04` |
| `level_04.vsc` | 0,0, 0,1, 0,2 | 3 | `level_03`, `rescue_02` | `level_05`, `rescue_03` |
| `level_05.vsc` | 0,0, 1,0, 1,1, 2,0, 2,1 | 2 | `level_04` | `level_06`, `multi_07`, `multir_07`, `rescue_04` |
| `level_06.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 1,1, 1,2, 1,3 | 4 | `level_05`, `rescue_03` | `challenge_01`, `level_07` |
| `level_07.vsc` | 0,0, 1,1 | 2 | `level_06` | `level_08`, `multi_03`, `multir_03`, `rescue_05` |
| `level_08.vsc` | 0,0, 0,1, 1,0, 1,1, 1,2, 1,3 | 4 | `level_07` | `level_09`, `rescue_06` |
| `level_09.vsc` | 0,0, 1,1 | 2 | `level_08`, `rescue_05` | `level_10`, `rescue_07` |
| `level_10.vsc` | 0,1, 1,0, 1,1, 2,0, 2,1 | 2 | `level_09`, `rescue_06` | `level_11`, `rescue_08` |
| `level_11.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_10` | `level_12` |
| `level_12.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 1,1, 1,2, 1,3, 2,0, 2,1, 2,2, 2,3 | 4 | `level_11`, `rescue_07` | `level_13`, `level_14`, `rescue_09` |
| `level_13.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_12`, `rescue_08` | `challenge_03`, `level_15`, `level_16`, `level_17`, `multi_08`, `multir_08`, `rescue_10` |
| `level_14.vsc` | 0,0, 0,1, 1,0, 1,1, 2,0 | 2 | `level_12`, `rescue_08` | `challenge_02`, `level_15`, `level_16`, `level_17`, `rescue_11` |
| `level_15.vsc` | 0,2, 0,3, 1,0, 1,1, 1,2, 1,3 | 4 | `level_13`, `level_14`, `rescue_09` | `level_18` |
| `level_16.vsc` | 0,0, 0,1, 1,0, 1,1, 2,0, 2,1 | 2 | `level_13`, `level_14`, `rescue_09` | `level_18`, `multi_06`, `multir_06`, `rescue_12` |
| `level_17.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_13`, `level_14`, `rescue_09` | `level_18`, `multi_05`, `multir_05` |
| `level_18.vsc` | 0,0, 0,1, 1,0, 1,1 | 2 | `level_15`, `level_16`, `level_17`, `rescue_10` | `level_19` |
| `level_19.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_18`, `rescue_11` | `level_20`, `rescue_13` |
| `level_20.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_19` | `challenge_05`, `level_21` |
| `level_21.vsc` | 0,0, 0,1, 1,0, 1,1, 2,0 | 2 | `level_20` | `challenge_04`, `level_22`, `multi_09`, `multir_09`, `rescue_14` |
| `level_22.vsc` | 1,0, 1,1, 1,2 | 3 | `level_21`, `rescue_12` | `level_23` |
| `level_23.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_22`, `rescue_13` | `level_24` |
| `level_24.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_23`, `rescue_14` | `level_25` |
| `level_25.vsc` | 0,0, 0,2 | 3 | `level_24` | `level_26`, `rescue_15` |
| `level_26.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_25` | `level_27` |
| `level_27.vsc` | 0,1, 1,0, 1,1, 2,0, 2,1 | 2 | `level_26` | `level_28` |
| `level_28.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 1,1, 1,2, 1,3 | 4 | `level_27` | `level_29` |
| `level_29.vsc` | 0,0, 0,1, 1,0, 1,1 | 2 | `level_28` | `rescue_16` |
| `level_30.vsc` | 0,0, 1,1 | 2 | `rescue_16` | `level_31` |
| `level_31.vsc` | 0,0, 0,1, 0,2, 1,0, 1,1, 1,2 | 3 | `level_30` | — |
| `mainmenu_01.vsc` | — | 2 | — | — |
| `multi_01.vsc` | — | 3 | — | — |
| `multi_02.vsc` | — | 4 | `level_02` | — |
| `multi_03.vsc` | — | 2 | `level_07` | — |
| `multi_04.vsc` | — | 4 | `level_03` | — |
| `multi_05.vsc` | — | 3 | `level_17` | — |
| `multi_06.vsc` | — | 2 | `level_16` | — |
| `multi_07.vsc` | — | 2 | `level_05` | — |
| `multi_08.vsc` | — | 3 | `level_13` | — |
| `multi_09.vsc` | — | 3 | `level_21` | — |
| `multir_01.vsc` | — | 3 | `rescue_06` | — |
| `multir_02.vsc` | — | 4 | `level_02`, `rescue_06` | — |
| `multir_03.vsc` | — | 2 | `level_07`, `rescue_06` | — |
| `multir_04.vsc` | — | 4 | `level_03`, `rescue_06` | — |
| `multir_05.vsc` | — | 3 | `level_17`, `rescue_06` | — |
| `multir_06.vsc` | — | 2 | `level_16`, `rescue_06` | — |
| `multir_07.vsc` | — | 2 | `level_05`, `rescue_06` | — |
| `multir_08.vsc` | — | 3 | `level_13`, `rescue_06` | — |
| `multir_09.vsc` | — | 3 | `level_21`, `rescue_06` | — |
| `rescue_01.vsc` | 0,0, 0,2, 1,1, 2,0, 2,2, 3,1 | 3 | `level_01` | `level_03`, `rescue_02` |
| `rescue_02.vsc` | 0,0, 0,1, 0,2, 0,3, 1,1, 2,0, 2,2, 2,3 | 4 | `level_02`, `rescue_01` | `level_04` |
| `rescue_03.vsc` | 0,0, 0,1, 0,2, 0,3, 1,0, 2,1, 2,2, 2,3 | 4 | `level_04` | `level_06` |
| `rescue_04.vsc` | 0,0, 0,1, 1,0, 2,1 | 2 | `level_05` | — |
| `rescue_05.vsc` | 0,0, 0,1, 0,2, 0,3, 1,1, 2,0, 2,2, 2,3 | 4 | `level_07` | `level_09` |
| `rescue_06.vsc` | 0,0, 0,1, 0,2, 1,0, 2,1, 2,2 | 3 | `level_08` | `level_10`, `multir_01`, `multir_02`, `multir_03`, `multir_04`, `multir_05`, `multir_06`, `multir_07`, `multir_08`, `multir_09` |
| `rescue_07.vsc` | 0,0, 0,1, 0,2, 1,1, 2,0, 2,2 | 3 | `level_09` | `level_12` |
| `rescue_08.vsc` | 0,0, 0,1, 1,1, 2,0 | 2 | `level_10` | `level_13`, `level_14` |
| `rescue_09.vsc` | 0,0, 0,1, 0,2, 0,3, 1,2, 2,0, 2,1, 2,3 | 4 | `level_12` | `level_15`, `level_16`, `level_17` |
| `rescue_10.vsc` | 0,0, 0,1, 1,0, 2,1 | 2 | `level_13` | `level_18` |
| `rescue_11.vsc` | 0,0, 0,1, 1,0, 2,1 | 2 | `level_14` | `level_19` |
| `rescue_12.vsc` | 0,0, 0,1, 0,2, 1,0, 2,1, 2,2 | 3 | `level_16` | `level_22` |
| `rescue_13.vsc` | 0,0, 0,1, 0,2, 1,1, 2,0, 2,2 | 3 | `level_19` | `level_23` |
| `rescue_14.vsc` | 0,0, 0,1, 0,2, 1,1, 2,0, 2,2 | 3 | `level_21` | `level_24` |
| `rescue_15.vsc` | — | — | `level_25` | — |
| `rescue_16.vsc` | 0,0, 0,1, 0,2, 1,1, 2,0, 2,2 | 3 | `level_29` | `level_30` |

## 2. 解锁链

### 2.1 `UnlockLevel` 的方向：它是“前置”而不是“奖励”

**结论：关卡文件里的 `UnlockLevel X` = 本关的前置关卡是 X。** 通关 X 之后，本关才出现在地图上。

证据：

1. 全新存档 `profile0.vsc` 只有 `UnlockLevel "level_01"` 与 `UnlockLevel "multi_01"`；而这两个恰好是**唯一没有 `UnlockLevel` 行**的关卡文件。它们是初始可用的根。若按“本关解锁 X”读，`level_01` 没有任何 UnlockLevel ⇒ 打通教程后无任何新关可开 ⇒ 游戏卡死。
2. 71 个文件里 `level_NN` 几乎都写 `UnlockLevel level_(NN-1)`（02←01、03←02、05←04、…、27←26、28←27、29←28、31←30）。只有“前置”读法得到 01→31 的单向链；“本关解锁”读法会得到 31→01 的倒流链，而且 01 是教程关（HINT_ANT/HINT_NECTAR），不可能排在最后。
3. 汇聚结构：`level_15/16/17` 都写 `UnlockLevel level_13 / level_14 / rescue_09`，`level_18` 写 `UnlockLevel level_15 / level_16 / level_17 / rescue_10`，只有“前置”读法能解释成“第 5 章三关全通 + 救援 09 之后才开第 6 章”。
4. exe `cProfile.cpp` 同时有写档串 `CompleteLevel "`、`UnlockLevel "`、`UnlockBug "`、`AddMedal `（0x000d8e0c–0x000d8e50），说明 profile 分开记录“已完成关卡”和“已解锁关卡”；关卡文件只提供依赖关系，引擎在通关时按依赖反向扫描决定解锁谁。

### 2.2 战役顺序（rank = 前置深度，root=0）

| rank | 关卡 | 类型 | 世界 | 地图格 | 前置 |
|---|---|---|---|---|---|
| 0 | `level_01` | gather | world_01 | 1,1 | — |
| 0 | `multi_01` | multibattle | world_01 | 2,7 | — |
| 0 | `mainmenu_01` | menu | world_09 | — | — |
| 1 | `level_02` | battle | world_02 | 1,2 | level_01 |
| 1 | `rescue_01` | rescue | world_01 | 7,1 | level_01 |
| 2 | `level_03` | battle | world_04 | 1,3 | level_02, rescue_01 |
| 2 | `rescue_02` | rescue | world_04 | 7,2 | level_02, rescue_01 |
| 2 | `multi_02` | multibattle | world_02 | 4,5 | level_02 |
| 3 | `level_04` | defense | world_01 | 1,4 | level_03, rescue_02 |
| 3 | `multi_04` | multibattle | world_04 | 7,0 | level_03 |
| 4 | `level_05` | battle | world_09 | 1,5 | level_04 |
| 4 | `rescue_03` | rescue | world_02 | 7,3 | level_04 |
| 5 | `level_06` | gather | world_02 | 2,1 | level_05, rescue_03 |
| 5 | `rescue_04` | rescue | world_09 | 7,4 | level_05 |
| 5 | `multi_07` | multibattle | world_09 | 8,7 | level_05 |
| 6 | `level_07` | defense | world_03 | 2,2 | level_06 |
| 6 | `challenge_01` | challenge | world_02 | 6,1 | level_06 |
| 7 | `level_08` | battle | world_04 | 2,3 | level_07 |
| 7 | `rescue_05` | rescue | world_04 | 7,5 | level_07 |
| 7 | `multi_03` | multibattle | world_03 | 3,1 | level_07 |
| 8 | `level_09` | battle | world_03 | 2,4 | level_08, rescue_05 |
| 8 | `rescue_06` | rescue | world_05 | 8,1 | level_08 |
| 9 | `level_10` | defense | world_09 | 2,5 | level_09, rescue_06 |
| 9 | `rescue_07` | rescue | world_01 | 8,2 | level_09 |
| 9 | `multir_01` | multirandom | world_01 | 3,7 | rescue_06 |
| 9 | `multir_02` | multirandom | world_02 | 5,5 | level_02, rescue_06 |
| 9 | `multir_03` | multirandom | world_03 | 4,1 | level_07, rescue_06 |
| 9 | `multir_04` | multirandom | world_04 | 8,0 | level_03, rescue_06 |
| 9 | `multir_07` | multirandom | world_09 | 9,7 | level_05, rescue_06 |
| 10 | `level_11` | battle | world_01 | 3,1 | level_10 |
| 10 | `rescue_08` | rescue | world_09 | 8,3 | level_10 |
| 11 | `level_12` | defense | world_02 | 3,2 | level_11, rescue_07 |
| 12 | `level_13` | gather | world_08 | 3,3 | level_12, rescue_08 |
| 12 | `level_14` | gather | world_03 | 3,4 | level_12, rescue_08 |
| 12 | `rescue_09` | rescue | world_02 | 8,4 | level_12 |
| 13 | `level_15` | defense | world_04 | 3,5 | level_13, level_14, rescue_09 |
| 13 | `level_16` | defense | world_06 | 4,1 | level_13, level_14, rescue_09 |
| 13 | `level_17` | defense | world_05 | 4,2 | level_13, level_14, rescue_09 |
| 13 | `rescue_10` | rescue | world_06 | 8,5 | level_13 |
| 13 | `rescue_11` | rescue | world_06 | 9,1 | level_14 |
| 13 | `challenge_02` | challenge | world_04 | 6,2 | level_14 |
| 13 | `challenge_03` | challenge | world_08 | 6,3 | level_13 |
| 13 | `multi_08` | multibattle | world_08 | 13,5 | level_13 |
| 13 | `multir_08` | multirandom | world_08 | 14,5 | level_13, rescue_06 |
| 14 | `level_18` | battle | world_06 | 4,3 | level_15, level_16, level_17, rescue_10 |
| 14 | `rescue_12` | rescue | world_05 | 9,2 | level_16 |
| 14 | `multi_05` | multibattle | world_05 | 10,4 | level_17 |
| 14 | `multi_06` | multibattle | world_06 | 12,1 | level_16 |
| 14 | `multir_05` | multirandom | world_05 | 11,4 | level_17, rescue_06 |
| 14 | `multir_06` | multirandom | world_06 | 13,1 | level_16, rescue_06 |
| 15 | `level_19` | defense | world_08 | 4,4 | level_18, rescue_11 |
| 16 | `level_20` | battle | world_05 | 4,5 | level_19 |
| 16 | `rescue_13` | rescue | world_07 | 9,3 | level_19 |
| 17 | `level_21` | gather | world_09 | 5,1 | level_20 |
| 17 | `challenge_05` | challenge | world_05 | 6,5 | level_20 |
| 18 | `level_22` | defense | world_07 | 5,2 | level_21, rescue_12 |
| 18 | `rescue_14` | rescue | world_07 | 9,4 | level_21 |
| 18 | `challenge_04` | challenge | world_09 | 6,4 | level_21 |
| 18 | `multi_09` | multibattle | world_07 | 13,8 | level_21 |
| 18 | `multir_09` | multirandom | world_07 | 14,8 | level_21, rescue_06 |
| 19 | `level_23` | battle | world_08 | 5,3 | level_22, rescue_13 |
| 20 | `level_24` | battle | world_07 | 5,4 | level_23, rescue_14 |
| 21 | `level_25` | battle | world_08 | 5,5 | level_24 |
| 22 | `level_26` | defense | world_07 | 1,6 | level_25 |
| 22 | `rescue_15` | rescue | — | 0,0 | level_25 |
| 23 | `level_27` | battle | world_09 | 1,7 | level_26 |
| 24 | `level_28` | gather | world_02 | 1,8 | level_27 |
| 25 | `level_29` | defense | world_06 | 1,9 | level_28 |
| 26 | `rescue_16` | rescue | world_08 | 9,5 | level_29 |
| 27 | `level_30` | battle | world_03 | 10,1 | rescue_16 |
| 28 | `level_31` | defense | world_05 | 2,6 | level_30 |

### 2.3 主线（level_01 → level_31）解锁图

```
level_01  <- (初始)                                         => level_02, rescue_01
level_02  <- level_01                                     => level_03, multi_02, multir_02, rescue_02
level_03  <- level_02 + rescue_01                         => level_04, multi_04, multir_04
level_04  <- level_03 + rescue_02                         => level_05, rescue_03
level_05  <- level_04                                     => level_06, multi_07, multir_07, rescue_04
level_06  <- level_05 + rescue_03                         => challenge_01, level_07
level_07  <- level_06                                     => level_08, multi_03, multir_03, rescue_05
level_08  <- level_07                                     => level_09, rescue_06
level_09  <- level_08 + rescue_05                         => level_10, rescue_07
level_10  <- level_09 + rescue_06                         => level_11, rescue_08
level_11  <- level_10                                     => level_12
level_12  <- level_11 + rescue_07                         => level_13, level_14, rescue_09
level_13  <- level_12 + rescue_08                         => challenge_03, level_15, level_16, level_17, multi_08, multir_08, rescue_10
level_14  <- level_12 + rescue_08                         => challenge_02, level_15, level_16, level_17, rescue_11
level_15  <- level_13 + level_14 + rescue_09              => level_18
level_16  <- level_13 + level_14 + rescue_09              => level_18, multi_06, multir_06, rescue_12
level_17  <- level_13 + level_14 + rescue_09              => level_18, multi_05, multir_05
level_18  <- level_15 + level_16 + level_17 + rescue_10   => level_19
level_19  <- level_18 + rescue_11                         => level_20, rescue_13
level_20  <- level_19                                     => challenge_05, level_21
level_21  <- level_20                                     => challenge_04, level_22, multi_09, multir_09, rescue_14
level_22  <- level_21 + rescue_12                         => level_23
level_23  <- level_22 + rescue_13                         => level_24
level_24  <- level_23 + rescue_14                         => level_25
level_25  <- level_24                                     => level_26, rescue_15
level_26  <- level_25                                     => level_27
level_27  <- level_26                                     => level_28
level_28  <- level_27                                     => level_29
level_29  <- level_28                                     => rescue_16
level_30  <- rescue_16                                    => level_31
level_31  <- level_30                                     => (末端)
```

### 2.4 救援 / 挑战 / 多人分支

| 类型 | 关卡 | 前置 | 后继（把它列为前置的关） |
|---|---|---|---|
| multibattle | `multi_01` | — | 无（纯可选） |
| rescue | `rescue_01` | level_01 | level_03, rescue_02 |
| rescue | `rescue_02` | level_02, rescue_01 | level_04 |
| multibattle | `multi_02` | level_02 | 无（纯可选） |
| multibattle | `multi_04` | level_03 | 无（纯可选） |
| rescue | `rescue_03` | level_04 | level_06 |
| rescue | `rescue_04` | level_05 | 无（纯可选） |
| multibattle | `multi_07` | level_05 | 无（纯可选） |
| challenge | `challenge_01` | level_06 | 无（纯可选） |
| rescue | `rescue_05` | level_07 | level_09 |
| multibattle | `multi_03` | level_07 | 无（纯可选） |
| rescue | `rescue_06` | level_08 | level_10, multir_01, multir_02, multir_03, multir_04, multir_05, multir_06, multir_07, multir_08, multir_09 |
| rescue | `rescue_07` | level_09 | level_12 |
| multirandom | `multir_01` | rescue_06 | 无（纯可选） |
| multirandom | `multir_02` | level_02, rescue_06 | 无（纯可选） |
| multirandom | `multir_03` | level_07, rescue_06 | 无（纯可选） |
| multirandom | `multir_04` | level_03, rescue_06 | 无（纯可选） |
| multirandom | `multir_07` | level_05, rescue_06 | 无（纯可选） |
| rescue | `rescue_08` | level_10 | level_13, level_14 |
| rescue | `rescue_09` | level_12 | level_15, level_16, level_17 |
| rescue | `rescue_10` | level_13 | level_18 |
| rescue | `rescue_11` | level_14 | level_19 |
| challenge | `challenge_02` | level_14 | 无（纯可选） |
| challenge | `challenge_03` | level_13 | 无（纯可选） |
| multibattle | `multi_08` | level_13 | 无（纯可选） |
| multirandom | `multir_08` | level_13, rescue_06 | 无（纯可选） |
| rescue | `rescue_12` | level_16 | level_22 |
| multibattle | `multi_05` | level_17 | 无（纯可选） |
| multibattle | `multi_06` | level_16 | 无（纯可选） |
| multirandom | `multir_05` | level_17, rescue_06 | 无（纯可选） |
| multirandom | `multir_06` | level_16, rescue_06 | 无（纯可选） |
| rescue | `rescue_13` | level_19 | level_23 |
| challenge | `challenge_05` | level_20 | 无（纯可选） |
| rescue | `rescue_14` | level_21 | level_24 |
| challenge | `challenge_04` | level_21 | 无（纯可选） |
| multibattle | `multi_09` | level_21 | 无（纯可选） |
| multirandom | `multir_09` | level_21, rescue_06 | 无（纯可选） |
| rescue | `rescue_15` | level_25 | 无（纯可选） |
| rescue | `rescue_16` | level_29 | level_30 |

### 2.5 断链 / 异常

- 根（初始解锁）：`level_01`, `mainmenu_01`, `multi_01`
- 终点（无人以它为前置）：`challenge_01`, `challenge_02`, `challenge_03`, `challenge_04`, `challenge_05`, `level_31`, `mainmenu_01`, `multi_01`, `multi_02`, `multi_03`, `multi_04`, `multi_05`, `multi_06`, `multi_07`, `multi_08`, `multi_09`, `multir_01`, `multir_02`, `multir_03`, `multir_04`, `multir_05`, `multir_06`, `multir_07`, `multir_08`, `multir_09`, `rescue_04`, `rescue_15`
- 环：无
- 指向不存在关卡的 UnlockLevel：无
- 从根不可达的关卡：无

**真正的断链只有两处，而且都不阻断主线：**

1. `rescue_04`（前置 level_05）——没有任何关卡把它列为前置，是纯可选救援关。同类“可选”的还有 rescue_01/02/03/05…，区别是那些被主线关列为前置（必须打）。
2. `rescue_15`（前置 level_25）——半成品：文件只有 6 行 sp，没有 World / NameText / BugSetup / SetLanes / RescueBug，`InitialNectar -9999999999999999`、MapX/MapY = 0。

另有 3 个结构特例：

- `level_30` 的前置不是 `level_29`，而是 `rescue_16`；`rescue_16` 的前置是 `level_29`。于是末段是 29 → rescue_16 → 30 → 31（魔改作者故意把最后一关串在救援关之后）。
- `multi_01` 与 `level_01` 一样没有 UnlockLevel，profile 初始就解锁它（多人入口）。
- `mainmenu_01` 是 `Type menu` 的主菜单 3D 场景，没有 MapX/MapY，不参与战役。

### 2.6 地图布局 = 章节分组（没有 chapter 字段）

`MapX/MapY` 直接决定按钮在 `GUI/map/map_bg_hires`（2048×1024）上的位置：exe 的 `cGame.cpp` 在枚举 `Data\Scripts\Levels\*.vsc` 之后依次读 `NameText`、`MapY`、`MapX`、`Type`（字符串表 0x000df064–0x000df080）；`cMenuInterface.cpp` 按 `Type` 选按钮贴图（0x000daf70–0x000db064）：

| Type | 按钮贴图 |
|---|---|
| multibattle | `GUI/map/map_button_battle` |
| multirandom | `GUI/map/map_button_random` |
| gather | `GUI/map/map_button_gather` |
| battle | `GUI/map/map_button_battle` |
| defense | `GUI/map/map_button_defense` |
| rescue | `GUI/map/map_button_rescue` |
| challenge | `GUI/map/map_button_challenge` |
| menu | （不进地图） |

实测网格（100px 一格，`MapX,MapY` = 格子 ×100）：

```
Y0     X0     rescue_15 | X700   multi_04 | X800   multir_04
Y100   X100   level_01 | X200   level_06 | X300   level_11,multi_03 | X400   level_16,multir_03 | X500   level_21 | X600   challenge_01 | X700   rescue_01 | X800   rescue_06 | X900   rescue_11 | X1000  level_30 | X1200  multi_06 | X1300  multir_06
Y200   X100   level_02 | X200   level_07 | X300   level_12 | X400   level_17 | X500   level_22 | X600   challenge_02 | X700   rescue_02 | X800   rescue_07 | X900   rescue_12
Y300   X100   level_03 | X200   level_08 | X300   level_13 | X400   level_18 | X500   level_23 | X600   challenge_03 | X700   rescue_03 | X800   rescue_08 | X900   rescue_13
Y400   X100   level_04 | X200   level_09 | X300   level_14 | X400   level_19 | X500   level_24 | X600   challenge_04 | X700   rescue_04 | X800   rescue_09 | X900   rescue_14 | X1000  multi_05 | X1100  multir_05
Y500   X100   level_05 | X200   level_10 | X300   level_15 | X400   level_20,multi_02 | X500   level_25,multir_02 | X600   challenge_05 | X700   rescue_05 | X800   rescue_10 | X900   rescue_16 | X1300  multi_08 | X1400  multir_08
Y600   X100   level_26 | X200   level_31
Y700   X100   level_27 | X200   multi_01 | X300   multir_01 | X800   multi_07 | X900   multir_07
Y800   X100   level_28 | X1300  multi_09 | X1400  multir_09
Y900   X100   level_29
```

结论：

- **没有“章节”数据字段**。章节感完全来自坐标：主线 level_01–25 落在 X=100..500、Y=100..500 的 **5×5 网格**（每列 5 关：01–05 在 X=100，06–10 在 X=200，11–15 在 X=300，16–20 在 X=400，21–25 在 X=500）。
- 救援关 rescue_01..14 占满 X=700/800/900 × Y=100..500 的 3×5 网格（rescue_16 补在最后一格 (900,500)），挑战 5 关占 X=600 × Y=100..500，多人 18 关（multi_01..09 / multir_01..09）坐标零散（207,790 / 472,550 …），共用同一张地图。
- 魔改新增的 26–29 关挤在 X=100、Y=600..900 一列，level_31 在 (200,600)，level_30 在 (1000,100)，明显是后期硬塞的，按钮可能重叠。
- `World`（world_01..09）是**战斗场景**（3D 地形/路径/灯光），不是章节：同一章可用不同 world，同一 world 也被不同章复用（world_02 被 9 个关卡使用）。

### 2.7 版本考古：哪些是本魔改版新增的关卡

语言文件里的关卡文本键只到 25（`LEVELNAME_01..25`、`LEVELDESC_01..25`、`LEVELWIN_01..25`、`LEVELLOSE_01..25`），救援只到 14（`_R01..R14`），挑战 `_C01..C05`，多人 `_M01..M09`。
把这条证据和 `GUI_BUYFULL` 的原文对上：exe/语言文件里写「所有的 39 个任务，5 个挑战以及 18 个多玩家战役」，而 25（主线）+ 14（救援）= 39 —— **原版内容 = 39 关 + 5 挑战 + 18 多人 = 62 个关卡文件**，加 1 个主菜单场景正好 63。

当前安装有 71 个文件，多出来的正是：

| 文件 | 判定依据 |
|---|---|
| `level_26` … `level_31`（6 个） | 没有对应的 `LEVELNAME_26..31` 等文本键，因此 NameText/WinText/LoseText 全部借用别的键（BUGCHAT_WIN_*、LEVELWIN_22、LEVELLOSE_04…），LoseText 甚至写成 `_` |
| `rescue_15` | 只有 6 行 sp 的空壳，没有 `LEVELNAME_R15` 键 |
| `rescue_16` | 没有 `LEVELNAME_R16` 键，NameText/WinText/LoseText 全部为空 |

因此这些关的坐标也被挤在 5×5 网格之外（Y≥600 / (1000,100)），是魔改作者后加的“续命内容”。
修改器应当把「原版 63」与「魔改追加 8」分开标注。

## 3. 脚本命令一览

共 835 条 `Script "..."` 行，只用了 10 种命令：

| 命令 | 次数 | 参数个数 | 说明 |
|---|---|---|---|
| `setflow` | 281 | 4 | 设置某通道的“虫流”强度（全 0 = 关闭该通道） |
| `wait` | 250 | 1 | 等待 N 秒（浮点，0.2 秒粒度常见） |
| `sendenemy` | 122 | 3,4 | 敌方从某通道放出一批虫，可带一句对话 |
| `addhint` | 70 | 1 | 加一条教学提示（HINT_*） |
| `sp` | 49 | 2 | 运行时设置关卡属性（这里只用来改 AirDefenseLevel） |
| `setlight` | 32 | 9 | 改灯光（过渡秒数 + 3 色 + 4 个参数） |
| `sethintfreq` | 22 | 1 | 提示重复频率（秒） |
| `sendplayer` | 7 | 3,4 | 给玩家增援一批虫（出现在指定通道），可带一句对话 |
| `waituntilnectar` | 1 | 1 | 等到玩家蜜露 ≥ N 才继续 |
| `removehint` | 1 | 1 | 移除某条提示 |

顶层（非 Script）命令：

| 命令 | 次数 | 说明 |
|---|---|---|
| `sp <Key> <Value>` | 1092 | 设置 cLevel 属性；同一命令也能在 Script 里用（运行时改属性） |
| `BugSetup <slot> <bug> <count>` | 287 | 槽位的初始虫群 |
| `SetLanes <slot> <lane>` | 305 | 启用某参战槽的某条通道 |
| `UnlockLevel <level>` | 98 | 声明前置关卡 |
| `setlight <9 args>` | 71 | 开场灯光（过渡时间恒为 0） |
| `menumode <n>` | 1 | 菜单模式（仅 mainmenu_01） |

每条命令的参数个数 / 取值域 / 语义证据见 `research/script_commands.json`。

## 4. 语言键覆盖

| 指标 | 值 |
|---|---|
| lang4.vln 键数 | 541 |
| 被数据引用的键 | 359 |
| **缺失键** | **7** |
| 未被引用的键（疑似废弃或纯 GUI 硬编码） | 189 |

| 类别 | 引用数 | 缺失数 |
|---|---|---|
| bug.base | 16 | 1 |
| bug.win | 22 | 2 |
| buginfo.desc | 20 | 0 |
| buginfo.name | 25 | 1 |
| buginfo.stat | 20 | 0 |
| level.description | 49 | 0 |
| level.lose | 41 | 2 |
| level.name | 58 | 0 |
| level.objective | 26 | 1 |
| level.objective_hint | 14 | 0 |
| level.win | 40 | 0 |
| script.dialog | 18 | 0 |
| script.hint | 19 | 0 |

缺失键逐条分析见 `research/lang_missing.md`，完整对照见 `research/lang_keys.json`。

## 5. 虫 / BugInfo 概览

| 虫 | 可建造 | Price | ReloadTime | Priority | NameText | StatText | DescText |
|---|---|---|---|---|---|---|---|
| `ant` | 是 | -3 | 20 | 0 | `BUGNAME_ANT` | `BUGSTAT_ANT` | `BUGDESC_ANT` |
| `bee` | 是 | 0 | 15 | 2 | `BUGNAME_BEE` | `BUGSTAT_BEE` | `BUGDESC_BEE` |
| `beetlehero` | 是 | 25 | 120 | 60 | `BUGNAME_BEETLEHERO` | `BUGSTAT_BEETLEHERO` | `BUGDESC_BEETLEHERO` |
| `beetlehero_tick` | 否 | — | — | 103 | `BUGNAME_BEETLEHEROTICK` | `—` | `—` |
| `bigbangbug` | 是 | 20 | 180 | 32 | `BUGNAME_BIGBANGBUG` | `BUGSTAT_BIGBANGBUG` | `BUGDESC_BIGBANGBUG` |
| `bomberbee` | 是 | 10 | 30 | 41 | `BUGNAME_BOMBERBEE` | `BUGSTAT_BOMBERBEE` | `BUGDESC_BOMBERBEE` |
| `caterpillar` | 是 | 4 | 30 | 30 | `BUGNAME_CATERPILLAR` | `BUGSTAT_CATERPILLAR` | `BUGDESC_CATERPILLAR` |
| `dufeng` | 否 | — | — | — | `—` | `—` | `—` |
| `giantwaterbeetle` | 是 | 7 | 30 | 51 | `BUGNAME_GIANTWATERBEETLE` | `BUGSTAT_GIANTWATERBEETLE` | `BUGDESC_GIANTWATERBEETLE` |
| `jingying1` | 是 | 25 | 120 | 60 | `—` | `BUGSTAT_BEETLEHERO` | `BUGDESC_BEETLEHERO` |
| `littlebeetle` | 是 | 3 | 10 | 10 | `BUGNAME_LITTLEBEETLE` | `BUGSTAT_LITTLEBEETLE` | `BUGDESC_LITTLEBEETLE` |
| `luzhang` | 是 | 7 | 30 | 51 | `—` | `BUGSTAT_GIANTWATERBEETLE` | `BUGDESC_GIANTWATERBEETLE` |
| `militant` | 是 | 1 | 15 | 1 | `BUGNAME_MILITANT` | `BUGSTAT_MILITANT` | `BUGDESC_MILITANT` |
| `poisonpillar` | 是 | 10 | 45 | 31 | `BUGNAME_POISONPILLAR` | `BUGSTAT_POISONPILLAR` | `BUGDESC_POISONPILLAR` |
| `rhinobeetle` | 是 | 6 | 15 | 11 | `BUGNAME_RHINOBEETLE` | `BUGSTAT_RHINOBEETLE` | `BUGDESC_RHINOBEETLE` |
| `shuaipao0` | 是 | -3 | 20 | 0 | `BUGNAME` | `BUGSTAT_ANT` | `BUGDESC_ANT` |
| `shuaipao1` | 是 | -3 | 20 | 0 | `BUGNAME` | `BUGSTAT_ANT` | `BUGDESC_ANT` |
| `spider` | 是 | 15 | 45 | 33 | `BUGNAME_SPIDER` | `BUGSTAT_SPIDER` | `BUGDESC_SPIDER` |
| `stagbeetle` | 是 | 12 | 30 | 12 | `BUGNAME_STAGBEETLE` | `BUGSTAT_STAGBEETLE` | `BUGDESC_STAGBEETLE` |
| `stinkbug` | 是 | 5 | 10 | 20 | `BUGNAME_STINKBUG` | `BUGSTAT_STINKBUG` | `BUGDESC_STINKBUG` |
| `tick` | 否 | — | — | 100 | `BUGNAME_TICK` | `—` | `—` |
| `toxicbug` | 是 | 9 | 15 | 21 | `BUGNAME_TOXICBUG` | `BUGSTAT_TOXICBUG` | `BUGDESC_TOXICBUG` |
| `toxichero` | 是 | 25 | 120 | 61 | `BUGNAME_TOXICHERO` | `BUGSTAT_TOXICHERO` | `BUGDESC_TOXICHERO` |
| `toxichero_tick` | 否 | — | — | 101 | `BUGNAME_TOXICHEROTICK` | `—` | `—` |
| `wasp` | 是 | 4 | 10 | 40 | `BUGNAME_WASP` | `BUGSTAT_WASP` | `BUGDESC_WASP` |
| `wasphero` | 是 | 25 | 120 | 62 | `BUGNAME_WASPHERO` | `BUGSTAT_WASPHERO` | `BUGDESC_WASPHERO` |
| `wasphero_tick` | 否 | — | — | 102 | `BUGNAME_WASPHEROTICK` | `—` | `—` |
| `waterbeetle` | 是 | 2 | 7 | 50 | `BUGNAME_WATERBEETLE` | `BUGSTAT_WATERBEETLE` | `BUGDESC_WATERBEETLE` |
| `wildbee` | 是 | 2 | 15 | 3 | `BUGNAME_WILDBEE` | `BUGSTAT_WILDBEE` | `BUGDESC_WILDBEE` |

`bugs/*.vsc` 的 `WinText`/`BaseText` 同样是语言键；`buginfos/dufeng.vsc` 是 0 字节空文件；`buginfos/tick.vsc`、`*_tick.vsc`、`jingying1`、`luzhang` 没有 Price/ReloadTime ⇒ 不出现在建造栏。

## 6. 数据质量 / 警告

| 关卡 | 警告 |
|---|---|
| `level_01.vsc` | line 51: Script 行引号数量异常 'Script "sethintfreq 30""' |
| `level_27.vsc` | BugSetup 引用了不存在的虫 'bingbangbug'（该行会被忽略） |
| `level_30.vsc` | 没有 BugSetup（双方初始虫群为空，只能靠脚本发兵） |
| `level_31.vsc` | line 17: BugSetup 虫名为空 'BugSetup 0  50' |
| `level_31.vsc` | NameText 为空（地图按钮/任务名会显示空或键名） |
| `level_31.vsc` | 脚本 sendenemy/sendplayer 缺虫名 'sendenemy  1 D_NONE 6' |
| `rescue_15.vsc` | 缺少 World（无法加载 3D 场景） |
| `rescue_15.vsc` | NameText 为空（地图按钮/任务名会显示空或键名） |
| `rescue_15.vsc` | 没有 BugSetup（双方初始虫群为空，只能靠脚本发兵） |
| `rescue_15.vsc` | 没有 SetLanes（没有任何可用通道） |
| `rescue_15.vsc` | 缺少/为空 RescueBug：救援目标为空，关卡无法完成（且无法 UnlockBug） |
| `rescue_15.vsc` | 缺少/为空 TravelDistance：护送距离为 0 |
| `rescue_16.vsc` | NameText 为空（地图按钮/任务名会显示空或键名） |

## 附录 A：Script 命令计数矩阵

| 文件 | setflow | wait | sendenemy | addhint | sp | setlight | sethintfreq | sendplayer | waituntilnectar | removehint | 合计 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `challenge_01.vsc` | 16 | 9 | 12 |  | 6 |  |  |  |  |  | 43 |
| `challenge_02.vsc` | 9 | 8 | 8 |  | 6 |  |  |  |  |  | 31 |
| `challenge_03.vsc` | 13 | 11 | 9 |  | 6 |  |  |  |  |  | 39 |
| `challenge_04.vsc` | 12 | 9 | 6 |  | 1 |  |  |  |  |  | 28 |
| `challenge_05.vsc` | 10 | 8 | 6 |  | 5 |  |  |  |  |  | 29 |
| `level_01.vsc` | 2 | 8 | 3 | 9 |  | 1 | 1 | 2 | 1 | 1 | 28 |
| `level_02.vsc` | 6 | 4 | 2 | 8 |  | 1 | 1 | 1 |  |  | 23 |
| `level_03.vsc` | 6 | 5 | 2 |  | 1 |  |  | 1 |  |  | 15 |
| `level_04.vsc` | 4 | 5 | 1 |  |  | 1 |  | 1 |  |  | 12 |
| `level_05.vsc` | 5 | 4 | 1 |  |  |  |  | 1 |  |  | 11 |
| `level_06.vsc` | 4 | 4 | 1 |  |  |  |  |  |  |  | 9 |
| `level_07.vsc` | 8 | 4 | 2 | 1 | 1 | 1 | 2 |  |  |  | 19 |
| `level_08.vsc` | 5 | 4 | 1 |  | 1 |  |  |  |  |  | 11 |
| `level_09.vsc` | 6 | 3 | 1 | 1 | 1 |  | 1 |  |  |  | 13 |
| `level_10.vsc` | 4 | 4 | 5 |  | 1 |  |  |  |  |  | 14 |
| `level_11.vsc` | 3 | 4 | 4 |  | 1 |  |  |  |  |  | 12 |
| `level_12.vsc` | 5 | 4 | 4 |  | 1 | 1 |  |  |  |  | 15 |
| `level_13.vsc` | 6 | 4 | 1 |  | 1 |  |  |  |  |  | 12 |
| `level_14.vsc` | 9 | 4 |  | 1 | 1 |  | 1 |  |  |  | 16 |
| `level_15.vsc` | 3 | 2 | 1 |  | 1 | 1 |  |  |  |  | 8 |
| `level_16.vsc` | 5 | 5 | 2 | 1 | 1 | 1 | 1 |  |  |  | 16 |
| `level_17.vsc` | 4 | 4 | 3 |  | 1 | 1 |  |  |  |  | 13 |
| `level_18.vsc` | 4 | 5 | 3 |  | 1 |  |  |  |  |  | 13 |
| `level_19.vsc` | 6 | 6 | 3 |  | 1 | 1 |  |  |  |  | 17 |
| `level_20.vsc` | 3 | 3 | 3 |  | 1 |  |  |  |  |  | 10 |
| `level_21.vsc` | 8 | 4 |  |  | 1 |  |  |  |  |  | 13 |
| `level_22.vsc` | 5 | 7 | 3 |  | 1 | 1 |  |  |  |  | 17 |
| `level_23.vsc` | 6 | 5 | 3 |  | 1 |  |  |  |  |  | 15 |
| `level_24.vsc` | 6 | 10 | 5 |  | 2 |  |  |  |  |  | 23 |
| `level_25.vsc` | 1 | 6 | 11 |  |  | 1 |  |  |  |  | 19 |
| `level_26.vsc` | 6 | 10 | 6 |  | 1 | 1 |  |  |  |  | 24 |
| `level_27.vsc` | 11 | 7 | 2 |  | 1 |  |  |  |  |  | 21 |
| `level_28.vsc` | 26 | 15 | 1 |  | 1 | 2 |  | 1 |  |  | 46 |
| `level_29.vsc` | 34 | 19 | 2 |  | 1 | 1 |  |  |  |  | 57 |
| `level_30.vsc` |  | 2 | 2 |  |  | 1 |  |  |  |  | 5 |
| `level_31.vsc` | 20 | 12 | 3 |  | 1 | 1 |  |  |  |  | 37 |
| `mainmenu_01.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_01.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_02.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_03.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_04.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_05.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_06.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_07.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_08.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multi_09.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_01.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_02.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_03.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_04.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_05.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_06.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_07.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_08.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `multir_09.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `rescue_01.vsc` |  | 4 |  | 5 |  | 1 | 1 |  |  |  | 11 |
| `rescue_02.vsc` |  | 3 |  | 4 |  | 1 | 1 |  |  |  | 9 |
| `rescue_03.vsc` |  | 3 |  | 4 |  | 1 | 1 |  |  |  | 9 |
| `rescue_04.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_05.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_06.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_07.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_08.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_09.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_10.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_11.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_12.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_13.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_14.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |
| `rescue_15.vsc` |  |  |  |  |  |  |  |  |  |  | 0 |
| `rescue_16.vsc` |  | 1 |  | 3 |  | 1 | 1 |  |  |  | 6 |

## 附录 B：新增一个关卡需要哪些字段

### B.1 最小可用集

| 字段 | 必需性 | 缺失后果（依据） |
|---|---|---|
| `Type` | **必须** | 地图按钮逻辑与玩法判定都靠它（cGame 读 Type；cMenuInterface 按 Type 选贴图）；缺失则该关卡无法进入正确模式 |
| `MapX` / `MapY` | **必须**（否则按钮在 (0,0)） | cGame 直接读这两个值定位按钮；rescue_15 缺坐标即落在左上角 (0,0) |
| `NameText` | **必须**（否则按钮空白） | cGame 读 NameText 作为按钮标题；mainmenu_01/rescue_15/rescue_16/level_31 缺它 ⇒ 按钮无字 |
| `World` | **必须**（否则进不去场景） | cLevel 注册表第一项；保存时报 `Cannot save level. World '`；rescue_15 缺 World 就是坏关 |
| `UnlockLevel <前置>` | **必须**（否则永远锁着） | profile 的解锁集合只能由前置关系推进；没有前置行且不在初始集合里的关卡永远不会被解锁 |
| `BugSetup` | 玩法上必须 | 没有初始虫群时双方基地空着（level_30 靠脚本发兵仍可玩，但地图上无虫） |
| `SetLanes` | 玩法上必须 | 没有通道则任何一方都无法出兵（mainmenu_01 除外） |
| `Music` | 可选 | 缺省不播音乐（每个关卡都写了，实际是习惯） |
| `InitialNectar` / `NectarOnPaths` | 可选（默认 0） | 所有 71 个文件都写了；不写按 0 处理 |
| `PlayerBaseSize` / `EnemyBaseSize` | 建议写 | 基地血量；challenge_02 用 100000、level_29 用 0.0001 当难度旋钮 |
| `GoalNectar` | gather 必须 | 没有目标蜜露则 gather 无法判定胜利 |
| `DefenseTime` | defense/多人必须 | 没有存活时长则防守局无法结束 |
| `RescueBug` + `TravelDistance` | rescue 必须 | 没有救援目标/护送距离则救援局无法完成或立即完成 |
| `WinText` / `LoseText` / `Description` / `Objective` / `ObjectiveHint` | 可选（纯文本） | 缺键时游戏显示空（见 lang_missing.md 的 `LEVELOBJ_GATHER120`） |
| `setlight <9 args>`（顶层） | 可选 | 71/71 个文件都写了；缺省用引擎默认灯光 |

### B.2 完整可玩模板（从 level_01/03/04 归纳）

```
sp World world_01                # 必须是 data/worlds/<name>.vsc 里存在的场景
sp NameText LEVELNAME_XX         # 按钮标题（lang4.vln 里要有同名键，否则显示空）
sp Objective LEVELOBJ_DESTROY    # 目标短句（仅显示）
sp Description LEVELDESC_XX      # 简报正文（仅显示）
sp WinText LEVELWIN_XX
sp LoseText LEVELLOSE_XX
sp IsReversed 0
sp MapX 100                     # 按钮 X，0..2048
sp MapY 800                     # 按钮 Y，0..1024
sp Type battle                  # battle|gather|defense|rescue|challenge|multibattle|multirandom|menu
sp PlayerBaseSize 10
sp EnemyBaseSize 10
sp InitialNectar 10
sp NectarOnPaths 0
sp Music ggg
UnlockLevel level_31            # 前置：打完 level_31 后才出现（不加则永远锁着）
BugSetup 0 ant 20               # 槽位 0 = 玩家
BugSetup 1 littlebeetle 20      # 槽位 1 = 敌方
SetLanes 0 0                    # 允许槽位 0 使用 0 号通道
SetLanes 1 0                    # 允许槽位 1 使用 0 号通道
Script "wait 5"
Script "sendenemy littlebeetle 0 null 5"
setlight 0 ffc0c0ff 20242420 ffffffff 1 40 0 -30 200
```

### B.3 引擎侧证据

- 关卡名单是**枚举目录**得到的，不是硬编码：`Data\Scripts\Levels\*.vsc`（0x000df030）、`Data\Scripts\BugInfos\*.vsc`（0x000deffc）。新增 `.vsc` 会被自动扫到。
- 地图按钮只用 4 个属性：`cGame.cpp` 在枚举后读 `NameText`、`MapY`、`MapX`、`Type`（0x000df064 / 0x000df070 / 0x000df078 / 0x000df080）。
- cLevel 属性注册表（0x000dc2bc 起 `LEVEL` 后的连续字符串）：`World NameText Objective IsReversed MapX MapY Type GoalNectar RescueBug DefenseTime PlayerBaseSize EnemyBaseSize InitialNectar NectarOnPaths AirDefenseLevel TravelDistance ObjectiveHint Description WinText LoseText Music OriginalName`。不在这个表里的 `sp` 键会被忽略。
- `OriginalName` 与 `AirDefenseLevel` 是注册表里唯二没有以顶层 `sp` 出现的属性（前者留给编辑器“另存为”，后者在关卡里一律用 `Script "sp AirDefenseLevel N"` 动态改）。
- 存档：`cProfile.cpp` 写 `CompleteLevel "` / `UnlockLevel "` / `UnlockBug "` / `AddMedal`（0x000d8e0c..）；cLevel 另有一整套 `Save_*` 运行期属性（`Save_PlayerHP`…），说明“任务进行中”存档会把这些行写进关卡侧文件，编辑器读写时必须容忍/剔除。
- 关卡保存路径 `Scripts/Levels/` + `.vsc`（0x000dca1c），错误串 `Cannot save level. World '`（0x000df44c）。

## 附录 C：修改器必须注意的坑

1. **`UnlockLevel` 是前置不是奖励**：要把新关挂在链尾，必须在新关文件里写 `UnlockLevel <前一关>`；在旧关里写 `UnlockLevel 新关` 只会让**旧关**变成依赖新关（互相死锁）。
2. **没有 UnlockLevel 的新关永远锁着**：除了 profile 初始集合里的 level_01 / multi_01，其他关卡都必须被别人“解锁”才会出现；新建文件后忘了加前置行 = 地图上永远看不到。
3. **`SetLanes` 的 lane 不能超过 World 的通道数**：world_XX.vsc 里每个 START 有 `SideID`+`Index`，通道数 = 该侧 Index 的最大值+1（world_01/05/07/08 = 3，world_02/04 = 4，world_03/06/09 = 2）。实测 71 个关卡无一越界；越界后 sendenemy 的兵找不到出生点。
4. **`BugSetup` / `SetLanes` 的槽位是“参战槽”0..3**：槽位 0 = 玩家，1..3 = 敌方/2P..4P；rescue 关把 `nectarbonus`（蜜露道具）放槽位 2、`trapped`（被俘虫）放槽位 3。改槽位号要同步改 SetLanes。
5. **`lang4.vln` 的值不是 ASCII**：键是 ASCII + `\0`，值用私有字形编码：ASCII 1 字节；gid 0x80..0xFE 1 字节；gid≥0xFF 为 `FF, 0x81+((gid-128)>>7), 0x80+((gid-128)&0x7F)`；gid 表在 `lang4_chars.vsc`（`char <HEX> <gid>`）。直接当 UTF-8 写会把所有中文写坏。
6. **缺失文本键不会崩，只是空白**：7 个缺失键（含 level_01 的 `LEVELOBJ_GATHER120`）在原版语言文件里也不存在，游戏照跑，所以“键存在”不能作为关卡有效的判据。
7. **`sp` 键大小写敏感、且必须在注册表内**：`LevelName` / `maptext` 之类的拼写不会被识别，且不会报错——只会静默失效。
8. **`Script` 行的引号解析很脆**：level_01 有 `Script "sethintfreq 30""`（多一个引号）、level_31 有 `sendenemy  1 D_NONE 6`（缺虫名）、`BugSetup 0  50`（缺虫名），引擎都容忍；编辑器写回时要按原样保留或规范化，不能直接 `split()` 后就当参数完整。
9. **`setlight` 有 10 个 token 的畸形行**：3 个关卡写了 `ffffffffff`（10 个 f）当颜色、challenge_04 出现 10 个参数；颜色是 AARRGGBB 8 位十六进制，超出会被截断/忽略。
10. **数字字段是 float**：`wait 0.2`、`sendenemy tick 1 D_10_ITICK 4.75`、`PlayerBaseSize 0.0001`、`PlayerBaseSize 100000` 都存在；编辑器不要按 int 读写。
11. **魔改新增关（26–31）复用了别的关卡的文本键**：语言的关卡键只到 `_25`（救援到 `_R14`），所以 26–31/rescue_15/rescue_16 没有自己的键：level_26 NameText=`BUGCHAT_WIN_TOXICHEROTICK`、level_28 Objective=`LEVELLOSE_05`（把失败文案当目标）、level_30 NameText=`GUI_POWERFUL`。改文本时会影响多处，需要按“键”而不是“关卡”去改。
12. **`rescue_15` 是废文件**：没有任何 World/BugSetup/SetLanes，坐标 (0,0)，`InitialNectar -9999999999999999`；level_25 通关后会解锁它 ⇒ 地图左上角出现一个进不去的空按钮。修改器应能识别并跳过/修复。
13. **`mainmenu_01` 是菜单场景**：`Type menu` + `menumode 1`，没有 MapX/MapY，不要把它当关卡列进关卡列表 UI。
14. **备份目录里已有别人改过的 lang4.vln**：`_backup/lang4.*.bak` 与 workspace 的 `lang4.vln.original` 键集合与当前文件完全一致（541 键），但字节数 32781 vs 32789 —— 说明当前 lang4.vln 被改过文本；覆盖前先备份。


# BugBits Hook Framework v2.7

> 运行时注入，改游戏行为不需要重建源码。

## 本版：单位独立战斗属性（数据驱动）

### 数据文件

`data\scripts\bug_extras.vsc`，每行一个单位类型：

```
# 类型名      key=value ...
littlebeetle crit=25 critmult=2.5 lifesteal=15
beetlehero   crit=35 critmult=3.0 lifesteal=20
toxichero    crit=30 critmult=2.5 lifesteal=25
```

| 键 | 含义 |
|---|---|
| `crit` | 暴击概率（%）|
| `critmult` | 暴击倍率 |
| `lifesteal` | 吸血（%）|
| `aura` | 光环伤害（预留）|

### 攻击者识别（关键改进）

之前靠猜寄存器，命中率只有 1/11。现在改为钩 **`FUN_004a8840`**（单位攻击函数）：

```
它的 this（ECX）就是攻击者 → 钩子把它存进 g_curAttacker
伤害钩子在 C_OnDamage 里直接用这个指针，再校验：
  类型名必须是小写标识符、HP 必须 > 0、不能等于受害者
```

日志确认：

```
[extra] loaded 5 types
[extra] attack hook=1
```

### 命令

| 命令 | 作用 |
|---|---|
| `extras` | 查看已加载类型 + 暴击次数 + 攻击者识别成功/失败计数 |
| `reload` | 重新读属性表（改完文件不用重启）|

### 当前验证状态

| 项 | 状态 |
|---|---|
| 属性表加载 | ✅ 5 个类型正确解析 |
| 攻击函数钩子 | ✅ 安装成功、游戏稳定 |
| 每单位暴击 | 🔶 逻辑已就位，测试窗口内无战斗，未观测到触发 |
| 每单位吸血 | 🔶 同上 |

> 判定方式：`extras` 命令里的 `atk +N/-M`。
> 若 N 持续增长 → 攻击者识别正常；若 M 增长 → 需要再调。

## 与之前全局特效的关系

| 命令 | 范围 |
|---|---|
| `crit <pct> <mult>` | **全局**，所有单位 |
| `lifesteal <pct>` | **全局**，我方整体 |
| `bug_extras.vsc` | **按单位类型**，精确到每个兵种 |

两者可共存，全局的作为快速开关。

## 完整命令表

| 类别 | 命令 |
|---|---|
| 单位属性 | `extras` / `reload` |
| 全局特效 | `crit <pct> <mult>` / `lifesteal <pct>` / `combat` |
| 速度 | `speed <x>` |
| 战斗 | `dmg` / `god` / `killside` |
| 单位 | `scan` / `sides` / `sethp` / `setmax` |
| 复活 | `revive` / `autorevive` / `zero` |
| 数值 | `scanval` / `refineval` / `writeval` |
| 探测 | `refs` / `dump` / `snap` / `interp` / `perf` |
| 面板 | `F6`：滑条 + 按钮 |

## 下一步

1. 实战验证每单位暴击（进有敌人的关卡，看 `extras` 的 `atk +N` 是否增长）
2. 把属性表编辑器做进「Bugbits 完全编辑器」（v1.67）
3. 光环效果（`aura` 字段已预留）

## 使用方法

1. `dist\d3d9.dll` → 游戏目录
2. 编辑 `data\scripts\bug_extras.vsc`
3. 启动 → `F4` → `extras` 确认加载

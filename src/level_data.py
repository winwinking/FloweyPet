# -*- coding: utf-8 -*-
"""关卡模式的数据(纯数据 + 常量,不依赖 Qt)。三关的数字都在这里;规则在 level_rules.py。

"""
from collections import namedtuple

# ------------------------------------------------------------------ 三关数字
# p1_script:   第一阶段每个回合放哪些花样(固定,不随机)
# patterns:    第二、三阶段从这个池里抽(本关能出现的全部花样)
# p2_kinds:    第二阶段每波同时放几种花样 = (底数, 从第几回合起换成 high, high 里随机抽一个数)
# heal_scale:  回血量倍率(heal 3 / healDrop 2 乘它,四舍五入)
LevelDef = namedtuple(
    "LevelDef",
    "num hp dmg p1_rounds p2_min_rounds sway_gate patterns p1_script p1_aim_bias "
    "p1_duration p2_duration p3_duration p2_kinds heal_scale",
)

_L1 = ("rain", "ring", "aimed", "fan", "bounce", "wall")
_L2 = _L1 + ("blueWall", "soul", "burst", "homing", "split")
_L3 = _L2 + ("orangeWall", "spiral", "orbit", "laser", "boomerang", "shrink")

LEVELS = {
    1: LevelDef(1, 20, 3, 2, 4, 4, _L1, (("rain",), ("aimed",)), 0.4, 5.0, 7.0, 5.0, (1, 3, (2,)), 1.0),
    2: LevelDef(2, 30, 4, 3, 6, 6, _L2, (("homing",), ("burst",), ("split",)), 0.0, 5.0, 8.0, 5.0, (2, 1, (2,)), 1.5),
    3: LevelDef(3, 40, 5, 3, 8, 8, _L3, (("boomerang",), ("orbit",), ("laser",)), 0.0, 5.0, 9.0, 5.0, (2, 3, (2, 3)), 2.0),
}

# 本关"新增"的花样(用来讲规则 / 第一阶段挑温和的)
NEW_PATTERNS = {
    1: _L1,
    2: ("blueWall", "soul", "burst", "homing", "split"),
    3: ("orangeWall", "spiral", "orbit", "laser", "boomerang", "shrink"),
}

# ------------------------------------------------------------------ 常量
LV_DISPLAY = 1  # 屏幕上的 LV 永远是 1
ENEMY_NAME = "FLOWEY"

# 难度系数 k
K_BASE = 1.0
K_MIN = 0.7
K_MAX = 1.3
K_PANIC = {0: 0.0, 1: -0.15, 2: -0.25, 3: -0.30}
PANIC_SLOW_FROM = 2  # 慌乱 >= 这个值时速度另外 ×PANIC_SPEED
PANIC_SPEED = 0.9
K_DEATH_STEP = -0.05  # 本关这次挑战死第 2 次起,每次 -0.05
K_DEATH_MAX = -0.20
K_PERFECT_1 = 0.10
K_PERFECT_2 = 0.20  # 连续完美(封顶)
K_MERCY_P1 = 0.10  # 第一阶段点 MERCY:下一波
K_PHASE3 = -0.20
SPEED_HALF = 0.5  # 速度只吃一半变化: 1 + (k-1)*0.5
PHASE1_COUNT = 0.7  # 第一阶段"温和"(颗粒少、慢):不算进 k 的固定倍率
PHASE1_SPEED = 0.85
JUST_LOADED_DURATION = 0.7  # 刚读档:下一波时长 ×0.7(不算进 k)

PANIC_MAX = 3
FLIRT_IMMUNE_FROM = 4  # 第一、二阶段的第 4 次调情起免疫
LOWHP_FRAC = 0.25
GREEN_WINDOW = (0.5, 2.5)  # 低血/第三阶段的绿颗粒在开始后这段时间内随机放
STUCK_ACT_ROUNDS = 4  # 第二阶段连续这么多回合没用 ACT -> 叙述框提示
TIRED_AFTER = 3  # 第二阶段回合数超过 最少回合+3 后每回合动摇 +1
P3_WAITING_ROUNDS = 2  # 第三阶段连续这么多回合没点 MERCY -> phase3_waiting
FLOWEY_FLIRT_CHANCE = 0.5

# 弹幕框的位置(B2 方案 A):弹幕框上移,下面留给 HP 行和按钮
ARENA_BOX = (62, 24, 196, 172)
# 发射点(fan / drift 从这里出):框顶正上方,和无尽模式"发射点在框顶上方"同理。
# Speaker 默认的 (160, 96) 在上移后的框里面,颗粒会从框中间冒出来。
SPEAKER_ORIGIN = (160, 8)

# FIGHT
BAR_SECONDS = 1.2  # 光标走完整条的时间
CRIT_FRAC = 0.06  # 暴击区 = 中心 ±6% 条宽
DMG_BASE = 40
DMG_MIN = 8
DMG_JITTER = 0.10
FLOWEY_HP = 100
KNIVES_WARN = (4, 6)
KNIVES_BORED = 8

# ACT 里"查看"的固定第一行
CHECK_LINE = "* FLOWEY - ATK %d DEF ??"

# ------------------------------------------------------------------ 台词池(dialogues_levels.json,一字不差)
POOLS = (
    "tut_intro tut_hit tut_miss1 tut_miss2_ring tut_ring_escape tut_ring_death tut_quit_return "
    "open_first_lv1 open_first_lv2 open_first_lv3 open_retry open_retry_many open_return open_replay "
    "phase2_enter_lv1 phase2_enter_lv2 phase2_enter_lv3 phase3_enter_lv1 phase3_enter_lv2 phase3_enter_lv3 "
    "phase_back_to_2 phase2_stuck_hint phase3_waiting "
    "turn_narr_p1 turn_narr_p2 turn_narr_p3 flowey_flirts state_strong new_pellet_blue new_pellet_orange "
    "new_pellet_green hit lowhp_narr p3_green "
    "fight_miss_self fight_reload fight_crit fight_dodge fight_take fight_warn ending_bored "
    "check_p1 check_p2 check_p3 check_flustered check_lowhp check_reply threat_p1 threat_p2 threat_p3 "
    "flirt_p1 flirt_p2 flirt_immune flirt_p3 flirt_counter "
    "item_pie_first item_pie item_empty "
    "mercy_reject mercy_shatter_first mercy_broken_press spare_lv1 spare_lv2 spare_lv3 spare_first_try "
    "spare_finally spare_replay "
    "execute_p1 execute_p2 execute_p3 gameover_narr "
    "after_win after_death after_bored after_quit unlock_next"
).split()

# text 以 "*" 开头的是叙述框;这些池整条都是叙述(占位文字也要写成 "* ...")
NARRATION_POOLS = (
    "turn_narr_p1", "turn_narr_p2", "turn_narr_p3", "lowhp_narr", "phase2_stuck_hint",
    "mercy_broken_press", "item_empty", "gameover_narr",
)

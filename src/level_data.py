# -*- coding: utf-8 -*-
"""关卡模式的数据(纯数据 + 常量,不依赖 Qt)。三关的数字都在这里;规则在 level_rules.py。

"""
from collections import namedtuple

# ------------------------------------------------------------------ 三关数字
# p1_script:   第一阶段每个回合放哪些花样(固定,不随机;蓝/橙颗粒第一次出现就在这里)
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
    2: LevelDef(2, 30, 4, 3, 6, 6, _L2, (("blueWall",), ("homing",), ("burst",)), 0.0, 5.0, 8.0, 5.0, (2, 1, (2,)), 1.5),
    3: LevelDef(3, 30, 5, 3, 8, 8, _L3, (("orangeWall",), ("laser",), ("boomerang",)), 0.0, 5.0, 9.0, 5.0, (2, 3, (2, 3)), 2.0),
}

# ------------------------------------------------------------------ 时间线(选关画面)的数据
# 画面上从上到下 = LEVELS 里的关号从小到大 = 解锁顺序(存档里 unlocked = N 就是前 N 关能选)。以后加一关: 在 LEVELS 里加一项(关卡内容),
# 想要特别的名字就在 LEVEL_TITLES 里加一项(不加就叫 "第 N 关");时间线画面的代码不用动。
LEVEL_TITLES = {1: "第 1 关", 2: "第 2 关", 3: "第 3 关"}
TIMELINE_TAIL = "* ……待续"  # 最下面灰色的一行,永远选不了


def timeline_entries():
    """时间线上的关: [(关号, 名字)],按解锁顺序。"""
    return [(n, LEVEL_TITLES.get(n, "第 %d 关" % n)) for n in sorted(LEVELS)]


# 第 3 关第二阶段是固定连招(不随机抽):回合 -> [(第几秒, 花样)]。越往后越密。
# 相邻两回合没有相同的花样;第 COMBO_LOOP_FROM~8 回合两两没有相同的花样,打完第 8 回合还没进第三阶段就在这几回合里循环。
# 每回合花样内部的随机数固定用 seed = COMBO_SEED + 第几回合(连招表里的序号),死了重来一模一样。
L3_COMBO = (
    ((0.3, "blueWall"), (3.4, "laser"), (5.4, "orangeWall")),
    ((0.3, "shrink"), (1.2, "spiral"), (5.6, "spiral")),
    ((0.3, "boomerang"), (1.6, "homing"), (5.4, "boomerang")),
    ((0.3, "wall"), (1.8, "fan"), (4.4, "burst"), (6.6, "fan")),
    ((0.3, "orbit"), (2.6, "laser"), (4.6, "laser"), (6.6, "laser")),
    ((0.3, "blueWall"), (2.6, "spiral"), (4.8, "orangeWall")),
    ((0.3, "shrink"), (1.2, "boomerang"), (3.0, "aimed"), (5.0, "boomerang"), (6.8, "aimed")),
    ((0.3, "split"), (1.6, "homing"), (3.8, "laser"), (5.2, "split"), (6.4, "homing")),
)
COMBO_LOOP_FROM = 6
COMBO_SEED = 3600


def combo_index(round_no):
    """第二阶段第 round_no 回合(从 1 起)用连招表的第几条(从 1 起)。"""
    if round_no <= len(L3_COMBO):
        return round_no
    return COMBO_LOOP_FROM + (round_no - len(L3_COMBO) - 1) % (len(L3_COMBO) - COMBO_LOOP_FROM + 1)


# ------------------------------------------------------------------ 连放(第 11 轮)
# 一波里的每个招式连着放 N 次、一次放完紧接着下一次(间隔 = 这个招式的 Pattern.dur),一波最长 WAVE_MAX 秒:放不下时下一次提前开始、
# 和上一次叠着打,不砍次数。N 按招式"一下放出的颗数"分两档: 一下 >= MANY_MIN 颗算"多",否则算"少"(soul / laser 按它一下实际的颗粒数算;
# 蓝 / 橙墙按一道墙的颗数算);下面这张表用 k=1、第 2 阶段、8 个种子的平均颗数分的(test_level_repeat_acceptance 会重新量一遍对一下)。
# 三个阶段都按同一张表(第三阶段也不放松)。
WAVE_MAX = 15.0
REPEAT_STEP = {"rain": 1.9}  # 第 12 轮: 雨连放的间隔(秒)。一次 20 颗 = 1.14 秒 + 每个"对准红心"的那颗多等 0.15 秒(约 4 个) = 约 1.75 秒,间隔 1.9 秒 = 两次之间不叠(叠了同一排会有 3 颗以上挤在一起);默认用 Pattern.dur
WALL_STEP = 0.8  # 蓝 / 橙墙连放的间隔(秒): 一道接一道(旧: 用 Pattern.dur 2.6 秒);None = 用 Pattern.dur
MANY_MIN = 8
REPEATS = {1: (5, 8), 2: (6, 10), 3: (8, 12)}  # 关号 -> (多, 少)
MANY_PATTERNS = ("rain", "ring", "aimed", "fan", "soul", "burst", "spiral", "split", "orbit", "blueWall", "orangeWall")  # 蓝 / 橙墙排密以后一道墙 8~19 颗,平均 >= 8


def repeats(level, key):
    many, few = REPEATS[level]
    return many if key in MANY_PATTERNS else few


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
def max_k(phase):
    """这个阶段按规则真实能到的最大难度系数(从上面的常量算出来,不写死):
    第一阶段 = 1 + 连续完美 + 第一阶段点 MERCY(1.3);第二阶段 = 1 + 连续完美(1.2,MERCY 加成只在第一阶段);
    第三阶段 = 1 + 连续完美 + K_PHASE3(1.0)。都夹在 K_MIN~K_MAX。"""
    k = K_BASE + K_PERFECT_2
    if phase == 1:
        k += K_MERCY_P1
    elif phase == 3:
        k += K_PHASE3
    return round(min(K_MAX, max(K_MIN, k)), 4)


def k_grid(phase):
    """check_levels 验这个阶段用的难度系数格子:0.7、1.0 和这个阶段真实能到的最大值(去重)。"""
    out = []
    for k in (K_MIN, K_BASE, max_k(phase)):
        if k not in out:
            out.append(k)
    return tuple(out)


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

# 窗口布局(第 5、6 轮,照原版 Undertale 的扁框): 关卡窗口贴在桌面小花脚下,从上到下只有 框 / LV HP 行 / 四个按钮。
# 所有框(叙述框和出招框)用同一个高度 BOX_H,顶边离框区域上沿 BOX_TOP(预览布局里框上面是画小花的那一条,小花站在白框上沿);叙述阶段是满宽长方形
# (宽 TEXT_W,原版 575x140 物理的比例),出招时高度不变、顶边和底边都不动,只往中间收窄成出招框(宽按招式,见 PATTERN_SHAPES),出完再展开。
# ★ BOX_H 在这里改: 改了会同时影响 框的高度(叙述框和出招框)、窗口高度(LH 在 level_window 里按 BOX_BOTTOM 推出来)、
#   所有出招框的大小(第 6 轮起招式是按 70 高重新摆的:LEVEL_TUNE 里的数,改高度要重新看每个招式)、攻击条垂直居中的位置、
#   ACT/ITEM 子菜单的位置、叙述每页行数(level_window.NARR_LINES)、发射点(SPEAKER_ORIGIN 是框顶上方多少)。
BOX_H = 70
BOX_TOP = 3  # 框顶(白边画在框外面 3 像素,所以白边正好贴着窗口最上沿)
BOX_BOTTOM = BOX_TOP + BOX_H
BOX_CX = 160
TEXT_W = 288  # 叙述框宽(满宽长方形)
WAVE_W = 100  # 出招框默认宽(没有特别规定宽度的招式用它)
TEXT_BOX = (BOX_CX - TEXT_W // 2, BOX_TOP, TEXT_W, BOX_H)
ARENA_BOX = (BOX_CX - WAVE_W // 2, BOX_TOP, WAVE_W, BOX_H)  # = (110, 3, 100, 70):出招框(默认形状)
# 发射点(fan / drift 从这里出): 框顶上方 20 像素。
# 附着在真小花上时用小花头部的屏幕位置换算,落在框里面才退回它。
SPEAKER_ORIGIN = (160, BOX_TOP - 20)

# 框随招式变宽窄(第 6 轮): 高度永远是 BOX_H;宽度默认 100,burst / orbit / ring 收成 70(小方块),
# wall / blueWall / orangeWall / soul 放宽到 160(扁长条)。一波里招式要的宽度不一样时取最宽的。
SHAPES_ENABLED = True
SHAPE_BIG = (WAVE_W, BOX_H)
SHAPE_SMALL = (70, BOX_H)  # 小方块: burst / orbit / ring
SHAPE_FLAT = (160, BOX_H)  # 放宽: soul / wall / blueWall / orangeWall
PATTERN_SHAPES = {
    "burst": SHAPE_SMALL, "orbit": SHAPE_SMALL, "ring": SHAPE_SMALL,
    "soul": SHAPE_FLAT, "wall": SHAPE_FLAT, "blueWall": SHAPE_FLAT, "orangeWall": SHAPE_FLAT,
}


def box_for_shape(shape):
    """形状 (w, h) -> 框矩形 (x, y, w, h): 顶边底边都固定(高度永远是 BOX_H)、水平居中。"""
    w, h = shape
    return (BOX_CX - w // 2, BOX_BOTTOM - h, w, h)


def wave_shape(kinds, enabled=None):
    """这一波的框形状。SHAPES_ENABLED 关着时一律是默认框;打开时一波里招式要的宽度不一样就取最宽的;没有招式 = 默认框。
    enabled 参数只给测试用(不改全局开关就能验表)。"""
    if not (SHAPES_ENABLED if enabled is None else enabled):
        return SHAPE_BIG
    widths = [PATTERN_SHAPES.get(k, SHAPE_BIG)[0] for k in kinds] or [SHAPE_BIG[0]]
    return (max(widths), BOX_H)


def wave_box(kinds, enabled=None):
    return box_for_shape(wave_shape(kinds, enabled))


# 关卡模式所有子弹的基础速度再乘这个常数(第 6 轮: Jo 觉得子弹有点慢)。和难度系数 k 给出的速度倍率(plan.speed)相乘,
# 在 make_battle / 教学关 make_battle 里乘进 Battle 的 speed_mult;各招式里的原始数字一个都没改,无尽模式不受影响。
# 教学关的友谊颗粒和圈也算。
LEVEL_SPEED_MULT = 1.2

# 关卡模式小框里每个招式的摆法旋钮(level_patterns.py 读它; Battle(tune=LEVEL_TUNE)): 框只有 70 高,17 种花样照大框的
# 数摆进去会挤成一团,所以按框重新摆了:减数量、拉间距、让出生点离红心近一点;红心不变小(颗粒略小一点)。
# 没出现在这里的招式(soul / laser / blueWall / orangeWall / heal / healDrop / drift)用原来的摆法,它们本来就按框的位置算。
LEVEL_TUNE = {
    "pellet_size": 0.85,
    # 第 10 轮: 关卡里红心 / 颗粒回到原版大小(框已经和原版一样)。红心画成 16x16 物理像素(素材 1:1,原来 32x32),半宽 / 半高 8 -> 4;
    # 颗粒画出来减半(level_window.PELLET_DRAW_K),判定半径 (5.5 + 3 x 0.85) x 0.5 ≈ 4.0 逻辑(原来 8.05)。无尽模式不看这两项。
    "heart_half": 4,
    "hit_scale": 0.5,
    # 第 11 轮: 第 6 轮在小框里砍掉的数量 / 调慢的速度 / 拉开的间隔恢复成原版(红心和颗粒第 10 轮已经缩小一半,框里有地方);
    # 没恢复的只有几何上必须留着的: ring / orbit 的半径、aimed 的扇角 0.24、fan 的扇角 0.38、spiral 每拍转角 0.8、homing 追踪 1.6 秒、
    # 出生点 inset / margin / R(burst 30)。
    "rain": {"n": 20, "gap": 0.06, "lane": 25, "lane_window": 2, "vk": 1.07, "vx": 3, "aim_every": (4, 5), "aim_jitter": 3, "aim_delay": 0.15, "cast": 1.8},  # 一次 20 颗、间隔 0.06 秒(总共 1.14 秒,和 Pattern.dur 1.2 衔接 = 连续下的雨);
    # lane: 车道间距 >= 25 逻辑像素(命中直径 8 + 缝 12 + 横向漂移 5),每颗和前 lane_window 颗不同车道;下落速度固定 1.07v、横向漂移 +-3(原版 0.9~1.25v / +-8):
    # 颗粒不再互相追上,同一排永远是时间上相邻的几颗(第 11 轮几何检查)。
    "ring": {"R": 70, "gap": 3},
    "aimed": {"gap": 0.32, "speed_k": 1.35, "spread": 0.24},
    "bounce": {"n": 4, "gap": 0.25, "margin": 12, "bounces": 3},
    "fan": {"volleys": 2, "interval": 0.5, "n": 7, "step": 0.38},
    "wall": {"hole_near": 50},
    # 第 11 轮: 蓝 / 橙墙的颗粒排密(中心间距 12 -> 8 逻辑像素,沿框高 5 -> 8 颗、沿框宽 13 -> 19 颗);白墙不动
    "blueWall": {"step": 8},
    "orangeWall": {"step": 8},
    "burst": {"n": 10, "R": 30, "speed_k": 1.9},
    "homing": {"n": 4, "gap": 0.2, "speed_k": 0.75, "home": 1.6},
    "spiral": {"inset": 14, "n": 16, "gap": 0.1, "step": 0.8},
    "split": {"n": 12, "standoff": 26},  # standoff: 分裂点离红心至少这么远(原版固定炸在框中间偏上,红心站在那里就生成在红心身上)
    "orbit": {"n": 14, "R": 60, "gap": 3},
    "boomerang": {"n": 5, "gap": 0.13, "margin": 12},
    "shrink": {"w": 0.6, "h": 1.0},
}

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
    "item_pie_first item_pie item_empty gift_pasta_say_p1 gift_pasta_say_p2 gift_pasta_say_p3 gift_pasta_narr item_pasta_eat gameover_say_1 gameover_say_2 gameover_say_3 gameover_say_pool fight_first explain_again "
    "phase2_enter_lv1_again phase2_enter_lv2_again phase2_enter_lv3_again phase3_enter_lv1_again phase3_enter_lv2_again phase3_enter_lv3_again "
    "mercy_reject mercy_shatter_first mercy_broken_press spare_lv1 spare_lv2 spare_lv3 spare_first_try "
    "spare_finally spare_replay "
    "execute_p1 execute_p2 execute_p3 gameover_narr "
    "after_win after_death after_bored after_quit unlock_next"
).split()

# text 以 "*" 开头的是叙述框;这些池整条都是叙述(占位文字也要写成 "* ...")
# 派的数量(每次挑战)/ Papyrus 的意面。加新关时在 PIE_COUNTS 里加一项(不加按 1 个)。
PIE_COUNTS = {1: 1, 2: 2, 3: 2}
PASTA_NAME = "Papyrus的意面"  # 物品名
PASTA_ROW = "* " + PASTA_NAME  # ITEM 栏里显示的那一行(和 "* 派" 一样带 "* ";量过: 约 104 逻辑像素宽,行宽 150 放得下)
PASTA_HEAL = 15
PASTA_FLIRT_CHOICES = (3, 4, 5)  # 每次挑战在第几次调情时送面(随机挑一个)


def pie_count(level):
    return PIE_COUNTS.get(level, 1)


NARRATION_POOLS = (
    "turn_narr_p1", "turn_narr_p2", "turn_narr_p3", "lowhp_narr", "phase2_stuck_hint",
    "mercy_broken_press", "item_empty", "gameover_narr",
)

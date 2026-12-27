# -*- coding: utf-8 -*-
"""躲颗粒(无尽模式)的规则层 -- 不依赖 Qt,可以在 offscreen 测试里一帧一帧地跑。

忠实移植自网页试玩版 play1.html(花样、手感、难度参数都以它为准)。和网页版
相比只有两处有意的改动:

1. 子步长: step(dt) 里 dt 仍然封顶 MAX_DT(0.05 秒),但内部会切成不超过
   SUBSTEP(1/60 秒)的子步,每个子步都做移动和碰撞。网页版丢帧时一帧最多走
   0.05 秒,警告线(laser)的颗粒约 400 px/s,一帧 20 逻辑像素,而碰撞直径只有
   17,会"穿"过红心(隧穿)。
2. 红心可活动范围: 上下左右各缩到 HEART_HALF_W/HEART_HALF_H = 8(网页版是
   左右 7、上下 6),因为原版 heart.png 是 16x16。碰撞半径不变。

坐标全是逻辑坐标(320x300 的画布),规则层不知道缩放、键盘、鼠标、声音和气泡。
输入只有三样: InputState(按住的方向键)、Battle.point_to(x, y)(鼠标/触点
目标)、Battle.press_jump()(蓝心时的"跳"),窗口层把真实输入翻译成它们。
输出是 step() 返回的事件列表(Event)和 snapshot() 返回的只读状态快照。

随机数一律走注入的 random.Random,延迟任务存数据(kind + params)而不是闭包,
并且保持网页版"开火那一刻才取红心/框的当前位置和速度"的延迟取值语义。

台词触发(被打中 50% 概率说一句、8 秒冷却)放在这一层:冷却按游戏时间走(暂停
时不走),50% 用的是注入的随机数(同 seed 可复现)。窗口层只管把 "say" 事件
变成气泡。
"""
import math
import random
from collections import namedtuple

# ------------------------------------------------------------------ 常量
W = 320
H = 300
BASE_BOX = (62, 108, 196, 172)  # x, y, w, h

MAX_HP = 20
DEFAULT_HEAL = 2  # 绿颗粒没写 heal 属性时回的血
HEAL_WITH_GUARDS = 3  # heal 花样(带护卫的那种)里绿颗粒回的血
BASE_V = 80
HEART_SPEED = 210  # 红心追鼠标目标的限速(逻辑像素/秒)
KEY_SPEED = 140
GRAVITY = 560
JUMP_V = 235

HEART_HALF_W = 8  # 网页版是 7;原版 heart.png 16x16
HEART_HALF_H = 8  # 网页版是 6
HIT_RADIUS_BASE = 5.5
HIT_RADIUS_PER_SIZE = 3
IFRAME_SECONDS = 1.0
MOVING_SPEED = 18  # 3.5.0 的"在动"阈值(单个子步的位移速度);3.6.0 起不再用它,见 MOVE_WINDOW_S / MOVE_DIST
# "在动"(蓝/橙颗粒用)按玩家的操作算:键盘有方向键按着 = 在动(松开立刻不动,没有残余);鼠标模式看最近 MOVE_WINDOW_S 秒
# 里红心的净位移 >= MOVE_DIST 逻辑像素(吸收手抖:目标抖 1~2px 不算动;也不会因为红心一个子步就追上目标、
# 同一帧后面的子步位移为 0 而误判成"停了")。3.5.0 是按单个子步位移 / dt > 18px/s 判的,两头都不对。
# 阈值的理由: 手抖/鼠标回报的来回摆幅一般不超过 4px(±2),净位移比它大一点就够了;5px/0.1s = 50px/s,
# 真正的躲避移动(红心追鼠标最快 210px/s,键盘 140px/s)远在它上面;窗口 0.1 秒约 6 个子步,足够抹平"追上目标就停一个子步"。
MOVE_WINDOW_S = 0.1
MOVE_DIST = 5.0
HIT_LINE_COOLDOWN = 8.0
HIT_LINE_CHANCE = 0.5

MAX_DT = 0.05  # 单次 step 的 dt 封顶(掉帧时变慢动作,不瞬移)
SUBSTEP = 1.0 / 60.0

MILESTONES = (10, 30, 60, 120, 300, 600)

DIFF = {
    "gentle": {"mult": 0.8, "dmg": 2, "gap": 4, "cap_max": 2, "cap_every": 60},
    "normal": {"mult": 1.0, "dmg": 3, "gap": 3, "cap_max": 3, "cap_every": 50},
    "evil": {"mult": 1.2, "dmg": 4, "gap": 2, "cap_max": 3, "cap_every": 40},
}
DIFFICULTY_ORDER = ("gentle", "normal", "evil")
# 只是显示名(界面、记录面板用);config / stats / 规则里的键名一直是 gentle / normal / evil。
DIFFICULTY_LABELS = {"gentle": "一级", "normal": "二级", "evil": "三级"}

COLORS = {"white": "#ffffff", "blue": "#3fa9ff", "orange": "#ff9f1a", "green": "#3ad43a"}

Pattern = namedtuple("Pattern", "key name unlock cost dur")

# key, 名字, 解锁秒, cost, 持续秒 -- 和网页版 PAT 一一对应
PAT = [
    Pattern("rain", "下雨", 0, 1, 1.2),
    Pattern("ring", "带缺口的包围圈", 8, 2, 2.6),
    Pattern("aimed", "瞄准连发", 15, 1, 1.2),
    Pattern("bounce", "弹弹球", 22, 1, 3.0),
    Pattern("fan", "扇形散射", 30, 1, 1.2),
    Pattern("wall", "一堵墙", 38, 2, 2.0),
    Pattern("blueWall", "蓝墙（别动）", 46, 2, 2.6),
    Pattern("orangeWall", "橙墙（要动）", 52, 2, 2.6),
    Pattern("soul", "红心变蓝", 58, 3, 7.5),
    Pattern("burst", "停顿突袭", 66, 2, 1.8),
    Pattern("homing", "慢慢追踪", 76, 2, 3.2),
    Pattern("spiral", "旋转花洒", 86, 2, 1.8),
    Pattern("split", "分裂", 96, 2, 2.6),
    Pattern("orbit", "绕圈收紧", 106, 2, 3.2),
    Pattern("laser", "警告线", 116, 1, 1.6),
    Pattern("boomerang", "回旋镖", 126, 1, 2.4),
    Pattern("shrink", "缩框", 140, 2, 4.6),
]
BY = dict((p.key, p) for p in PAT)
# 回血颗粒不在 PAT 里(自动模式由导演单独放,练习模式用它)
HEAL_PATTERN = Pattern("heal", "回血颗粒", 0, 0, 3.0)  # 一颗绿颗粒从侧面横着飘,带三颗白护卫,回 3
HEAL_DROP_PATTERN = Pattern("healDrop", "回血颗粒（落下）", 0, 0, 3.0)  # 一颗绿颗粒从框顶垂直落下,没有护卫,回 2
HEAL_PATTERNS = {"heal": HEAL_PATTERN, "healDrop": HEAL_DROP_PATTERN}
HEAL_ORDER = ("healDrop", "heal")  # 自动模式里两种轮流放,先 healDrop
PRACTICE_KEYS = tuple(p.key for p in PAT) + ("heal", "healDrop")

# 事件名
EV_START = "start"
EV_NEW_PATTERN = "new_pattern"
EV_SOUL_BLUE = "soul_blue"
EV_HIT = "hit"
EV_HEAL = "heal"
EV_MILESTONE = "milestone"
EV_SAY = "say"
EV_DEATH = "death"
EV_NEW_RECORD = "new_record"

Event = namedtuple("Event", "kind data")
PelletView = namedtuple("PelletView", "x y ang color size waiting owner from_speaker", defaults=(False,))
Snapshot = namedtuple(
    "Snapshot",
    "running over el hp max_hp iframe best god difficulty arena soul_x soul_y blue moving "
    "pellets warnings active_names breather flash flash_t spawn_count",
)


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


# ------------------------------------------------------------------ 数据对象
class Speaker(object):
    """发射点(小花)。origin 是逻辑坐标;默认 (160, 96) 是网页版里小花占位框的位置。
    以后多朵小花 = speakers 列表里多几项。"""

    def __init__(self, origin=(160.0, 96.0)):
        self.origin = (float(origin[0]), float(origin[1]))


class Pellet(object):
    __slots__ = (
        "x", "y", "vx", "vy", "ax", "ay", "age", "ang", "color", "size", "owner",
        "wait", "orbit", "home", "drag", "bounces", "entered", "split_at", "dead", "heal", "burst_k", "from_speaker",
    )

    def __init__(self, x, y, vx, vy, **extra):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.ax = 0.0
        self.ay = 0.0
        self.age = 0.0
        self.ang = math.atan2(vy, vx)
        self.color = "white"
        self.size = 1
        self.owner = 0
        self.from_speaker = False  # True = 从小花(发射点)出生的: 关卡窗口里在"小花和框顶之间"那一段也画出来(判定不变)
        self.wait = None  # 不为 None = 停顿突袭里还没动、也不碰撞的颗粒
        self.orbit = None
        self.home = 0.0
        self.heal = DEFAULT_HEAL  # 只有绿颗粒用:吃到回多少血
        self.burst_k = 1.9  # 只有停顿突袭的颗粒用:放出去的速度 = v() x 它(关卡模式的小框里调慢)
        self.drag = 0.0
        self.bounces = 0
        self.entered = False
        self.split_at = None
        self.dead = False
        for k, v in extra.items():
            setattr(self, k, v)  # 拼错的键直接 AttributeError


class Arena(object):
    """战斗框。x,y,w,h 是当前矩形,target 是缩框要去的矩形(每步指数逼近)。"""

    def __init__(self, base=BASE_BOX):
        self.base = tuple(float(v) for v in base)
        self.x, self.y, self.w, self.h = self.base
        self.target = list(self.base)

    def set_target(self, x, y, w, h):
        self.target = [float(x), float(y), float(w), float(h)]

    def reset_target(self):
        self.target = list(self.base)

    def step(self, dt):
        k = 1 - math.pow(0.002, dt)
        self.x += (self.target[0] - self.x) * k
        self.y += (self.target[1] - self.y) * k
        self.w += (self.target[2] - self.w) * k
        self.h += (self.target[3] - self.h) * k

    def contains(self, px, py):
        return self.x < px < self.x + self.w and self.y < py < self.y + self.h

    def rect(self):
        return (self.x, self.y, self.w, self.h)


class InputState(object):
    """按住的方向键。鼠标和跳跃是事件(Battle.point_to / Battle.press_jump)。"""

    def __init__(self):
        self.left = False
        self.right = False
        self.up = False
        self.down = False

    def clear(self):
        self.left = self.right = self.up = self.down = False

    @property
    def kx(self):
        return (1 if self.right else 0) - (1 if self.left else 0)

    @property
    def ky(self):
        return (1 if self.down else 0) - (1 if self.up else 0)


class Soul(object):
    """红心。红色:键盘八方向 / 鼠标限速追赶;蓝色(blue_t>0):重力 + 跳跃。"""

    def __init__(self, arena, half_w=HEART_HALF_W, half_h=HEART_HALF_H):
        self.half_w = float(half_w)  # 红心半宽 / 半高: 无尽模式用上面的 8(原来的常数);关卡模式 tune["heart_half"] 缩成原版比例
        self.half_h = float(half_h)
        self.x = arena.x + arena.w / 2
        self.y = arena.y + arena.h * 0.65
        self.tx = self.x
        self.ty = self.y
        self.vy = 0.0
        self.ground = False
        self.blue_t = 0.0
        self.jump_queued = False
        self.moving = False
        self._t = 0.0
        self._trail = []  # [(时刻, x, y)],最近 MOVE_WINDOW_S 秒的位置(鼠标模式判"在动"用)
        self._had_keys = False

    @property
    def blue(self):
        return self.blue_t > 0

    def become_blue(self, seconds):
        self.blue_t = seconds
        self.vy = 0.0
        self.ground = False

    def point_to(self, x, y):
        self.tx = x
        if self.blue_t <= 0:
            self.ty = y

    def step(self, dt, arena, kx, ky, up_held):
        b = arena
        px, py = self.x, self.y
        if self.blue_t > 0:
            self.blue_t -= dt
            if kx:
                self.x += kx * KEY_SPEED * dt
                self.tx = self.x
            else:
                dx = self.tx - self.x
                st = HEART_SPEED * dt
                self.x += max(-st, min(st, dx))
            if (self.jump_queued or up_held) and self.ground:
                self.vy = -JUMP_V
                self.ground = False
            self.jump_queued = False
            self.vy += GRAVITY * dt
            self.y += self.vy * dt
            floor = b.y + b.h - self.half_h
            if self.y >= floor:
                self.y = floor
                self.vy = 0.0
                self.ground = True
            if self.y <= b.y + self.half_h:
                self.y = b.y + self.half_h
                self.vy = max(0.0, self.vy)
            if self.blue_t <= 0:
                self.tx = self.x
                self.ty = self.y
        elif kx or ky:
            ln = math.hypot(kx, ky)
            self.x += kx / ln * KEY_SPEED * dt
            self.y += ky / ln * KEY_SPEED * dt
            self.tx = self.x
            self.ty = self.y
        else:
            ddx = self.tx - self.x
            ddy = self.ty - self.y
            d = math.hypot(ddx, ddy)
            st = HEART_SPEED * dt
            if d <= st:
                self.x = self.tx
                self.y = self.ty
            else:
                self.x += ddx / d * st
                self.y += ddy / d * st
        self.x = clamp(self.x, b.x + self.half_w, b.x + b.w - self.half_w)
        self.y = clamp(self.y, b.y + self.half_h, b.y + b.h - self.half_h)
        self._update_moving(dt, kx, ky)

    def _update_moving(self, dt, kx, ky):
        self._t += dt
        keys = bool(kx) if self.blue_t > 0 else bool(kx or ky)  # 蓝心模式上键是"跳",不算移动键
        if keys:
            self.moving = True
            self._trail = []
        else:
            if self._had_keys:
                self._trail = []  # 刚松开键盘: 不留残余,立刻算没动
            self._trail.append((self._t, self.x, self.y))
            while len(self._trail) > 1 and self._trail[1][0] <= self._t - MOVE_WINDOW_S:
                self._trail.pop(0)
            t0, x0, y0 = self._trail[0]
            self.moving = math.hypot(self.x - x0, self.y - y0) >= MOVE_DIST
        self._had_keys = keys


# ------------------------------------------------------------------ 导演
class Director(object):
    """导演接口:每个子步被 Battle 调用一次,决定"现在开始放哪个花样"
    (通过 battle.begin_pattern(pattern))。这个基类什么都不做,测试里拿它
    当"空导演"用。回合制以后实现自己的 ScriptedDirector。"""

    def update(self, battle, dt):
        pass

    def active_keys(self):
        return []

    def active_cost(self):
        return 0

    def is_breather(self):
        return False


class EndlessDirector(Director):
    """无尽模式的导演:按时间解锁花样、同时在场的花样总 cost 受 cap() 限制、
    每 50 秒喘一口气、血不满时每 35-50 秒放一颗回血颗粒。
    practice != "auto" 时只反复练某个花样(PRACTICE_KEYS 之一)。"""

    def __init__(self, practice="auto"):
        if practice != "auto" and practice not in PRACTICE_KEYS:
            raise ValueError("unknown practice key: %r" % (practice,))
        self.practice = practice
        self.active = []  # [{"key","cost","t"}]
        self.gap_t = 1.0
        self.breather_at = 50.0
        self.breather_t = 0.0
        self.heal_at = 60.0
        self.heal_turn = 0  # 下一次放 HEAL_ORDER 里的哪一种
        self.last = ""

    def active_keys(self):
        return [a["key"] for a in self.active]

    def active_cost(self):
        return sum(a["cost"] for a in self.active)

    def is_breather(self):
        return self.breather_t > 0

    def can_start(self, battle, p):
        used = self.active_cost()
        if battle.soul.blue_t > 0:
            return False
        if p.key == "soul" and self.active:
            return False
        if p.key == "shrink" and any(a["key"] == "shrink" for a in self.active):
            return False
        return used + p.cost <= battle.cap()

    def _begin(self, battle, p):
        self.active.append({"key": p.key, "cost": p.cost, "t": p.dur})
        self.last = p.key
        battle.begin_pattern(p)

    def update(self, battle, dt):
        for a in self.active:
            a["t"] -= dt
        self.active = [a for a in self.active if a["t"] > 0]

        if self.practice != "auto":
            self.gap_t -= dt
            if not self.active and self.gap_t <= 0:
                p = HEAL_PATTERNS.get(self.practice) or BY[self.practice]
                self._begin(battle, p)
                self.gap_t = 1.0
            return

        if battle.el >= self.heal_at:
            if battle.hp < battle.max_hp and battle.soul.blue_t <= 0:
                battle.start_pattern(HEAL_ORDER[self.heal_turn % len(HEAL_ORDER)])
                self.heal_turn += 1
            self.heal_at = battle.el + battle.rnd(35, 50)
        if battle.el >= self.breather_at:
            self.breather_t = 3.0
            self.breather_at = battle.el + 50
        if self.breather_t > 0:
            self.breather_t -= dt
            return

        self.gap_t -= dt
        if self.gap_t > 0:
            return
        choices = [p for p in PAT if battle.el >= p.unlock and p.key != self.last and self.can_start(battle, p)]
        if not choices:
            return
        self._begin(battle, battle.pick(choices))
        self.gap_t = max(0.6, 1.6 - battle.el * 0.006)


# ------------------------------------------------------------------ 花样
# 每个花样分两部分:
#   _start_xxx(battle)      花样开始那一刻要做的事(立刻放的颗粒 + 排延迟任务)
#   _task_xxx(battle, p)    延迟任务到点时执行;红心/框的位置、速度 V() 都在这
#                           一刻才取,和网页版闭包里的取值时机一致
def _start_rain(bt):
    n = bt.count(4 + int(math.floor(min(bt.el / 30, 4))))
    for i in range(n):
        bt.schedule(i * 0.14, "rain")


def _task_rain(bt, p):
    b = bt.arena
    bt.add(bt.rnd(b.x + 6, b.x + b.w - 6), b.y - 8, bt.rnd(-8, 8), bt.v() * bt.rnd(0.9, 1.25))


def _start_ring(bt):
    n = 16
    gap = bt.diff["gap"]
    start = int(math.floor(bt.rng.random() * n))
    R = 150
    sp = bt.v() * 0.5
    off = bt.rng.random() * math.pi * 2
    cx, cy = bt.soul.x, bt.soul.y
    for i in range(n):
        if ((i - start + n) % n) < gap:
            continue
        a = off + i * math.pi * 2 / n
        bt.add(cx + math.cos(a) * R, cy + math.sin(a) * R, -math.cos(a) * sp, -math.sin(a) * sp)


def _start_aimed(bt):
    for k in range(bt.count(3)):
        bt.schedule(k * 0.32, "aimed")


def _task_aimed(bt, p):
    b = bt.arena
    left = bt.rng.random() < 0.5
    x = b.x - 8 if left else b.x + b.w + 8
    y = bt.rnd(b.y + 16, b.y + b.h - 16)
    base = math.atan2(bt.soul.y - y, bt.soul.x - x)
    sp = bt.v() * 1.35
    for j in (-1, 0, 1):
        a = base + j * 0.15
        if bt.aim_bias:  # 关卡模式:故意打偏,每颗随机取符号
            a += bt.aim_bias if bt.rng.random() < 0.5 else -bt.aim_bias
        bt.add(x, y, math.cos(a) * sp, math.sin(a) * sp)


def _start_bounce(bt):
    for i in range(bt.count(4)):
        bt.schedule(i * 0.25, "bounce")


def _task_bounce(bt, p):
    b = bt.arena
    x = bt.rnd(b.x + 20, b.x + b.w - 20)
    a = bt.rnd(0.5, 1.2) * (1 if bt.rng.random() < 0.5 else -1) + math.pi / 2
    sp = bt.v() * 0.95
    bt.add(x, b.y - 6, math.cos(a) * sp, math.sin(a) * sp, bounces=3)


def _start_fan(bt):
    for r in range(2):
        bt.schedule(r * 0.5, "fan", r=r)


def _task_fan(bt, p):
    r = p["r"]
    ox, oy = bt.speakers[0].origin
    base = math.atan2(bt.soul.y - oy, bt.soul.x - ox)
    sp = bt.v() * 1.05
    n = bt.count(7)
    for i in range(n):
        a = base + (i - (n - 1) / 2.0) * 0.16 + (0.08 if r else 0)
        bt.add(ox, oy, math.cos(a) * sp, math.sin(a) * sp, owner=0, from_speaker=True)


def _wall_line(bt, color, hole, speed_k):
    b = bt.arena
    step = 12
    horizontal_move = bt.rng.random() < 0.5
    span = b.h if horizontal_move else b.w
    count = int(math.floor((span - 4) / step))
    h = int(math.floor(bt.rnd(1, count - 4))) if hole else -99
    direction = 1 if bt.rng.random() < 0.5 else -1
    sp = bt.v() * speed_k * direction
    for i in range(count):
        if h <= i < h + 3:
            continue
        c = 6 + i * step
        if horizontal_move:
            bt.add(b.x - 8 if direction > 0 else b.x + b.w + 8, b.y + c, sp, 0, color=color)
        else:
            bt.add(b.x + c, b.y - 8 if direction > 0 else b.y + b.h + 8, 0, sp, color=color)


def _start_wall(bt):
    _wall_line(bt, "white", True, 0.8)


def _start_blue_wall(bt):
    _wall_line(bt, "blue", False, 0.85)


def _start_orange_wall(bt):
    _wall_line(bt, "orange", False, 0.85)


def _start_soul(bt):
    bt.soul.become_blue(BY["soul"].dur)
    bt.emit(EV_SOUL_BLUE)
    bt.say("soul")
    for i in range(6):
        bt.schedule(0.9 + i * 0.95, "soul")


def _task_soul(bt, p):
    b = bt.arena
    from_left = bt.rng.random() < 0.5
    x = b.x - 8 if from_left else b.x + b.w + 8
    floor = b.y + b.h - 5
    sp = bt.v() * 1.1 * (1 if from_left else -1)
    bt.add(x, floor, sp, 0)
    if bt.rng.random() < 0.45:
        bt.add(x, floor - 9, sp, 0)


def _start_burst(bt):
    n = bt.count(10)
    R = 80
    off = bt.rng.random() * math.pi
    b = bt.arena
    for i in range(n):
        a = off + i * math.pi * 2 / n
        x = max(b.x + 5, min(b.x + b.w - 5, bt.soul.x + math.cos(a) * R))
        y = max(b.y + 5, min(b.y + b.h - 5, bt.soul.y + math.sin(a) * R))
        bt.add(x, y, 0, 0, wait=0.9, ang=a + math.pi)


def _start_homing(bt):
    b = bt.arena
    corners = [(b.x - 6, b.y - 6), (b.x + b.w + 6, b.y - 6), (b.x - 6, b.y + b.h + 6), (b.x + b.w + 6, b.y + b.h + 6)]
    for i in range(bt.count(4)):
        bt.schedule(i * 0.2, "homing", c=corners[i % 4])


def _task_homing(bt, p):
    c = p["c"]
    a = math.atan2(bt.soul.y - c[1], bt.soul.x - c[0])
    sp = bt.v() * 0.75
    bt.add(c[0], c[1], math.cos(a) * sp, math.sin(a) * sp, home=2.4)


def _start_spiral(bt):
    b = bt.arena
    left = bt.rng.random() < 0.5
    ex = b.x + 20 if left else b.x + b.w - 20
    ey = b.y + 20
    a0 = bt.rng.random() * 6
    for i in range(bt.count(16)):
        bt.schedule(i * 0.1, "spiral", ex=ex, ey=ey, a0=a0, i=i)


def _task_spiral(bt, p):
    sp = bt.v() * 0.8
    for arm in range(2):
        a = p["a0"] + p["i"] * 0.45 + arm * math.pi
        bt.add(p["ex"], p["ey"], math.cos(a) * sp, math.sin(a) * sp)


def _start_split(bt):
    b = bt.arena
    cx = b.x + b.w / 2
    cy = b.y + b.h * 0.4
    bt.add(cx, b.y - 10, 0, (cy - b.y + 10) / 1.0, size=2, split_at=1.2, drag=2.2)


def _start_orbit(bt):
    n = 14
    gap = bt.diff["gap"]
    start = int(math.floor(bt.rng.random() * n))
    cx, cy = bt.soul.x, bt.soul.y
    a0 = bt.rng.random() * 6
    w = (1 if bt.rng.random() < 0.5 else -1) * 1.1 * bt.mult()
    for i in range(n):
        if ((i - start + n) % n) < gap:
            continue
        a = a0 + i * math.pi * 2 / n
        bt.add(
            cx + math.cos(a) * 95, cy + math.sin(a) * 95, 0, 0,
            orbit={"cx": cx, "cy": cy, "a": a, "r": 95.0, "w": w, "shrink": 30 * bt.mult()},
        )


def _start_laser(bt):
    b = bt.arena
    horizontal = bt.rng.random() < 0.5
    if horizontal:
        line = (b.x, bt.soul.y, b.x + b.w, bt.soul.y)
    else:
        line = (bt.soul.x, b.y, bt.soul.x, b.y + b.h)
    bt.warnings.append({"line": line, "t": 0.8})
    bt.schedule(0.8, "laser", horizontal=horizontal, line=line)


def _task_laser(bt, p):
    b = bt.arena
    horizontal = p["horizontal"]
    line = p["line"]
    sp = bt.v() * 2.6
    from_start = bt.rng.random() < 0.5
    for i in range(bt.count(7)):
        if horizontal:
            x = b.x - 8 - i * 11 if from_start else b.x + b.w + 8 + i * 11
            bt.add(x, line[1], sp if from_start else -sp, 0)
        else:
            y = b.y - 8 - i * 11 if from_start else b.y + b.h + 8 + i * 11
            bt.add(line[0], y, 0, sp if from_start else -sp)


def _start_boomerang(bt):
    for i in range(bt.count(5)):
        bt.schedule(i * 0.13, "boomerang")


def _task_boomerang(bt, p):
    b = bt.arena
    pl = bt.add(bt.rnd(b.x + 16, b.x + b.w - 16), b.y + b.h + 8, bt.rnd(-12, 12), -bt.v() * bt.rnd(1.45, 1.65))
    pl.ay = bt.v() * 1.35


def _start_shrink(bt):
    bx, by, bw, bh = bt.arena.base
    cx = bx + bw / 2
    cy = by + bh / 2
    w = bw * 0.6
    h = bh * 0.6
    bt.arena.set_target(cx - w / 2, cy - h / 2, w, h)
    bt.schedule(BY["shrink"].dur - 0.6, "shrink_restore")
    for i in range(bt.count(3)):
        bt.schedule(0.8 + i * 1.0, "shrink_drop")


def _task_shrink_restore(bt, p):
    bt.arena.reset_target()


def _task_shrink_drop(bt, p):
    b = bt.arena
    bt.add(bt.rnd(b.x + 6, b.x + b.w - 6), b.y - 8, 0, bt.v() * 0.9)


def _start_heal_drop(bt):
    """一颗绿颗粒从框顶随机位置垂直慢慢落下(速度和 heal 横飘的一样),没有护卫,回 2。"""
    b = bt.arena
    x = bt.rnd(b.x + 6, b.x + b.w - 6)
    bt.add(x, b.y - 8, 0, bt.v() * 0.45, color="green", heal=bt.heal_amount.get("healDrop", DEFAULT_HEAL))


def _start_heal(bt):
    b = bt.arena
    y = bt.rnd(b.y + 30, b.y + b.h - 30)
    from_left = bt.rng.random() < 0.5
    x = b.x - 10 if from_left else b.x + b.w + 10
    sp = bt.v() * 0.45 * (1 if from_left else -1)
    bt.add(x, y, sp, 0, color="green", heal=bt.heal_amount.get("heal", HEAL_WITH_GUARDS))
    for ox, oy in ((0, -13), (0, 13), (13 if from_left else -13, 0)):
        bt.add(x + ox, y + oy, sp, 0)


# 3.6.0 关卡模式的小框(70 高)里重新摆的招式: Battle(tune=...) 不为空时,start_pattern 优先用这里的版本
# (在 level_patterns.py 里注册);tune 为空(无尽模式、默认)时一律走下面 PATTERN_STARTERS 里原来的版本,一个数字都没动。
TUNED_STARTERS = {}

PATTERN_STARTERS = {
    "rain": _start_rain,
    "ring": _start_ring,
    "aimed": _start_aimed,
    "bounce": _start_bounce,
    "fan": _start_fan,
    "wall": _start_wall,
    "blueWall": _start_blue_wall,
    "orangeWall": _start_orange_wall,
    "soul": _start_soul,
    "burst": _start_burst,
    "homing": _start_homing,
    "spiral": _start_spiral,
    "split": _start_split,
    "orbit": _start_orbit,
    "laser": _start_laser,
    "boomerang": _start_boomerang,
    "shrink": _start_shrink,
    "heal": _start_heal,
    "healDrop": _start_heal_drop,
}
TASK_HANDLERS = {
    "rain": _task_rain,
    "aimed": _task_aimed,
    "bounce": _task_bounce,
    "fan": _task_fan,
    "soul": _task_soul,
    "homing": _task_homing,
    "spiral": _task_spiral,
    "laser": _task_laser,
    "boomerang": _task_boomerang,
    "shrink_restore": _task_shrink_restore,
    "shrink_drop": _task_shrink_drop,
}


# ------------------------------------------------------------------ 战斗
class Battle(object):
    """一局躲颗粒。用法:
        b = Battle(difficulty="normal", seed=1)
        events = b.start()
        每帧: b.point_to(x, y) / b.press_jump() / 改 inp 的方向键, 然后
              events = b.step(dt)
        画图: b.snapshot()
    """

    def __init__(self, difficulty="normal", seed=None, rng=None, practice="auto", god=False,
                 speakers=None, best=0.0, director=None, arena_box=None, diff=None, max_hp=None, hp=None,
                 speed_mult=None, count_mult=1.0, aim_bias=0.0, endless=True, heal_amount=None, iframe_s=None, tune=None):
        # 3.6.0 关卡模式的可选参数(全部默认 = 3.5.0 行为):
        #   arena_box   战斗框基准矩形 (x,y,w,h),默认 BASE_BOX
        #   diff        覆盖 DIFF[difficulty] 里的键(mult/dmg/gap/...)
        #   max_hp/hp   最大血量 / 开局血量(默认 MAX_HP / max_hp)
        #   speed_mult  不为 None 时 mult() 固定返回它(没有时间斜坡、不乘难度 mult)
        #   count_mult  颗粒数量倍率(bt.count();ring/orbit 的缺口不乘)
        #   aim_bias    aimed 每颗额外偏移的角度(弧度,正负随机)
        #   endless     False = 没有里程碑/纪录/"被打中"台词(回合制的台词由关卡层决定)
        #   heal_amount {"heal":n,"healDrop":n} 绿颗粒回血量覆盖
        #   iframe_s    受伤后无敌秒数,默认 IFRAME_SECONDS
        #   tune        {招式key: {旋钮: 值}, "pellet_size": 倍率}:关卡模式小框里的重新摆法(见 TUNED_STARTERS / level_patterns.py),
        #               默认 None = 空 = 3.5.0 的原样
        if difficulty not in DIFF:
            raise ValueError("unknown difficulty: %r" % (difficulty,))
        self.difficulty = difficulty
        self.diff = dict(DIFF[difficulty])
        if diff:
            self.diff.update(diff)
        self.rng = rng if rng is not None else random.Random(seed)
        self.god = bool(god)
        self.speakers = list(speakers) if speakers else [Speaker()]
        self.best = float(best)
        self.max_hp = int(max_hp) if max_hp is not None else MAX_HP
        self.fixed_mult = float(speed_mult) if speed_mult is not None else None
        self.count_mult = float(count_mult)
        self.aim_bias = float(aim_bias)
        self.endless = bool(endless)
        self.heal_amount = dict(heal_amount) if heal_amount else {}
        self.iframe_s = float(iframe_s) if iframe_s is not None else IFRAME_SECONDS
        self.tune = dict(tune) if tune else {}
        self.pellet_scale = float(self.tune.get("pellet_size", 1.0))

        self.arena = Arena(arena_box if arena_box is not None else BASE_BOX)
        hh = float(self.tune.get("heart_half", HEART_HALF_W))
        self.hit_scale = float(self.tune.get("hit_scale", 1.0))  # 判定半径倍率(关卡模式红心 / 颗粒缩小后跟着缩)
        self.soul = Soul(self.arena, hh, hh)
        self.inp = InputState()
        self.director = director if director is not None else EndlessDirector(practice)

        self.running = False
        self.over = False
        self.el = 0.0
        self.hp = int(hp) if hp is not None else self.max_hp
        self.hit_count = 0  # 实际扣过血的次数(关卡模式数"完美回合"用;无敌期内/god 不算)
        self.iframe = 0.0
        self.hit_line_cd = 0.0
        self.milestones = list(MILESTONES) if self.endless else []
        self.flash = ""
        self.flash_t = 0.0
        self.pellets = []
        self.tasks = []
        self.warnings = []
        self.spawn_count = 0  # 到目前为止生成过的颗粒总数(测试/统计用)
        self._events = []

    # --- 小工具(花样和导演用) ---
    def count(self, n):
        """数量倍率:默认 1.0 时原样返回 n;最少 1 颗。"""
        if self.count_mult == 1.0:
            return n
        return max(1, int(math.floor(n * self.count_mult + 0.5)))

    def mult(self):
        if self.fixed_mult is not None:
            return self.fixed_mult
        return self.diff["mult"] * min(1.6, 1 + self.el / 180)

    def v(self):
        return BASE_V * self.mult()

    def cap(self):
        return min(self.diff["cap_max"], 1 + int(math.floor(self.el / self.diff["cap_every"])))

    def rnd(self, a, b):
        return a + self.rng.random() * (b - a)

    def pick(self, seq):
        return seq[int(math.floor(self.rng.random() * len(seq)))]

    def emit(self, kind, **data):
        data["t"] = self.el
        self._events.append(Event(kind, data))

    def say(self, line):
        self.emit(EV_SAY, line=line)

    def schedule(self, delay, kind, **params):
        self.tasks.append({"t": delay, "kind": kind, "params": params})

    def add(self, x, y, vx, vy, **extra):
        if self.pellet_scale != 1.0:  # 关卡模式小框里颗粒按比例缩小(判定半径和画的大小都跟着 size 走)
            extra["size"] = extra.get("size", 1) * self.pellet_scale
        p = Pellet(x, y, vx, vy, **extra)
        self.pellets.append(p)
        self.spawn_count += 1
        return p

    def start_pattern(self, key):
        if self.tune and key in TUNED_STARTERS and key in self.tune:
            TUNED_STARTERS[key](self)
        else:
            PATTERN_STARTERS[key](self)

    def begin_pattern(self, pattern):
        self.emit(EV_NEW_PATTERN, key=pattern.key, name=pattern.name)
        self.start_pattern(pattern.key)

    # --- 输入 ---
    def point_to(self, x, y):
        self.soul.point_to(x, y)

    def press_jump(self):
        if self.soul.blue_t > 0:
            self.soul.jump_queued = True

    # --- 流程 ---
    def start(self):
        self.running = True
        self._events = []
        self.emit(EV_START, difficulty=self.difficulty)
        self.say("start")
        events = self._events
        self._events = []
        return events

    def step(self, dt):
        """推进 dt 秒(先封顶 MAX_DT,再切成 <= SUBSTEP 的子步),返回这期间的事件。"""
        if not self.running:
            return []
        dt = min(MAX_DT, dt)
        if dt <= 0:
            return []
        n = max(1, int(math.ceil(dt / SUBSTEP - 1e-9)))
        sub = dt / n
        for _ in range(n):
            self._update(sub)
            if not self.running:
                break
        events = self._events
        self._events = []
        return events

    def _hurt(self):
        """返回 True 表示这一下把血打光了(游戏结束)。"""
        if self.iframe > 0 or self.god:
            return False
        self.hp = max(0, self.hp - self.diff["dmg"])
        self.hit_count += 1
        self.iframe = self.iframe_s
        fatal = self.hp <= 0
        self.emit(EV_HIT, damage=self.diff["dmg"], hp=self.hp, fatal=fatal)
        if fatal:
            self._game_over()
            return True
        if self.endless and self.hit_line_cd <= 0 and self.rng.random() < HIT_LINE_CHANCE:
            self.say("hit")
            self.hit_line_cd = HIT_LINE_COOLDOWN
        return False

    def _game_over(self):
        self.running = False
        self.over = True
        is_record = False
        set_best = False
        if self.endless and not self.god and self.el > self.best:
            is_record = self.best > 0  # 第一次打出成绩不算"破纪录"
            set_best = True
            self.best = self.el
        self.emit(EV_DEATH, time=self.el, best=self.best, set_best=set_best, is_record=is_record)
        if not self.endless:
            return
        if is_record:
            self.emit(EV_NEW_RECORD, seconds=self.el)
            self.say("record")
        else:
            self.say("death")

    def _update(self, dt):
        self.el += dt
        if self.iframe > 0:
            self.iframe -= dt
        if self.flash_t > 0:
            self.flash_t -= dt
        if self.hit_line_cd > 0:
            self.hit_line_cd -= dt
        if self.milestones and self.el >= self.milestones[0]:
            m = self.milestones.pop(0)
            self.flash = "坚持 %d 分钟" % (m // 60) if m >= 60 else "坚持 %d 秒" % m
            self.flash_t = 1.5
            self.emit(EV_MILESTONE, seconds=m, label=self.flash)
            if m == 60:
                self.say("m1")
            if m == 300:
                self.say("m5")
            if m == 600:
                self.say("m10")

        self.arena.step(dt)
        b = self.arena
        self.soul.step(dt, b, self.inp.kx, self.inp.ky, self.inp.up)

        # 延迟任务(网页版是倒着遍历的,保持)
        for i in range(len(self.tasks) - 1, -1, -1):
            if i >= len(self.tasks):
                continue
            t = self.tasks[i]
            t["t"] -= dt
            if t["t"] <= 0:
                self.tasks.pop(i)
                TASK_HANDLERS[t["kind"]](self, t["params"])
        for w in self.warnings:
            w["t"] -= dt
        self.warnings = [w for w in self.warnings if w["t"] > 0]
        self.director.update(self, dt)

        spawned = []
        keep = []
        sx, sy = self.soul.x, self.soul.y
        for p in self.pellets:
            p.age += dt
            if p.wait is not None:
                p.wait -= dt
                if p.wait <= 0:
                    a = math.atan2(sy - p.y, sx - p.x)
                    sp = self.v() * p.burst_k
                    p.vx = math.cos(a) * sp
                    p.vy = math.sin(a) * sp
                    p.ang = a
                    p.wait = None
            elif p.orbit is not None:
                o = p.orbit
                o["a"] += o["w"] * dt
                o["r"] -= o["shrink"] * dt
                p.x = o["cx"] + math.cos(o["a"]) * o["r"]
                p.y = o["cy"] + math.sin(o["a"]) * o["r"]
                p.ang = o["a"] + math.pi / 2
                if o["r"] < -60:
                    p.dead = True
            else:
                if p.home > 0:
                    p.home -= dt
                    want = math.atan2(sy - p.y, sx - p.x)
                    cur = math.atan2(p.vy, p.vx)
                    diff = math.atan2(math.sin(want - cur), math.cos(want - cur))
                    turn = max(-2.2 * dt, min(2.2 * dt, diff))
                    spd = math.hypot(p.vx, p.vy)
                    p.vx = math.cos(cur + turn) * spd
                    p.vy = math.sin(cur + turn) * spd
                if p.drag:
                    f = max(0.0, 1 - p.drag * dt)
                    p.vx *= f
                    p.vy *= f
                p.vx += p.ax * dt
                p.vy += p.ay * dt
                p.x += p.vx * dt
                p.y += p.vy * dt
                if abs(p.vx) + abs(p.vy) > 1:
                    p.ang = math.atan2(p.vy, p.vx)
                if p.bounces > 0 and p.entered:
                    if p.x < b.x + 4 and p.vx < 0:
                        p.vx = -p.vx
                        p.bounces -= 1
                    elif p.x > b.x + b.w - 4 and p.vx > 0:
                        p.vx = -p.vx
                        p.bounces -= 1
                    elif p.y < b.y + 4 and p.vy < 0:
                        p.vy = -p.vy
                        p.bounces -= 1
                    elif p.y > b.y + b.h - 4 and p.vy > 0:
                        p.vy = -p.vy
                        p.bounces -= 1
                if p.split_at and p.age >= p.split_at:
                    p.dead = True
                    n = self.count(self.tune.get("split", {}).get("n", 12))
                    off = self.rng.random()
                    for q in range(n):
                        aa = off + q * math.pi * 2 / n
                        ssp = self.v() * 0.8
                        spawned.append((p.x, p.y, math.cos(aa) * ssp, math.sin(aa) * ssp))
            inside = b.contains(p.x, p.y)
            if inside:
                p.entered = True
            if (not p.dead and p.wait is None and inside
                    and math.hypot(p.x - sx, p.y - sy) < (HIT_RADIUS_BASE + HIT_RADIUS_PER_SIZE * p.size) * self.hit_scale):
                if p.color == "green":
                    before = self.hp
                    self.hp = min(self.max_hp, self.hp + p.heal)
                    p.dead = True
                    self.emit(EV_HEAL, hp=self.hp, amount=p.heal, gained=self.hp - before)
                elif p.color == "blue":
                    if self.soul.moving and self._hurt():
                        return
                elif p.color == "orange":
                    if not self.soul.moving and self._hurt():
                        return
                else:
                    if self._hurt():
                        return
            far = p.x < b.x - 150 or p.x > b.x + b.w + 150 or p.y < b.y - 220 or p.y > b.y + b.h + 150
            if not p.dead and not (far and p.age > 1.5) and p.age < 16:
                keep.append(p)
        self.pellets = keep
        for a in spawned:
            self.add(a[0], a[1], a[2], a[3])

    # --- 快照 ---
    def snapshot(self):
        names = []
        for k in self.director.active_keys():
            names.append(BY[k].name if k in BY else HEAL_PATTERNS[k].name)
        return Snapshot(
            running=self.running, over=self.over, el=self.el, hp=self.hp, max_hp=self.max_hp,
            iframe=self.iframe, best=self.best, god=self.god, difficulty=self.difficulty,
            arena=self.arena.rect(), soul_x=self.soul.x, soul_y=self.soul.y, blue=self.soul.blue,
            moving=self.soul.moving,
            pellets=tuple(PelletView(p.x, p.y, p.ang, p.color, p.size, p.wait is not None, p.owner, p.from_speaker) for p in self.pellets),
            warnings=tuple((w["line"], w["t"]) for w in self.warnings),
            active_names=tuple(names), breather=self.director.is_breather(),
            flash=self.flash, flash_t=max(0.0, self.flash_t), spawn_count=self.spawn_count,
        )

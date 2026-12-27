# -*- coding: utf-8 -*-
"""关卡模式小框(高 70,宽 70 / 100 / 160)里重新摆的招式 -- 纯逻辑,不依赖 Qt。

battle_rules.PATTERN_STARTERS 里的 17 种花样是照 196x172 的大框摆的(出生位置、间距、数量、速度都是那个尺寸下的数)。
关卡模式的框现在是 70 高的扁框(原版比例;第 7 轮放大成 84 高后第 8 轮又改回 70,旋钮回到第 6 轮的数):同样的摆法放进去会挤成一团(比如 fan 的 7 颗间隔 0.16 弧度,在 60 像素远的地方间隙只有 9 像素,
比红心还窄)。这里按框重新摆,原则:优先减数量、改间距、让出生点离红心近一点,不把红心变小(颗粒按 level_data.LEVEL_TUNE["pellet_size"]
略微缩小)。每个招式的旋钮都在 level_data.LEVEL_TUNE 里;Battle(tune=LEVEL_TUNE) 时 start_pattern 优先用这里的版本,
tune 为空(无尽模式)时 battle_rules 里原来的版本一个数字都没动。

没有重摆的招式(用原来的版本,它们本来就按当前框的位置算):soul、laser、healDrop、blueWall、orangeWall、split(只是裂开的颗粒数走 tune)。
这一轮没有跑任何自动躲避检查,摆得合不合理只凭下面每条的几何推算(都写在注释里),等 Jo 实机看。
"""
import math

import battle_rules as br

# ------------------------------------------------------------------ rain
# 原版: 4~8 颗从框顶随机 x 落下、间隔 0.14 秒。小框里 4 颗的碰撞带(每颗 17 宽)加起来就盖住 70 宽的活动范围。
# 现在: 按框宽分成 n 个槽,每个槽里抖动一点(保证相邻两颗中心 >= 槽宽的一半以上),间隔拉到 0.22 秒(上下错开 22 像素)。
def _rain_free(lo, hi, near, sep):
    """[lo, hi] 里离 near 里每个 x 都 >= sep 的那些区间(去掉短到不到 1 像素的)。near 里的元素也可以是 (x, 这一个自己的 sep)。"""
    segs = [(lo, hi)]
    for x in near:
        s = sep
        if isinstance(x, tuple):
            x, s = x
        out = []
        for a, b in segs:
            if x - s > a:
                out.append((a, min(b, x - s)))
            if x + s < b:
                out.append((max(a, x + s), b))
        segs = out
    return [(a, b) for a, b in segs if b - a >= 1.0]


def _rain_pick(bt, lo, hi, prev, sep, want=None, extra=()):
    """下一颗雨的 x: 在框里连续随机(不是几条线),但离时间上紧挨着的前两颗 prev 都 >= sep(它们下落速度一样,同一排最多就是这几颗,
    缝 = 中心距离 - 2 x 判定半径 >= 12),并且留着后路: 选完以后下一颗至少还有地方可去。want 不为 None = 对准这个 x(抖动已加),被前两颗挡住就挪到最近的空处。"""
    free = _rain_free(lo, hi, list(prev) + list(extra), sep)
    if not free:  # 框太窄、前两颗把框盖满了: 挑离它们最远的点(不会发生在 100 / 160 宽的框里)
        return max((lo + (hi - lo) * i / 40.0 for i in range(41)), key=lambda x: min(abs(x - q) for q in prev) if prev else 0)
    if want is not None:
        best = None
        for a, b in free:
            x = min(max(want, a), b)
            if best is None or abs(x - want) < abs(best - want):
                best = x
        return best
    total = sum(b - a for a, b in free)
    for _ in range(12):
        r = bt.rng.random() * total
        for a, b in free:
            if r <= b - a:
                x = a + r
                break
            r -= b - a
        else:
            x = free[-1][1]
        if _rain_free(lo, hi, [prev[-1] if prev else x, x], sep):
            return x
    return x


def _start_rain(bt):
    T = bt.tune["rain"]
    n = bt.count(T["n"])
    gap = T["gap"] * 20.0 / max(20, n)  # 数量被 k 放大时间隔跟着缩,一次的总时长不变(和下一次连放衔接)
    # 第 12 轮: 取消固定车道(第 11 轮的车道之间永远安全,站着不动不用躲)。每一颗的 x 在落下的那一刻才定: 框里连续随机,
    # 只保证离时间上紧挨着的前两颗 >= T["lane"] 逻辑像素(= 命中直径 8 + 缝 12 + 横向漂移 5);下落速度统一。
    # 每隔 4~5 颗(随机,跨连放接着数)有一颗对准红心当时的横向位置落(加一点小抖动),逼玩家挪位置。
    left = getattr(bt, "_rain_to_aim", None)
    if left is None:
        left = bt.rng.randint(*T["aim_every"])
    flags = []
    for i in range(n):
        left -= 1
        aim = left <= 0
        if aim:
            left = bt.rng.randint(*T["aim_every"])
        flags.append(aim)
    bt._rain_to_aim = left
    aims = sum(1 for i, a in enumerate(flags) if a and i > 0)
    gap = min(gap, max(0.02, (T["cast"] - aims * T["aim_delay"]) / max(1, n - 1)))  # 一次雨最长 T["cast"] 秒(连放间隔比它长,两次不叠)
    t = 0.0
    for i, aim in enumerate(flags):
        if aim and i > 0:
            t += T["aim_delay"]  # 对准红心的那颗比前一颗晚落 0.15 秒(下落速度一样 = 比前一颗低 >= 21 像素,不在同一排),
            # 所以它不用和前面的雨挤着让位,能真的落在红心头上;它后面的两颗照旧要和它拉开 >= lane
        bt.schedule(t, "rain_t", aim=aim)
        t += gap


def _task_rain(bt, p):
    T = bt.tune["rain"]
    b = bt.arena
    lo, hi = b.x + 6, b.x + b.w - 6
    log = [(tt, xx) for tt, xx in getattr(bt, "_rain_log", []) if bt.el - tt < T["aim_delay"] + 0.06]  # 刚落下不久(还在同一排附近)的
    prev = [xx for _, xx in log][-T["lane_window"]:]
    want = None
    if p.get("aim"):
        want = min(max(bt.soul.x + bt.rnd(-T["aim_jitter"], T["aim_jitter"]), lo), hi)
    if want is not None:  # 对准的那颗: 和 0.2 秒内落下的(同一排的)雨拉开,拉不开就挪到最近的空处(一般 0.2 秒内没有别的)
        recent = [xx for tt, xx in log if bt.el - tt < 0.21]
        x = _rain_pick(bt, lo, hi, recent, T["lane"], want)
    else:
        x = _rain_pick(bt, lo, hi, prev, T["lane"], None)
    bt._rain_log = (log + [(bt.el, x)])[-4:]
    bt.add(x, b.y - 8, bt.rnd(-T["vx"], T["vx"]), bt.v() * T["vk"])


# ------------------------------------------------------------------ ring
# 原版: 16 颗围成 R=150 的圈、缺口 3 颗(90 度)。小框里(70x70)圈太远,颗粒要走 2 秒多才进框。
# 现在: R=70(颗粒出生点都在框外:框半对角线约 50),缺口至少 4 颗(112 度):红心在圈心附近往缺口方向走 20 像素就够。
def _start_ring(bt):
    T = bt.tune["ring"]
    n = 16
    gap = max(bt.diff["gap"], T["gap"])
    start = int(math.floor(bt.rng.random() * n))
    R = T["R"]
    sp = bt.v() * 0.5
    off = bt.rng.random() * math.pi * 2
    cx, cy = bt.soul.x, bt.soul.y
    for i in range(n):
        if ((i - start + n) % n) < gap:
            continue
        a = off + i * math.pi * 2 / n
        bt.add(cx + math.cos(a) * R, cy + math.sin(a) * R, -math.cos(a) * sp, -math.sin(a) * sp)


# ------------------------------------------------------------------ aimed
# 原版: 3 轮、每轮 3 颗(±0.15 弧度)、速度 1.35v、间隔 0.32。框宽 100 时从边到红心只有 50 像素,三颗挤成 15 像素宽的一束。
# 现在: 速度 1.0v、扇角 ±0.24、间隔 0.45(在 50 像素远处三颗相隔 12 像素,仍会一起打来,但红心有 0.5 秒横移 25 像素躲开)。
def _start_aimed(bt):
    T = bt.tune["aimed"]
    for k in range(bt.count(3)):
        bt.schedule(k * T["gap"], "aimed_t")


def _task_aimed(bt, p):
    T = bt.tune["aimed"]
    b = bt.arena
    left = bt.rng.random() < 0.5
    x = b.x - 8 if left else b.x + b.w + 8
    y = bt.rnd(b.y + 16, b.y + b.h - 16)
    base = math.atan2(bt.soul.y - y, bt.soul.x - x)
    sp = bt.v() * T["speed_k"]
    for j in (-1, 0, 1):
        a = base + j * T["spread"]
        if bt.aim_bias:  # 第 1 关第一阶段故意打偏
            a += bt.aim_bias if bt.rng.random() < 0.5 else -bt.aim_bias
        bt.add(x, y, math.cos(a) * sp, math.sin(a) * sp)


# ------------------------------------------------------------------ bounce
# 原版: 4 颗、间隔 0.25、能弹 3 次。70 高的框里 0.7 秒就撞一次底,弹 3 次 = 来回扫 4 趟。
# 现在: 3 颗、间隔 0.5、弹 2 次、出生 x 离边 12。
def _start_bounce(bt):
    T = bt.tune["bounce"]
    for i in range(bt.count(T["n"])):
        bt.schedule(i * T["gap"], "bounce_t")


def _task_bounce(bt, p):
    T = bt.tune["bounce"]
    b = bt.arena
    x = bt.rnd(b.x + T["margin"], b.x + b.w - T["margin"])
    a = bt.rnd(0.5, 1.2) * (1 if bt.rng.random() < 0.5 else -1) + math.pi / 2
    sp = bt.v() * 0.95
    bt.add(x, b.y - 10, math.cos(a) * sp, math.sin(a) * sp, bounces=T["bounces"])  # 第 11 轮: 出生点从框上沿外 6 -> 10 像素(红心贴着框顶时不会直接生成在红心身上)


# ------------------------------------------------------------------ fan
# 原版: 2 轮 x 7 颗,间隔 0.16 弧度。发射点在框顶上方 17~20 像素,到红心只有 60~80 像素,7 颗的间隙才 9~13 像素(比红心窄)。
# 现在: 每轮 3 颗、间隔 0.38 弧度(60 像素远处间隙 23 像素)、第二轮错开半格、两轮间隔 0.7 秒。
def _start_fan(bt):
    T = bt.tune["fan"]
    for r in range(T["volleys"]):
        bt.schedule(r * T["interval"], "fan_t", r=r)


def _task_fan(bt, p):
    T = bt.tune["fan"]
    r = p["r"]
    ox, oy = bt.speakers[0].origin
    base = math.atan2(bt.soul.y - oy, bt.soul.x - ox)
    sp = bt.v() * 1.05
    n = bt.count(T["n"])
    for i in range(n):
        a = base + (i - (n - 1) / 2.0) * T["step"] + (T["step"] / 2.0 if r else 0)
        bt.add(ox, oy, math.cos(a) * sp, math.sin(a) * sp, owner=0, from_speaker=True)


# ------------------------------------------------------------------ wall
# 原版: 一排间隔 12 像素的颗粒横着/竖着扫过整个框,留 3 颗宽(36 像素)的洞。
#  - 横着扫(沿框高): 70 高的框只有 5 颗一排,洞固定在 1..3,两头各一颗,中间过道 31 像素(红心 16)——够,不改。
#  - 竖着扫(沿框宽 160): 13 颗一排,洞在宽 160 里随机,红心要在颗粒落下来之前(约 0.8 秒、能走 110 像素)横移过去,
#    洞离得远就躲不到。现在: 竖着扫时洞选在红心当前位置左右 T["hole_near"] 像素以内。
def _start_wall(bt):
    T = bt.tune["wall"]
    b = bt.arena
    step = 12
    horizontal_move = bt.rng.random() < 0.5
    span = b.h if horizontal_move else b.w
    count = int(math.floor((span - 4) / step))
    if horizontal_move:
        h = int(math.floor(bt.rnd(1, max(1.0, count - 4))))
    else:
        cx = bt.soul.x + bt.rnd(-T["hole_near"], T["hole_near"])
        h = int(round((cx - b.x - 6) / float(step))) - 1
        h = max(1, min(h, count - 4))
    direction = 1 if bt.rng.random() < 0.5 else -1
    sp = bt.v() * 0.8 * direction
    for i in range(count):
        if h <= i < h + 3:
            continue
        c = 6 + i * step
        if horizontal_move:
            bt.add(b.x - 8 if direction > 0 else b.x + b.w + 8, b.y + c, sp, 0, color="white")
        else:
            bt.add(b.x + c, b.y - 8 if direction > 0 else b.y + b.h + 8, 0, sp, color="white")


# ------------------------------------------------------------------ burst
# 原版: 红心周围 R=80 一圈 10 颗闪 0.9 秒、放出去以 1.9v 冲向红心。小框里贴着框边的颗粒离红心不到 45 像素,
# 1.9v(约 190 像素/秒)0.23 秒就到,根本躲不开。
# 现在: 6 颗、R=30(都在框里)、放出去速度 0.9v(约 90 像素/秒,到红心约 0.35 秒);和原版一样: 放出去那一刻才瞄准红心,
# 红心在闪的时候就挪到颗粒之间的空当(60 度间隔,R=30 时相邻颗粒相距 30 像素)。
def _start_burst(bt):
    T = bt.tune["burst"]
    n = T["n"]  # 数量固定,不乘 k(和 level_director.COUNT_FIXED 一致)
    R = T["R"]
    off = bt.rng.random() * math.pi
    b = bt.arena
    lo_x, hi_x, lo_y, hi_y = b.x + 5, b.x + b.w - 5, b.y + 5, b.y + b.h - 5
    for i in range(n):
        a = off + i * math.pi * 2 / n
        x = bt.soul.x + math.cos(a) * R
        y = bt.soul.y + math.sin(a) * R
        # 出生点在框外时从边上折回框里(原来是夹到边上,红心贴边时颗粒会直接生成在红心身上): 折回以后离红心的距离还有 R 左右
        if x < lo_x:
            x = 2 * lo_x - x
        elif x > hi_x:
            x = 2 * hi_x - x
        if y < lo_y:
            y = 2 * lo_y - y
        elif y > hi_y:
            y = 2 * hi_y - y
        x = max(lo_x, min(hi_x, x))
        y = max(lo_y, min(hi_y, y))
        bt.add(x, y, 0, 0, wait=0.9, ang=a + math.pi, burst_k=T["speed_k"])


# ------------------------------------------------------------------ homing
# 原版: 四个角各一颗(间隔 0.2),追 2.4 秒、速度 0.75v。小框里四颗同时追一个 16 像素的红心,转弯半径 32 像素的颗粒在 70 高的框里绕不开。
# 现在: 对角两颗、间隔 0.35、追 1.6 秒、速度 0.7v。
def _start_homing(bt):
    T = bt.tune["homing"]
    b = bt.arena
    corners = [(b.x - 6, b.y - 6), (b.x + b.w + 6, b.y - 6), (b.x - 6, b.y + b.h + 6), (b.x + b.w + 6, b.y + b.h + 6)]
    pick = [0, 3] if bt.rng.random() < 0.5 else [1, 2]
    if T["n"] >= 4:
        pick = [0, 1, 2, 3]
    for i, ci in enumerate(pick):
        bt.schedule(i * T["gap"], "homing_t", c=corners[ci])


def _task_homing(bt, p):
    T = bt.tune["homing"]
    c = p["c"]
    a = math.atan2(bt.soul.y - c[1], bt.soul.x - c[0])
    sp = bt.v() * T["speed_k"]
    bt.add(c[0], c[1], math.cos(a) * sp, math.sin(a) * sp, home=T["home"])


# ------------------------------------------------------------------ spiral
# 原版: 框角里(离边 20)每 0.1 秒发 2 臂,共 16 拍 = 32 颗,每拍转 0.45 弧度。小框里挤满。
# 现在: 离边 14、每 0.2 秒一拍、8 拍 = 16 颗、每拍转 0.8 弧度(30 像素远处同臂前后两颗相距 15x24 像素,斜着 28 像素 > 红心直径)。
def _start_spiral(bt):
    T = bt.tune["spiral"]
    b = bt.arena
    left = bt.rng.random() < 0.5
    ex = b.x + T["inset"] if left else b.x + b.w - T["inset"]
    ey = b.y + T["inset"]
    a0 = bt.rng.random() * 6
    for i in range(bt.count(T["n"])):
        bt.schedule(i * T["gap"], "spiral_t", ex=ex, ey=ey, a0=a0, i=i)


def _task_spiral(bt, p):
    T = bt.tune["spiral"]
    sp = bt.v() * 0.8
    for arm in range(2):
        a = p["a0"] + p["i"] * T["step"] + arm * math.pi
        bt.add(p["ex"], p["ey"], math.cos(a) * sp, math.sin(a) * sp)


# ------------------------------------------------------------------ orbit
# 原版: 14 颗(缺 gap)绕红心 R=95 转、半径每秒缩 30*mult。小框里要 1.4 秒才进框。
# 现在: 12 颗、R=70、缺口至少 4 颗(12 颗里空 4 个 = 120 度)。转速、收缩速度照原版。
def _start_orbit(bt):
    T = bt.tune["orbit"]
    n = T["n"]
    gap = max(bt.diff["gap"], T["gap"])
    start = int(math.floor(bt.rng.random() * n))
    cx, cy = bt.soul.x, bt.soul.y
    a0 = bt.rng.random() * 6
    w = (1 if bt.rng.random() < 0.5 else -1) * 1.1 * bt.mult()
    R = float(T["R"])
    for i in range(n):
        if ((i - start + n) % n) < gap:
            continue
        a = a0 + i * math.pi * 2 / n
        bt.add(cx + math.cos(a) * R, cy + math.sin(a) * R, 0, 0,
               orbit={"cx": cx, "cy": cy, "a": a, "r": R, "w": w, "shrink": 30 * bt.mult()})


# ------------------------------------------------------------------ boomerang
# 原版: 5 颗(间隔 0.13)从框底往上抛,上冲约 90 像素再落回来。70 高的框里 5 条竖线上下各扫一遍,碰撞带盖满 100 宽。
# 现在: 3 颗、间隔 0.25、出生 x 离边 12。
def _start_boomerang(bt):
    T = bt.tune["boomerang"]
    for i in range(bt.count(T["n"])):
        bt.schedule(i * T["gap"], "boomerang_t")


def _task_boomerang(bt, p):
    T = bt.tune["boomerang"]
    b = bt.arena
    pl = bt.add(bt.rnd(b.x + T["margin"], b.x + b.w - T["margin"]), b.y + b.h + 8, bt.rnd(-12, 12), -bt.v() * bt.rnd(1.45, 1.65))
    pl.ay = bt.v() * 1.35


# ------------------------------------------------------------------ shrink
# 原版: 框缩到 60% x 60%。70 高的框缩到 42 高,红心只剩 26 像素的活动范围。
# 现在: 只收窄宽度(到 60%),高度不动(框的顶边底边不动,和出招框的规矩一致)。
def _start_shrink(bt):
    T = bt.tune["shrink"]
    bx, by, bw, bh = bt.arena.base
    cx = bx + bw / 2
    w = bw * T["w"]
    h = bh * T["h"]
    bt.arena.set_target(cx - w / 2, by + (bh - h) / 2, w, h)
    bt.schedule(br.BY["shrink"].dur - 0.6, "shrink_restore")
    for i in range(bt.count(3)):
        bt.schedule(0.8 + i * 1.0, "shrink_drop")


# ------------------------------------------------------------------ blueWall / orangeWall
# 第 11 轮: 和 battle_rules._wall_line 一样(随机沿框高或沿框宽扫过、随机方向、速度 0.85v、没有洞 -- 蓝墙站着不动能过、橙墙动着能过),
# 只是颗粒中心间距由 12 改成 T["step"](8)排得更密。无尽模式仍然用 battle_rules 里的 12。
def _wall_dense(bt, color, key):
    T = bt.tune[key]
    b = bt.arena
    step = T["step"]
    horizontal_move = bt.rng.random() < 0.5
    span = b.h if horizontal_move else b.w
    count = int(math.floor((span - 4) / step))
    direction = 1 if bt.rng.random() < 0.5 else -1
    sp = bt.v() * 0.85 * direction
    for i in range(count):
        c = 6 + i * step
        if horizontal_move:
            bt.add(b.x - 8 if direction > 0 else b.x + b.w + 8, b.y + c, sp, 0, color=color)
        else:
            bt.add(b.x + c, b.y - 8 if direction > 0 else b.y + b.h + 8, 0, sp, color=color)


def _start_blue_wall(bt):
    _wall_dense(bt, "blue", "blueWall")


def _start_orange_wall(bt):
    _wall_dense(bt, "orange", "orangeWall")


# ------------------------------------------------------------------ split
# 原版: 一颗大颗粒从框顶中间落到 y = 框顶 + 0.4 x 框高 处裂成 n 颗。红心正好站在那里的话,裂开的颗粒就生成在红心身上。
# 现在: 裂开点离红心不到 standoff(26)像素时,换到框顶 / 框底附近离红心最远的那个位置(框高 70,红心不管站哪总有一个 >= 26)。
def _start_split(bt):
    T = bt.tune["split"]
    b = bt.arena
    cx = b.x + b.w / 2
    cands = [b.y + b.h * 0.4, b.y + 8, b.y + b.h - 8]
    ty = cands[0]
    if math.hypot(cx - bt.soul.x, ty - bt.soul.y) < T["standoff"]:
        ty = max(cands, key=lambda y: math.hypot(cx - bt.soul.x, y - bt.soul.y))
    bt.add(cx, b.y - 10, 0, (ty - b.y + 10) / 1.0, size=2, split_at=1.2, drag=2.2)


TUNED = {
    "rain": (_start_rain, {"rain_t": _task_rain}),
    "ring": (_start_ring, {}),
    "aimed": (_start_aimed, {"aimed_t": _task_aimed}),
    "bounce": (_start_bounce, {"bounce_t": _task_bounce}),
    "fan": (_start_fan, {"fan_t": _task_fan}),
    "wall": (_start_wall, {}),
    "burst": (_start_burst, {}),
    "homing": (_start_homing, {"homing_t": _task_homing}),
    "split": (_start_split, {}),
    "spiral": (_start_spiral, {"spiral_t": _task_spiral}),
    "orbit": (_start_orbit, {}),
    "blueWall": (_start_blue_wall, {}),
    "orangeWall": (_start_orange_wall, {}),
    "boomerang": (_start_boomerang, {"boomerang_t": _task_boomerang}),
    "shrink": (_start_shrink, {}),
}


def register():
    for key, (starter, tasks) in TUNED.items():
        br.TUNED_STARTERS[key] = starter
        br.TASK_HANDLERS.update(tasks)


register()

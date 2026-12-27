# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 11 轮: 几何检查(不是机器人,几秒钟跑完)。
每一道白墙的洞、每一排雨、每一圈 ring / orbit 的缺口,都要留出比红心宽的缝: 红心直径 8 逻辑像素,缝 >= 12 逻辑像素。
缝 = 相邻两颗颗粒的判定圆之间的净空 = 中心距离 - 2 x 判定半径(判定半径见 Battle.hit_scale,约 4.03)。颗粒不能直接生成在红心身上。
蓝墙 / 橙墙不留洞(规则: 蓝墙站着不动能过、橙墙动着能过),这里只量它们的排布(中心间距 8)和一道接一道的间隔。
Run:  QT_QPA_PLATFORM=offscreen python test_level_geometry_acceptance.py
"""
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import battle_rules as br  # noqa: E402
import level_data as D  # noqa: E402
import level_director  # noqa: E402
import level_patterns  # noqa: E402,F401
import level_rules as lr  # noqa: E402

PASS = FAIL = 0
HEART = 8.0  # 红心直径(逻辑像素)
NEED = 12.0  # 缝至少这么宽
R_HIT = (br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE * D.LEVEL_TUNE["pellet_size"]) * D.LEVEL_TUNE["hit_scale"]


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


def clear(d):
    """两颗颗粒中心相距 d 时,它们的判定圆之间的净空。"""
    return d - 2 * R_HIT


def make(keys, cues, duration=15.0, seed=1, heart=None):
    d = level_director.ScriptedDirector(cues, duration)
    b = br.Battle("normal", rng=random.Random(seed), god=True, speakers=[br.Speaker(D.SPEAKER_ORIGIN)], director=d,
                  arena_box=D.wave_box(keys), diff={"dmg": 3}, max_hp=30, hp=30, speed_mult=D.LEVEL_SPEED_MULT, count_mult=1.0,
                  aim_bias=0.0, endless=False, heal_amount={"heal": 3, "healDrop": 2}, tune=D.LEVEL_TUNE)
    b.start()
    if heart is not None:
        b.soul.x, b.soul.y = heart
    return b


check("红心直径 8、判定半径 %.2f 逻辑像素(缝 >= 12 = 中心距离 >= %.2f)" % (R_HIT, 12 + 2 * R_HIT), abs(2 * D.LEVEL_TUNE["heart_half"] - HEART) < 1e-9)

# ---------------------------------------------------------------- 白墙: 洞
worst = 1e9
orient = set()
for sd in range(1, 61):
    b = make(["wall"], [(0.0, "wall")], seed=sd)
    b.step(1 / 60.0)
    ps = [p for p in b.pellets if p.color == "white"]
    horiz = len({round(p.y, 1) for p in ps}) > 1
    orient.add(horiz)
    axis = sorted((p.y if horiz else p.x) for p in ps)
    lo, hi = (b.arena.y, b.arena.y + b.arena.h) if horiz else (b.arena.x, b.arena.x + b.arena.w)
    pts = [lo - 0] + axis + [hi]
    gaps = [clear(pts[i + 1] - pts[i]) for i in range(1, len(pts) - 2)]  # 颗粒之间的缝(不含框边)
    worst = min(worst, max(gaps))
check("每一道白墙(60 个种子,沿框高 / 沿框宽两种方向都出现)的洞净空 >= 12(最窄的洞 %.1f)" % worst, worst >= NEED and orient == {True, False}, worst)

# ---------------------------------------------------------------- 蓝 / 橙墙: 排布 + 一道接一道
for key, color in (("blueWall", "blue"), ("orangeWall", "orange")):
    steps = set()
    for sd in range(1, 41):
        b = make([key], [(0.0, key)], seed=sd)
        b.step(1 / 60.0)
        ps = [p for p in b.pellets if p.color == color]
        horiz = len({round(p.y, 1) for p in ps}) > 1
        axis = sorted((p.y if horiz else p.x) for p in ps)
        steps.update(round(b_ - a, 3) for a, b_ in zip(axis, axis[1:]))
    check("%s: 颗粒中心间距 %s(旧 12)" % (key, sorted(steps)), steps == {float(D.LEVEL_TUNE[key]["step"])})
check("蓝 / 橙墙一道接一道: 连放间隔 WALL_STEP = %.1f 秒(旧: 2.6 秒)" % D.WALL_STEP, D.WALL_STEP == 0.8)
cues = lr.layout_cues(["blueWall"], 2)
ts = [c[0] for c in cues]
check("第 2 关(只有蓝): 蓝墙连续 %d 道,每道隔 0.8 秒" % len(ts), len(ts) == D.repeats(2, "blueWall") == 6 and all(abs((b_ - a) - 0.8) < 1e-6 for a, b_ in zip(ts, ts[1:])))
cues = lr.layout_cues(["blueWall", "orangeWall"], 3)
seq = [c[1] for c in cues]
check("第 3 关: 蓝橙交替连续来(蓝橙蓝橙……)共 %d 道、每道隔 0.8 秒、15 秒内放完" % len(seq),
      seq == ["blueWall", "orangeWall"] * 8 and all(abs((b_[0] - a[0]) - 0.8) < 1e-6 for a, b_ in zip(cues, cues[1:])) and lr.wave_end(cues) <= D.WAVE_MAX)

# ---------------------------------------------------------------- 雨: 同一排
worst = 1e9
rows = 0
for sd in range(1, 21):
    for box in (["rain"], ["rain", "wall"]):  # 默认框 100 宽 / 和白墙同波(160 宽)
        cues = lr.layout_cues(["rain"], 3)
        b = make(box, cues, seed=sd)
        t = 0.0
        while b.running and t < 14:
            b.step(1 / 60.0)
            t += 1 / 60.0
            live = [p for p in b.pellets if b.arena.y - 4 <= p.y <= b.arena.y + b.arena.h + 4 and b.arena.x - 4 <= p.x <= b.arena.x + b.arena.w + 4]
            for i in range(len(live)):
                for j in range(i + 1, len(live)):
                    if abs(live[i].y - live[j].y) < NEED:
                        rows += 1
                        worst = min(worst, clear(abs(live[i].x - live[j].x)))
check("每一排雨(同一行 12 像素内的两颗,第 3 关 8 连放 x 20 个种子 x 两种框宽,共 %d 对)的横向缝 >= 12(最窄 %.1f)" % (rows, worst), rows > 0 and worst >= NEED, worst)

# ---------------------------------------------------------------- 雨: 不是几条固定车道(第 12 轮)、没有一条竖线从头到尾都安全
def rain_wave(seed, heart_x=None, level=1, hp=100000):
    """第 level 关第一阶段那种雨(连放)打满一波; heart_x 不为 None = 红心站着不动在这个 x(不无敌、血很多,数被打中几次)。"""
    cues = lr.layout_cues(["rain"], level)
    d = level_director.ScriptedDirector(cues, D.WAVE_MAX)
    b = br.Battle("normal", rng=random.Random(seed), god=heart_x is None, speakers=[br.Speaker(D.SPEAKER_ORIGIN)], director=d,
                  arena_box=D.wave_box(["rain"]), diff={"dmg": 3}, max_hp=hp, hp=hp, speed_mult=D.LEVEL_SPEED_MULT, count_mult=1.0,
                  aim_bias=0.0, endless=False, heal_amount={"heal": 3, "healDrop": 2}, tune=D.LEVEL_TUNE)
    b.start()
    if heart_x is not None:
        b.soul.x = heart_x
        b.invuln = 0.0
    xs = []
    seen = []
    t = 0.0
    while b.running and t < D.WAVE_MAX:
        if heart_x is not None:
            b.soul.x = heart_x  # 站着不动
        b.step(1 / 60.0)
        t += 1 / 60.0
        for q in b.pellets:
            if not any(q is s for s in seen[-80:]):
                seen.append(q)
                xs.append(q.x)
    return b, xs


b0, xs0 = rain_wave(1)
ax = [b0.arena.x + 6, b0.arena.x + b0.arena.w - 6]
buckets = {round(x / 2.0) for x in xs0}
check("雨的横向位置是连续随机的: %d 颗落在 %d 个不同的 2 像素格里(固定车道只会有几条线)" % (len(xs0), len(buckets)), len(xs0) >= 90 and len(buckets) >= 25, (len(xs0), len(buckets)))
hx0 = b0.arena.x + b0.arena.w / 2.0
walls = {}
for hx in [ax[0] + i * (ax[1] - ax[0]) / 14.0 for i in range(15)]:
    tot = 0
    for sd in (1, 2, 3):
        bb, _ = rain_wave(sd, heart_x=hx)
        tot += bb.hit_count
    walls[round(hx)] = tot
check("一波雨(第 1 关第一阶段 5 连放 x 3 个种子)里站着不动: 框里 15 个横向位置每个都会被打到(没有从头到尾都安全的竖线) %s" % walls, all(v >= 1 for v in walls.values()), walls)
aimed = 0
tot = 0
for sd in range(1, 21):
    bb_x = b0.arena.x + 30.0
    bb = make(["rain"], [(0.0, "rain")], seed=sd, heart=(bb_x, b0.arena.y + 40.0))
    t_ = 0.0
    xs = []
    seen = []
    while bb.running and t_ < 2.0:
        bb.soul.x = bb_x
        bb.step(1 / 60.0)
        t_ += 1 / 60.0
        for q in bb.pellets:
            if not any(q is s for s in seen[-80:]):
                seen.append(q)
                xs.append(q.x)
    tot += len(xs)
    aimed += sum(1 for x in xs if abs(x - bb_x) <= 5.0)
check("每 4~5 颗里有一颗对准红心当时的横向位置(抖动 <= 3,量 5 像素以内): 20 个种子里 %d / %d 颗 = %.0f%%(没对准时随机撞上的约 10%%)" % (aimed, tot, 100.0 * aimed / max(1, tot)), 0.15 <= aimed / float(tot) <= 0.50, aimed / float(tot))

# ---------------------------------------------------------------- ring / orbit 的缺口
def ring_gaps(key, seed):
    b = make([key], [(0.0, key)], seed=seed, heart=(160.0, 38.0))
    b.step(1 / 60.0)
    cx, cy = b.soul.x, b.soul.y
    ps = [p for p in b.pellets]
    angs = sorted(math.atan2(p.y - cy, p.x - cx) % (2 * math.pi) for p in ps)
    rad = sum(math.hypot(p.x - cx, p.y - cy) for p in ps) / len(ps)
    seg = [(angs[(i + 1) % len(angs)] - angs[i]) % (2 * math.pi) for i in range(len(angs))]
    chord = [2 * rad * math.sin(a / 2.0) if a < math.pi else 2 * rad for a in seg]
    return [clear(c) for c in chord], len(ps), rad


for key in ("ring", "orbit"):
    gaps_all, n_set, rads = [], set(), []
    for sd in range(1, 31):
        g, n, rad = ring_gaps(key, sd)
        gaps_all.append(g)
        n_set.add(n)
        rads.append(rad)
    hole = min(max(g) for g in gaps_all)
    ordinary = min(min(g) for g in gaps_all)
    check("%s: 缺口(洞)净空 >= 12(最小 %.1f,半径约 %.0f),相邻两颗之间也 >= 12(最小 %.1f);每圈 %s 颗" % (key, hole, sum(rads) / len(rads), ordinary, sorted(n_set)),
          hole >= NEED and ordinary >= NEED, (hole, ordinary))

# ---------------------------------------------------------------- 颗粒不能直接生成在红心身上
def hearts_for(box):
    """红心可能站的位置: 框的中心、四个角(贴着边,红心半宽 4)、四条边的中点。"""
    x, y, w, h = box
    m = 4.0
    xs = (x + m, x + w / 2.0, x + w - m)
    ys = (y + m, y + h / 2.0, y + h - m)
    return [(a, b_) for a in xs for b_ in ys]


minimum = 1e9
where = None
for key in br.BY:
    for sd in range(1, 7):
        for hp in hearts_for(D.wave_box([key])):
            n_made = []
            b = make([key], [(0.0, key)], seed=sd, heart=hp)
            orig = b.add

            def add(x, y, vx, vy, _b=b, _o=orig, _hp=hp, **extra):
                p = _o(x, y, vx, vy, **extra)
                d = math.hypot(x - _hp[0], y - _hp[1])  # 红心站的位置(每帧开头摆好;Battle.step 里它自己会被推着走一点,不算)
                n_made.append(d)
                return p

            b.add = add
            t = 0.0
            while b.running and t < 4.0:
                b.soul.x, b.soul.y = hp  # 红心不动(躲不躲是别的检查的事,这里只看出生点)
                b.step(1 / 60.0)
                t += 1 / 60.0
            if n_made and min(n_made) < minimum:
                minimum, where = min(n_made), (key, sd, hp)
check("所有 17 种招式的颗粒出生点离红心 >= 12(框里 9 个红心位置 x 6 个种子,最近 %.1f,出现在 %s)" % (minimum, where), minimum >= NEED, (minimum, where))

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

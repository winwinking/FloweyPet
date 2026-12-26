# -*- coding: utf-8 -*-
"""关卡模式"每波弹幕都留了能躲的空隙"的自动检查(纯逻辑,不开 Qt)。

  python tools/check_levels.py                 # 第 1 关 × 三个阶段 × 难度系数 0.7/1.0/1.3 × 5 个 seed(几十秒)
  python tools/check_levels.py --level 2 --seeds 10
  python tools/check_levels.py --all --seeds 8 # 三关全测(慢,手动跑)

三层检查(第 4 层 = 第 3 关第二阶段固定连招,见下):
 (a) 静态几何: 不依赖红心位置的花样(wall 的洞、ring 的缺口、shrink 缩到的最小框……)用 Battle 的几何参数算最小净空,
     低于下限就报。
 (b) 动态可达性: "规划机器人"在真实 Battle 里打:每 1/hz 秒把当前这一波复制一份往后推 horizon 秒(rng 一并拷贝,
     所以会瞄准红心的花样也被模拟),在上面对红心做束搜索,走最优路线的第一步。机器人只用键盘速度
     (KEY_SPEED=140,比鼠标的 210 保守),新决定的动作 0.15 秒后才生效(反应延迟)。
     通过标准: N 个 seed 里 >=95% 的波 0 次受伤,100% 的波 <=1 次受伤。
 (d) 第 3 关第二阶段固定连招逐回合(随机数固定,打一遍就够): k=1.0 时 0 次受伤、k=1.3 时 <=1 次,并报最小净空。
 (c) 出生点:颗粒生成那一瞬间离红心太近(< 命中半径 + 12)的次数;第 1 关第一阶段 aimed 的偏移是否真的打不中站着不动的红心。
"""
import argparse
import copy
import math
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import battle_rules as br  # noqa: E402
import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402

KS = (0.7, 1.0, 1.3)
REACTION_S = 0.15
SPAWN_MARGIN = 12.0
MIN_CORRIDOR = 16.0  # 红心中心要从两排颗粒之间钻过去,中心能走的宽度至少这么宽
ACTIONS = [(kx, ky) for kx in (-1, 0, 1) for ky in (-1, 0, 1)]


# ------------------------------------------------------------------ 造一波
def make_wave(level, phase, round_no, k, seed, extra=None):
    """返回 (LevelState, WavePlan, Battle(god=False, 还没 start))。k 用 k_override 强行指定。"""
    st = lr.LevelState(level, seed=seed + 5000)
    st.jump_to(phase, round_no)
    st.k_override = k
    for key, val in (extra or {}).items():
        setattr(st, key, val)
    plan = st.plan_wave(random.Random(seed))
    return st, plan, lr.make_battle(plan, random.Random(seed))


# ------------------------------------------------------------------ (a) 静态几何
def static_report(plan, box=None):
    """按这一波用到的花样,算几个不依赖红心位置的最小净空。返回 {指标名: (数值, 下限)}。"""
    m = {}
    kinds = set(c[1] for c in plan.cues)
    bx, by, bw, bh = box if box is not None else plan.arena_box  # 这一波的框形状(level_data.wave_box)
    hit_r = br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE
    if "wall" in kinds:
        # 一排间隔 12 的颗粒,缺 3 颗:两侧最近的颗粒中心相距 4*12=48,红心中心要离它们各 hit_r
        m["wall 洞的净宽"] = (4 * 12 - 2 * hit_r, MIN_CORRIDOR)
    if "ring" in kinds:
        gap = br.DIFF["normal"]["gap"]
        # 红心在圈心,圈以 sp 往里缩;红心以 KEY_SPEED 往缺口走,碰头时圈的半径 R,缺口两侧颗粒的弦长
        sp = br.BASE_V * plan.speed * 0.5
        R0 = 150.0
        t = R0 / (br.KEY_SPEED + sp)
        R = R0 - sp * t
        span = (gap + 1) * 2 * math.pi / 16
        m["ring 缺口弦长(红心走到缺口时)"] = (2 * R * math.sin(span / 2) - 2 * hit_r, MIN_CORRIDOR)
    if "shrink" in kinds:
        m["shrink 最小框的短边"] = (min(bw, bh) * 0.6, 3 * 16.0)
    if "orbit" in kinds:
        gap = br.DIFF["normal"]["gap"]
        span = (gap + 1) * 2 * math.pi / 14
        m["orbit 缺口弦长(半径 95 时)"] = (2 * 95 * math.sin(span / 2) - 2 * hit_r, MIN_CORRIDOR)
    if "soul" in kinds:
        h = br.JUMP_V ** 2 / (2.0 * br.GRAVITY)
        m["soul 跳起最高点(要 > 贴地颗粒两层 9+8)"] = (h, 17.0)
    return m


# ------------------------------------------------------------------ (b) 规划机器人
# 做法:每 1/hz 秒 (1) 把当前这一波复制一份,红心停在原地往后推 horizon 秒,记下每一帧颗粒在哪(rng 一起复制,
# 所以还没出现的颗粒也在里面;会瞄红心的花样按红心现在的位置算,下一次决策再修正);
# (2) 在这份"未来"上对红心做束搜索:每一步 8 方向 + 站着(蓝心时 左/停/右 x 跳不跳),按
# (被打中次数, 贴得太近的累计量, 离框中心距离) 排序,同一小格只留最好的一个;
# (3) 取最优路线的第一步。新决定的动作 0.15 秒后才生效(反应延迟),这之前红心照旧执行已经排上的动作。
HIT_PAD = 0.6  # 搜索里把颗粒当得稍大一点(逻辑像素),抵消帧间离散
NEAR = 9.0  # 净空小于它就记"贴得太近"
BEAM = 32
CELL = 4.0  # 同一格里只留一个状态
FINE_STEPS = 6  # 前这么多步按决策步长,之后步长翻倍(远处不用那么细)
HASH = 24.0  # 颗粒空间哈希的格子
FRAME = 1.0 / 30.0  # 预测用的帧长
_DIAG = 1.0 / math.sqrt(2.0)


def _set_inp(b, kx, ky):
    b.inp.left, b.inp.right, b.inp.up, b.inp.down = kx < 0, kx > 0, ky < 0, ky > 0


def _forecast(b, frames):
    """从 b 现在起每 FRAME 秒一帧,返回 ([(框, {格子: [(x, y, 判定半径, 颜色)]})], 停顿突袭)。
    停顿突袭(wait 不为 None)的颗粒放出那一刻才瞄准红心,不能按"红心停着不动"推,单独记成
    {放出的帧号: [(x, y, 判定半径, 速度, 放出时刻)]},由搜索里每条路线按自己那一刻的位置算弹道。"""
    c = copy.deepcopy(b)
    c.god = True  # 只看颗粒怎么走
    c.inp.clear()
    c.soul.tx, c.soul.ty = c.soul.x, c.soul.y
    out = []
    bursts = {}
    waiting = set()

    def note(now):
        for p in c.pellets:
            if p.wait is not None and id(p) not in waiting:
                waiting.add(id(p))
                keep.append(p)  # 留着引用,id 才不会被复用
                at = now + p.wait
                frame = max(0, int(math.ceil(at / FRAME - 1e-9)) - 1)
                r = br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE * p.size
                bursts.setdefault(frame, []).append((p.x, p.y, r, c.v() * 1.9, at))

    keep = []
    note(0.0)
    for i_frame in range(frames):
        c.step(FRAME)
        note((i_frame + 1) * FRAME)
        box = c.arena.rect()
        grid = {}
        bx, by, bw, bh = box
        for p in c.pellets:
            if id(p) in waiting or p.color == "green" or not (bx < p.x < bx + bw and by < p.y < by + bh):
                continue
            r = br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE * p.size
            key = (int(p.x // HASH), int(p.y // HASH))
            item = (p.x, p.y, r, p.color)
            for i in (-1, 0, 1):  # 登记到周围 9 格,查的时候只看红心所在那一格
                for j in (-1, 0, 1):
                    grid.setdefault((key[0] + i, key[1] + j), []).append(item)
        out.append((box, grid))
    return out, bursts


def _advance(state, action, frame, dt):
    """红心按 action 走 dt 秒。state = (x, y, vy, ground, blue_t)。和 battle_rules.Soul.step 的键盘分支一致。"""
    x, y, vy, ground, blue = state
    bx, by, bw, bh = frame[0]
    kx, ky = action
    if blue > 0:
        blue -= dt
        x += kx * br.KEY_SPEED * dt
        if ky < 0 and ground:  # 蓝心: ky=-1 表示跳
            vy, ground = -br.JUMP_V, False
        vy += br.GRAVITY * dt
        y += vy * dt
        floor = by + bh - br.HEART_HALF_H
        if y >= floor:
            y, vy, ground = floor, 0.0, True
        if y <= by + br.HEART_HALF_H:
            y, vy = by + br.HEART_HALF_H, max(0.0, vy)
    elif kx or ky:
        k = br.KEY_SPEED * dt * (_DIAG if kx and ky else 1.0)
        x += kx * k
        y += ky * k
    x = min(max(x, bx + br.HEART_HALF_W), bx + bw - br.HEART_HALF_W)
    y = min(max(y, by + br.HEART_HALF_H), by + bh - br.HEART_HALF_H)
    return (x, y, vy, ground, blue)


def _touch(x, y, moving, frame):
    """这一帧在 (x, y):返回 (会不会被打中, 贴得多近的量)。"""
    hit = False
    near = 0.0
    for px, py, r, color in frame[1].get((int(x // HASH), int(y // HASH)), ()):
        dx = px - x
        dy = py - y
        lim = r + NEAR
        if dx >= lim or dx <= -lim or dy >= lim or dy <= -lim:
            continue
        if (color == "blue" and not moving) or (color == "orange" and moving):
            continue
        d = math.sqrt(dx * dx + dy * dy) - r
        if d < HIT_PAD:
            hit = True
        elif d < NEAR:
            near += NEAR - d
    return hit, near


def _burst_touch(x, y, aims, bursts, i, box):
    """第 i 帧,已经放出的突袭颗粒(按放出时红心的位置 aims 算弹道)打不打得到 (x, y)。"""
    hit = False
    near = 0.0
    bx, by, bw, bh = box
    now = (i + 1) * FRAME
    for frame, ax, ay in aims:
        for px, py, r, sp, at in bursts[frame]:
            d0 = math.hypot(ax - px, ay - py) or 1.0
            for t in (now - FRAME / 2.0, now):  # 突袭颗粒很快(一帧走好几像素),半帧也查一次
                run = sp * max(0.0, t - at)
                qx = px + (ax - px) / d0 * run
                qy = py + (ay - py) / d0 * run
                if not (bx < qx < bx + bw and by < qy < by + bh):
                    continue
                d = math.hypot(qx - x, qy - y) - r
                if d < HIT_PAD + 0.9:
                    hit = True
                elif d < NEAR:
                    near += (NEAR - d) / 2.0
    return hit, near


def _walk(state, action, future, f0, n, aims=()):
    """按 action 走 n 帧(从第 f0 帧起)。返回 (新状态, 这几帧里被打中没有, 贴近量, 突袭瞄准点)。"""
    frames, bursts = future
    hit = False
    near = 0.0
    for i in range(f0, min(f0 + n, len(frames))):
        nxt = _advance(state, action, frames[i], FRAME)
        # 和引擎一致(battle_rules.Soul._update_moving):键盘按着方向键 = 在动,松开立刻不动;蓝心模式(重力)没按键时在空中也算动
        moving = bool(action[0]) if nxt[4] > 0 else bool(action[0] or action[1])
        if nxt[4] > 0 and not nxt[3]:
            moving = True
        state = nxt
        h, m = _touch(state[0], state[1], moving, frames[i])
        hit = hit or h
        near += m
        if i in bursts:
            aims = aims + ((i, state[0], state[1]),)
        if aims:
            h, m = _burst_touch(state[0], state[1], aims, bursts, i, frames[i][0])
            hit = hit or h
            near += m
    return state, hit, near, aims


def _plan(b, queued, step_frames, delay_frames, horizon):
    """queued: 反应延迟里已经排上的动作(每帧一个,长 delay_frames)。返回下一步的动作。"""
    future = _forecast(b, delay_frames + int(round(horizon / FRAME)))
    frames = future[0]
    s = b.soul
    state = (s.x, s.y, s.vy, s.ground, s.blue_t)
    aims = ()
    for i, a in enumerate(queued):
        state, _, _, aims = _walk(state, a, future, i, 1, aims)
    cx, cy = 160.0, b.arena.y + b.arena.h / 2.0
    # 捷径:站着不动、整个视野里都没有东西靠近,而且离中心不远 -> 就站着
    if state[4] <= 0 and math.hypot(state[0] - cx, state[1] - cy) < 30.0:
        _, hit, near, _ = _walk(state, (0, 0), future, delay_frames, len(frames), aims)
        if not hit and near == 0.0 and not future[1]:
            return (0, 0)
    beam = [(0, 0.0, 0.0, state, None, aims)]  # (打中次数, 贴近量, 离中心, 状态, 第一步动作, 突袭瞄准点)
    f = delay_frames
    depth = 0
    while f < len(frames):
        n = step_frames if depth < FINE_STEPS else step_frames * 2
        depth += 1
        best = {}
        for hits, near, _, st, first, aimed in beam:
            acts = [(k, j) for k in (-1, 0, 1) for j in (0, -1)] if st[4] > 0 else ACTIONS
            for a in acts:
                nxt, h, m, after = _walk(st, a, future, f, n, aimed)
                item = (hits + (1 if h else 0), near + m, math.hypot(nxt[0] - cx, nxt[1] - cy), nxt, first or a, after)
                key = (int(nxt[0] // CELL), int(nxt[1] // CELL), int(nxt[2] // 40), first is None and a,
                       tuple((int(ax // 10), int(ay // 10)) for _, ax, ay in after))
                old = best.get(key)
                if old is None or item[:3] < old[:3]:
                    best[key] = item
        beam = sorted(best.values(), key=lambda t: (t[0], t[1] + t[2] * 0.02))[:BEAM * 4 if future[1] else BEAM]  # 有待放出的突袭时多留几条路线(放出前大家代价一样)
        f += n
    return beam[0][4] if beam and beam[0][4] is not None else (0, 0)


def _clearance(b):
    """红心离"此刻碰上就扣血"的颗粒最近还有多远(扣掉判定半径;蓝/橙颗粒按此刻动没动算)。"""
    best = 1e9
    bx, by, bw, bh = b.arena.rect()
    for p in b.pellets:
        if p.wait is not None or p.color == "green" or not (bx < p.x < bx + bw and by < p.y < by + bh):
            continue
        if (p.color == "blue" and not b.soul.moving) or (p.color == "orange" and b.soul.moving):
            continue
        d = math.hypot(p.x - b.soul.x, p.y - b.soul.y) - (br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE * p.size)
        best = min(best, d)
    return best


def run_bot(battle, hz=10, horizon=1.5, limit=30.0):
    """让规划机器人打一整波(直到 wave_end / 死亡)。返回 dict(hits, spawn_close, el, ended)。"""
    b = battle
    b.start()
    step_frames = max(1, int(round(1.0 / hz / FRAME)))
    delay_frames = int(math.ceil(REACTION_S / FRAME - 1e-9))
    queued = [(0, 0)] * delay_frames  # 接下来 delay_frames 帧要执行的动作
    spawn_close = 0
    seen_spawn = 0
    ended = False
    tick = 0
    min_clear = 1e9
    while b.running and b.el < limit:
        if tick % step_frames == 0:
            a = _plan(b, queued, step_frames, delay_frames, horizon)
            queued += [a] * step_frames
        a = queued.pop(0)
        tick += 1
        _set_inp(b, a[0], 0 if b.soul.blue_t > 0 else a[1])
        if b.soul.blue_t > 0 and a[1] < 0:
            b.press_jump()
        evs = b.step(FRAME)
        min_clear = min(min_clear, _clearance(b))
        # (c) 出生点
        if b.spawn_count != seen_spawn:
            seen_spawn = b.spawn_count
            for p in b.pellets:
                if p.age <= 2 * br.SUBSTEP + 1e-9 and p.wait is None and p.color != "green":
                    d = math.hypot(p.x - b.soul.x, p.y - b.soul.y)
                    if d < br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE * p.size + SPAWN_MARGIN:
                        spawn_close += 1
        if any(e.kind == "wave_end" for e in evs):
            ended = True
    return {"hits": b.hit_count, "spawn_close": spawn_close, "el": b.el, "ended": ended, "min_clear": min_clear}


# ------------------------------------------------------------------ (c) 静止红心 vs aimed 偏移
def static_soul_hits(level, phase, round_no, seed, points):
    """红心站着不动(在 points 里的每个位置各打一遍这一波),返回每个位置被打中的次数。"""
    out = []
    for (x, y) in points:
        st, plan, b = make_wave(level, phase, round_no, 1.0, seed)
        b.start()
        b.soul.x = b.soul.tx = float(x)
        b.soul.y = b.soul.ty = float(y)
        while b.running and b.el < plan.duration + 0.5:
            b.step(1.0 / 60.0)
        out.append(b.hit_count)
    return out


# ------------------------------------------------------------------ 批量
def check_cell(level, phase, round_no, k, seeds, hz=10, horizon=1.5):
    res = []
    for sd in range(1, seeds + 1):
        st, plan, b = make_wave(level, phase, round_no, k, sd)
        r = run_bot(b, hz=hz, horizon=horizon)
        r["kinds"] = list(plan.kinds)
        r["static"] = static_report(plan)
        res.append(r)
    return res


def summarize(results):
    n = len(results)
    zero = sum(1 for r in results if r["hits"] == 0)
    le1 = sum(1 for r in results if r["hits"] <= 1)
    spawn = sum(r["spawn_close"] for r in results)
    return {"n": n, "zero": zero, "le1": le1, "spawn_close": spawn, "max_hits": max(r["hits"] for r in results)}


def passes(summary):
    return summary["zero"] >= 0.95 * summary["n"] and summary["le1"] == summary["n"]


# ------------------------------------------------------------------ (d) 第 3 关固定连招
COMBO_LIMITS = ((1.0, 0), (1.3, 1))  # (k, 最多受伤几次)


def check_combo(round_no, k):
    st, plan, b = make_wave(3, 2, round_no, k, 1)
    r = run_bot(b)
    r["kinds"] = list(plan.kinds)
    return r


# ------------------------------------------------------------------ 格子 / 多进程
# 一个"格子" = ("cell", 关, 阶段, 回合, k) 或 ("combo", 回合, k)。每个格子自己从固定 seed 排波、打波,不依赖别的格子,
# 也不用全局随机数,所以丢给多个进程算、再按原来的顺序拼起来,结果和单进程逐字一样。
def iter_cells(levels):
    for lvl in levels:
        spec = D.LEVELS[lvl]
        for phase in (1, 2, 3):
            if lvl == 3 and phase == 2:
                continue  # 固定连招,单独逐回合查
            if phase == 1:
                rounds = list(range(1, spec.p1_rounds + 1))  # 第一阶段每个回合都是固定花样,逐个查
            else:
                rounds = [1] if phase == 3 else [1, 3]
            for rnd in rounds:
                for k in D.k_grid(phase):  # 按阶段取真实能到的范围(第一阶段到 1.3、第二阶段到 1.2、第三阶段到 1.0)
                    yield ("cell", lvl, phase, rnd, k)
    if 3 in levels:
        for rnd in range(1, len(D.L3_COMBO) + 1):
            for k, limit in COMBO_LIMITS:
                yield ("combo", rnd, k)


def cell_kinds(cell, seeds):
    """这个格子的各个 seed 排出来的波里出现过哪些招式(只排波、不打,很快)。"""
    if cell[0] == "combo":
        return {k for _, k in D.L3_COMBO[cell[1] - 1]}
    _, lvl, phase, rnd, k = cell
    out = set()
    for sd in range(1, seeds + 1):
        out.update(make_wave(lvl, phase, rnd, k, sd)[1].kinds)
    return out


def eval_cell(job):
    """(cell, seeds, hz, horizon) -> 这个格子的结果(可以 pickle,多进程用)。"""
    cell, seeds, hz, horizon = job
    if cell[0] == "combo":
        _, rnd, k = cell
        limit = dict(COMBO_LIMITS)[k]
        r = check_combo(rnd, k)
        return {"cell": cell, "hits": r["hits"], "ended": r["ended"], "min_clear": r["min_clear"], "kinds": r["kinds"], "limit": limit}
    _, lvl, phase, rnd, k = cell
    res = check_cell(lvl, phase, rnd, k, seeds, hz, horizon)
    s = summarize(res)
    worst = None
    for r in res:
        for name, (val, lo) in r["static"].items():
            if worst is None or val - lo < worst[1] - worst[2]:
                worst = (name, val, lo)
    return {"cell": cell, "summary": s, "ok": passes(s), "worst": worst,
            "hurt": [(sd, r["hits"], list(r["kinds"])) for sd, r in enumerate(res, 1) if r["hits"]]}


def default_jobs():
    return max(1, (os.cpu_count() or 2) // 2)


def evaluate(cells, seeds, hz=10, horizon=1.5, jobs=1):
    """按 cells 的顺序返回每个格子的结果;jobs > 1 时用多个进程同时算(Pool.imap 保持顺序)。"""
    work = [(c, seeds, hz, horizon) for c in cells]
    if jobs <= 1 or len(work) <= 1:
        for w in work:
            yield eval_cell(w)
        return
    import multiprocessing

    with multiprocessing.Pool(min(jobs, len(work))) as pool:
        for r in pool.imap(eval_cell, work):
            yield r


HEAD = "%-5s %-6s %-5s %-4s %-8s %-8s %-6s %-5s  %s" % ("关", "阶段", "回合", "k", "0 次受伤", "<=1 次", "出生近", "通过", "静态净空最小项")
COMBO_HEAD = ["第 3 关第二阶段固定连招:", "%-5s %-4s %-6s %-9s %-5s  %s" % ("回合", "k", "受伤", "最小净空", "通过", "花样")]


def format_row(r):
    """一个格子的结果 -> 要打印的行(列表)。同一个结果永远打印出同样的文字。"""
    if r["cell"][0] == "combo":
        _, rnd, k = r["cell"]
        ok = r["hits"] <= r["limit"] and r["ended"]
        clear = "-" if r["min_clear"] > 1e8 else "%.1f" % r["min_clear"]
        return ["%-5d %-4.1f %-6d %-9s %-5s  %s" % (rnd, k, r["hits"], clear, "OK" if ok else "FAIL", "+".join(r["kinds"]))]
    _, lvl, phase, rnd, k = r["cell"]
    s = r["summary"]
    worst = r["worst"]
    lines = ["%-5d %-6d %-5d %-4.1f %-8s %-8s %-6d %-5s  %s" % (
        lvl, phase, rnd, k, "%d/%d" % (s["zero"], s["n"]), "%d/%d" % (s["le1"], s["n"]), s["spawn_close"],
        "OK" if r["ok"] else "FAIL", "%s %.1f(下限 %.1f)" % worst if worst else "-")]
    if not r["ok"]:
        lines += ["      seed %d 受伤 %d 次: %s" % (sd, h, "+".join(kinds)) for sd, h, kinds in r["hurt"]]
    return lines


def cell_ok(r):
    if r["cell"][0] == "combo":
        return r["hits"] <= r["limit"] and r["ended"]
    return r["ok"]


def report_combo(jobs=1):
    """打印逐回合的表,返回不通过的行数。"""
    for line in COMBO_HEAD:
        print(line)
    bad = 0
    cells = [c for c in iter_cells([3]) if c[0] == "combo"]
    for r in evaluate(cells, 1, jobs=jobs):
        bad += 0 if cell_ok(r) else 1
        for line in format_row(r):
            print(line, flush=True)
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description="关卡弹幕可躲性检查")
    ap.add_argument("--level", type=int, default=1, choices=[1, 2, 3])
    ap.add_argument("--all", action="store_true", help="三关全测")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--hz", type=float, default=10.0)
    ap.add_argument("--horizon", type=float, default=1.5, help="机器人每次决策往前看多少秒(ring 这种要提前很久走位)")
    ap.add_argument("--jobs", type=int, default=None, help="同时用几个进程(默认 = CPU 核数的一半,至少 1);结果和单进程逐字一样")
    ap.add_argument("--only-kinds", default=None, help="只测排出来的波里含这些招式(逗号分隔)的格子,别的格子跳过(连招 8 回合不受这个过滤影响)")
    args = ap.parse_args(argv)
    jobs = args.jobs if args.jobs is not None else default_jobs()
    levels = (1, 2, 3) if args.all else (args.level,)
    cells = list(iter_cells(levels))
    skipped = 0
    if args.only_kinds:
        want = {s.strip() for s in args.only_kinds.split(",") if s.strip()}
        keep = []
        for c in cells:
            if c[0] == "combo" or cell_kinds(c, args.seeds) & want:
                keep.append(c)
            else:
                skipped += 1
        cells = keep
    bad = 0
    t0 = time.time()
    print(HEAD)
    printed_combo_head = False
    for r in evaluate(cells, args.seeds, args.hz, args.horizon, jobs):
        if r["cell"][0] == "combo" and not printed_combo_head:
            for line in COMBO_HEAD:
                print(line)
            printed_combo_head = True
        bad += 0 if cell_ok(r) else 1
        for line in format_row(r):
            print(line, flush=True)
    print("用时 %.1f 秒,%d 组不通过%s" % (time.time() - t0, bad, ",%d 格按 --only-kinds 跳过(沿用上一轮结果)" % skipped if skipped else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # 重定向到文件时 Windows 默认用 GBK 写,统一成 UTF-8
    except (AttributeError, ValueError):
        pass
    sys.exit(main())

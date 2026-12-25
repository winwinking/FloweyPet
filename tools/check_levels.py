# -*- coding: utf-8 -*-
"""关卡模式"每波弹幕都留了能躲的空隙"的自动检查(纯逻辑,不开 Qt)。

  python tools/check_levels.py                 # 第 1 关 × 三个阶段 × 难度系数 0.7/1.0/1.3 × 5 个 seed(几十秒)
  python tools/check_levels.py --level 2 --seeds 10
  python tools/check_levels.py --all --seeds 8 # 三关全测(慢,手动跑)

三层检查(第 3 轮再加第 4 层:第 3 关第二阶段固定连招逐时刻最小净空)。
已知局限:机器人是贪心的(只往前看 1.2 秒),ring/orbit 要提前走到"两排颗粒之间"的窄缝里,
ring 和别的花样叠在一起时它躲不干净,这时是机器人弱还是真的太难,要真人试。:
 (a) 静态几何:不依赖红心位置的花样(wall 的洞、ring 的缺口、shrink 缩到的最小框……)用 Battle 的几何参数算最小净空,
     低于下限就报。
 (b) 动态可达性:"规划机器人"在真实 Battle 里打:每 1/hz 秒对 9 个动作(8 方向 + 站着;蓝心时再加跳)各自
     copy.deepcopy(battle) 往前滚一小段(rng 一并拷贝,所以会瞄准红心的花样也被正确模拟),选"不被打中 /
     离颗粒最远"的动作。机器人只用键盘速度(KEY_SPEED=140,比鼠标的 210 保守),并且有 0.15 秒反应延迟
     (滚的时候前 0.15 秒还在做上一个动作)。通过标准:N 个 seed 里 >=95% 的波 0 次受伤,100% 的波 <=1 次受伤。
 (c) 出生点:颗粒生成那一瞬间离红心太近(< 命中半径 + 12)的次数;第 1 关第一阶段 aimed 的偏移是否真的打不中站着不动的红心。
"""
import argparse
import copy
import math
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
def static_report(plan, box=D.ARENA_BOX):
    """按这一波用到的花样,算几个不依赖红心位置的最小净空。返回 {指标名: (数值, 下限)}。"""
    m = {}
    kinds = set(c[1] for c in plan.cues)
    bx, by, bw, bh = box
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
def _set_inp(b, kx, ky):
    b.inp.left, b.inp.right, b.inp.up, b.inp.down = kx < 0, kx > 0, ky < 0, ky > 0


def _min_clearance(b):
    sx, sy = b.soul.x, b.soul.y
    best = 1e9
    for p in b.pellets:
        if p.wait is not None or p.color == "green":
            continue
        d = math.hypot(p.x - sx, p.y - sy) - (br.HIT_RADIUS_BASE + br.HIT_RADIUS_PER_SIZE * p.size)
        if d < best:
            best = d
    return best


def _rollout(b, cur, cand, jump, horizon, step_dt):
    c = copy.deepcopy(b)
    h0 = c.hit_count
    t = 0.0
    worst = 1e9
    first = True
    while t < horizon - 1e-9 and c.running:
        kx, ky = cur if t < REACTION_S else cand
        _set_inp(c, kx, ky)
        if jump and first and t >= REACTION_S - 1e-9:
            c.press_jump()
            first = False
        c.step(step_dt)
        worst = min(worst, _min_clearance(c))
        t += step_dt
    return c.hit_count - h0, -worst, abs(c.soul.x - 160.0) * 0.001 + abs(c.soul.y - 110.0) * 0.001


def run_bot(battle, hz=10, horizon=1.2, rollout_dt=1.0 / 20.0, limit=30.0):
    """让规划机器人打一整波(直到 wave_end / 死亡)。返回 dict(hits, spawn_close, el, ended)。"""
    b = battle
    b.start()
    cur = (0, 0)
    interval = 1.0 / hz
    since = interval  # 一开始就决策
    spawn_close = 0
    seen_spawn = 0
    ended = False
    dt = 1.0 / 60.0
    while b.running and b.el < limit:
        if since >= interval:
            since = 0.0
            cands = [(a, False) for a in ACTIONS]
            if b.soul.blue_t > 0 and b.soul.ground:
                cands += [(a, True) for a in ((0, 0), (-1, 0), (1, 0))]
            best = None
            for a, jump in cands:
                score = _rollout(b, cur, a, jump, horizon, rollout_dt)
                if best is None or score < best[0]:
                    best = (score, a, jump)
            cur = best[1]
            if best[2]:
                b.press_jump()
        _set_inp(b, *cur)
        evs = b.step(dt)
        since += dt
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
    return {"hits": b.hit_count, "spawn_close": spawn_close, "el": b.el, "ended": ended}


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
def check_cell(level, phase, round_no, k, seeds, hz=10, horizon=1.2):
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


def main(argv=None):
    ap = argparse.ArgumentParser(description="关卡弹幕可躲性检查")
    ap.add_argument("--level", type=int, default=1, choices=[1, 2, 3])
    ap.add_argument("--all", action="store_true", help="三关全测")
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--hz", type=float, default=10.0)
    ap.add_argument("--horizon", type=float, default=1.2, help="机器人每次决策往前滚多少秒(ring 这种要提前很久走位的花样需要 >=1.2)")
    args = ap.parse_args(argv)
    levels = (1, 2, 3) if args.all else (args.level,)
    bad = 0
    t0 = time.time()
    print("%-5s %-6s %-5s %-4s %-8s %-8s %-6s %-5s  %s" % ("关", "阶段", "回合", "k", "0 次受伤", "<=1 次", "出生近", "通过", "静态净空最小项"))
    for lvl in levels:
        spec = D.LEVELS[lvl]
        for phase in (1, 2, 3):
            rounds = [1] if phase != 2 else [1, 3]
            for rnd in rounds:
                for k in KS:
                    res = check_cell(lvl, phase, rnd, k, args.seeds, args.hz, args.horizon)
                    s = summarize(res)
                    ok = passes(s)
                    bad += 0 if ok else 1
                    worst = None
                    for r in res:
                        for name, (val, lo) in r["static"].items():
                            if worst is None or val - lo < worst[1] - worst[2]:
                                worst = (name, val, lo)
                    print("%-5d %-6d %-5d %-4.1f %-8s %-8s %-6d %-5s  %s" % (
                        lvl, phase, rnd, k, "%d/%d" % (s["zero"], s["n"]), "%d/%d" % (s["le1"], s["n"]), s["spawn_close"],
                        "OK" if ok else "FAIL", "%s %.1f(下限 %.1f)" % worst if worst else "-"))
    print("用时 %.1f 秒,%d 组不通过" % (time.time() - t0, bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

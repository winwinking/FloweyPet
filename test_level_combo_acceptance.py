# -*- coding: utf-8 -*-
"""第 2、3 关第一阶段脚本 + 第 3 关第二阶段固定连招。连招的可躲性这里只查 k=1.0 的前 8 回合里
缩减的一部分,完整的逐回合表在 tools/check_levels.py。

Run:  python test_level_combo_acceptance.py
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import battle_rules as br  # noqa: E402
import check_levels as cl  # noqa: E402
import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def at(level, phase, rnd, seed=1, **attrs):
    st = lr.LevelState(level, seed=seed)
    st.jump_to(phase, rnd)
    for k, v in attrs.items():
        setattr(st, k, v)
    return st


# ================================================================ 第一阶段脚本
for level, want in ((2, ["blueWall", "homing", "burst"]), (3, ["orangeWall", "laser", "boomerang"])):
    got = [at(level, 1, r).plan_wave(random.Random(r)).kinds for r in (1, 2, 3)]
    check("第 %d 关第一阶段固定: %s" % (level, " / ".join(want)), got == [[k] for k in want], str(got))
p = at(2, 1, 1, flirted_p1=True).plan_wave(random.Random(1))
check("蓝颗粒第一次在第一阶段,只放蓝墙(温和;第 11 轮起连放,次数按 D.repeats),配 new_pellet_blue", p.pre_say == "new_pellet_blue" and {c[1] for c in p.cues} == {"blueWall"} and len(p.cues) == D.repeats(2, "blueWall") and p.speed < 1.0, "%s %s" % (p.pre_say, p.cues))
p = at(3, 1, 1, flirted_p1=True).plan_wave(random.Random(1))
check("橙颗粒第一次在第一阶段,配 new_pellet_orange", p.pre_say == "new_pellet_orange" and {c[1] for c in p.cues} == {"orangeWall"} and len(p.cues) == D.repeats(3, "orangeWall"))

# ================================================================ 固定连招
check("连招表至少 8 回合,每回合 2~3 种花样,时刻递增且在 9 秒内", len(D.L3_COMBO) >= 8
      and all(2 <= len({k for _, k in r}) <= 3 and [t for t, _ in r] == sorted(t for t, _ in r) and r[-1][0] < 9.0 for r in D.L3_COMBO))
sets = [{k for _, k in r} for r in D.L3_COMBO]
loop = sets[D.COMBO_LOOP_FROM - 1:]
check("相邻回合没有相同花样,循环接缝处也没有", all(not (a & b) for a, b in zip(sets, sets[1:])) and not (loop[-1] & loop[0]))
check("第 8 回合以后循环第 6~8 回合", [D.combo_index(n) for n in range(1, 16)] == [1, 2, 3, 4, 5, 6, 7, 8, 6, 7, 8, 6, 7, 8, 6])
p = at(3, 2, 1).plan_wave(random.Random(1))
check("第 1 回合照表放(第 11 轮: 每项按次数连放、波长由连放决定,最长 15 秒)", p.combo == 1 and p.duration == min(D.WAVE_MAX, round(lr.wave_end(lr.combo_cues(1, 3)) + 0.2, 2)) and [tuple(c) for c in p.cues] == [tuple(c) for c in lr.combo_cues(1, 3)], str(p.cues))
check("第 9 回合 = 表里第 6 条", at(3, 2, 9).plan_wave(random.Random(1)).combo == 6)
check("别的关/阶段不走连招", at(2, 2, 1).plan_wave(random.Random(1)).combo is None and at(3, 3, 1).plan_wave(random.Random(1)).seed is None)


def trace(seed_state, script_seed, threat):
    st = at(3, 2, 2, seed=seed_state, threat_extra=threat, hp=5)
    plan = st.plan_wave(random.Random(script_seed))
    b = lr.make_battle(plan, random.Random(script_seed), god=True)
    b.start()
    seen = []
    for i in range(420):
        b.step(1 / 60.0)
        if i % 30 == 0:
            seen.append(tuple((round(q.x, 3), round(q.y, 3)) for q in b.pellets))
    return plan.cues, seen


check("死了重来完全一样: 换掉两个随机源,时间表(含威胁的 aimed、绿颗粒)和颗粒轨迹都不变", trace(1, 2, 2) == trace(99, 77, 2))
loaded = at(3, 2, 1, just_loaded=True).plan_wave(random.Random(1))
check("刚读档时长 x0.7: 超出时长的那几个不放(第 11 轮: 正常波长 x0.7)", abs(loaded.duration - round(at(3, 2, 1).plan_wave(random.Random(1)).duration * 0.7, 4)) < 1e-9 and all(c[0] < loaded.duration for c in loaded.cues) and loaded.cues)
hi, lo = at(3, 2, 1, k_override=1.3).plan_wave(random.Random(1)), at(3, 2, 1, k_override=0.7).plan_wave(random.Random(1))
check("难度系数照常作用在数量/速度上", hi.count > lo.count and hi.speed > lo.speed)

# ================================================================ 可躲性(缩减版)
for rnd in (1, 4, 8):
    r = cl.check_combo(rnd, 1.0)
    check("连招第 %d 回合: 机器人 k=1.0 时 0 次受伤(最小净空 %.1f)" % (rnd, r["min_clear"]), r["hits"] == 0 and r["ended"], str(r["hits"]))

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("第 3 关连招用例全部通过")
sys.exit(0)

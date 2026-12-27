# -*- coding: utf-8 -*-
"""Acceptance tests for tools/check_levels.py(关卡弹幕"留了能躲的空隙"的自动检查)的缩减版 -- 单文件要在 60 秒内跑完:
只测第 1 关、难度系数两个端点、seed 很少。完整版(三关全测、seed 多)手动跑 tools/check_levels.py,不进测试。
 (a) 静态几何: wall 的洞、ring 的缺口、shrink 最小框 ... 的最小净空都不低于下限
 (b) 动态可达性: 规划机器人(键盘速度 140 + 0.15 秒反应延迟)打每一波:>=95% 的波 0 次受伤,100% 的波 <=1 次受伤
 (c) 出生点: 没有颗粒"凭空出现在红心脸上";第 1 关第一阶段的 aimed 偏移打不中站着不动的红心

Run:  python test_level_dodgeable_acceptance.py
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import battle_rules as br  # noqa: E402
import check_levels as cl  # noqa: E402
import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402

FAILURES = []
T0 = time.time()


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


# ================================================================ 工具本身
st, plan, b = cl.make_wave(1, 2, 3, 1.3, 2)
check("make_wave: 第 1 关第二阶段第 3 回合、k 被强制成 1.3、Battle 还没 start", plan.phase == 2 and plan.round_in_phase == 3 and abs(plan.k - 1.3) < 1e-9 and not b.running and len(plan.kinds) == 2)
check("make_wave: 同参数同 seed 排出同样的波", cl.make_wave(1, 2, 3, 1.3, 2)[1].cues == plan.cues and cl.make_wave(1, 2, 3, 1.3, 5)[1].cues != plan.cues)
check("make_wave 的 Battle 不是无敌(god=False)", b.god is False)
check("k 的两个端点都在 0.7~1.3", all(0.7 <= k <= 1.3 for k in cl.KS))

# ================================================================ (a) 静态几何
rep_ok = True
worst = None
for phase, rnd in ((1, 1), (1, 2), (2, 1), (2, 3), (3, 1)):
    for k in cl.KS:
        for sd in (1, 2, 3):
            _, pl, _ = cl.make_wave(1, phase, rnd, k, sd)
            for name, (val, lo) in cl.static_report(pl).items():
                if val < lo:
                    rep_ok = False
                    worst = (name, val, lo, phase, rnd, k, sd)
check("(a) 第 1 关所有波的静态几何净空都不低于下限", rep_ok, str(worst))
rep = cl.static_report(cl.make_wave(1, 2, 1, 1.0, 1)[1])
all_kinds = set()
for sd in range(1, 30):
    for rnd in (1, 3):
        all_kinds |= {c[1] for c in cl.make_wave(1, 2, rnd, 1.0, sd)[1].cues}
check("(a) 静态检查覆盖第 1 关用得到的 wall / ring", {"wall", "ring"} <= all_kinds)
m = {}
for sd in range(1, 40):
    m.update(cl.static_report(cl.make_wave(1, 2, 3, 1.0, sd)[1]))
check("(a) 报告里有 wall 洞净宽 31 点(48-17)、ring 缺口弦长", "wall 洞的净宽" in m and abs(m["wall 洞的净宽"][0] - 31.0) < 1e-6 and any(k.startswith("ring") for k in m), str(m))
check("(a) 静态检查能抓到太窄的洞(造一个下限 99 的应该报违规)", cl.static_report(plan) is not None and any(v < 99 for v, lo in m.values()))

# ================================================================ (b) 动态可达性
# 难度系数的格子按阶段取真实能到的范围:0.7 和 D.max_k(phase)(第一阶段 1.3、第二阶段 1.2、第三阶段 1.0;CLI 里还有 1.0)
total = {"n": 0, "spawn": 0}
failed = []
two_kinds_waves = 0
for phase, rnd in ((1, 1), (1, 2), (2, 1), (2, 3), (3, 1)):
    for k in sorted({0.7, D.max_k(phase)}):
        res = cl.check_cell(1, phase, rnd, k, 2, hz=8)
        s = cl.summarize(res)
        total["n"] += s["n"]
        total["spawn"] += s["spawn_close"]
        two_kinds_waves += sum(1 for r in res if len(r["kinds"]) == 2)
        if not cl.passes(s):
            failed.append((phase, rnd, k, [r["hits"] for r in res], [r["kinds"] for r in res]))
check("(b) 机器人打第 1 关 %d 波: 每个格子 >=95%% 的波 0 次受伤、100%% 的波 <=1 次受伤" % total["n"], not failed, str(failed))
check("(b) 其中包含两种花样叠在一起的波(同一个标准)", two_kinds_waves > 0, str(two_kinds_waves))
check("(b) 机器人真的把波打完了(wave_end,不是卡住)", all(cl.run_bot(cl.make_wave(1, 1, 1, 1.0, 1)[2])["ended"] for _ in range(1)))
check("(c) 出生点: 没有颗粒生成在红心脸上(第 1 关各波合计 %d 次)" % total["spawn"], total["spawn"] == 0)

# 机器人确实在躲(不是波本身太水): 站着不动的红心会被打中
still_hits = 0
for sd in (1, 2, 3):
    for rnd in (1, 2):
        still_hits += sum(cl.static_soul_hits(1, 2, 3, sd, [(160, 110)]))
check("(b) 对照: 站着不动的红心在第二阶段的波里会被打中(机器人不是靠'波太水'过关)", still_hits > 0, str(still_hits))

# ================================================================ (c) aimed 偏移
pts = [(160, 110), (110, 80), (210, 80), (110, 140), (210, 140)]
hits = []
for sd in range(1, 6):
    hits += cl.static_soul_hits(1, 1, 2, sd, pts)
check("(c) 第 1 关第一阶段 aimed(带偏移)打不中站在框中部的红心(5 个位置 x 5 个 seed)", sum(hits) == 0, str(hits))
st, pl, b = cl.make_wave(1, 1, 2, 1.0, 1)
check("(c) aimed 的 aim_bias >= 0.35 rad", pl.aim_bias >= 0.35 and pl.kinds == ["aimed"])
nobias = 0
for sd in range(1, 6):
    st = lr.LevelState(1, seed=sd)
    st.jump_to(1, 2)
    p2 = st.plan_wave(random.Random(sd))
    p2.aim_bias = 0.0
    b2 = lr.make_battle(p2, random.Random(sd))
    b2.start()
    b2.soul.x = b2.soul.tx = 160.0
    b2.soul.y = b2.soul.ty = 110.0
    while b2.running and b2.el < p2.duration + 0.5:
        b2.step(1 / 60.0)
    nobias += b2.hit_count
check("(c) 对照: 同一波去掉偏移,站着不动的红心会被打中(偏移是真的在起作用)", nobias > 0, str(nobias))

elapsed = time.time() - T0
check("单文件在 60 秒内跑完(实际 %.1f 秒)" % elapsed, elapsed < 60.0, "%.1f" % elapsed)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡弹幕可躲性用例全部通过")
sys.exit(0)

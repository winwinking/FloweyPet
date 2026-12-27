# -*- coding: utf-8 -*-
"""Acceptance tests: 每个阶段难度系数 k 的上限 = 规则里真实能到的最大 k(level_data.max_k / k_grid),
check_levels 的难度格子就按它取。真实能到的最大值是把 LevelState 的各个加减项穷举出来算的,
不是照抄常量,所以规则以后变了这里会红。

Run:  python test_level_kcap_acceptance.py
"""
import itertools
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def reachable_max(phase):
    """穷举能到的状态,取 plan_wave 里真实算出的 k 的最大值。mercy_bonus 只有在第一阶段点 MERCY 才会有(用真实调用造出来)。"""
    best = 0.0
    for panic, deaths, streak in itertools.product(range(0, 4), range(0, 8), range(0, 4)):
        for mercy in (False, True):
            st = lr.LevelState(1, seed=1)
            st.jump_to(phase, 1)
            st.panic, st.deaths_run, st.perfect_streak = panic, deaths, streak
            if mercy:
                st.phase = 1
                st.mercy()  # 第一阶段点 MERCY -> 下一波 +0.10
                st.phase = phase
                st.mercy_look = "normal"
            # 下一波真实会不会带着 mercy_bonus: 只有"点完 MERCY 马上要放的那一波"还在第一阶段时才算
            if mercy and phase != 1:
                st.mercy_bonus = False
                st.phase = 1
                st.mercy()
                st.plan_wave(random.Random(1))  # 第一阶段的这一波用掉并清掉加成
                st.phase = phase
            best = max(best, st.plan_wave(random.Random(1)).k)
    return best


for ph in (1, 2, 3):
    check("第 %d 阶段 max_k = 真实能到的最大 k(%.2f)" % (ph, D.max_k(ph)), abs(reachable_max(ph) - D.max_k(ph)) < 1e-9, "%s vs %s" % (reachable_max(ph), D.max_k(ph)))
check("上限: 第一阶段 1.3、第二阶段 1.2、第三阶段 1.0", (D.max_k(1), D.max_k(2), D.max_k(3)) == (1.3, 1.2, 1.0))
check("k_grid: 第一阶段 0.7/1.0/1.3、第二阶段 0.7/1.0/1.2、第三阶段 0.7/1.0",
      (D.k_grid(1), D.k_grid(2), D.k_grid(3)) == ((0.7, 1.0, 1.3), (0.7, 1.0, 1.2), (0.7, 1.0)))
check("没有任何阶段的格子超过它真实能到的最大值", all(max(D.k_grid(p)) <= reachable_max(p) + 1e-9 for p in (1, 2, 3)))
st = lr.LevelState(1)
st.jump_to(2, 1)
st.mercy()
check("第二阶段点 MERCY 不会给 k 加成", st.mercy_bonus is False)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("难度系数上限用例全部通过")
sys.exit(0)

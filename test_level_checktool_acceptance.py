# -*- coding: utf-8 -*-
"""Acceptance tests for tools/check_levels.py 的多进程(--jobs)和 --only-kinds:
同参数同 seed,单进程和多进程的结果(以及打印出来的每一行)必须逐字一样;格子的顺序和数量;默认进程数 = CPU 核数的一半(至少 1);
--only-kinds 只留含这些招式的格子。这是检查工具,不是测试套件("测试绝不并行"的规矩只管 tools/run_tests_isolated.py;
这里只是同一个小检查开两个进程,为了证明多进程不改结果)。

Run:  python test_level_checktool_acceptance.py
"""
import contextlib
import io
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

import check_levels as cl  # noqa: E402
import level_data as D  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def main_out(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = cl.main(argv)
    return rc, buf.getvalue()


def strip_time(s):
    return "\n".join(line for line in s.split("\n") if not line.startswith("用时"))


if __name__ == "__main__":
    # ---------------------------------------------------------------- 默认进程数
    real = os.cpu_count
    try:
        for n, want in ((16, 8), (8, 4), (4, 2), (2, 1), (1, 1), (None, 1)):
            os.cpu_count = lambda n=n: n
            check("默认进程数: CPU %s 核 -> %d(核数的一半,至少 1)" % (n, want), cl.default_jobs() == want)
    finally:
        os.cpu_count = real

    # ---------------------------------------------------------------- 格子
    cells = list(cl.iter_cells([1, 2, 3]))
    rand = [c for c in cells if c[0] == "cell"]
    combo = [c for c in cells if c[0] == "combo"]
    check("格子数: 三关随机波 14 + 17 + 11 = 42 格,连招 8 回合 x 2 个 k = 16 格", len(rand) == 42 and len(combo) == 16, "%d %d" % (len(rand), len(combo)))
    check("难度格子按阶段取: 第一阶段 0.7/1.0/1.3、第二阶段 0.7/1.0/1.2、第三阶段 0.7/1.0",
          {c[4] for c in rand if c[2] == 1} == {0.7, 1.0, 1.3} and {c[4] for c in rand if c[2] == 2} == {0.7, 1.0, 1.2} and {c[4] for c in rand if c[2] == 3} == {0.7, 1.0})
    check("第 3 关第二阶段不在随机格子里(固定连招单独查)", not any(c[1] == 3 and c[2] == 2 for c in rand))
    check("格子顺序: 关 -> 阶段 -> 回合 -> k,连招排在最后", cells[:len(rand)] == rand and cells[len(rand):] == combo and rand == sorted(rand, key=lambda c: (c[1], c[2], c[3], c[4])))
    check("连招格子的 k 是 1.0 和 1.3(更严)", {c[2] for c in combo} == {1.0, 1.3})
    check("只迭代第 1 关时没有连招", not [c for c in cl.iter_cells([1]) if c[0] == "combo"] and len(list(cl.iter_cells([1]))) == 14)

    # ---------------------------------------------------------------- 单进程 == 多进程
    # 第 11 轮: 波变长(连放,最长 15 秒)以后机器人模拟慢了一个量级,实打的格子 / 种子数调小到一分钟左右跑完(检查的内容和标准不变)。
    # 旧: 5 个格子(含第 1 关第三阶段一格和连招第 4 回合 k=1.3,后者单格要 150 秒)x 2 个种子 -> 新: 3 个格子 x 1 个种子。
    sub = [("cell", 1, 1, 1, 0.7), ("cell", 1, 1, 2, 1.3), ("combo", 1, 1.0)]
    one = list(cl.evaluate(sub, 1, jobs=1))
    two = list(cl.evaluate(sub, 1, jobs=2))
    check("同参数同 seed: 单进程和 2 进程的每个格子的结果逐字一样", one == two)
    check("结果按格子原来的顺序返回(不是谁先算完谁先出)", [r["cell"] for r in two] == sub)
    check("打印出来的行也逐字一样", [cl.format_row(r) for r in one] == [cl.format_row(r) for r in two])
    check("(对照)结果里有真实的数字(不是空的)", one[0]["summary"]["n"] == 1 and one[2]["min_clear"] < 1e8 and one[2]["kinds"])

    # 旧: --only-kinds ring(第 1 关有 8 个含 ring 的格子,每格一波连放 8 次 ring、15 秒,三次调用共 400 多秒)-> 新: --only-kinds rain(3 个第一阶段的格子)
    rc1, out1 = main_out(["--level", "1", "--seeds", "1", "--jobs", "1", "--only-kinds", "rain"])
    rc2, out2 = main_out(["--level", "1", "--seeds", "1", "--jobs", "2", "--only-kinds", "rain"])
    check("main 在小规模下: 单进程和多进程的整段输出(除了'用时')逐字一样、返回码一样", rc1 == rc2 and strip_time(out1) == strip_time(out2) and "OK" in out1, out1[:200])

    # ---------------------------------------------------------------- --only-kinds
    out = out1  # 旧: 同样的参数再跑一遍;新: 直接用上面那次的输出(参数完全一样)
    check("--only-kinds rain: 只留排出过 rain 的格子,别的跳过并在末尾说明'沿用'", "格按 --only-kinds 跳过" in out and "沿用" in out and out.count("\n1 ") >= 1)
    ks = cl.cell_kinds(("cell", 1, 1, 1, 0.7), 3)
    check("cell_kinds: 第 1 关第一阶段第 1 回合只有 rain", ks == {"rain"}, str(ks))
    check("cell_kinds: 连招回合 = 脚本里的招式", cl.cell_kinds(("combo", 4, 1.0), 1) == {"wall", "fan", "burst"})

    print()
    if FAILURES:
        print(f"共 {len(FAILURES)} 项失败")
        sys.exit(1)
    print("检查工具(多进程 / --only-kinds)用例全部通过")
    sys.exit(0)

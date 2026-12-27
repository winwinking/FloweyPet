# -*- coding: utf-8 -*-
"""Acceptance tests for tools/battle_preview.py 的关卡模式参数(--mode levels / --level / --phase / --round /
--difficulty-k / --god)和 level_rules 里给预览用的 jump_to() / k_override;以及"用预览脚本建出来的窗口,
读真正的 dialogues_levels.json,第 1 关从开场一路打到饶恕 / 死亡 / 腻了都能走通"。
默认(--mode endless)的行为不变(无尽模式的参数测试在 test_battle_window_acceptance.py)。
offscreen,不弹真实窗口,不读写用户数据。

Run:  QT_QPA_PLATFORM=offscreen python test_level_preview_acceptance.py
"""
import contextlib
import io
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelprev_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from PyQt6.QtCore import QEvent, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import battle_preview  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_rules as lr  # noqa: E402
import level_window as lw  # noqa: E402

level_lines.log_message = lambda *a, **k: None

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def key(win, k):
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def run_until(win, cond, max_s=120.0):
    t = 0.0
    while not cond():
        if t > max_s:
            raise AssertionError("超时 mode=%s wait=%r" % (win.mode, win._wait))
        if win.mode == lw.MODE_SCRIPT and win._wait == "ok":
            key(win, Qt.Key.Key_Z)
            key(win, Qt.Key.Key_Z)
        win.advance(DT)
        t += DT
    return t


def press(win, i):
    win._sel = i
    key(win, Qt.Key.Key_Z)


def reject(argv):
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            battle_preview.parse_args(argv)
        return False
    except SystemExit:
        return True


# ===================================================================== 1 参数
a = battle_preview.parse_args([])
check("默认参数: --mode endless(无尽模式,行为不变)", a.mode == "endless" and (a.difficulty, a.practice, a.god, a.scale, a.seed) == ("normal", "auto", False, 2, None))
check("默认的关卡参数: level/phase/round/difficulty-k 都没给(不给 --level = 时间线)", (a.level, a.phase, a.round, a.difficulty_k) == (None, None, None, None))
a = battle_preview.parse_args(["--mode", "levels", "--level", "2", "--phase", "2", "--round", "3", "--difficulty-k", "1.3", "--god", "--seed", "5"])
check("关卡参数: --mode levels --level 2 --phase 2 --round 3 --difficulty-k 1.3 --god", (a.mode, a.level, a.phase, a.round, a.difficulty_k, a.god, a.seed) == ("levels", 2, 2, 3, 1.3, True, 5))
check("--difficulty-k 是浮点数,边界 0.7 / 1.3 可以", battle_preview.parse_args(["--difficulty-k", "0.7"]).difficulty_k == 0.7 and battle_preview.parse_args(["--difficulty-k", "1.3"]).difficulty_k == 1.3)
for bad in (["--mode", "x"], ["--level", "4"], ["--level", "0"], ["--phase", "0"], ["--phase", "4"], ["--round", "0"], ["--round", "-1"],
            ["--difficulty-k", "0.69"], ["--difficulty-k", "1.31"], ["--difficulty-k", "abc"]):
    check("预览脚本: 拒绝非法参数 %s" % (bad,), reject(bad))
check("旧参数仍然有效(--scale 3 / 拒绝 --scale 4)", battle_preview.parse_args(["--scale", "3"]).scale == 3 and reject(["--scale", "4"]))
src = (ROOT / "tools" / "battle_preview.py").read_text(encoding="utf-8")
check("无尽模式的窗口还是照旧建(lines=BattleLines())", "lines=BattleLines()" in src and "BattleWindow(difficulty=args.difficulty" in src)

# ===================================================================== 2 jump_to / k_override
st = lr.LevelState(1)
st.jump_to(2, 3)
check("jump_to(2, 3): 第二阶段、已经打完 2 回合(下一波是第 3 回合)、MERCY 完好", st.phase == 2 and st.round_in_phase == 2 and st.round_total == D.LEVELS[1].p1_rounds + 2 and st.mercy_look == "normal")
p = st.plan_wave(random.Random(2))
check("jump_to(2, 3): 第 1 关第二阶段第 3 回合起同时放 2 种", len(p.kinds) == 2 and p.round_in_phase == 3)
st = lr.LevelState(1)
st.jump_to(1, 2)
check("jump_to(1, 2): 第一阶段第 2 回合 = aimed(带偏移)", st.plan_wave(random.Random(1)).kinds == ["aimed"])
st = lr.LevelState(2)
st.jump_to(3)
check("jump_to(3): 第三阶段、第二阶段回合数记成最少回合、MERCY 修好", st.phase == 3 and st.round_in_phase == D.LEVELS[2].p2_min_rounds and st.mercy_look == "normal")
check("jump_to(3) 之后每波混绿颗粒", st.plan_wave(random.Random(1)).green == "healDrop")
st.jump_to(3, 4)
check("jump_to(3, 4): 已经连续 3 回合没点 MERCY -> 出手前说 phase3_waiting", st.p3_no_mercy == 3 and st.plan_wave(random.Random(1)).pre_say in ("phase3_waiting", "new_pellet_green"))
for bad in ((0, 1), (4, 1), (1, 0)):
    try:
        lr.LevelState(1).jump_to(*bad)
        check("jump_to%s 报错" % (bad,), False)
    except ValueError:
        check("jump_to%s 报错" % (bad,), True)
st = lr.LevelState(1)
check("k_override 默认 None,k 照旧算", st.k_override is None and abs(st.difficulty_k() - 1.0) < 1e-9)
st.k_override = 1.3
check("k_override=1.3: k 固定 1.3(数量 x1.3、速度 x1.15)", abs(st.difficulty_k() - 1.3) < 1e-9 and abs(lr.LevelState.plan_wave(st, random.Random(1)).speed - 1.15 * 0.85) < 1e-3)
st.k_override = 5.0
check("k_override 仍然夹在 0.7~1.3", abs(st.difficulty_k() - 1.3) < 1e-9)
st.k_override = 0.1
check("k_override 下限 0.7", abs(st.difficulty_k() - 0.7) < 1e-9)
st.k_override = 0.7
st.panic = 0
st.perfect_streak = 2
check("k_override 盖过慌乱/完美这些加减", abs(st.difficulty_k() - 0.7) < 1e-9)

# ===================================================================== 3 用预览脚本建窗口
args = battle_preview.parse_args(["--mode", "levels", "--level", "1", "--phase", "2", "--round", "2", "--difficulty-k", "1.2", "--god", "--seed", "3", "--no-topmost"])
win = battle_preview.make_level_window(args)
win._click_grace_s = 0.0
check("预览窗口: 关卡 1、无敌、不置顶、种子", win.ls.level == 1 and win._god and not win.is_pinned() and win._seed == 3)
check("预览窗口: 直接在第二阶段第 2 回合、k 被强制成 1.2", win.ls.phase == 2 and win.ls.round_in_phase == 1 and abs(win.ls.difficulty_k() - 1.2) < 1e-9)
check("预览窗口: 读的是真的 dialogues_levels.json(85 个池)", len(win._lines.pools) == 85)
check("预览窗口固定 scale=2(640x600 物理)", win.scale_px == 2)
win.start()
run_until(win, lambda: win.mode == lw.MODE_MENU)
_p2_narr = {s["text"] for e in win._lines.pools["turn_narr_p2"] for s in __import__("battle_lines").to_segments(e)}
check("预览窗口: 开场走完进玩家回合,叙述框是第二阶段的叙述(turn_narr_p2 池里的一句)", win.mode == lw.MODE_MENU and win._narr_pages[0] in _p2_narr, str(win._narr_pages))
win.close()
args = battle_preview.parse_args(["--mode", "levels"])
win = battle_preview.make_level_window(args)
check("不带 --phase/--round: 第 1 关从头(第一阶段第 1 回合)", win.ls.phase == 1 and win.ls.round_in_phase == 0 and not win._god and win.is_pinned())
win.close()

# ===================================================================== 4 第 1 关在预览里走通:饶恕 / 死亡 / 腻了
def new_preview(**extra):
    argv = ["--mode", "levels", "--level", "1", "--seed", "11"] + extra.pop("argv", [])
    w = battle_preview.make_level_window(battle_preview.parse_args(argv), extra or None)
    w._click_grace_s = 0.0
    w.start()
    return w


# 饶恕: god 机器人,ACT 查看直到第三阶段,然后 MERCY
events = []
win = new_preview(argv=["--god"])
win.run_event.connect(lambda k, d: events.append(k))
run_until(win, lambda: win.mode == lw.MODE_MENU)
phases = [win.ls.phase]
for _ in range(80):
    if win.mode == lw.MODE_END:
        break
    ph = win.ls.phase
    if ph == 3:
        press(win, 3)
    else:
        press(win, 1)
        key(win, Qt.Key.Key_Z)
    run_until(win, lambda: win.mode in (lw.MODE_MENU, lw.MODE_END))
    if win.ls.phase != phases[-1]:
        phases.append(win.ls.phase)
check("预览打第 1 关: 开场 -> 第一 -> 第二 -> 第三阶段 -> MERCY 饶恕通关", phases == [1, 2, 3] and win.mode == lw.MODE_END and events[-1] == "clear", str((phases, events)))
check("通关画面有'下一关'/'回时间线'/'退出'", win._rows() == [("下一关", True), ("回时间线", True), ("退出", True)])
win.close()

# 死亡: 非无敌,把血压到 1 点然后让弹幕打中
events = []
win = new_preview()
win.run_event.connect(lambda k, d: events.append(k))
run_until(win, lambda: win.mode == lw.MODE_MENU)
press(win, 0)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
b = win._battle
b.hp = 3
b.add(b.soul.x, b.soul.y, 0, 0)
run_until(win, lambda: win.mode == lw.MODE_OVER)
check("预览打第 1 关: 死亡 -> 心裂/心碎 -> game over(再来一次 / 退出)", events == ["death", "over"] and win._rows()[0][0] == "再来一次", str(events))
for _ in range(12):  # 第 10 轮: 先把 game over 的话翻完,选项才出来
    for _ in range(120):
        win.advance(DT)
    if win._go_options_visible():
        break
    key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("预览: 再来一次 -> 重新开场 -> 回到玩家回合(本关从头)", events[-1] == "retry" and win.ls.phase == 1 and win.ls.deaths_run == 1)
win.close()

# 腻了
events = []
win = new_preview(argv=["--god"])
win.run_event.connect(lambda k, d: events.append(k))
run_until(win, lambda: win.mode == lw.MODE_MENU)
for i in range(8):
    press(win, 0)
    if i < 7:
        run_until(win, lambda: win._bar is not None and win._bar["stop"] is not None)
        run_until(win, lambda: win.mode == lw.MODE_MENU)
run_until(win, lambda: win.mode == lw.MODE_END)
check("预览打第 1 关: 连砍 8 刀 -> 腻了结局(只有退出)", events == ["bored"] and win._rows() == [("退出", True)])
win.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("预览脚本关卡模式用例全部通过")
sys.exit(0)

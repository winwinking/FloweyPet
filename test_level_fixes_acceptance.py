# -*- coding: utf-8 -*-
"""第 3 轮修复项的验收(规则层部分):发射点在框顶上方、调情免疫只管慌乱和台词、ring/orbit 单独成波。

Run:  python test_level_fixes_acceptance.py
"""
import os
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import battle_rules as br  # noqa: E402
import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def inside(pt, box):
    x, y, w, h = box
    return x <= pt[0] <= x + w and y <= pt[1] <= y + h


# ================================================================ 发射点
ox, oy = D.SPEAKER_ORIGIN
check("SPEAKER_ORIGIN = (160, -17),在弹幕框顶上方 20 像素(窗口外面,小花那边;和第 4 轮验过可躲性时框顶 6 / 发射点 -14 的相对位置一样)", D.SPEAKER_ORIGIN == (160, -17) and oy == D.ARENA_BOX[1] - 20)
bad = []
for level in (1, 2, 3):
    for phase in (1, 2, 3):
        for rnd in (1, 3):
            for sd in range(1, 8):
                st = lr.LevelState(level, seed=sd)
                st.jump_to(phase, rnd)
                plan = st.plan_wave(random.Random(sd))
                b = lr.make_battle(plan, random.Random(sd))
                for sp in b.speakers:
                    if inside(sp.origin, D.ARENA_BOX):
                        bad.append((level, phase, rnd, sd, sp.origin))
check("关卡模式任何一波的发射点都不在弹幕框内", not bad, str(bad[:3]))
b = lr.make_battle(plan, random.Random(1), speakers=[br.Speaker((5, 6))])
check("make_battle 仍然认调用方给的 speakers", b.speakers[0].origin == (5.0, 6.0))

# ================================================================ 调情
def p2():
    st = lr.LevelState(1, seed=1)
    st.jump_to(2)
    return st


s = p2()
got = []
for _ in range(5):
    before = s.sway
    r = s.act_flirt()
    got.append((s.sway - before, s.panic, r.lines[0]))
check("第二阶段连调 5 次: 动摇 +2 +1 +1 0 0;慌乱 1 2 3 后不涨;第 4 次起 flirt_immune",
      got == [(2, 1, "flirt_p2"), (1, 2, "flirt_p2"), (1, 3, "flirt_p2"), (0, 3, "flirt_immune"), (0, 3, "flirt_immune")], str(got))

s = lr.LevelState(1, seed=1)
for _ in range(3):
    s.act_flirt()
s.jump_to(2)
s.panic = 0
got = []
for _ in range(4):
    before = s.sway
    r = s.act_flirt()
    got.append((s.sway - before, s.panic, r.lines[0]))
check("第一阶段调满 3 次后: 第二阶段免疫(慌乱不涨、flirt_immune),但前 3 次照样涨动摇 +2 +1 +1",
      got == [(2, 0, "flirt_immune"), (1, 0, "flirt_immune"), (1, 0, "flirt_immune"), (0, 0, "flirt_immune")], str(got))

# ================================================================ ring / orbit 单独成波
check("EXCLUSIVE 含 soul / ring / orbit,ONCE_ONLY 保留 ring / orbit",
      {"soul", "ring", "orbit"} <= set(lr.EXCLUSIVE) and set(lr.ONCE_ONLY) == {"ring", "orbit"})
mixed = []
solo = set()
for level, phase in ((1, 2), (2, 2), (3, 3)):  # 第 3 关第二阶段是固定连招(不随机抽),随机抽的是它的第三阶段;连招单独在下面验
    for rnd in range(1, 10):
        for sd in range(1, 40):
            st = lr.LevelState(level, seed=sd)
            st.jump_to(phase, rnd)
            kinds = st._choose_kinds(random.Random(sd), st._duration())
            for k in ("ring", "orbit", "soul"):
                if k in kinds:
                    solo.add(k)
                    if len(kinds) != 1:
                        mixed.append((level, rnd, sd, kinds))
check("随机抽花样时 ring / orbit / soul 只单独成一波(而且抽得到)", not mixed and solo == {"ring", "orbit", "soul"}, str(mixed[:3]))

# ================================================================ 窗口:said_line / 兜底 / 关窗后的台词池不在窗口里播
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_levelfix_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_lines  # noqa: E402
import level_window as lw  # noqa: E402

level_lines.log_message = lambda *a, **k: None
POOLS = {
    "open_first_lv1": [{"text": ["第一段", "第二段比较长一些"], "face": ["smile", ["evil", "grin"]]}],
    "hit": [{"text": "打中啦", "face": "evil"}],
}
win = lw.LevelWindow(attached=True, god=True, seed=1, lines=level_lines.LevelLines(pools=POOLS))
got = []
win.said_line.connect(lambda t, f, p: got.append((t, f, p)))
win.start()
check("said_line: 多段台词先只发第一段(带文字和表情)", got == [("第一段", "smile", "open_first_lv1")], str(got))
win.say_finished()
check("said_line: 说完才发第二段;表情列表原样交出去", got[1:] == [("第二段比较长一些", ["evil", "grin"], "open_first_lv1")], str(got))
check("兜底时间 = say_seconds(text) + 3", abs(win._say_failsafe - (lw.say_seconds("第二段比较长一些") + 3.0)) < 1e-9)
win.say_finished()
got.clear()
win._say_now("hit")
check("弹幕中途的 hit 也走 said_line,不进入等待", got == [("打中啦", "evil", "hit")] and win._wait != "say", str(got))
check("窗口没有旧的 said 信号", not hasattr(win, "said"))
win.close()


# 第 3 关第二阶段固定连招: ring / orbit / soul 只出现在脚本写好的位置(连招表里写了才有,不会随机冒出来)
_combo_ok = True
_combo_where = set()
for _rnd in range(1, 25):
    _st = lr.LevelState(3, seed=_rnd)
    _st.jump_to(2, _rnd)
    _plan = _st.plan_wave(random.Random(_rnd))
    _idx = D.combo_index(_rnd)
    _script = D.L3_COMBO[_idx - 1]
    _want = [c for c in lr.combo_cues(_idx, 3) if c[0] < _plan.duration]  # 第 11 轮: 连招里每一项连放,时刻由 combo_cues 排
    _keys = {c[1] for c in _script}
    for _c in _plan.cues:
        if _c[1] in ("ring", "orbit", "soul") and (_c not in _want or _c[1] not in _keys):
            _combo_ok = False
    _got = [c for c in _plan.cues if c[1] in ("ring", "orbit", "soul")]
    _exp = [c for c in _want if c[1] in ("ring", "orbit", "soul")]
    if _got != _exp:
        _combo_ok = False
    _combo_where.update(c[1] for c in _got)
check("第 3 关第二阶段固定连招里 ring/orbit/soul 只出现在连招里写了它们的回合、时刻是 combo_cues 排好的(24 个回合,含循环;连招里有 orbit)", _combo_ok and "orbit" in _combo_where, str(_combo_where))

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("第 3 轮修复项(规则层)用例全部通过")
sys.exit(0)

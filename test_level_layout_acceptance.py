# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 4 轮的布局: 窗口贴在桌面小花脚下(附着窗口从上到下只有 框区域 / LV HP 行 / 四个按钮)、
框底边固定往上长、框随招式变形(burst/orbit/ring 小方块、soul/wall/blueWall/orangeWall 扁长条,其它招式大框,
一波里招式要不同形状时取大框),以及每种招式放进它的形状里都正常。预览窗口(没有真小花)上方多一条画真小花图的区域。

Run:  QT_QPA_PLATFORM=offscreen python test_level_layout_acceptance.py
"""
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levellayout_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import battle_rules as br  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_rules as lr  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402
from level_lines import LevelLines  # noqa: E402

level_lines.log_message = lambda *a, **k: None
FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


# ================================================================ 形状表
check("大框 = ARENA_BOX = (62,6,196,172),底边 178、水平居中 160", D.box_for_shape(D.SHAPE_BIG) == D.ARENA_BOX == (62, 6, 196, 172) and D.BOX_BOTTOM == 178 and D.BOX_CX == 160)
check("小方块 120x120、扁长条 240x84", D.SHAPE_SMALL == (120, 120) and D.SHAPE_FLAT == (240, 84))
for key in ("burst", "orbit", "ring"):
    check("%s 用小方块" % key, D.wave_shape([key]) == D.SHAPE_SMALL)
for key in ("soul", "wall", "blueWall", "orangeWall"):
    check("%s 用扁长条" % key, D.wave_shape([key]) == D.SHAPE_FLAT)
others = [p.key for p in br.PAT if p.key not in D.PATTERN_SHAPES]
check("其它招式(%s)保持原来的大框" % ",".join(others), all(D.wave_shape([k]) == D.SHAPE_BIG for k in others) and len(others) == 10)
check("同一波里招式要不同形状时取大框(burst+rain、wall+ring)", D.wave_shape(["burst", "rain"]) == D.SHAPE_BIG and D.wave_shape(["wall", "ring"]) == D.SHAPE_BIG)
check("同一波里招式形状相同就用它(wall+blueWall 都是扁长条)", D.wave_shape(["wall", "blueWall"]) == D.SHAPE_FLAT and D.wave_shape(["burst", "orbit"]) == D.SHAPE_SMALL)
check("没有招式时取大框", D.wave_shape([]) == D.SHAPE_BIG)
for shape in (D.SHAPE_BIG, D.SHAPE_SMALL, D.SHAPE_FLAT):
    x, y, w, h = D.box_for_shape(shape)
    check("形状 %s: 底边固定在 178、水平居中、在窗口里(y>=0)" % (shape,), y + h == 178 and x + w / 2.0 == 160 and y >= 0 and x >= 0 and x + w <= 320)
check("每个形状都比文本框(288x70)要么更高要么更窄:变形时底边不动、往上长", D.SHAPE_SMALL[1] > 70 and D.SHAPE_BIG[1] > 70 and D.SHAPE_FLAT[1] > 70)

# ================================================================ 计划里带形状
seen = {}
for lvl in (1, 2, 3):
    for ph in (1, 2, 3):
        for sd in range(1, 25):
            st = lr.LevelState(lvl, seed=sd)
            st.jump_to(ph, 1 + sd % 4)
            plan = st.plan_wave(random.Random(sd))
            seen.setdefault(D.wave_shape(plan.kinds), set()).update(plan.kinds)
            if plan.arena_box != D.wave_box(plan.kinds):
                check("plan.arena_box == wave_box(kinds)", False, str((lvl, ph, plan.kinds)))
check("plan.arena_box == wave_box(kinds)(三关三阶段 24 个种子)", True)
check("三种形状都出现过", set(seen) == {D.SHAPE_BIG, D.SHAPE_SMALL, D.SHAPE_FLAT}, str(sorted(seen)))
st = lr.LevelState(1, seed=1)
b = lr.make_battle(st.plan_wave(random.Random(1)), random.Random(1))
check("make_battle 用 plan.arena_box(不再用固定的 ARENA_BOX)", tuple(b.arena.base) == tuple(float(v) for v in D.wave_box(st.last_plan.kinds)))
st = lr.LevelState(2, seed=1)
st.jump_to(1, 3)  # 第 2 关第一阶段第 3 回合 = burst
p = st.plan_wave(random.Random(1))
check("第 2 关第一阶段第 3 回合(burst)是小方块", p.kinds == ["burst"] and p.arena_box == D.box_for_shape(D.SHAPE_SMALL))
st = lr.LevelState(3, seed=1)
st.jump_to(1, 1)  # 第 3 关第一阶段第 1 回合 = orangeWall
p = st.plan_wave(random.Random(1))
check("第 3 关第一阶段第 1 回合(orangeWall)是扁长条", p.kinds == ["orangeWall"] and p.arena_box == D.box_for_shape(D.SHAPE_FLAT))
combo_ok = True
combo_shapes = []
for r in range(1, 9):
    st = lr.LevelState(3, seed=1)
    st.jump_to(2, r)
    pl = st.plan_wave(random.Random(1))
    kinds = {k for _, k in D.L3_COMBO[r - 1]}  # 直接从连招脚本里取这一回合有哪些招式
    want = D.SHAPE_SMALL if kinds <= {"burst", "orbit", "ring"} else (D.SHAPE_FLAT if kinds <= {"soul", "wall", "blueWall", "orangeWall"} else D.SHAPE_BIG)
    combo_shapes.append(want)
    combo_ok = combo_ok and pl.arena_box == D.box_for_shape(want)
check("第 3 关连招每回合按里面的招式套同一张表(8 回合都有多种招式 -> 大框)", combo_ok and all(s == D.SHAPE_BIG for s in combo_shapes), str(combo_shapes))

# ================================================================ 每种招式放进它的形状里都正常
for p in br.PAT:
    box = D.wave_box([p.key])
    b = br.Battle("normal", seed=3, director=br.Director(), god=True, arena_box=box, endless=False)
    b.start()
    b.start_pattern(p.key)
    for _ in range(int(2.5 * 60)):
        b.step(1 / 60.0)
    x, y, w, h = b.arena.base
    check("%s 在 %s 的框里能放(有颗粒、红心一直在框里)" % (p.key, (int(w), int(h))), b.spawn_count > 0 and b.arena.x - 1 <= b.soul.x <= b.arena.x + b.arena.w + 1
          and b.arena.y - 1 <= b.soul.y <= b.arena.y + b.arena.h + 1, str(b.spawn_count))
# wall 的洞在扁长条里: 横着扫的墙至少有 6 排,洞留得出来
b = br.Battle("normal", seed=1, director=br.Director(), god=True, arena_box=D.wave_box(["wall"]))
b.start()
holes_ok = True
for sd in range(1, 30):
    bb = br.Battle("normal", seed=sd, director=br.Director(), god=True, arena_box=D.wave_box(["wall"]))
    bb.start()
    bb.start_pattern("wall")
    ys = sorted(p_.y for p_ in bb.pellets)
    xs = sorted(p_.x for p_ in bb.pellets)
    span = (ys if len({round(v) for v in xs}) == 1 else xs)
    gaps = [b2 - a2 for a2, b2 in zip(span, span[1:])]
    holes_ok = holes_ok and max(gaps) >= 36 - 1e-6
check("wall 放进扁长条: 每个种子都留得出 3 颗宽(36px)的洞", holes_ok)
b = br.Battle("normal", seed=2, director=br.Director(), god=True, arena_box=D.wave_box(["soul"]))
b.start()
b.start_pattern("soul")
ground = b.arena.y + b.arena.h - br.HEART_HALF_H
b.soul.y = b.soul.ty = ground
for _ in range(5):
    b.step(1 / 60.0)
b.press_jump()
top = ground
for _ in range(60):
    b.step(1 / 60.0)
    top = min(top, b.soul.y)
check("soul 放进扁长条: 蓝心能跳起来(跳得比两颗叠着的贴地颗粒还高),不会顶到框顶", ground - top >= 17 and top >= b.arena.y + br.HEART_HALF_H - 1e-6, str(ground - top))

# ================================================================ 窗口里框变形
def make_win(**kw):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 1
    w = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, lines=LevelLines(pools={}), **kw)
    return w


w = make_win(attached=True)
check("附着窗口: 高 LH*2 = 472、没有预览那一条(_oy=0)", (w.height(), w._oy) == (lw.LH * 2, 0) and lw.LH == 236)
check("布局: 框区域在最上面(框顶 6)、HP 行在框下面、按钮在 HP 行下面、全在窗口里", lw.ARENA_BOX[1] == 6 and lw.STATUS_Y > D.BOX_BOTTOM and lw.BTN_PHYS_Y > lw.STATUS_Y * 2 and lw.BTN_PHYS_Y + 44 <= lw.LH * 2)
w.start()
for _ in range(400):
    w.advance(1 / 60.0)
    if w.mode == lw.MODE_TIMELINE or w.mode == lw.MODE_MENU or w.mode == lw.MODE_SCRIPT:
        break
w.close()

pv = make_win()
check("预览窗口: 上方多 112 的区域(_oy=112)、高 (236+112)*2", (pv._oy, pv.height()) == (lw.PREVIEW_TOP, (lw.LH + lw.PREVIEW_TOP) * 2))
img = pv.render_frame()
check("预览窗口画面 = 640 x 696,小花图画在最上面那条里", (img.width(), img.height()) == (640, 696) and any(img.pixelColor(x, y).alpha() and img.pixelColor(x, y).red() > 0
      for x in range(lw.FLOWEY_BOX[0] * 2, (lw.FLOWEY_BOX[0] + lw.FLOWEY_BOX[2]) * 2, 3) for y in range(lw.FLOWEY_BOX[1] * 2, (lw.FLOWEY_BOX[1] + lw.FLOWEY_BOX[3]) * 2, 3)))
pv.close()

# 框变形: 底边固定、往上长
w = make_win(attached=True)
w.morph_to(D.wave_box(["wall"]))
bottoms = []
tops = []
for _ in range(120):
    w.advance(1 / 60.0)
    x, y, ww, hh = w.arena_rect
    bottoms.append(y + hh)
    tops.append(y)
check("文本框变形成扁长条: 底边一直是 178(固定),框顶往上长(108 -> 94)", max(abs(b2 - 178) for b2 in bottoms) < 0.5 and tops[-1] < 108 and tops[-1] <= tops[0], str((bottoms[0], bottoms[-1], tops[0], tops[-1])))
check("到位: 扁长条 (40,94,240,84)", [round(v) for v in w.arena_rect] == [40, 94, 240, 84], str(w.arena_rect))
w.morph_to(D.wave_box(["burst"]))
for _ in range(120):
    w.advance(1 / 60.0)
check("再变形成小方块 (100,58,120,120),底边仍是 178", [round(v) for v in w.arena_rect] == [100, 58, 120, 120], str(w.arena_rect))
w.morph_to(lw.TEXT_BOX)
for _ in range(120):
    w.advance(1 / 60.0)
check("回到文本框 (16,108,288,70)", [round(v) for v in w.arena_rect] == [16, 108, 288, 70])
w.close()

# 一整波: 小花的回合里窗口按这一波的形状开波
w = make_win(attached=True)
st = lr.LevelState(2, seed=1)
st.jump_to(1, 3)
w2 = lw.LevelWindow(level=2, state=st, god=True, seed=1, attached=True, lines=LevelLines(pools={}))
w2.start()
for _ in range(60 * 30):
    if w2.mode == lw.MODE_WAVE:
        break
    if w2.mode == lw.MODE_MENU:
        w2._sel = 3
        w2._activate_button(3)  # MERCY 拒绝 -> 用掉回合 -> 小花出手
    w2.advance(1 / 60.0)
check("第 2 关第一阶段第 3 回合(burst): 开波时窗口的框是小方块,Battle 的框也是", w2.mode == lw.MODE_WAVE and [round(v) for v in w2._battle.arena.rect()] == [100, 58, 120, 120], str(w2.mode))
img = w2.render_frame()
check("小方块框的白边画在窗口里(左边白边的位置是白色)", img.pixelColor((100 - 2) * 2, 100 * 2).red() == 255)
w2.close()
w.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡布局/框形状用例全部通过")
sys.exit(0)

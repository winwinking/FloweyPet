# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 的布局: 窗口贴在桌面小花脚下(附着窗口从上到下只有 框 / LV HP 行 / 四个按钮)。
第 5 轮: 所有框(叙述框和出招框)同一个高度 BOX_H、顶边紧贴窗口上沿;叙述阶段满宽 288,出招时高度不变、只往中间收窄成 196 宽的出招框;
所有招式先都映射到默认出招框(SHAPES_ENABLED 关着)。第 4 轮做的按招式变形的表(burst/orbit/ring 小方块、soul/wall/blueWall/
orangeWall 扁长条)保留在代码里,这里用 enabled=True 验表本身。预览窗口(没有真小花)上方多一条画真小花图的区域。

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
check("BOX_H = 172(所有框同一个高度)、框顶 3(紧贴窗口上沿)、底边 175、水平居中 160", D.BOX_H == 172 and D.BOX_TOP == 3 and D.BOX_BOTTOM == 175 and D.BOX_CX == 160)
check("出招框 = 默认形状 196 x BOX_H = ARENA_BOX = (62,3,196,172);叙述框 = 满宽 288 x BOX_H = (16,3,288,172)",
      D.box_for_shape(D.SHAPE_BIG) == D.ARENA_BOX == (62, 3, 196, 172) and D.TEXT_BOX == (16, 3, 288, 172) and D.SHAPE_BIG == (D.WAVE_W, D.BOX_H))
check("叙述框和出招框同一个高度、同一个顶边(变形只改宽度)", D.TEXT_BOX[1] == D.ARENA_BOX[1] and D.TEXT_BOX[3] == D.ARENA_BOX[3] and D.TEXT_BOX[2] > D.ARENA_BOX[2])
check("这一轮所有招式都映射到默认框(SHAPES_ENABLED 关着): 17 种花样 + heal/healDrop/drift 单放、混放都是 ARENA_BOX",
      D.SHAPES_ENABLED is False and all(D.wave_box([k]) == D.ARENA_BOX for k in [p.key for p in br.PAT] + ["heal", "healDrop", "drift"])
      and D.wave_box(["burst", "wall"]) == D.ARENA_BOX and D.wave_box([]) == D.ARENA_BOX)
check("PATTERN_SHAPES 那张表还保留在代码里(第 4 轮的 7 种招式)", set(D.PATTERN_SHAPES) == {"burst", "orbit", "ring", "soul", "wall", "blueWall", "orangeWall"})
check("小方块 120x120、扁长条 240x84", D.SHAPE_SMALL == (120, 120) and D.SHAPE_FLAT == (240, 84))
for key in ("burst", "orbit", "ring"):
    check("(表,enabled=True)%s 用小方块" % key, D.wave_shape([key], enabled=True) == D.SHAPE_SMALL)
for key in ("soul", "wall", "blueWall", "orangeWall"):
    check("(表,enabled=True)%s 用扁长条" % key, D.wave_shape([key], enabled=True) == D.SHAPE_FLAT)
others = [p.key for p in br.PAT if p.key not in D.PATTERN_SHAPES]
check("其它招式(%s)保持原来的大框" % ",".join(others), all(D.wave_shape([k], enabled=True) == D.SHAPE_BIG for k in others) and len(others) == 10)
check("(表,enabled=True)同一波里招式要不同形状时取大框(burst+rain、wall+ring)", D.wave_shape(["burst", "rain"], True) == D.SHAPE_BIG and D.wave_shape(["wall", "ring"], True) == D.SHAPE_BIG)
check("(表,enabled=True)同一波里招式形状相同就用它(wall+blueWall 都是扁长条)", D.wave_shape(["wall", "blueWall"], True) == D.SHAPE_FLAT and D.wave_shape(["burst", "orbit"], True) == D.SHAPE_SMALL)
check("(表,enabled=True)没有招式时取大框", D.wave_shape([], True) == D.SHAPE_BIG)
for shape in (D.SHAPE_BIG, D.SHAPE_SMALL, D.SHAPE_FLAT):
    x, y, w, h = D.box_for_shape(shape)
    check("形状 %s: 底边固定在 175、水平居中、在窗口里(y>=0)" % (shape,), y + h == 175 and x + w / 2.0 == 160 and y >= 0 and x >= 0 and x + w <= 320)

# ================================================================ 计划里带形状
seen = {}
for lvl in (1, 2, 3):
    for ph in (1, 2, 3):
        for sd in range(1, 25):
            st = lr.LevelState(lvl, seed=sd)
            st.jump_to(ph, 1 + sd % 4)
            plan = st.plan_wave(random.Random(sd))
            seen.setdefault(D.wave_shape(plan.kinds, enabled=True), set()).update(plan.kinds)
            if plan.arena_box != D.ARENA_BOX or plan.arena_box != D.wave_box(plan.kinds):
                check("plan.arena_box == wave_box(kinds)", False, str((lvl, ph, plan.kinds)))
check("三关三阶段 24 个种子: 每一波的 plan.arena_box 都是默认出招框 ARENA_BOX(这一轮不按招式变形)", True)
check("(表)三种形状在排出来的波里都出现过(用 enabled=True 算)", set(seen) == {D.SHAPE_BIG, D.SHAPE_SMALL, D.SHAPE_FLAT}, str(sorted(seen)))
st = lr.LevelState(1, seed=1)
b = lr.make_battle(st.plan_wave(random.Random(1)), random.Random(1))
check("make_battle 用 plan.arena_box(= 默认出招框)", tuple(b.arena.base) == tuple(float(v) for v in D.ARENA_BOX))
st = lr.LevelState(2, seed=1)
st.jump_to(1, 3)  # 第 2 关第一阶段第 3 回合 = burst
p = st.plan_wave(random.Random(1))
check("第 2 关第一阶段第 3 回合(burst): 这一轮也是默认出招框(表里 burst 是小方块,但没打开)", p.kinds == ["burst"] and p.arena_box == D.ARENA_BOX and D.wave_box(["burst"], True) == D.box_for_shape(D.SHAPE_SMALL))
D.SHAPES_ENABLED = True  # 临时打开开关,验"打开以后"的行为还在(验完关回去)
try:
    p = lr.LevelState(2, seed=1)
    p.jump_to(1, 3)
    p = p.plan_wave(random.Random(1))
    check("(开关打开)第 2 关第一阶段第 3 回合(burst)是小方块", p.arena_box == D.box_for_shape(D.SHAPE_SMALL))
    p = lr.LevelState(3, seed=1)
    p.jump_to(1, 1)
    p = p.plan_wave(random.Random(1))
    check("(开关打开)第 3 关第一阶段第 1 回合(orangeWall)是扁长条", p.kinds == ["orangeWall"] and p.arena_box == D.box_for_shape(D.SHAPE_FLAT))
finally:
    D.SHAPES_ENABLED = False
combo_ok = True
combo_shapes = []
for r in range(1, 9):
    st = lr.LevelState(3, seed=1)
    st.jump_to(2, r)
    pl = st.plan_wave(random.Random(1))
    kinds = {k for _, k in D.L3_COMBO[r - 1]}  # 直接从连招脚本里取这一回合有哪些招式
    want = D.SHAPE_SMALL if kinds <= {"burst", "orbit", "ring"} else (D.SHAPE_FLAT if kinds <= {"soul", "wall", "blueWall", "orangeWall"} else D.SHAPE_BIG)
    combo_shapes.append(want)
    combo_ok = combo_ok and pl.arena_box == D.ARENA_BOX and D.wave_box(sorted(kinds), True) == D.box_for_shape(want)
check("第 3 关连招每回合: 这一轮都是默认出招框;按表(enabled=True)8 回合都有多种招式 -> 大框", combo_ok and all(s == D.SHAPE_BIG for s in combo_shapes), str(combo_shapes))

# ================================================================ 每种招式放进它的形状里都正常
for p in br.PAT:
    box = D.wave_box([p.key], True)  # 表里的形状(enabled=True)
    b = br.Battle("normal", seed=3, director=br.Director(), god=True, arena_box=box, endless=False)
    b.start()
    b.start_pattern(p.key)
    for _ in range(int(2.5 * 60)):
        b.step(1 / 60.0)
    x, y, w, h = b.arena.base
    check("%s 在 %s 的框里能放(有颗粒、红心一直在框里)" % (p.key, (int(w), int(h))), b.spawn_count > 0 and b.arena.x - 1 <= b.soul.x <= b.arena.x + b.arena.w + 1
          and b.arena.y - 1 <= b.soul.y <= b.arena.y + b.arena.h + 1, str(b.spawn_count))
# wall 的洞在扁长条里: 横着扫的墙至少有 6 排,洞留得出来
b = br.Battle("normal", seed=1, director=br.Director(), god=True, arena_box=D.wave_box(["wall"], True))
b.start()
holes_ok = True
for sd in range(1, 30):
    bb = br.Battle("normal", seed=sd, director=br.Director(), god=True, arena_box=D.wave_box(["wall"], True))
    bb.start()
    bb.start_pattern("wall")
    ys = sorted(p_.y for p_ in bb.pellets)
    xs = sorted(p_.x for p_ in bb.pellets)
    span = (ys if len({round(v) for v in xs}) == 1 else xs)
    gaps = [b2 - a2 for a2, b2 in zip(span, span[1:])]
    holes_ok = holes_ok and max(gaps) >= 36 - 1e-6
check("wall 放进扁长条: 每个种子都留得出 3 颗宽(36px)的洞", holes_ok)
b = br.Battle("normal", seed=2, director=br.Director(), god=True, arena_box=D.wave_box(["soul"], True))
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
check("附着窗口: 高 LH*2 = 466、没有预览那一条(_oy=0);LH = 框底 175 + 58", (w.height(), w._oy) == (lw.LH * 2, 0) and lw.LH == 233 == D.BOX_BOTTOM + 58)
check("布局: 框顶紧贴窗口上沿(框顶 3、白边在 0..3)、HP 行在框下面、按钮在 HP 行下面、全在窗口里", lw.ARENA_BOX[1] == 3 and lw.STATUS_Y > D.BOX_BOTTOM and lw.BTN_PHYS_Y > lw.STATUS_Y * 2 and lw.BTN_PHYS_Y + 44 <= lw.LH * 2)
_im = w.render_frame()
check("窗口最上面一行就是框的白边(上面没有空出一截黑)", all(_im.pixelColor(x, 0).red() == 255 for x in range(40, 280, 8)) and _im.pixelColor(160, 0).green() == 255)
w.start()
for _ in range(400):
    w.advance(1 / 60.0)
    if w.mode == lw.MODE_TIMELINE or w.mode == lw.MODE_MENU or w.mode == lw.MODE_SCRIPT:
        break
w.close()

pv = make_win()
check("预览窗口: 上方多 112 的区域(_oy=112)、高 (233+112)*2", (pv._oy, pv.height()) == (lw.PREVIEW_TOP, (lw.LH + lw.PREVIEW_TOP) * 2))
img = pv.render_frame()
check("预览窗口画面 = 640 x 690,小花图画在最上面那条里", (img.width(), img.height()) == (640, 690) and any(img.pixelColor(x, y).alpha() and img.pixelColor(x, y).red() > 0
      for x in range(lw.FLOWEY_BOX[0] * 2, (lw.FLOWEY_BOX[0] + lw.FLOWEY_BOX[2]) * 2, 3) for y in range(lw.FLOWEY_BOX[1] * 2, (lw.FLOWEY_BOX[1] + lw.FLOWEY_BOX[3]) * 2, 3)))
pv.close()

# 框变形(第 5 轮): 高度不变、顶边和底边都不动,只改宽度(叙述框 288 宽 <-> 出招框 196 宽,居中)
w = make_win(attached=True)
rects = []
w.morph_to(D.ARENA_BOX)
for _ in range(120):
    w.advance(1 / 60.0)
    rects.append(w.arena_rect)
check("文本框 -> 出招框: 每一帧 y=3、h=172 都不变(顶边底边不动),只有宽度在变(288 -> 196),始终水平居中",
      all(abs(r[1] - 3) < 1e-6 and abs(r[3] - 172) < 1e-6 and abs(r[0] + r[2] / 2.0 - 160) < 1e-6 for r in rects) and rects[0][2] > rects[-1][2] and abs(rects[-1][2] - 196) < 1e-6,
      str((rects[0], rects[-1])))
check("到位: 出招框 (62,3,196,172)", [round(v) for v in w.arena_rect] == [62, 3, 196, 172], str(w.arena_rect))
w.morph_to(lw.TEXT_BOX)
rects = []
for _ in range(120):
    w.advance(1 / 60.0)
    rects.append(w.arena_rect)
check("出完展开回满宽长方形 (16,3,288,172),展开过程里也只有宽度在变", [round(v) for v in w.arena_rect] == [16, 3, 288, 172]
      and all(abs(r[1] - 3) < 1e-6 and abs(r[3] - 172) < 1e-6 for r in rects))
img = w.render_frame()
check("叙述框画面: 白边上沿贴着窗口最上面、满宽长方形(左右白边在 x=13..16 和 304..307)", img.pixelColor(100, 0).red() == 255 and img.pixelColor(14 * 2, 80 * 2).red() == 255 and img.pixelColor(305 * 2, 80 * 2).red() == 255)
w.close()

# 一整波(临时打开按招式变形的开关): 小花的回合里窗口按这一波的形状开波
D.SHAPES_ENABLED = True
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
check("(开关打开)第 2 关第一阶段第 3 回合(burst): 开波时窗口的框是小方块,Battle 的框也是", w2.mode == lw.MODE_WAVE and [round(v) for v in w2._battle.arena.rect()] == [100, 55, 120, 120], str(w2.mode))
img = w2.render_frame()
check("(开关打开)小方块框的白边画在窗口里(左边白边的位置是白色)", img.pixelColor((100 - 2) * 2, 100 * 2).red() == 255)
w2.close()
D.SHAPES_ENABLED = False
w3 = lw.LevelWindow(level=2, state=lr.LevelState(2, seed=1), god=True, seed=1, attached=True, lines=LevelLines(pools={}))
w3.ls.jump_to(1, 3)
w3.start()
for _ in range(60 * 30):
    if w3.mode == lw.MODE_WAVE:
        break
    if w3.mode == lw.MODE_MENU:
        w3._sel = 3
        w3._activate_button(3)
    w3.advance(1 / 60.0)
check("(开关关着,这一轮的默认)同一回合 burst 开波: 框是默认出招框 (62,3,196,172)", w3.mode == lw.MODE_WAVE and [round(v) for v in w3._battle.arena.rect()] == [62, 3, 196, 172])
w3.close()


# ================================================================ 框里的东西跟着新位置走
import level_assets  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402

_pools = {"turn_narr_p1": [{"text": ["* 轮到你了。这是一句比较长的叙述,会换行,用来看叙述文字是不是从框内左上角开始排。"], "face": ["neutral"]}]}
pr = level_save.LevelProgress()
pr.data["tutorial"] = "done"
pr.data["unlocked"] = 1
wm = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=True, lines=LevelLines(pools=_pools))
wm.start()
for _ in range(600):
    wm.advance(1 / 60.0)
    if wm.mode == lw.MODE_MENU and wm._narr_complete() and not wm._morphing():
        break
img = wm.render_frame()
bx, by, bw, bh = lw.TEXT_BOX
pix = [(x, y) for y in range(by * 2, (by + bh) * 2, 1) for x in range((bx + 2) * 2, (bx + bw - 2) * 2, 1) if img.pixelColor(x, y).red() > 200 and img.pixelColor(x, y).green() > 200 and img.pixelColor(x, y).blue() > 200]
check("叙述文字在框内左上(文字像素都在框的上半、最左的字离框左边 < 20 像素)", pix and min(y for _, y in pix) < (by + 30) * 2 and max(y for _, y in pix) < (by + bh / 2) * 2 and min(x for x, _ in pix) < (bx + 20) * 2, str((min(pix), max(pix)) if pix else None))
wm._sel = 1
wm._activate_button(1)
rr = wm._row_rects()
check("ACT 子菜单的行在框内左上(都在文本框里、在框的上半)", rr and all(r.x() >= bx and r.right() <= bx + bw and r.y() >= by and r.bottom() <= by + bh / 2 for r in rr), str(rr))
wm.close()
wb = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=True, lines=LevelLines(pools=_pools), assets=level_assets.LevelAssets(), battle_assets=BattleAssets())
wb.start()
for _ in range(600):
    wb.advance(1 / 60.0)
    if wb.mode == lw.MODE_MENU:
        break
wb._sel = 0
wb._activate_button(0)
wb.advance(0.05)
img = wb.render_frame()
tgt = wb._assets.target
ox = bx * 2 + (bw * 2 - 562) // 2
oy_bar = by * 2 + (bh * 2 - tgt.height()) // 2
same = sum(1 for dx in range(0, 562, 31) for dy in range(0, tgt.height(), 9) if (img.pixel(ox + dx, oy_bar + dy) & 0xFFFFFF) == (tgt.pixel(dx, dy) & 0xFFFFFF))
tot = len(range(0, 562, 31)) * len(range(0, tgt.height(), 9))
check("FIGHT 攻击条画在框里垂直居中(上下各留 22 物理像素)、和 target.png 一致", same > 0.9 * tot and (oy_bar - by * 2) == (bh * 2 - 128) // 2, "%d/%d" % (same, tot))
wb.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡布局/框形状用例全部通过")
sys.exit(0)

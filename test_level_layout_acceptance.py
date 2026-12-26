# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 的布局: 窗口贴在桌面小花脚下(附着窗口从上到下只有 框 / LV HP 行 / 四个按钮)。
第 6 轮(原版扁框): 所有框(叙述框和出招框)同一个高度 BOX_H = 84、顶边紧贴窗口上沿;叙述阶段满宽 288,出招时高度不变、只往中间收窄,
宽度按招式(默认 120;burst/orbit/ring 84;wall/blueWall/orangeWall/soul 180;一波里取最宽的)。第 7 轮把第 6 轮的框放大两成。招式在小框里重新摆过(level_patterns.py)。
预览窗口(没有真小花)上方多一条画真小花图的区域。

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
check("BOX_H = 84(所有框同一个高度)、框顶 9(紧贴窗口上沿)、底边 93、水平居中 160", D.BOX_H == 84 and D.BOX_TOP == 9 and D.BOX_BOTTOM == 93 and D.BOX_CX == 160)
check("默认出招框 120 x BOX_H = ARENA_BOX = (100,9,120,84);叙述框 = 满宽 288 x BOX_H = (16,9,288,84)",
      D.box_for_shape(D.SHAPE_BIG) == D.ARENA_BOX == (100, 9, 120, 84) and D.TEXT_BOX == (16, 9, 288, 84) and D.SHAPE_BIG == (D.WAVE_W, D.BOX_H) == (120, 84))
check("叙述框和出招框同一个高度、同一个顶边(变形只改宽度)", D.TEXT_BOX[1] == D.ARENA_BOX[1] and D.TEXT_BOX[3] == D.ARENA_BOX[3] and D.TEXT_BOX[2] > D.ARENA_BOX[2])
check("框比第 6 轮放大两成: 高 70 -> 84、默认出招框宽 100 -> 120、小方块 70 -> 84、放宽 160 -> 180(叙述框宽 288 已经满宽,不变)", D.BOX_H == round(70 * 1.2) and D.WAVE_W == 100 * 1.2 and D.SHAPE_SMALL[0] == 84 and D.SHAPE_FLAT[0] == 180 and D.TEXT_W == 288)
check("SHAPES_ENABLED 打开;PATTERN_SHAPES 表是 7 种招式", D.SHAPES_ENABLED is True and set(D.PATTERN_SHAPES) == {"burst", "orbit", "ring", "soul", "wall", "blueWall", "orangeWall"})
check("三种宽度: 默认 120、小方块 84(84x84)、放宽 180", D.SHAPE_BIG == (120, 84) and D.SHAPE_SMALL == (84, 84) and D.SHAPE_FLAT == (180, 84))
for key in ("burst", "orbit", "ring"):
    check("%s 收成 84 宽的小方块" % key, D.wave_shape([key]) == D.SHAPE_SMALL and D.wave_box([key]) == (118, 9, 84, 84))
for key in ("soul", "wall", "blueWall", "orangeWall"):
    check("%s 放宽到 180" % key, D.wave_shape([key]) == D.SHAPE_FLAT and D.wave_box([key]) == (70, 9, 180, 84))
others = [p.key for p in br.PAT if p.key not in D.PATTERN_SHAPES]
check("其它招式(%s)和 heal / healDrop / drift 用默认 120 宽" % ",".join(others),
      all(D.wave_shape([k]) == D.SHAPE_BIG for k in others + ["heal", "healDrop", "drift"]) and len(others) == 10)
check("一波里招式要的宽度不一样时取最宽的(burst+rain -> 120、burst+wall -> 180、ring+orbit -> 84、wall+rain -> 180)",
      D.wave_shape(["burst", "rain"]) == (120, 84) and D.wave_shape(["burst", "wall"]) == (180, 84) and D.wave_shape(["ring", "orbit"]) == (84, 84) and D.wave_shape(["wall", "rain"]) == (180, 84))
check("没有招式时取默认 120", D.wave_shape([]) == D.SHAPE_BIG)
check("开关关掉(enabled=False)所有招式都是默认框", all(D.wave_box([k], enabled=False) == D.ARENA_BOX for k in ("burst", "wall", "ring", "rain")))
for shape in (D.SHAPE_BIG, D.SHAPE_SMALL, D.SHAPE_FLAT):
    x, y, w, h = D.box_for_shape(shape)
    check("形状 %s: 顶边 9 / 底边 93 都固定、水平居中、在窗口里" % (shape,), (y, y + h) == (9, 93) and x + w / 2.0 == 160 and x >= 0 and x + w <= 320)

check("叙述每页 4 行(框高 84 放得下:第 4 行基线 by+63,下面还留 20 像素)", lw.NARR_LINES == 4 and D.BOX_H - (18 + 3 * 15) >= 20)

# ================================================================ 计划里带形状
seen = {}
bad = []
for lvl in (1, 2, 3):
    for ph in (1, 2, 3):
        for sd in range(1, 25):
            st = lr.LevelState(lvl, seed=sd)
            st.jump_to(ph, 1 + sd % 4)
            plan = st.plan_wave(random.Random(sd))
            seen.setdefault(D.wave_shape(plan.kinds), set()).update(plan.kinds)
            if plan.arena_box != D.wave_box(plan.kinds):
                bad.append((lvl, ph, plan.kinds))
            if plan.arena_box[1] != 9 or plan.arena_box[3] != 84:
                bad.append(("高度变了", lvl, ph, plan.kinds))
check("三关三阶段 24 个种子: 每一波的 plan.arena_box == wave_box(kinds),而且顶边 9、高 84 都没变", not bad, str(bad[:3]))
check("三种宽度在排出来的波里都出现过", set(seen) == {D.SHAPE_BIG, D.SHAPE_SMALL, D.SHAPE_FLAT}, str(sorted(seen)))
st = lr.LevelState(1, seed=1)
b = lr.make_battle(st.plan_wave(random.Random(1)), random.Random(1))
check("make_battle 用 plan.arena_box、带 LEVEL_TUNE", tuple(b.arena.base) == tuple(float(v) for v in D.ARENA_BOX) and b.tune == D.LEVEL_TUNE and b.pellet_scale == D.LEVEL_TUNE["pellet_size"])
st = lr.LevelState(2, seed=1)
st.jump_to(1, 3)  # 第 2 关第一阶段第 3 回合 = burst
p = st.plan_wave(random.Random(1))
check("第 2 关第一阶段第 3 回合(burst)是 84 宽的小方块", p.kinds == ["burst"] and p.arena_box == D.box_for_shape(D.SHAPE_SMALL) == (118, 9, 84, 84))
st = lr.LevelState(3, seed=1)
st.jump_to(1, 1)  # 第 3 关第一阶段第 1 回合 = orangeWall
p = st.plan_wave(random.Random(1))
check("第 3 关第一阶段第 1 回合(orangeWall)放宽到 180", p.kinds == ["orangeWall"] and p.arena_box == D.box_for_shape(D.SHAPE_FLAT) == (70, 9, 180, 84))
combo_ok = True
combo_w = []
for r in range(1, 9):
    st = lr.LevelState(3, seed=1)
    st.jump_to(2, r)
    pl = st.plan_wave(random.Random(1))
    kinds = {k for _, k in D.L3_COMBO[r - 1]}  # 直接从连招脚本里取这一回合有哪些招式
    want = max(D.PATTERN_SHAPES.get(k, D.SHAPE_BIG)[0] for k in kinds)
    combo_w.append(want)
    combo_ok = combo_ok and pl.arena_box == D.box_for_shape((want, 84))
check("第 3 关连招每回合: 框宽 = 这一回合里招式要的最宽", combo_ok, str(combo_w))

# ================================================================ 招式放进 84 高的框里都正常(原来的摆法和关卡重摆的都验)
for tune_name, tune in (("原摆法", None), ("关卡重摆", D.LEVEL_TUNE)):
    for p in br.PAT:
        box = D.wave_box([p.key])
        b = br.Battle("normal", seed=3, director=br.Director(), god=True, arena_box=box, endless=False, tune=tune)
        b.start()
        b.start_pattern(p.key)
        for _ in range(int(2.5 * 60)):
            b.step(1 / 60.0)
        x, y, w, h = b.arena.base
        check("(%s)%s 在 %dx%d 的框里能放(有颗粒、红心一直在框里)" % (tune_name, p.key, int(w), int(h)), b.spawn_count > 0 and b.arena.x - 1 <= b.soul.x <= b.arena.x + b.arena.w + 1
              and b.arena.y - 1 <= b.soul.y <= b.arena.y + b.arena.h + 1, str(b.spawn_count))
# 重摆的招式: 颗粒按比例缩小、不改红心
b = br.Battle("normal", seed=3, director=br.Director(), god=True, arena_box=D.ARENA_BOX, endless=False, tune=D.LEVEL_TUNE)
b.start()
q = b.add(0, 0, 0, 0)
check("重摆: 颗粒缩到 pellet_size 倍(红心判定不动)", abs(q.size - D.LEVEL_TUNE["pellet_size"]) < 1e-9 and br.HIT_RADIUS_BASE == 5.5)
# 无尽模式(没有 tune): 招式一个数字都没变
def _fp(tune):
    bb = br.Battle("normal", seed=11, director=br.Director(), god=True, endless=True, tune=tune)
    bb.start()
    out = []
    for key in sorted(br.PATTERN_STARTERS):
        bb.pellets = []
        bb.tasks = []
        bb.start_pattern(key)
        for _ in range(30):
            bb.step(1 / 60.0)
        out.append((key, [(round(q.x, 3), round(q.y, 3)) for q in bb.pellets]))
    return out
check("无尽模式(tune 为空)和 tune={} 的摆法逐颗一样,不受关卡重摆影响", _fp(None) == _fp({}))
# 每个重摆的招式摆出来的颗粒在框里的位置: 同一时刻在场的颗粒"不挤"(任意两颗之间至少 10 像素)
crowd = []
for key in D.LEVEL_TUNE:
    if key in ("pellet_size", "split") or key not in br.PATTERN_STARTERS:
        continue
    for sd in range(1, 6):
        bb = br.Battle("normal", seed=sd, director=br.Director(), god=True, arena_box=D.wave_box([key]), endless=False, tune=D.LEVEL_TUNE)
        bb.start()
        bb.start_pattern(key)
        for _ in range(60 * 3):
            bb.step(1 / 60.0)
            ps = [q for q in bb.pellets if bb.arena.x - 4 <= q.x <= bb.arena.x + bb.arena.w + 4 and bb.arena.y - 4 <= q.y <= bb.arena.y + bb.arena.h + 4 and q.orbit is None]
            for i in range(len(ps)):
                for j in range(i + 1, len(ps)):
                    if (ps[i].vx, ps[i].vy) != (ps[j].vx, ps[j].vy) or (ps[i].vx, ps[i].vy) == (0, 0):
                        continue  # 只看"一起飞"的邻居(排成一排 / 一圈 / 一束的)
                    d = ((ps[i].x - ps[j].x) ** 2 + (ps[i].y - ps[j].y) ** 2) ** 0.5
                    if d < 9.0:
                        crowd.append((key, sd, round(d, 1)))
check("重摆的招式: 一起飞的邻居颗粒中心距离都 >= 9 像素(不糊成一团)", not crowd, str(crowd[:4]))
# wall 的洞: 横着扫(沿框高 84)只有 6 排,洞还留得出;竖着扫(宽 180)15 列,洞在红心附近
holes_ok = True
near_ok = True
for sd in range(1, 40):
    for tune in (None, D.LEVEL_TUNE):
        bb = br.Battle("normal", seed=sd, director=br.Director(), god=True, arena_box=D.wave_box(["wall"]), endless=False, tune=tune)
        bb.start()
        bb.start_pattern("wall")
        ys = sorted(p_.y for p_ in bb.pellets)
        xs = sorted(p_.x for p_ in bb.pellets)
        vertical = len({round(v) for v in xs}) > 1
        span = xs if vertical else ys
        gaps = [b2 - a2 for a2, b2 in zip(span, span[1:])]
        holes_ok = holes_ok and max(gaps) >= 36 - 1e-6
        if tune is not None and vertical:
            hole_mid = [(a2 + b2) / 2.0 for a2, b2 in zip(span, span[1:]) if b2 - a2 > 30][0]
            near_ok = near_ok and abs(hole_mid - bb.soul.x) <= D.LEVEL_TUNE["wall"]["hole_near"] + 14
check("wall 在 84 高 / 180 宽的框里: 每个种子都留得出 3 颗宽(36px)的洞", holes_ok)
check("wall 竖着扫(重摆):洞在红心左右 hole_near 像素以内,红心来得及躲进去", near_ok)
b = br.Battle("normal", seed=2, director=br.Director(), god=True, arena_box=D.wave_box(["soul"]), endless=False, tune=D.LEVEL_TUNE)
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
check("soul 放进 84 高的框: 蓝心能跳起来(比两颗叠着的贴地颗粒还高),不会顶到框顶", ground - top >= 17 and top >= b.arena.y + br.HEART_HALF_H - 1e-6, str(ground - top))

# ================================================================ 窗口里框变形
def make_win(**kw):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 1
    w = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, lines=LevelLines(pools={}), **kw)
    return w


w = make_win(attached=True)
check("附着窗口: 高 LH*2 = 302、没有预览那一条(_oy=0);LH = 框底 93 + 58 = 151", (w.height(), w._oy) == (lw.LH * 2, 0) and lw.LH == 151 == D.BOX_BOTTOM + 58)
check("布局: 框顶 9(白边在 6..9,上面 0..6 是黑底)、HP 行在框下面、按钮在 HP 行下面、全在窗口里", lw.ARENA_BOX[1] == 9 and lw.STATUS_Y > D.BOX_BOTTOM and lw.BTN_PHYS_Y > lw.STATUS_Y * 2 and lw.BTN_PHYS_Y + 44 <= lw.LH * 2)
_im = w.render_frame()
check("窗口最上面 6 逻辑像素(物理 0..12)是黑底、白边在 6..9(物理 12..18):白框上下左右都被黑色包住", all(_im.pixelColor(x, y).red() == 0 for x in range(40, 280, 8) for y in range(0, 12)) and all(_im.pixelColor(x, 14).red() == 255 for x in range(40, 280, 8)))
w.start()
for _ in range(400):
    w.advance(1 / 60.0)
    if w.mode == lw.MODE_TIMELINE or w.mode == lw.MODE_MENU or w.mode == lw.MODE_SCRIPT:
        break
w.close()

pv = make_win()
check("预览窗口: 上方多 112 的区域(_oy=112)、高 (151+112)*2", (pv._oy, pv.height()) == (lw.PREVIEW_TOP, (lw.LH + lw.PREVIEW_TOP) * 2))
img = pv.render_frame()
check("预览窗口画面 = 640 x 526,小花图画在最上面那条里", (img.width(), img.height()) == (640, 526) and any(img.pixelColor(x, y).alpha() and img.pixelColor(x, y).red() > 0
      for x in range(lw.FLOWEY_BOX[0] * 2, (lw.FLOWEY_BOX[0] + lw.FLOWEY_BOX[2]) * 2, 3) for y in range(lw.FLOWEY_BOX[1] * 2, (lw.FLOWEY_BOX[1] + lw.FLOWEY_BOX[3]) * 2, 3)))
_cols = [x for x in range(0, 2 * (lw.BUBBLE_PREVIEW_X - 8)) if any(img.pixelColor(x, y).red() + img.pixelColor(x, y).green() + img.pixelColor(x, y).blue() > 30 for y in range(0, lw.PREVIEW_TOP * 2, 2))]
check("预览窗口上面画的小花: 身体(有颜色的像素左右边界中点)在框的正中间(逻辑 160 = 物理 320,误差 <= 1)", _cols and abs((_cols[0] + _cols[-1] + 1) / 2.0 - 320) <= 1.0, str((_cols[0], _cols[-1]) if _cols else None))
from pet_fx import body_center_x  # noqa: E402
from PyQt6.QtGui import QColor, QPainter, QPixmap  # noqa: E402
_pm = QPixmap(100, 50)
_pm.fill(QColor(0, 0, 0, 0))
_pp = QPainter(_pm)
_pp.fillRect(20, 10, 30, 30, QColor(255, 0, 0))
_pp.fillRect(24, 0, 2, 5, QColor(255, 0, 0, 5))  # 几乎透明的一点杂边不算
_pp.end()
check("body_center_x: 非透明像素(alpha >= 16)的左右边界中点,忽略几乎透明的杂边", abs(body_center_x(_pm) - 35.0) < 1e-6, str(body_center_x(_pm)))
pv.close()

# 框变形: 高度不变、顶边和底边都不动,只改宽度(叙述框 288 宽 <-> 出招框,居中)
w = make_win(attached=True)
rects = []
w.morph_to(D.ARENA_BOX)
for _ in range(120):
    w.advance(1 / 60.0)
    rects.append(w.arena_rect)
check("文本框 -> 出招框: 每一帧 y=9、h=84 都不变(顶边底边不动),只有宽度在变(288 -> 120),始终水平居中",
      all(abs(r[1] - 9) < 1e-6 and abs(r[3] - 84) < 1e-6 and abs(r[0] + r[2] / 2.0 - 160) < 1e-6 for r in rects) and rects[0][2] > rects[-1][2] and abs(rects[-1][2] - 120) < 1e-6,
      str((rects[0], rects[-1])))
check("到位: 出招框 (100,9,120,84)", [round(v) for v in w.arena_rect] == [100, 9, 120, 84], str(w.arena_rect))
w.morph_to(lw.TEXT_BOX)
rects = []
for _ in range(120):
    w.advance(1 / 60.0)
    rects.append(w.arena_rect)
check("出完展开回满宽扁长方形 (16,9,288,84),展开过程里也只有宽度在变", [round(v) for v in w.arena_rect] == [16, 9, 288, 84]
      and all(abs(r[1] - 9) < 1e-6 and abs(r[3] - 84) < 1e-6 for r in rects))
img = w.render_frame()
check("叙述框画面: 白边上沿在 6..9、上面是黑底、满宽扁长方形(左右白边在 x=13..16 和 304..307)", img.pixelColor(100, 14).red() == 255 and img.pixelColor(100, 4).red() == 0 and img.pixelColor(14 * 2, 40 * 2).red() == 255 and img.pixelColor(305 * 2, 40 * 2).red() == 255)
w.close()

# 一整波: 小花的回合里窗口按这一波的宽度开波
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
check("第 2 关第一阶段第 3 回合(burst): 开波时窗口的框是 84 宽的小方块,Battle 的框也是", w2.mode == lw.MODE_WAVE and [round(v) for v in w2._battle.arena.rect()] == [118, 9, 84, 84], str(w2.mode))
img = w2.render_frame()
check("小方块框的白边画在窗口里(左边白边的位置是白色)", img.pixelColor((118 - 2) * 2, 40 * 2).red() == 255 and img.pixelColor((118 - 6) * 2, 40 * 2).red() == 0)
w2.close()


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
check("叙述文字在框内左上(第一行在框上部、文字像素都在框里、最左的字离框左边 < 20 像素)", pix and min(y for _, y in pix) < (by + 20) * 2 and max(y for _, y in pix) < (by + bh) * 2 and min(x for x, _ in pix) < (bx + 20) * 2, str((min(pix), max(pix)) if pix else None))
wm._sel = 1
wm._activate_button(1)
rr = wm._row_rects()
check("ACT 子菜单的行在框内左上(三行都在 84 高的文本框里)", rr and all(r.x() >= bx and r.right() <= bx + bw and r.y() >= by and r.bottom() <= by + bh for r in rr), str(rr))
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
check("FIGHT 攻击条画在框里垂直居中(框高 140 物理、条高 128,上下各留 6)、和 target.png 一致", same > 0.9 * tot and (oy_bar - by * 2) == (bh * 2 - 128) // 2, "%d/%d" % (same, tot))
wb.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡布局/框形状用例全部通过")
sys.exit(0)

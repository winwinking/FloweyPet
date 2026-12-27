# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 对"红心在不在动"(蓝颗粒: 动了才扣血;橙颗粒: 不动才扣血)判定的修正(纯逻辑,不开 Qt)。
旧判定(3.5.0)是按单个子步位移/dt > 18px/s 算的:
  - 鼠标追踪时红心一个子步就追上目标,同一帧后面的子步位移为 0 -> 误判"停了",边走边被橙颗粒扣血;
  - 鼠标目标抖 1px,一个子步位移 1px = 60px/s -> 误判"在动",不动也被蓝颗粒扣血。
新判定: 键盘按着方向键 = 动(松开立刻不动,没有残余,被夹在框边按着键也算动);鼠标模式看最近 MOVE_WINDOW_S 秒的净位移 >= MOVE_DIST。

Run:  python test_battle_moving_acceptance.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import battle_rules as br  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def quiet(**kw):
    b = br.Battle("normal", seed=1, director=br.Director(), **kw)
    b.start()
    return b


def plant(b, color):
    b.add(b.soul.x, b.soul.y, 0, 0, color=color)


def frames(b, n, dt, mouse=None):
    """每帧 dt 秒(会被 step 切成子步);mouse(i) 返回这一帧鼠标目标 (x, y) 或 None。"""
    hurt = 0
    for i in range(n):
        if mouse is not None:
            t = mouse(i)
            if t is not None:
                b.point_to(*t)
        hp = b.hp
        b.step(dt)
        hurt += 1 if b.hp < hp else 0
    return hurt


check("常量: MOVE_WINDOW_S=0.1、MOVE_DIST=5.0", br.MOVE_WINDOW_S == 0.1 and br.MOVE_DIST == 5.0)

# ---------------------------------------------------------------- 橙: 鼠标连续移动时不该被扣血(旧: 帧长 2 个子步时后一个子步位移为 0)
for dt in (1 / 60.0, 1 / 30.0, 0.05):
    b = quiet(god=False)
    b.point_to(b.soul.x, b.soul.y)
    x0 = b.soul.x
    n_ok = 0
    tripped = 0
    for i in range(60):
        b.point_to(x0 + 5.0 * i * (dt * 60), b.soul.y)  # 150 px/s 的鼠标
        if i >= 3:
            b.pellets = []
            plant(b, "orange")
        hp = b.hp
        b.step(dt)
        tripped += 1 if b.hp < hp else 0
        b.iframe = 0
        if b.soul.x > b.arena.x + b.arena.w - 12:
            break
    check("鼠标连续移动(帧长 %.0fms): 橙颗粒不扣血" % (dt * 1000), tripped == 0, str(tripped))
    check("(对照)同样的移动: 红心确实一直在动", b.soul.moving is True)

# ---------------------------------------------------------------- 蓝: 鼠标抖 1~2px 不该算动(旧: 一个子步 1px = 60px/s)
for amp in (1.0, 2.0):
    b = quiet(god=False)
    cx, cy = b.soul.x, b.soul.y
    b.point_to(cx, cy)
    tripped = 0
    for i in range(90):
        b.pellets = []
        plant(b, "blue")
        b.point_to(cx + (amp if i % 2 else -amp), cy)
        hp = b.hp
        b.step(1 / 60.0)
        tripped += 1 if b.hp < hp else 0
        b.iframe = 0
    check("鼠标手抖 ±%.0fpx(60Hz): 蓝颗粒不扣血" % amp, tripped == 0, str(tripped))

# 真的移动要算动(蓝颗粒扣血)
b = quiet(god=False, max_hp=999)
b.point_to(b.soul.x, b.soul.y)
x0 = b.soul.x
hurt = 0
for i in range(30):
    b.pellets = []
    plant(b, "blue")
    b.point_to(x0 + 3.0 * i, b.soul.y)  # 180 px/s
    hp = b.hp
    b.step(1 / 60.0)
    hurt += 1 if b.hp < hp else 0
    b.iframe = 0
check("鼠标真的在移动(180px/s): 蓝颗粒扣血", hurt > 20, str(hurt))

# 停下来: 鼠标停住后 MOVE_WINDOW_S 内恢复"没动"
b = quiet()
b.point_to(b.soul.x + 80, b.soul.y)
frames(b, 10, 1 / 60.0)
check("(前提)追鼠标时在动", b.soul.moving is True)
while abs(b.soul.x - b.soul.tx) > 1e-9:
    b.step(1 / 60.0)  # 追到目标
t = 0.0
while b.soul.moving and t < 1.0:
    b.step(1 / 60.0)
    t += 1 / 60.0
check("红心追到目标停下后,最多再过 MOVE_WINDOW_S(+一个子步)就算'没动'", t <= br.MOVE_WINDOW_S + 1 / 60.0 + 1e-9, str(t))

# ---------------------------------------------------------------- 键盘
b = quiet()
b.inp.right = True
b.step(1 / 60.0)
check("键盘: 按住方向键 -> 在动", b.soul.moving is True)
b.inp.right = False
b.step(1 / 60.0)
check("键盘: 松开的下一步立刻'没动'(没有残余)", b.soul.moving is False)
b = quiet(god=False)
b.soul.x = b.soul.tx = b.arena.x + b.arena.w - br.HEART_HALF_W  # 贴着右边框
b.inp.right = True
tripped = 0
for i in range(60):
    b.pellets = []
    plant(b, "orange")
    hp = b.hp
    b.step(1 / 60.0)
    tripped += 1 if b.hp < hp else 0
    b.iframe = 0
check("键盘顶着框边按着方向键(位置不变): 仍算在动,橙颗粒不扣血", tripped == 0 and b.soul.moving is True, str(tripped))
b = quiet()
b.soul.become_blue(3.0)
for _ in range(90):
    b.step(1 / 60.0)
check("蓝心落到地面后站着不动: 没在动", b.soul.ground and b.soul.moving is False)
b.press_jump()
b.step(1 / 60.0)
b.step(1 / 60.0)
check("蓝心跳起来(在空中): 算在动", b.soul.moving is True)
b = quiet()
b.soul.become_blue(3.0)
b.inp.left = True
b.step(1 / 60.0)
check("蓝心模式按住左键: 在动", b.soul.moving is True)

# ---------------------------------------------------------------- 同一帧里 键盘 -> 松开 -> 鼠标
b = quiet()
b.inp.right = True
frames(b, 10, 1 / 60.0)
b.inp.right = False
b.step(1 / 60.0)
check("键盘松开后不会因为旧的位移记录误判(没有残余)", b.soul.moving is False)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("红心'在动'判定用例全部通过")
sys.exit(0)

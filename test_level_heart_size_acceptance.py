# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 10 轮: 关卡模式里红心 / 颗粒回到原版大小(红心 16x16 物理像素,颗粒画出来和判定半径减半);
无尽模式一个数都没动;蓝心跳跃 / 贴框边的范围跟着红心尺寸走。
Run:  QT_QPA_PLATFORM=offscreen python test_level_heart_size_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_heartsize_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))

# 借 test_level_fight_acceptance 开头那一段的小工具(make / to_wave / key ...),不重复抄
_src = (ROOT / "test_level_fight_acceptance.py").read_text(encoding="utf-8").split("# ====")[0]
_src = _src.split("def phys(")[0]
ns = {"__file__": str(ROOT / "test_level_fight_acceptance.py")}
exec(compile(_src, "fight_header", "exec"), ns)
rules, D, lw, to_wave, adv = ns["rules"], ns["D"], ns["lw"], ns["to_wave"], ns["adv"]

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


# ---- 数值
check("LEVEL_TUNE: heart_half 4 / hit_scale 0.5", D.LEVEL_TUNE["heart_half"] == 4 and D.LEVEL_TUNE["hit_scale"] == 0.5)
rad_old = rules.HIT_RADIUS_BASE + rules.HIT_RADIUS_PER_SIZE * 0.85
rad_new = rad_old * 0.5
print("判定半径(逻辑): %.2f -> %.2f(物理 %.1f -> %.1f)" % (rad_old, rad_new, rad_old * 2, rad_new * 2))

# ---- 无尽模式不动
b0 = rules.Battle("normal", seed=1)
check("无尽的 Battle: 红心半宽 / 半高 = 8、判定倍率 1.0(原来的数)", b0.soul.half_w == 8 and b0.soul.half_h == 8 and b0.hit_scale == 1.0 and rules.HEART_HALF_W == 8 and rules.HIT_RADIUS_BASE == 5.5 and rules.HIT_RADIUS_PER_SIZE == 3)
bw_src = (ROOT / "src" / "battle_window.py").read_text(encoding="utf-8")
check("无尽的窗口(battle_window)没提 heart_half / hit_scale / HEART_DRAW_K", not any(k in bw_src for k in ("heart_half", "hit_scale", "HEART_DRAW_K", "PELLET_DRAW_K")))

# ---- 关卡: 画出来的大小
win = to_wave()
b = win._battle
check("关卡的 Battle: 红心半宽 / 半高 = 4、判定倍率 0.5", b.soul.half_w == 4 and b.soul.half_h == 4 and b.hit_scale == 0.5)
b.pellets = []
b.tasks = []
b.director.cues = []
b.soul.x = b.soul.tx = 160.0
b.soul.y = b.soul.ty = 50.0
b.add(130.0, 30.0, 0, 0)
win.advance(0.001)
img = win.render_frame()
oy = img.height() - lw.LH * 2


def span(pred, x0, x1, y0, y1):
    xs, ys = [], []
    for y in range(y0, y1):
        for x in range(x0, x1):
            c = img.pixelColor(x, y)
            if pred(c):
                xs.append(x)
                ys.append(y)
    return (max(xs) - min(xs) + 1, max(ys) - min(ys) + 1) if xs else None


red = lambda c: c.red() > 200 and c.green() < 60 and c.blue() < 60  # noqa: E731
white = lambda c: c.red() > 200 and c.green() > 200 and c.blue() > 200  # noqa: E731
hs = span(red, 300, 340, oy + 80, oy + 120)
check("战斗里的红心画成 16x16 物理像素(素材 1:1)", hs == (16, 16), hs)
ps = span(white, 250, 280, oy + 50, oy + 70)
print("颗粒(白)画出来可见部分 %s 物理像素(原来 10x20 左右)" % (ps,))
check("颗粒画出来比原来小一半(可见部分 <= 6 x 11 物理像素)", ps is not None and ps[0] <= 6 and ps[1] <= 11, ps)

# ---- 判定半径减半: 距离 5 逻辑(旧半径 8.05 内会中、新半径 4.03 外不中)
b.pellets = []
b.hp = b.max_hp
b.god = False
b.soul.iframe = 0.0
b.add(b.soul.x + 5.0, b.soul.y, 0, 0)
hp0 = b.hp
b.step(1 / 60.0)
check("颗粒离红心 5 逻辑像素: 不再算中(旧半径 8.05 会中)", b.hp == hp0, (b.hp, hp0))
b.pellets = []
b.add(b.soul.x + 3.0, b.soul.y, 0, 0)
b.step(1 / 60.0)
check("颗粒离红心 3 逻辑像素: 照样中", b.hp < hp0, (b.hp, hp0))

# ---- 贴框边: 红心中心能到离边 4 逻辑像素,不穿墙
b.pellets = []
b.soul.tx = -500.0
b.soul.ty = -500.0
for _ in range(120):
    b.step(1 / 60.0)
ax, ay = b.arena.x, b.arena.y
check("红心拖到左上角: 贴在离框边 4 的位置(不穿墙、不卡在更里面)", abs(b.soul.x - (ax + 4)) < 1e-6 and abs(b.soul.y - (ay + 4)) < 1e-6, (b.soul.x, b.soul.y, ax, ay))
b.soul.tx = 9999.0
b.soul.ty = 9999.0
for _ in range(120):
    b.step(1 / 60.0)
check("红心拖到右下角: 离框边 4", abs(b.soul.x - (ax + b.arena.w - 4)) < 1e-6 and abs(b.soul.y - (ay + b.arena.h - 4)) < 1e-6, (b.soul.x, b.soul.y))

# ---- 蓝心: 落地、跳起、不顶穿框顶
b.soul.become_blue(3.0)
for _ in range(30):
    b.step(1 / 60.0)
ground = b.arena.y + b.arena.h - 4
check("蓝心落在框底往上 4(红心中心 = 框底 - 半高)", abs(b.soul.y - ground) < 1e-6 and b.soul.ground, (b.soul.y, ground))
b.press_jump()
top = b.soul.y
for _ in range(60):
    b.step(1 / 60.0)
    top = min(top, b.soul.y)
check("蓝心能跳起来,且不超出框顶(中心 >= 框顶 + 4)", ground - top > 10 and top >= b.arena.y + 4 - 1e-6, (ground - top, top))
win.close()

# ---- 碎心 / 碎片也按同样比例画
win = to_wave()
b = win._battle
win._dying = {"pos": (160.0, 40.0), "stage": "crack", "t": 0.0, "shards": []}
img2 = win.render_frame()
oy = img2.height() - lw.LH * 2
img = img2
cs = span(red, 300, 340, oy + 70, oy + 100)
check("裂开的红心画成原素材 20x16 物理像素(不再是 40x32)", cs is not None and cs[0] <= 20 and cs[1] <= 16, cs)
win.close()

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

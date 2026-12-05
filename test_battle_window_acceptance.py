# -*- coding: utf-8 -*-
"""Acceptance tests for src/battle_window.py + battle_assets.py (躲颗粒战斗窗口)。

offscreen 平台,不会弹出真实窗口。offscreen 证明不了的东西(真实键盘焦点、
中文输入法下 WASD、125%/150% 系统缩放下像素是否均匀、手感)不在这里测,
由 tools/battle_preview.py 实机验收。

Run:  QT_QPA_PLATFORM=offscreen python test_battle_window_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_battlewin_"))
DATA = TMP / "data"
os.environ["FLOWEYPET_DATA_DIR"] = str(DATA)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QColor, QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import battle_rules as rules  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from battle_window import (  # noqa: E402
    DEATH_HOLD_S, DEATH_SHARD_S, STATE_DYING, STATE_OVER, STATE_PLAYING, STATE_READY, BattleWindow,
)

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


ASSETS = BattleAssets()  # 只读一次,各窗口共用


def make(**kw):
    kw.setdefault("god", True)
    kw.setdefault("seed", 1)
    kw.setdefault("assets", ASSETS)
    win = BattleWindow(**kw)
    win._click_grace_s = 0.0  # 测试里不等 0.3 秒的防误触
    return win


def run(win, seconds, dt=DT):
    n = int(round(seconds / dt))
    for _ in range(n):
        win.advance(dt)


def mouse(win, kind, lx, ly, button=Qt.MouseButton.LeftButton):
    """在逻辑坐标 (lx,ly) 处给窗口一个鼠标事件(直接调处理函数,不依赖真实光标)。"""
    pos = QPointF(lx * win.width() / 320.0, ly * win.height() / 300.0)
    if kind == "move":
        ev = QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        win.mouseMoveEvent(ev)
    else:
        ev = QMouseEvent(QEvent.Type.MouseButtonPress, pos, button, button, Qt.KeyboardModifier.NoModifier)
        win.mousePressEvent(ev)


def row_center(win, label):
    for lab, r in win._rows():
        if lab == label:
            return r.center().x(), r.center().y()
    raise AssertionError("no row " + label)


def rgb(img, lx, ly, scale):
    c = img.pixelColor(int(round(lx * scale)), int(round(ly * scale)))
    return (c.red(), c.green(), c.blue())


# ===================================================================== 1
# 窗口类型
win = make()
check("窗口类型是 Tool(不是 Popup)", win.windowType() == Qt.WindowType.Tool and win.windowType() != Qt.WindowType.Popup)
check("带 FramelessWindowHint", bool(win.windowFlags() & Qt.WindowType.FramelessWindowHint))
check("默认置顶 WindowStaysOnTopHint", bool(win.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) and win.is_pinned())
check("不带 WindowDoesNotAcceptFocus", not (win.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus))
check("不带 WA_ShowWithoutActivating", not win.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))
check("关掉 WA_InputMethodEnabled(防输入法吞 WASD)", not win.testAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled))
check("StrongFocus", win.focusPolicy() == Qt.FocusPolicy.StrongFocus)
check("鼠标跟踪打开", win.hasMouseTracking())
nt = make(always_on_top=False)
check("always_on_top=False 时不带置顶", not (nt.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
nt.close()
try:
    BattleWindow(difficulty="nope", assets=ASSETS)
    check("不认识的难度报错", False)
except ValueError:
    check("不认识的难度报错", True)
try:
    BattleWindow(practice="nope", assets=ASSETS)
    check("不认识的练习花样报错", False)
except ValueError:
    check("不认识的练习花样报错", True)
check("窗口模块不碰小花本体/音频/统计/配置", not any(m in sys.modules for m in ("pet_window", "audio", "stats", "config", "dialogue_manager")),
      str([m for m in ("pet_window", "audio", "stats", "config", "dialogue_manager") if m in sys.modules]))
win.close()

# ===================================================================== 2
# 尺寸
dpr = BattleWindow._screen_dpr()
for s in (2, 3):
    w = make(scale=s)
    exp = (int(round(320 * s / dpr)), int(round(300 * s / dpr)))
    check(f"scale={s}: 窗口尺寸 = 320x300 * {s} / dpr(dpr={dpr})", (w.width(), w.height()) == exp, f"{(w.width(), w.height())} != {exp}")
    img = w.render_frame()
    check(f"scale={s}: 画面 QImage = {320 * s}x{300 * s} 物理像素", (img.width(), img.height()) == (320 * s, 300 * s))
    check(f"scale={s}: 窗口是固定大小(不能拖大拖小)", w.minimumSize() == w.maximumSize())
    w.close()
if dpr == 1.0:
    w = make(scale=2)
    check("dpr=1 时 scale 2 = 640x600", (w.width(), w.height()) == (640, 600))
    w.close()

# ===================================================================== 3
# READY 画面与开局
win = make(difficulty="evil")
check("开局先是 READY,不会直接开局", win.state == STATE_READY and not win.battle.running)
check("--difficulty 决定 READY 默认选中", win.difficulty == "evil" and win._menu_index == 2)
QTest.keyClick(win, Qt.Key.Key_Up)
check("READY: 上键选上一个难度(evil -> normal)", win.difficulty == "normal")
QTest.keyClick(win, Qt.Key.Key_W)
check("READY: W 也能选(normal -> gentle)", win.difficulty == "gentle")
QTest.keyClick(win, Qt.Key.Key_Down)
QTest.keyClick(win, Qt.Key.Key_S)
check("READY: 下键/S 往下选(gentle -> evil)", win.difficulty == "evil")
QTest.keyClick(win, Qt.Key.Key_Down)
check("READY: 选择会循环(evil -> gentle)", win.difficulty == "gentle")
QTest.keyClick(win, Qt.Key.Key_Space)
check("READY: 空格开局(按所选难度)", win.state == STATE_PLAYING and win.battle.running and win.battle.difficulty == "gentle")
win.close()

win = make()
closed = []
win.closed.connect(lambda: closed.append(1))
QTest.keyClick(win, Qt.Key.Key_Escape)
check("READY: Esc 退出(关闭窗口并发 closed)", closed == [1] and win._timer.isActive() is False)

# 防误触:刚打开的 0.3 秒里点击无效
win = BattleWindow(assets=ASSETS, god=True)
cx, cy = row_center(win, "二级")
mouse(win, "press", cx, cy)
check("刚打开 0.3 秒内的点击不开局(防止点菜单的那一下直接开局)", win.state == STATE_READY)
win._click_grace_s = 0.0
mouse(win, "press", cx, cy)
check("过了防误触时间,点难度那一行开局", win.state == STATE_PLAYING and win.battle.difficulty == "normal")
win.close()

win = make()
mouse(win, "press", 70, 200)  # READY 画面框内但不在任何一行上
mouse(win, "press", 160, 20)
check("READY: 点空白处不开局(避免误触)", win.state == STATE_READY)
cx, cy = row_center(win, "三级")
mouse(win, "move", cx, cy)
check("READY: 鼠标移到行上选中该难度", win.difficulty == "evil" and win._menu_index == 2)
mouse(win, "press", cx, cy)
check("READY: 点击所选行开局", win.state == STATE_PLAYING and win.battle.difficulty == "evil")
win.close()

win = make()
r = win._close_rect()
mouse(win, "press", r.center().x(), r.center().y())
check("READY: 点右上角 × 退出", win._closing is True)

# ===================================================================== 4
# 局中输入:方向键 / WASD / 鼠标
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
x0, y0 = win.battle.soul.x, win.battle.soul.y
QTest.keyPress(win, Qt.Key.Key_Right)
run(win, 0.5)
dx = win.battle.soul.x - x0
check("按住右方向键 0.5 秒红心右移约 70", abs(dx - 70) < 1.0 and abs(win.battle.soul.y - y0) < 1e-9, str(dx))
QTest.keyRelease(win, Qt.Key.Key_Right)
x1 = win.battle.soul.x
run(win, 0.3)
check("松开后红心停住", abs(win.battle.soul.x - x1) < 1e-9)
QTest.keyPress(win, Qt.Key.Key_A)
run(win, 0.5)
check("按住 A 红心左移约 70", abs((x1 - win.battle.soul.x) - 70) < 1.0, str(x1 - win.battle.soul.x))
QTest.keyRelease(win, Qt.Key.Key_A)
y1 = win.battle.soul.y
QTest.keyPress(win, Qt.Key.Key_W)
QTest.keyPress(win, Qt.Key.Key_D)
x2 = win.battle.soul.x
run(win, 0.2)
import math  # noqa: E402

d = math.hypot(win.battle.soul.x - x2, win.battle.soul.y - y1)
check("W+D 斜向走也是 140px/s(0.2 秒 28,不是 39.6)", abs(d - 28) < 0.5, str(d))
QTest.keyRelease(win, Qt.Key.Key_W)
QTest.keyRelease(win, Qt.Key.Key_D)
check("松开全部按键后 inp 清空", not (win.battle.inp.up or win.battle.inp.down or win.battle.inp.left or win.battle.inp.right))

# 自动重复的按键事件要被忽略(不产生移动)
ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier, "", True, 1)
app.sendEvent(win, ev)
check("忽略 isAutoRepeat 的按下", win.battle.inp.left is False and Qt.Key.Key_Left not in win._keys)
ev = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier, "", False, 1)
app.sendEvent(win, ev)
ev2 = QKeyEvent(QEvent.Type.KeyRelease, Qt.Key.Key_Left, Qt.KeyboardModifier.NoModifier, "", True, 1)
app.sendEvent(win, ev2)
check("忽略 isAutoRepeat 的松开(按住时 Qt 会连发松开+按下)", win.battle.inp.left is True)
QTest.keyRelease(win, Qt.Key.Key_Left)
check("真正的松开才清掉", win.battle.inp.left is False)

# 鼠标追赶,限速
win.battle.soul.tx, win.battle.soul.ty = win.battle.soul.x, win.battle.soul.y
bx0 = win.battle.soul.x
mouse(win, "move", 250, win.battle.soul.y)
run(win, 0.2)
check("鼠标移动 -> 红心追过去,0.2 秒最多走 42(限速 210)", 0 < win.battle.soul.x - bx0 <= 42.5, str(win.battle.soul.x - bx0))
check("局中隐藏光标", win.cursor().shape() == Qt.CursorShape.BlankCursor)
win.close()

# 蓝心跳跃:空格 / 上键 / 点击
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.soul.become_blue(5.0)
floor = win.battle.arena.y + win.battle.arena.h - rules.HEART_HALF_H
win.battle.soul.y = floor
run(win, 0.05)
QTest.keyClick(win, Qt.Key.Key_Space)
win.advance(DT)
check("蓝心: 空格起跳", win.battle.soul.y < floor - 1)
run(win, 1.5)
mouse(win, "press", 100, 200)
win.advance(DT)
check("蓝心: 鼠标点击起跳", win.battle.soul.y < floor - 1)
run(win, 1.5)
QTest.keyPress(win, Qt.Key.Key_Up)
win.advance(DT)
check("蓝心: 上键起跳", win.battle.soul.y < floor - 1)
QTest.keyRelease(win, Qt.Key.Key_Up)
win.close()

# ===================================================================== 5
# 暂停 / 失焦
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
QTest.keyPress(win, Qt.Key.Key_Right)
run(win, 0.1)
el = win.battle.el
app.sendEvent(win, QEvent(QEvent.Type.WindowDeactivate))
check("失去焦点自动暂停", win.paused is True and win.state == STATE_PLAYING)
check("失去焦点清空按键", not win._keys and win.battle.inp.right is False)
check("暂停后恢复箭头光标", win.cursor().shape() != Qt.CursorShape.BlankCursor)
run(win, 1.0)
check("暂停期间游戏时间不走", win.battle.el == el)
QTest.keyRelease(win, Qt.Key.Key_Right)
win.render_frame()
QTest.keyClick(win, Qt.Key.Key_Space)
check("回来后按空格继续", win.paused is False)
run(win, 0.1)
check("继续后游戏时间继续走", win.battle.el > el)
QTest.keyClick(win, Qt.Key.Key_P)
check("P 暂停", win.paused is True)
QTest.keyClick(win, Qt.Key.Key_P)
check("暂停中按 P 继续", win.paused is False)
QTest.keyClick(win, Qt.Key.Key_Escape)
check("Esc 暂停", win.paused is True)
QTest.keyClick(win, Qt.Key.Key_Down)
check("暂停画面: 下键选到'退出'", win._rows()[win._menu_index][0] == "退出")
QTest.keyClick(win, Qt.Key.Key_Up)
QTest.keyClick(win, Qt.Key.Key_Return)
check("暂停画面: 选中'继续'回车继续", win.paused is False)
win.pause()
cx, cy = row_center(win, "继续")
mouse(win, "press", cx, cy)
check("暂停画面: 点'继续'继续", win.paused is False)
app.sendEvent(win, QEvent(QEvent.Type.WindowDeactivate))
mouse(win, "press", 30, 150)
check("失焦暂停后,点窗口别处也能继续", win.paused is False)
app.sendEvent(win, QEvent(QEvent.Type.WindowDeactivate))
cx, cy = row_center(win, "退出")
mouse(win, "press", cx, cy)
check("暂停画面: 点'退出'关闭窗口", win._closing is True)

# 恢复时重置计时,避免一帧跳太多
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
win.pause()
import time  # noqa: E402

time.sleep(0.3)
win.resume()
win._on_timer()
check("恢复后第一帧 dt 很小(游戏时间只前进一点点,不是 0.3 秒)", win.battle.el < 0.06, str(win.battle.el))
win.close()

# 非局中失焦不影响
win = make()
app.sendEvent(win, QEvent(QEvent.Type.WindowDeactivate))
check("READY 画面失焦不会进入暂停", win.paused is False and win.state == STATE_READY)
win.close()

# ===================================================================== 6
# 死亡、结束画面
win = make(god=False, scale=2)
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.director = rules.Director()  # 空导演:只测死亡流程
finished = []
win.run_finished.connect(lambda d, s, r: finished.append((d, s, r)))
run(win, 1.0)
win.battle.hp = 1
win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
win.advance(DT)
check("hp 归零 -> 进入死亡画面", win.state == STATE_DYING and win.battle.hp == 0)
check("死亡: 发 run_finished(难度, 秒数, 是否破纪录)", len(finished) == 1 and finished[0][0] == "normal" and finished[0][1] > 0.9 and finished[0][2] is False, str(finished))
img = win.render_frame()
check("死亡: 先画碎心图,没有碎片", not win._shards)
run(win, DEATH_HOLD_S + 0.05)
check("死亡: 停一下之后出现 4 片碎片", len(win._shards) == 4, str(len(win._shards)))
y_a = [s["y"] for s in win._shards]
run(win, 0.2)
check("死亡: 碎片在飞(位置在变)", [s["y"] for s in win._shards] != y_a)
win.render_frame()
check("死亡: 动画期间按键无效", (QTest.keyClick(win, Qt.Key.Key_Space) or True) and win.state == STATE_DYING)
run(win, DEATH_SHARD_S)
check("死亡动画结束 -> 结束画面", win.state == STATE_OVER)
check("结束画面: 本窗口记住了这次最高秒数", win.best_for("normal") > 0.9)
win.render_frame()
check("结束画面有'再来一局'和'退出'两行", [r[0] for r in win._rows()] == ["再来一局", "退出"])
QTest.keyClick(win, Qt.Key.Key_Space)
check("结束画面: 空格 = 再来一局", win.state == STATE_PLAYING and win.battle.el < 0.1)
check("再来一局的 HUD 最高秒数沿用", win.battle.best == win.best_for("normal"))
win.close()

win = make(god=False)
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.hp = 1
win.battle.director = rules.Director()
win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
win.advance(DT)
run(win, DEATH_HOLD_S + DEATH_SHARD_S + 0.2)
check("(另一局)进入结束画面", win.state == STATE_OVER)
QTest.keyClick(win, Qt.Key.Key_Down)
QTest.keyClick(win, Qt.Key.Key_Return)
check("结束画面: 选'退出'回车退出", win._closing is True)
win = make(god=False)
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.hp = 1
win.battle.director = rules.Director()
win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
win.advance(DT)
run(win, DEATH_HOLD_S + DEATH_SHARD_S + 0.2)
QTest.keyClick(win, Qt.Key.Key_Escape)
check("结束画面: Esc 退出", win._closing is True)
win = make(god=False)
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.hp = 1
win.battle.director = rules.Director()
win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
win.advance(DT)
run(win, DEATH_HOLD_S + DEATH_SHARD_S + 0.2)
cx, cy = row_center(win, "退出")
mouse(win, "press", cx, cy)
check("结束画面: 点'退出'行退出", win._closing is True)

# 破纪录:第二局比第一局长
win = make(god=False)
win._best["normal"] = 0.5
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.director = rules.Director()
fin = []
win.run_finished.connect(lambda d, s, r: fin.append(r))
run(win, 2.0)
win.battle.hp = 1
win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
win.advance(DT)
check("超过本窗口里的旧纪录 -> run_finished(is_record=True)", fin == [True], str(fin))
win.close()

# ===================================================================== 7
# 绘制:关键点取色
for scale in (2, 3):
    win = make(scale=scale)
    QTest.keyClick(win, Qt.Key.Key_Space)
    win.advance(DT)
    img = win.render_frame()
    check(f"scale={scale}: 战斗框上边线是白色", rgb(img, 160, 106, scale) == (255, 255, 255), str(rgb(img, 160, 106, scale)))
    check(f"scale={scale}: 战斗框左边线是白色", rgb(img, 60, 200, scale) == (255, 255, 255))
    check(f"scale={scale}: 战斗框右边线/下边线是白色", rgb(img, 259, 200, scale) == (255, 255, 255) and rgb(img, 160, 281, scale) == (255, 255, 255))
    check(f"scale={scale}: 战斗框里面是黑色", rgb(img, 100, 140, scale) == (0, 0, 0))
    sx, sy = win.battle.soul.x, win.battle.soul.y
    check(f"scale={scale}: 红心中心是红色", rgb(img, sx, sy, scale) == (255, 0, 0), str(rgb(img, sx, sy, scale)))
    check(f"scale={scale}: 红心是 16x16 的整数倍放大(左右边缘像素)",
          rgb(img, sx - 7.5, sy, scale) == (255, 0, 0) and rgb(img, sx + 7.5, sy, scale) == (255, 0, 0))
    win.battle.soul.become_blue(5.0)
    img = win.render_frame()
    check(f"scale={scale}: 蓝心用 heart_blue.png 的颜色", rgb(img, win.battle.soul.x, win.battle.soul.y, scale) == (0, 60, 255),
          str(rgb(img, win.battle.soul.x, win.battle.soul.y, scale)))
    win.close()

win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.director = rules.Director()
for color, hexv in (("white", (255, 255, 255)), ("blue", (0x3F, 0xA9, 0xFF)), ("orange", (0xFF, 0x9F, 0x1A)), ("green", (0x3A, 0xD4, 0x3A))):
    win.battle.pellets = []
    win.battle.add(100, 140, 0, 0, color=color)
    img = win.render_frame()
    got = rgb(img, 100, 140, 2)
    check(f"颗粒 {color}: 中心像素 = 染色后的颜色", got == hexv, str(got))
win.battle.pellets = []
win.battle.add(100, 140, 0, 0)
check("颗粒染色不改透明度(颗粒外是黑底)", rgb(win.render_frame(), 100 - 5.5, 140 - 5.5, 2) == (0, 0, 0))
win.battle.pellets = []
win.battle.add(100, 140, 0, 0, ang=0.6)
img_rot = win.render_frame().copy()
QTest.keyClick(win, Qt.Key.Key_R)
check("按 R 不改变旋转设置(画面不变,也没有旋转开关了)", win.render_frame() == img_rot and not hasattr(win, "rotate_pellets"))
win.battle.pellets = []
win.battle.add(100, 140, 0, 0, ang=0.0)
check("颗粒默认跟着运动方向转(ang=0.6 和 ang=0 画出来不同)", win.render_frame() != img_rot)
win.close()

# 框外的颗粒不画(被框裁掉)
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.director = rules.Director()
win.battle.add(40, 200, 0, 0)  # 在框左边外面
check("框外的颗粒被裁掉", rgb(win.render_frame(), 40, 200, 2) == (0, 0, 0))
win.close()

# say 事件 -> 占位气泡;里程碑闪字不报错
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
check("开局的 say 事件显示占位气泡", win._bubble is not None and win._bubble[0] == "【占位】start", str(win._bubble))
img = win.render_frame()
check("气泡画成白底(气泡中心附近有白像素)", rgb(img, 208, 20, 2) == (255, 255, 255))
run(win, 3.0)
check("气泡 2.8 秒后消失", win._bubble is None)
win.battle.el = 9.99
run(win, 0.1)
check("里程碑 10 秒触发闪字", win.battle.snapshot().flash == "坚持 10 秒")
win.render_frame()
win.close()

# HUD 不挡战斗框:HUD 文字都在框上方(y<100)/左侧
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.director = rules.Director()
img = win.render_frame()
rows_above_box = True
for ly in range(104, 108):  # 框线上方紧贴的几行逻辑像素里,框外两侧不应有 HUD 字
    for lx in range(0, 58):
        if rgb(img, lx, ly, 2) != (0, 0, 0):
            rows_above_box = False
check("HUD 没有压到战斗框附近", rows_above_box)
win.close()

# ===================================================================== 8
# 计时器
win = make()
check("没显示时计时器没开", not win._timer.isActive())
win.show()
check("显示后计时器在跑", win._timer.isActive())
check("计时器是 PreciseTimer、16ms", win._timer.timerType() == Qt.TimerType.PreciseTimer and win._timer.interval() == 16)
win.hide()
check("隐藏后计时器停", not win._timer.isActive())
win.show()
cl = []
win.closed.connect(lambda: cl.append(1))
win.close()
check("关闭后计时器已停、发 closed", not win._timer.isActive() and cl == [1])
win = make()
win.show()
win.close()
win.open_and_focus()
QTest.qWait(30)
check("关闭后延迟的 open_and_focus 不会把窗口再打开", not win.isVisible())
win = make()
win.open_and_focus()
check("open_and_focus 推迟到事件循环(调用时还没显示)", not win.isVisible())
QTest.qWait(50)
check("事件循环转一下之后窗口显示、计时器在跑", win.isVisible() and win._timer.isActive())
win.close()

# ===================================================================== 8b
# 难度显示名:一级/二级/三级(内部键名 gentle/normal/evil 不变)
import battle_rules as _rules  # noqa: E402

check("显示名: gentle=一级 normal=二级 evil=三级", _rules.DIFFICULTY_LABELS == {"gentle": "一级", "normal": "二级", "evil": "三级"})
check("内部键名没变(规则/config/stats 用的还是 gentle/normal/evil)", tuple(_rules.DIFF) == ("gentle", "normal", "evil") and _rules.DIFFICULTY_ORDER == ("gentle", "normal", "evil"))
win = make(difficulty="normal")
check("READY 画面三行的标签是 一级/二级/三级", [r[0] for r in win._rows()] == ["一级", "二级", "三级"])
drawn = []
_orig_text = win._text
win._text = lambda p, s, *a, **k: (drawn.append(s), _orig_text(p, s, *a, **k))[1]
win.render_frame()
check("READY 画面画出来的字里有 一级/二级/三级,没有旧的难度名", {"一级", "二级", "三级"} <= set(drawn) and not ({"温柔", "正常", "恶毒"} & set(drawn)), str(drawn))
check("没选中的两行各有一个星号(选中的那行没有)", drawn.count("*") == 2, str(drawn))
check("左上角 HUD 的难度标签是'二级·无敌'(win 是无敌的测试窗口)", "二级·无敌" in drawn, str(drawn))
win.close()
for diff, label in (("gentle", "一级"), ("evil", "三级")):
    w2 = make(difficulty=diff, god=False)
    seen = []
    o2 = w2._text
    w2._text = lambda p, s, *a, **k: (seen.append(s), o2(p, s, *a, **k))[1]
    w2.render_frame()
    check(f"HUD 难度标签跟着改({diff} -> {label})", label in seen, str(seen))
    w2.close()

# 红心画在星号的位置上、盖住星号
for sel_diff, sel_i in (("gentle", 0), ("normal", 1), ("evil", 2)):
    w3 = make(difficulty=sel_diff)
    img = w3.render_frame()
    for i, (lab, r) in enumerate(w3._rows()):
        base = r.y() + 22
        star_w = w3._text_width("*", 24)
        x0 = 160 - (star_w + 8 + w3._text_width(lab, 24)) / 2.0
        cx, cy = x0 + star_w / 2.0, base - 6
        got = rgb(img, cx, cy, 2)
        if i == sel_i:
            check(f"选中 {lab}: 红心画在星号的位置上(星号中心是红色)", got == (255, 0, 0), str(got))
        else:
            # 没选中:星号位置是白色星号,不是红心。星号在中心附近有白色像素
            whites = sum(1 for dx in range(-4, 5) for dy in range(-6, 7) if rgb(img, cx + dx * 0.5, cy + dy * 0.5, 2) == (255, 255, 255))
            reds = sum(1 for dx in range(-4, 5) for dy in range(-6, 7) if rgb(img, cx + dx * 0.5, cy + dy * 0.5, 2) == (255, 0, 0))
            check(f"没选中 {lab}: 星号位置有白色星号、没有红心", whites > 0 and reds == 0, f"white={whites} red={reds}")
    w3.close()
bw_src = (Path(__file__).resolve().parent / "src" / "battle_window.py").read_text(encoding="utf-8")
sp_src = (Path(__file__).resolve().parent / "src" / "stats_panel.py").read_text(encoding="utf-8")
check("battle_window.py / stats_panel.py 里不再有旧的难度名字面量", not any(n in bw_src + sp_src for n in ("温柔", "恶毒")))

# ===================================================================== 9
# 预览脚本的参数
sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import battle_preview  # noqa: E402
import contextlib  # noqa: E402
import io  # noqa: E402

a = battle_preview.parse_args([])
check("预览脚本: 默认参数 = 正常无尽模式", (a.difficulty, a.practice, a.god, a.scale, a.seed) == ("normal", "auto", False, 2, None))
a = battle_preview.parse_args(["--difficulty", "evil", "--practice", "laser", "--god", "--scale", "3", "--seed", "7"])
check("预览脚本: 各参数", (a.difficulty, a.practice, a.god, a.scale, a.seed) == ("evil", "laser", True, 3, 7))
for bad in (["--difficulty", "x"], ["--practice", "x"], ["--scale", "4"]):
    try:
        with contextlib.redirect_stderr(io.StringIO()):  # argparse 的报错不用打到屏幕上
            battle_preview.parse_args(bad)
        check(f"预览脚本: 拒绝非法参数 {bad}", False)
    except SystemExit:
        check(f"预览脚本: 拒绝非法参数 {bad}", True)

check("整个测试没有往用户数据目录写任何东西", not DATA.exists() or not list(DATA.iterdir()), str(list(DATA.iterdir()) if DATA.exists() else []))

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗窗口用例全部通过")
sys.exit(0)

# -*- coding: utf-8 -*-
"""Acceptance tests for src/level_window.py + level_assets.py (关卡模式/时间线 窗口,offscreen,不弹真实窗口)。
offscreen 证明不了的东西(真实键盘焦点、中文输入法、125%/150% 系统缩放下位图按钮的观感)
不在这里测,由 tools/battle_preview.py --mode levels 实机验收。

Run:  QT_QPA_PLATFORM=offscreen python test_level_window_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelwin_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402
import level_window as lw  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from level_assets import LevelAssets  # noqa: E402
from level_lines import LevelLines  # noqa: E402

import level_lines  # noqa: E402

level_lines.log_message = lambda *a, **k: None  # 缺池时的"安静跳过"日志不用印出来

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


ASSETS = LevelAssets()
BASSETS = BattleAssets()

POOLS = {
    "open_first_lv1": [{"text": ["* 开场叙述", "你好呀"], "face": ["neutral", "smile"]}],
    "open_retry": [{"text": ["* 重来一次"], "face": ["neutral"]}],
    "turn_narr_p1": [{"text": "* 轮到你了", "face": "neutral"}],
    "turn_narr_p2": [{"text": "* 第二阶段回合", "face": "neutral"}],
}


def lines(pools=None):
    return LevelLines(pools=dict(POOLS if pools is None else pools))


def make(**kw):
    kw.setdefault("god", True)
    kw.setdefault("seed", 1)
    kw.setdefault("assets", ASSETS)
    kw.setdefault("battle_assets", BASSETS)
    kw.setdefault("lines", lines())
    win = lw.LevelWindow(**kw)
    win._click_grace_s = 0.0
    return win


def run(win, seconds, dt=DT):
    for _ in range(int(round(seconds / dt))):
        win.advance(dt)


def key(win, k):
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def mouse(win, kind, lx, ly):
    pos = QPointF(lx * win.width() / 320.0, (ly + win._view_oy()) * win.height() / float(win._canvas_h()))
    if kind == "move":
        ev = QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier)
        win.mouseMoveEvent(ev)
    else:
        b = Qt.MouseButton.LeftButton
        win.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, b, b, Qt.KeyboardModifier.NoModifier))


def phys(img, x, y):
    """(x, y) 是视图坐标(物理像素,不含预览窗口上方那条小花区域):预览窗口的画面比视图高出 img.height() - LH*2。"""
    c = img.pixelColor(int(x), int(y) + img.height() - lw.LH * 2)
    return (c.red(), c.green(), c.blue())


def to_menu(win):
    """走完开场,进到玩家回合。"""
    win.start()
    for _ in range(40):
        if win.mode == lw.MODE_MENU:
            return
        if win._wait == "ok":
            key(win, Qt.Key.Key_Z)
            key(win, Qt.Key.Key_Z)
        run(win, 0.5)
    raise AssertionError("没走到菜单 mode=%s wait=%r" % (win.mode, win._wait))


ORANGE = (255, 127, 39)
YELLOW_BTN = None

# ===================================================================== 1 素材
a = ASSETS
check("四个按钮都有 普通/选中/broken/broken_selected", all(set(a.buttons[n]) == {"normal", "selected", "broken", "broken_selected"} for n in ("fight", "act", "item", "mercy")))
check("按钮尺寸 110x42(act_broken 两张是 112x44)", all((a.buttons[n][k].width(), a.buttons[n][k].height()) == (110, 42)
      for n in ("fight", "act", "item", "mercy") for k in ("normal", "selected")) and
      (a.buttons["act"]["broken"].width(), a.buttons["act"]["broken"].height()) == (112, 44)
      and (a.buttons["act"]["broken_selected"].width(), a.buttons["act"]["broken_selected"].height()) == (112, 44))
check("攻击条 562x128、光标 14x128 x2、刀光 26x110 x6、miss 124x38",
      (a.target.width(), a.target.height()) == (562, 128) and len(a.cursors) == 2 and all((c.width(), c.height()) == (14, 128) for c in a.cursors)
      and len(a.slashes) == 6 and all((s.width(), s.height()) == (26, 110) for s in a.slashes) and (a.miss.width(), a.miss.height()) == (124, 38))
check("MERCY 碎片 11 个(每个 110x42)", len(a.mercy_shards) == 11 and all((s.width(), s.height()) == (110, 42) for s in a.mercy_shards))


def colors(img):
    out = {}
    for y in range(img.height()):
        for x in range(img.width()):
            px = img.pixel(x, y)
            if (px >> 24) & 0xFF:
                out[px & 0xFFFFFF] = out.get(px & 0xFFFFFF, 0) + 1
    return out


mb = colors(a.buttons["mercy"]["broken"])
ms = colors(a.buttons["mercy"]["broken_selected"])
sel = colors(a.buttons["mercy"]["selected"])
check("MERCY broken = 11 个碎片按原位叠成(只有橙色一种颜色,有字有裂缝)", set(mb) == {0xFF7F27} and 1200 < mb[0xFF7F27] < 1700, str(mb))
check("MERCY broken 比完整的 btn_mercy 少(裂开了)但读得出(>60% 的像素)", mb[0xFF7F27] < colors(a.buttons["mercy"]["normal"])[0xFF7F27] and mb[0xFF7F27] > 0.6 * colors(a.buttons["mercy"]["normal"])[0xFF7F27])
sel_color = max(sel, key=sel.get)
check("MERCY broken_selected = 同一张图换成 btn_mercy_selected 的选中色", set(ms) == {sel_color} and ms[sel_color] == mb[0xFF7F27] and sel_color != 0xFF7F27, "%s %s" % (hex(sel_color), set(map(hex, ms))))
check("button() 取图: 普通/选中/broken/broken_selected", a.button("fight") is a.buttons["fight"]["normal"] and a.button("fight", selected=True) is a.buttons["fight"]["selected"]
      and a.button("mercy", broken=True) is a.buttons["mercy"]["broken"] and a.button("mercy", selected=True, broken=True) is a.buttons["mercy"]["broken_selected"])
import paths  # noqa: E402

n_png = len([q for q in paths.BATTLE_ASSETS_DIR.rglob("*") if q.is_file()])
check("没有新增任何图片文件(assets/battle 里还是 3.5.0 的 %d 个 png)" % n_png, len(list(paths.BATTLE_ASSETS_DIR.rglob("*.png"))) == n_png == 54, str(n_png))

# ===================================================================== 2 窗口
win = make(scale=3)
check("窗口类型是 Tool(不是 Popup)、Frameless、置顶", win.windowType() == Qt.WindowType.Tool and bool(win.windowFlags() & Qt.WindowType.FramelessWindowHint)
      and bool(win.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) and win.is_pinned())
check("StrongFocus、不带 WindowDoesNotAcceptFocus、关输入法、鼠标跟踪", win.focusPolicy() == Qt.FocusPolicy.StrongFocus
      and not (win.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus) and not win.testAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled) and win.hasMouseTracking())
dpr = lw.LevelWindow._screen_dpr()
check("scale 传 3 也锁定 2: 预览窗口尺寸 = 320 x (LH 233 + 上方小花区域 112) * 2 / dpr", win.scale_px == 2
      and (win.width(), win.height()) == (int(round(640 / dpr)), int(round((lw.LH + lw.PREVIEW_TOP) * 2 / dpr))))
_att = make(attached=True)
check("附着在真小花上的窗口: 没有上方那块空地,尺寸 = 320 x LH 233 * 2 / dpr(从上到下只有 框 / HP 行 / 按钮,没有上方空地)",
      (_att.width(), _att.height()) == (int(round(640 / dpr)), int(round(lw.LH * 2 / dpr))))
_att.close()
img = win.render_frame()
check("预览窗口画面 QImage = 640 x (131+112)*2 = 640x486 物理像素(UI 素材按物理 1x 画;上方 224 是小花区域)", (img.width(), img.height()) == (640, 486))
check("第 8 轮: 预览 / 正式窗口可以拖边缩放(最小 = 默认大小、最大 >= 最小),附着布局(不再用)还是固定大小", win.minimumSize().width() == win.width() and win.maximumSize().width() >= win.minimumSize().width() and _att.minimumSize() == _att.maximumSize())
check("窗口模块不碰小花本体/音频/统计/配置", not any(m in sys.modules for m in ("pet_window", "audio", "stats", "config", "dialogue_manager")))
nt = make(always_on_top=False)
check("always_on_top=False 时不带置顶", not (nt.windowFlags() & Qt.WindowType.WindowStaysOnTopHint))
nt.close()
check("框: 所有框同一个高度 BOX_H=70、顶边紧贴窗口上沿(y=3,白边画在框外 3 像素正好贴着窗口最上沿);叙述框满宽 288、默认出招框 100,居中",
      lw.ARENA_BOX == (110, 3, 100, 70) and lw.TEXT_BOX == (16, 3, 288, 70) and lw.ARENA_BOX[1] == lw.TEXT_BOX[1] == D.BOX_TOP == 3
      and lw.ARENA_BOX[3] == lw.TEXT_BOX[3] == D.BOX_H == 70 and lw.TEXT_BOX[1] + lw.TEXT_BOX[3] == D.BOX_BOTTOM == 73)
check("文本框宽 288x70 逻辑 = 576x140 物理,放得下 562x128 的攻击条", lw.TEXT_BOX[2] * 2 >= 562 + 2 and lw.TEXT_BOX[3] * 2 >= 128 + 2)
check("四个按钮在 640 物理宽里等距放得下(右端 < 640、间隔 > 0)", lw.BTN_PHYS_X[-1] + 110 < 640 and all(lw.BTN_PHYS_X[i + 1] - lw.BTN_PHYS_X[i] > 110 for i in range(3)))
check("按钮不压 HP 行也不出窗口(物理 y 194..238,HP 行基线物理 182,窗口高 262)", lw.BTN_PHYS_Y + 44 <= lw.LH * 2 and lw.STATUS_Y * 2 < lw.BTN_PHYS_Y and lw.STATUS_Y > D.BOX_BOTTOM)
win.close()

# ===================================================================== 3 开场脚本
win = make()
check("还没 start 时什么都没发生", not win._started and win.mode == lw.MODE_SCRIPT and win._wait is None)
win.start()
check("start: 开场台词第一句是叙述,等 OK", win.mode == lw.MODE_SCRIPT and win._wait == "ok" and win._narr_pages == ["* 开场叙述"])
check("叙述框打字机: 刚开始 0 个字", int(win._narr_shown) == 0)
run(win, 0.1)
check("叙述框打字机: 0.1 秒 = 40 字/秒 -> 约 4 个字", 3 <= int(win._narr_shown) <= 5, str(win._narr_shown))
key(win, Qt.Key.Key_Z)
check("打字没打完按 OK: 先整句显示出来,不跳下一步", win._narr_complete() and win._wait == "ok" and win.mode == lw.MODE_SCRIPT)
key(win, Qt.Key.Key_Z)
check("打完再按 OK: 下一步是小花说话(窗口内气泡)", win._bubble is not None and win._bubble[0] == "你好呀" and isinstance(win._wait, tuple))
check("气泡时长 = 字数 x 38ms + 1100ms", abs(win._bubble[1] - (3 * 0.038 + 1.1)) < 1e-9 and abs(lw.say_seconds("你好呀") - 1.214) < 1e-9)
run(win, 1.1)
check("气泡还没到时间: 还在说", win.mode == lw.MODE_SCRIPT and win._bubble is not None)
run(win, 0.2)
check("气泡到时间: 脚本走完,进玩家回合(菜单)", win.mode == lw.MODE_MENU)
check("玩家回合叙述框 = turn_narr_p1", win._narr_pages == ["* 轮到你了"])
check("没有第二次 start(重复 start 不会重播开场)", (win.start(), win.mode)[1] == lw.MODE_MENU)
win.close()

win = make(lines=lines({}))
win.start()
check("缺池/空池: 安静跳过、流程照走,直接进菜单", win.mode == lw.MODE_MENU and win._narr_pages == [""])
win.close()
w2 = make(lines=lines({"open_first_lv1": []}))
w2.start()
check("空池同样安静跳过", w2.mode == lw.MODE_MENU)
w2.close()

# 长叙述分页
long_text = "* " + "很长的叙述" * 30
wl = make(lines=lines({"open_first_lv1": [{"text": long_text, "face": "neutral"}]}))
wl.start()
check("长叙述分页: 每页最多 4 行", len(wl._narr_pages) > 1 and all(len(p.split("\n")) <= 4 for p in wl._narr_pages), str(len(wl._narr_pages)))
for _ in range(len(wl._narr_pages)):
    key(wl, Qt.Key.Key_Z)
    key(wl, Qt.Key.Key_Z)
check("翻完所有页才进菜单", wl.mode == lw.MODE_MENU)
wl.close()

# ===================================================================== 4 菜单:选择 / 输入
ui = []
win = make(ui_move=lambda: ui.append("move"), ui_select=lambda: ui.append("select"))
to_menu(win)
check("进菜单: 选中 FIGHT(第 0 个)", win._sel == 0 and win.mode == lw.MODE_MENU)
key(win, Qt.Key.Key_Right)
check("→ 选下一个(ACT)", win._sel == 1)
key(win, Qt.Key.Key_D)
check("D 也行(ITEM)", win._sel == 2)
key(win, Qt.Key.Key_Down)
check("↓ 也是下一个(MERCY)", win._sel == 3)
key(win, Qt.Key.Key_Right)
check("选择循环(MERCY -> FIGHT)", win._sel == 0)
key(win, Qt.Key.Key_Left)
check("← 往回循环(FIGHT -> MERCY)", win._sel == 3)
key(win, Qt.Key.Key_A)
check("A 往回选(MERCY -> ITEM)", win._sel == 2)
key(win, Qt.Key.Key_Up)
check("↑ 往回选(ITEM -> ACT)", win._sel == 1)
check("每次移动选中项都有'移动'界面音(上面一共 7 次)", ui.count("move") == 7 and ui.count("select") == 0, str(ui))
win.close()
# 确认键:每种键各用一个新窗口(确认之后的流程由后面的提交接管,这里只看 choice_made 和确认音)
for label, k in (("Z", Qt.Key.Key_Z), ("Enter", Qt.Key.Key_Return), ("Space", Qt.Key.Key_Space)):
    ui_k = []
    wk = make(ui_select=lambda: ui_k.append("select"))
    got = []
    wk.choice_made.connect(got.append)
    to_menu(wk)
    wk._sel = 1
    key(wk, k)
    check("%s 确认选中的按钮: choice_made(act) + 确认音" % label, got == ["act"] and ui_k == ["select"], str(got))
    wk.close()
# 鼠标(同样每个动作一个新窗口)
x = lambda i: lw.BTN_PHYS_X[i] / 2.0 + 25  # noqa: E731
y = lw.BTN_PHYS_Y / 2.0 + 10
wm = make()
to_menu(wm)
mouse(wm, "move", x(3), y)
check("鼠标移到 MERCY 上: 选中它", wm._sel == 3)
mouse(wm, "move", 5, 280)
check("鼠标移到按钮外面选中项不变", wm._sel == 3)
wm.close()
wm = make()
got = []
wm.choice_made.connect(got.append)
to_menu(wm)
mouse(wm, "press", x(2), y)
check("点 ITEM: 选中并确认(choice_made item)", got == ["item"] and wm._sel == 2)
wm.close()
wm = make()
got = []
wm.choice_made.connect(got.append)
to_menu(wm)
mouse(wm, "press", 160, 150)
check("点别处(框里)不触发按钮", got == [])
wm.close()
wm = make()
got = []
wm.choice_made.connect(got.append)
to_menu(wm)
wm._click_grace_s = 0.3
mouse(wm, "press", x(0), y)
check("刚打开 0.3 秒内的点击忽略(别把点菜单的那一下当成选择)", got == [])
wm.close()
# 在脚本里不能选按钮
w4 = make()
w4.start()
chosen4 = []
w4.choice_made.connect(chosen4.append)
key(w4, Qt.Key.Key_Right)
mouse(w4, "press", x(1), y)
check("脚本在播(不是玩家回合)时,方向键/点按钮不起作用", w4._sel == 0 and chosen4 == [])
w4.close()

# ===================================================================== 5 绘制(逐像素)
win = make()
to_menu(win)
win.advance(DT)
img = win.render_frame()
bx = lambda i: lw.BTN_PHYS_X[i]  # noqa: E731
_c = ASSETS.buttons["fight"]["selected"].pixelColor(2, 1)
check("选中的 FIGHT 按钮用 selected 图(黄色边框),和素材同一个像素", phys(img, bx(0) + 2, lw.BTN_PHYS_Y + 1) == (_c.red(), _c.green(), _c.blue()) and _c.green() > 200 and _c.blue() < 120, str(phys(img, bx(0) + 2, lw.BTN_PHYS_Y + 1)))
check("没选中的按钮边框是橙色", phys(img, bx(1) + 2, lw.BTN_PHYS_Y + 1) == ORANGE and phys(img, bx(3) + 2, lw.BTN_PHYS_Y + 1) == ORANGE)
heart_img = BASSETS.heart
heart_cols = {(heart_img.pixelColor(i, j).red(), heart_img.pixelColor(i, j).green()) for i in range(16) for j in range(16) if heart_img.pixelColor(i, j).alpha() > 0}
_off = img.height() - lw.LH * 2
seen = {(img.pixelColor(lw.BTN_PHYS_X[0] + 12 + i, lw.BTN_PHYS_Y + 13 + j + _off).red(), img.pixelColor(lw.BTN_PHYS_X[0] + 12 + i, lw.BTN_PHYS_Y + 13 + j + _off).green())
        for i in range(16) for j in range(16)}
check("选中的按钮左边放红心(物理 16x16)", bool(heart_cols & seen) and (255, 0) in seen)
win._sel = 3
win.advance(DT)
img2 = win.render_frame()
check("选中换成 MERCY: 红心跟过去、FIGHT 变回橙色边框", phys(img2, bx(0) + 2, lw.BTN_PHYS_Y + 1) == ORANGE and (255, 0) in
      {(img2.pixelColor(lw.BTN_PHYS_X[3] + 12 + i, lw.BTN_PHYS_Y + 13 + j + _off).red(), img2.pixelColor(lw.BTN_PHYS_X[3] + 12 + i, lw.BTN_PHYS_Y + 13 + j + _off).green()) for i in range(16) for j in range(16)})
# 框
l, t, w_, h_ = lw.TEXT_BOX
check("文本框的白边(逻辑 3px 画在框外)", phys(img, (l - 2) * 2, (t + 30) * 2) == (255, 255, 255) and phys(img, (l + w_ + 1) * 2, (t + 30) * 2) == (255, 255, 255)
      and phys(img, (l + 50) * 2, (t - 2) * 2) == (255, 255, 255) and phys(img, (l + 50) * 2, (t + h_ + 1) * 2) == (255, 255, 255))
check("框内是黑底", phys(img, (l + w_ - 30) * 2, (t + h_ - 30) * 2) == (0, 0, 0))
check("此刻框是文本框: 弹幕框基准位置(62,24)那一带是黑的", phys(img, 70 * 2, 40 * 2) == (0, 0, 0))
# HP 条
win.ls.hp = 10
win.ls.max_hp = 20
win.advance(DT)
img = win.render_frame()
bar_w = int(round(20 * 1.5))
y_bar = (lw.STATUS_Y - 6) * 2
check("HP 条: 血量 10/20 -> 左半黄、右半红", phys(img, (96 + 5) * 2, y_bar) == (255, 225, 0) and phys(img, (96 + bar_w - 5) * 2, y_bar) == (196, 22, 28), str((phys(img, (96 + 5) * 2, y_bar), phys(img, (96 + bar_w - 5) * 2, y_bar))))
win.ls.hp = 20
win.advance(DT)
img = win.render_frame()
check("HP 满: 全黄", phys(img, (96 + bar_w - 2) * 2, y_bar) == (255, 225, 0))
win.ls.hp = 0
img = win.render_frame()
check("HP 0: 全红", phys(img, (96 + 2) * 2, y_bar) == (196, 22, 28))
win.ls.hp = 20
st2 = lr.LevelState(3)
w5 = make(state=st2)
check("第 3 关 HP 条(第 11 轮: 30 点 x1.5 = 45 逻辑像素,和第 2 关一样长;原来 40 点 = 60,量 96+55 处)", phys(w5.render_frame(), (96 + 40) * 2, y_bar) == (255, 225, 0) and phys(w5.render_frame(), (96 + 50) * 2, y_bar) != (255, 225, 0))
w5.close()
# MERCY broken 外观
win._sel = 0
win.advance(DT)
n0 = win.render_frame().copy()
win.ls.mercy_look = "broken"
n1 = win.render_frame().copy()
diff = sum(1 for yy in range(lw.BTN_PHYS_Y + _off, lw.BTN_PHYS_Y + _off + 42) for xx in range(lw.BTN_PHYS_X[3], lw.BTN_PHYS_X[3] + 110) if n0.pixel(xx, yy) != n1.pixel(xx, yy))
check("mercy_look=broken: MERCY 按钮换成 broken 图(其它三个按钮不变)", diff > 100 and all(n0.pixel(xx, lw.BTN_PHYS_Y + 20) == n1.pixel(xx, lw.BTN_PHYS_Y + 20) for xx in range(lw.BTN_PHYS_X[0], lw.BTN_PHYS_X[0] + 110)), str(diff))
win.ls.mercy_look = "normal"
# act broken 中心对齐
check("act_broken(112x44)按中心对齐不出窗口", lw.BTN_PHYS_X[1] - 1 >= 0 and lw.BTN_PHYS_Y - 1 >= 0 and lw.BTN_PHYS_Y + 43 <= lw.LH * 2)
win.close()

# ===================================================================== 6 框变形
win = make()
to_menu(win)
done = []
win.morph_to(lw.ARENA_BOX, lambda: done.append(1))
check("变形中: 还没到位、回调没触发", win._morphing() and done == [])
t0 = 0.0
while win._morphing() and t0 < 3.0:
    win.advance(DT)
    t0 += DT
r = win.arena_rect
check("变形到出招框(110,3,100,70),1.5 秒内到位,回调只触发一次", [round(v) for v in r] == [110, 3, 100, 70] and t0 < 1.5 and done == [1], "%s %.2f" % (r, t0))
win.advance(DT)
check("到位后吸附到精确值", win.arena_rect == (110.0, 3.0, 100.0, 70.0) and done == [1])
win.morph_to(lw.ARENA_BOX, lambda: done.append(2))
win.advance(DT)
check("已经在目标位置: 不再变形", not win._morphing())
win.morph_to(lw.TEXT_BOX)
win.advance(DT)
mid = win.render_frame()
check("变形中画面正常出图", mid.width() == 640)
win.close()

# ===================================================================== 7 暂停 / 失焦
win = make()
to_menu(win)
win._set_narr("* 这是一句话")
shown0 = win._narr_shown
ev = QEvent(QEvent.Type.WindowDeactivate)
win.event(ev)
check("失焦: 暂停(by_focus)", win.paused and win._paused_by_focus)
run(win, 0.5)
check("暂停时打字机/计时都不走", win._narr_shown == shown0)
b0 = [ "x", 5.0]
win._bubble = list(b0)
run(win, 0.5)
check("暂停时气泡倒计时也不走", win._bubble[1] == 5.0)
win._bubble = None
img = win.render_frame()
check("暂停画面: 半透明黑罩住画面(框内文字被盖住)", phys(img, 100, 100) == (0, 0, 0))
mouse(win, "press", 100, 100)
check("暂停时点一下窗口 = 继续", not win.paused)
run(win, 0.2)
check("继续后打字机又走起来", win._narr_shown > shown0)
key(win, Qt.Key.Key_P)
check("P 键暂停", win.paused and not win._paused_by_focus)
key(win, Qt.Key.Key_Escape)
check("暂停时 Esc 继续", not win.paused)
closed = []
win.closed.connect(lambda: closed.append(1))
key(win, Qt.Key.Key_Escape)
check("没暂停时 Esc 退出(关窗口并发 closed)", win._closing and closed == [1])

win = make()
stops = []
win2 = make(sfx_stop=lambda: stops.append(1))
win2.close()
check("关窗口时停掉 game over 音乐(sfx_stop)", stops == [1])
win = make()
closed = []
win.closed.connect(lambda: closed.append(1))
to_menu(win)
win.advance(DT)
mouse(win, "move", 307, 14 - win._view_oy())  # × 画在窗口右上角(窗口坐标 307,14);mouse() 收的是视图坐标
check("鼠标移到右上角 × 上: 高亮", win._hover_close)
mouse(win, "press", 307, 14 - win._view_oy())
check("点右上角 ×: 退出", win._closing and closed == [1])

# ===================================================================== 8 预览占位框 / attached
win = make()
to_menu(win)
win._bubble = ["哈哈哈", 3.0]
win.advance(DT)
img = win.render_frame()
def raw(img_, x, y):  # 窗口坐标(物理像素),不加预览偏移
    c = img_.pixelColor(int(x), int(y))
    return (c.red(), c.green(), c.blue())


fx0, fy0, fw_, fh_ = lw.FLOWEY_BOX
check("预览: 窗口上方那一条画着真的小花图(assets/faces 的表情;图的位置不是黑的)",
      any(raw(img, (fx0 + 34) * 2 + dx, (fy0 + 50) * 2 + dy) != (0, 0, 0) for dx in range(-20, 21, 5) for dy in range(-20, 21, 5)))
check("预览: 小花图在窗口上方那一条里(底边 = 地面 y=110,在按钮/框的区域上面)", fy0 + fh_ <= lw.PREVIEW_TOP and raw(img, 160, (lw.PREVIEW_TOP + 40) * 2) != (255, 255, 255))
_head = fy0 + fh_ * 0.3  # 小花头部的高度(窗口坐标);气泡一行字: 高 34,尖角正对着头
check("预览: 气泡是原版式白气泡(圆角白底主体,黑边在黑底上看不出来,所以查白底;在小花图右边)",
      raw(img, (lw.BUBBLE_PREVIEW_X + 100) * 2, (_head - 14) * 2) == (255, 255, 255) and raw(img, (lw.BUBBLE_PREVIEW_X + lw.BUBBLE_PREVIEW_W - 20) * 2, (_head - 12) * 2) == (255, 255, 255))
check("预览: 气泡左边正中伸出一个指向小花的尖角(尖角里是白色,同一高度往上 10 像素就是黑底)",
      raw(img, (lw.BUBBLE_PREVIEW_X - 6) * 2, _head * 2) == (255, 255, 255) and raw(img, (lw.BUBBLE_PREVIEW_X - 6) * 2, _head * 2 - 10) == (0, 0, 0))
check("预览: 尖角只在正中一小块(主体左边最上一行的左外侧没有白色)", all(raw(img, x, int(_head - 17) * 2 + 2) == (0, 0, 0) for x in range((lw.BUBBLE_PREVIEW_X - 12) * 2, lw.BUBBLE_PREVIEW_X * 2 - 4)))
win.close()
att = make(attached=True)
said = []
att.said_line.connect(lambda text, face, pool: said.append((text, face, pool)))
att.start()
key(att, Qt.Key.Key_Z)
key(att, Qt.Key.Key_Z)
check("attached: 小花的话只通过 said_line 信号交出去(文字/表情/池名),窗口里不画气泡", said == [("你好呀", "smile", "open_first_lv1")] and att._bubble is None and att._wait == "say", str(said))
run(att, 1.0)
check("attached: 在等 say_finished,不会自己往下走", att.mode == lw.MODE_SCRIPT and att._wait == "say")
att.say_finished()
check("attached: say_finished() 之后进玩家回合", att.mode == lw.MODE_MENU)
img = att.render_frame()
check("attached: 不画小花占位框", phys(img, 17 * 2, 248 * 2) == (0, 0, 0) and phys(img, 80 * 2, 250 * 2) == (0, 0, 0))
att.close()
att2 = make(attached=True)
att2.start()
key(att2, Qt.Key.Key_Z)
key(att2, Qt.Key.Key_Z)
run(att2, lw.say_seconds("你好呀") + 3.0 - 0.2)
waiting = att2._wait == "say"
run(att2, 0.4)
check("attached: say_seconds(text) + 3 秒没等到 say_finished 就兜底继续(之前一直在等)", waiting and att2.mode == lw.MODE_MENU)
att2.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡窗口用例全部通过")
sys.exit(0)

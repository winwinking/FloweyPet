# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 的 GAME OVER 全屏画面和新素材目录 assets/level/:
死亡后整个关卡窗口变成黑底,上方居中画 assets/level/gameover.png(1x,整数倍),下面一行叙述(gameover_narr),再下面选项
(再来一次 / 退出;教学关圈里死了是 回时间线 / 退出),选中项前面放红心;按钮、HP 行、框在这个画面都不画;gameover.wav 照旧。
素材: assets/level/gameover.png + assets/level/bubble/ 13 张原版气泡,不在 assets/battle/ 里,build_release.py REQUIRED 有哨兵。

Run:  QT_QPA_PLATFORM=offscreen python test_level_gameover_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelgo_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402
import paths  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from level_assets import LevelAssets  # noqa: E402
from level_lines import LevelLines  # noqa: E402

level_lines.log_message = lambda *a, **k: None
FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


ASSETS = LevelAssets()
BASSETS = BattleAssets()
POOLS = {
    "gameover_narr": [{"text": ["* 你死了。"], "face": ["neutral"]}],
    "turn_narr_p1": [{"text": ["* 轮到你了"], "face": ["neutral"]}],
}


def make(sfx=None, **kw):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 1
    kw.setdefault("level", 1)
    w = lw.LevelWindow(progress=pr, god=False, seed=1, assets=ASSETS, battle_assets=BASSETS, lines=LevelLines(pools=dict(POOLS)), sfx_play=sfx, **kw)
    w._click_grace_s = 0.0
    return w


def phys(img, x, y):
    c = img.pixelColor(int(x), int(y))
    return (c.red(), c.green(), c.blue())


def key(w, k):
    w.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def mouse(w, kind, lx, ly):
    pos = QPointF(lx * w.width() / 320.0, ly * w.height() / float(w._canvas_h()))
    if kind == "move":
        w.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    else:
        b = Qt.MouseButton.LeftButton
        w.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, b, b, Qt.KeyboardModifier.NoModifier))


# ===================================================================== 素材
g = ASSETS.gameover
check("gameover.png 640x240、放在 assets/level/(不在 assets/battle/)", (g.width(), g.height()) == (640, 240) and (paths.LEVEL_ASSETS_DIR / "gameover.png").is_file()
      and not (paths.BATTLE_ASSETS_DIR / "gameover.png").exists())
bubbles = sorted(q.name for q in (paths.LEVEL_ASSETS_DIR / "bubble").glob("*.png"))
check("assets/level/bubble/ 有 13 张原版气泡", len(bubbles) == 13 and "spr_blconwd_0.png" in bubbles, str(bubbles))
check("assets/battle/ 里没有多出关卡的素材(test_battle_assets 钉死的清单没动)", not any("level" in str(q) or "bubble" in str(q) for q in paths.BATTLE_ASSETS_DIR.rglob("*")))
check("build_release.py REQUIRED 有哨兵 assets/level/gameover.png", '"assets/level/gameover.png"' in (ROOT / "tools" / "build_release.py").read_text(encoding="utf-8"))
check("窗口宽 = 640 物理像素 = gameover.png 的宽(整数倍 1x)", lw.W * lw.SCALE == g.width())

# ===================================================================== 死亡 -> GAME OVER 全屏
sfx = []
w = make(sfx.append)
w.start()
w._enter_over()
check("进 game over: 画面类型是全屏 game over、放 gameover.wav", w._gameover_view() and sfx.count("gameover") == 1 and w.mode == lw.MODE_OVER)
check("选项: 再来一次 / 退出", w._rows() == [("再来一次", True), ("退出", True)])
img = w.render_frame()
iy, ny, r0 = w._go_layout()
same = sum(1 for dx in range(0, 640, 23) for dy in range(0, 240, 7) if (img.pixel(dx, iy * 2 + dy) & 0xFFFFFF) == (g.pixel(dx, dy) & 0xFFFFFF))
nonblack = sum(1 for dx in range(0, 640, 23) for dy in range(0, 240, 7) if (g.pixel(dx, dy) & 0xFFFFFF) != 0)
check("上方画着 gameover.png(1x,和素材逐像素一致)", nonblack > 20 and same == len(range(0, 640, 23)) * len(range(0, 240, 7)), "%d/%d" % (same, nonblack))
check("图水平居中(窗口宽 = 图宽,从 x=0 画)", (img.width(), g.width()) == (640, 640))
band = [phys(img, x, ny * 2 - 8) for x in range(200, 440, 2)]
check("图下面一行叙述(有白色文字像素)", any(c == (255, 255, 255) for c in band))
check("叙述在图的下面、选项在叙述下面", iy * 2 + 240 <= ny * 2 and r0 > ny)
hh = BASSETS.heart
rr = w._row_rects()[0]
red = [(x, y) for x in range(int((160 - w._text_width("再来一次") / 2 - 26) * 2), int((160 - w._text_width("再来一次") / 2) * 2)) for y in range(int((rr.y() - 4) * 2), int((rr.y() + 18) * 2)) if phys(img, x, y) == (255, 0, 0)]
check("选中项('再来一次')前面有红心", len(red) > 20)
rr2 = w._row_rects()[1]
red2 = [(x, y) for x in range(150, 250) for y in range(int((rr2.y() - 4) * 2), int((rr2.y() + 18) * 2)) if phys(img, x, y) == (255, 0, 0)]
check("没选中的那行前面没有红心", not red2)
# 别的都不画: 框的白边、HP 行(黄/红条)、按钮
tx, ty, tw, th = lw.TEXT_BOX
check("不画框(文本框左右白边的位置是黑的)", phys(img, (tx - 2) * 2, (ty + 30) * 2) == (0, 0, 0) and phys(img, (tx + tw + 1) * 2, (ty + 30) * 2) == (0, 0, 0))
colors = {phys(img, x, y) for x in range(0, 640, 3) for y in range(lw.BTN_PHYS_Y, lw.BTN_PHYS_Y + 42, 3)}
check("不画四个按钮(按钮那一带只有黑色/文字色,没有按钮的橙色边框)", (255, 127, 39) not in colors, str(colors))
yel_bar = [phys(img, x, (lw.STATUS_Y - 6) * 2) for x in range(190, 330, 3)]
check("不画 HP 行(没有 HP 条的黄/红色)", (255, 225, 0) not in yel_bar and (196, 22, 28) not in yel_bar)
check("预览里的小花占位框也不画(灰色虚线位置是黑的)", phys(img, 17 * 2, 248 * 2) == (0, 0, 0) and phys(img, 40 * 2, 248 * 2) == (0, 0, 0))

# 选择 / 鼠标
key(w, Qt.Key.Key_Down)
check("↓ 选到'退出'", w._row_sel == 1)
key(w, Qt.Key.Key_Up)
mouse(w, "move", 160, w._row_rects()[1].y() + 6)
check("鼠标移到'退出'上选中它", w._row_sel == 1)
mouse(w, "press", 160, w._row_rects()[0].y() + 6)
check("鼠标点'再来一次': 本关从头(回到开场台词/玩家回合),不再是 game over 画面", not w._gameover_view())
w.close()

w = make()
w.start()
w._enter_over()
closed = []
w.closed.connect(lambda: closed.append(1))
key(w, Qt.Key.Key_Down)
key(w, Qt.Key.Key_Z)
check("选'退出': 关窗口", w._closing and closed == [1])

# 教学关圈里死了: 回时间线 / 退出
w = make()
w._tut = object()
w._enter_over()
check("教学关圈里死了: 全屏 game over,选项 回时间线 / 退出", w._gameover_view() and w._rows_kind == "tut_over" and w._rows() == [("回时间线", True), ("退出", True)], str(w._rows()))
img = w.render_frame()
check("教学关的 game over 也画 GAME OVER 大字", sum(1 for dx in range(0, 640, 23) for dy in range(0, 240, 7)
                                           if (img.pixel(dx, w._go_layout()[0] * 2 + dy) & 0xFFFFFF) == (g.pixel(dx, dy) & 0xFFFFFF)) == len(range(0, 640, 23)) * len(range(0, 240, 7)))
w._tut = None
w.close()

# 别的画面不是全屏 game over
w = make()
w.start()
check("普通画面(没死)不是全屏 game over", not w._gameover_view())
w._rows_kind = "bored"
w.mode = lw.MODE_END
check("腻了结局画面不是全屏 game over", not w._gameover_view())
w.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("GAME OVER 全屏用例全部通过")
sys.exit(0)

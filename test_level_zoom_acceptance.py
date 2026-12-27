# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 8 轮: 关卡窗口(预览 / 正式)拖边 / 角等比例缩放。
Run:  QT_QPA_PLATFORM=offscreen python test_level_zoom_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelzoom_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QPoint, QPointF, QRect, Qt  # noqa: E402
from PyQt6.QtGui import QGuiApplication, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_save  # noqa: E402
import level_window as lw  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


def mk(**kw):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 1
    return lw.LevelWindow(progress=pr, **kw)


def mouse(w, kind, x, y, gx=None, gy=None):
    gx = x + w.x() if gx is None else gx
    gy = y + w.y() if gy is None else gy
    btn = Qt.MouseButton.NoButton if kind == "move" else Qt.MouseButton.LeftButton
    typ = {"press": QMouseEvent.Type.MouseButtonPress, "release": QMouseEvent.Type.MouseButtonRelease,
           "move": QMouseEvent.Type.MouseMove}[kind]
    ev = QMouseEvent(typ, QPointF(x, y), QPointF(gx, gy), btn, btn, Qt.KeyboardModifier.NoModifier)
    {"press": w.mousePressEvent, "release": w.mouseReleaseEvent, "move": w.mouseMoveEvent}[kind](ev)


win = mk()
win._click_grace_s = 0.0
win.move(100, 100)
win.show()
app.processEvents()
bw, bh = win.width(), win.height()
check("默认大小 = 最小大小(缩放倍数 1.0),宽高比 = 画面比例", win.minimumSize().width() == bw and abs(win.zoom - 1.0) < 1e-6 and (bw, bh) == (640, (lw.LH + lw.PREVIEW_TOP) * 2), (bw, bh))
av = QGuiApplication.primaryScreen().availableGeometry()
check("最大 = 屏幕可用区域放得下的最大倍数(比例不变)", win.maximumSize().width() <= av.width() and win.maximumSize().height() <= av.height() and abs(win.maximumSize().height() / win.maximumSize().width() - bh / bw) < 0.01, (win.maximumSize(), av))

# 拖右下角放大
mouse(win, "press", bw - 2, bh - 2)
check("右下角按下 = 开始缩放(不是点按钮)", win._rs is not None)
mouse(win, "move", bw + 100, bh + 10, win.x() + bw + 100, win.y() + bh + 10)
check("拖右下角: 等比例放大(宽高比不变,左上角不动)", win.width() > bw and abs(win.height() / win.width() - bh / bw) < 0.01 and (win.x(), win.y()) == (100, 100), (win.width(), win.height(), win.x(), win.y()))
got = []
win.zoom_changed.connect(got.append)
mouse(win, "release", 0, 0)
check("松开鼠标发 zoom_changed(记大小用),倍数 > 1", len(got) == 1 and got[0] > 1.0 and abs(got[0] - win.zoom) < 1e-6, got)
z1 = win.zoom
# 缩到比最小还小: 夹在最小
mouse(win, "press", win.width() - 2, win.height() - 2)
mouse(win, "move", 0, 0, win.x() - 500, win.y() - 500)
check("缩小不会小过默认大小", win.width() == bw and win.height() == bh, (win.width(), win.height()))
mouse(win, "release", 0, 0)
# 左上角: 右下角不动
win.set_zoom(1.5)
rb = (win.x() + win.width(), win.y() + win.height())
mouse(win, "press", 2, 2)
mouse(win, "move", 30, 30, win.x() + 30, win.y() + 30)
check("拖左上角: 右下角不动", (win.x() + win.width(), win.y() + win.height()) == rb and win.width() < int(bw * 1.5), (win.geometry(), rb))
mouse(win, "release", 0, 0)
# 拖边(右边)
win.set_zoom(1.0)
mouse(win, "press", win.width() - 2, win.height() // 2)
mouse(win, "move", 0, 0, win.x() + win.width() + 80, win.y() + win.height() // 2)
check("拖右边: 也是等比例", win.width() > bw and abs(win.height() / win.width() - bh / bw) < 0.01, (win.width(), win.height()))
mouse(win, "release", 0, 0)

# 任意大小下鼠标坐标换算对
win.set_zoom(2.0)
x, y = win._to_logic(QPointF(win.width() / 2, win.height() / 2))
check("2 倍大小下 _to_logic: 窗口中心 = 逻辑坐标中心", abs(x - 160) < 0.6 and abs(y + win._view_oy() - (win._canvas_h() / 2.0)) < 0.6, (x, y))
img = win.grab().toImage()
check("2 倍大小画面按最近邻放大(整张图尺寸 = 窗口大小)", (img.width(), img.height()) == (win.width(), win.height()), (img.width(), img.height()))
# 点在边缘感应区之外的按钮 / 小花那块区域拖窗口
win.set_zoom(1.0)
win.move(300, 200)
n_got = len(got)
mouse(win, "press", 320, 40)
check("按住上方小花那块区域 = 开始拖窗口", win._drag is not None)
mouse(win, "move", 0, 0, win.x() + 320 + 50, win.y() + 40 + 30)
mouse(win, "release", 0, 0)
check("拖动后窗口跟着挪(+50, +30)", (win.x(), win.y()) == (350, 230), (win.x(), win.y()))
check("拖动窗口不发 zoom_changed(位置不记)", len(got) == n_got)
# 拖动阈值: 按下后挪不到 4 窗口像素就松开 = 普通点击(脚本画面点一下推进台词);挪够 4 像素才拖窗口
win.move(300, 200)
clicks = []
win._press_ok = lambda: clicks.append(1)
win._click_grace_s = 0.0
win.mode = lw.MODE_SCRIPT
pos0 = (win.x(), win.y())
mouse(win, "press", 320, 40)
mouse(win, "move", 0, 0, win.x() + 320 + 2, win.y() + 40 + 2)
check("挪 < 4 像素: 还没开始拖(窗口没动)", (win.x(), win.y()) == pos0 and win._drag is not None and not win._drag["moved"])
mouse(win, "release", 320, 40)
check("挪 < 4 像素就松开 = 普通点击: 走原来的点击逻辑(脚本画面推进台词)", clicks == [1] and win._drag is None and (win.x(), win.y()) == pos0, (clicks, win._drag))
mouse(win, "press", 320, 40)
mouse(win, "move", 0, 0, win.x() + 320 + 4, win.y() + 40)
check("挪 >= 4 像素: 开始拖窗口", win._drag["moved"] and win.x() == pos0[0] + 4, (win.x(), win._drag))
mouse(win, "move", 0, 0, win.x() + 320 + 1, win.y() + 40)
mouse(win, "release", 0, 0)
check("拖过的不算点击(不推进台词)", clicks == [1], clicks)
win.mode = lw.MODE_END
del win._press_ok
# 弹幕进行中: 鼠标控制红心,不拖窗口、不缩放
win.mode = lw.MODE_WAVE
win._paused = False
from unittest.mock import MagicMock
win._battle = MagicMock()
mouse(win, "press", 320, 40)
mouse(win, "press", win.width() - 2, win.height() - 2)
check("弹幕进行中按小花区域 / 边角都不拖窗口、不缩放", win._drag is None and win._rs is None)
win._battle = None
win.mode = lw.MODE_END
win.close()

# × 按钮随大小走
wx = mk()
wx._click_grace_s = 0.0
wx.move(50, 50)
wx.show()
wx.set_zoom(1.25)
cr = wx._close_rect()
sx = wx.width() / 320.0
closed = []
wx.closed.connect(lambda: closed.append(1))
mouse(wx, "press", (cr.x() + cr.width() / 2) * sx, (cr.y() + wx._view_oy() + cr.height() / 2) * wx.height() / wx._canvas_h())
check("× 按钮在放大后位置对、没被边缘感应区 / 拖动区吃掉(按下不进缩放也不拖窗口,窗口关了)", wx._rs is None and wx._drag is None and len(closed) == 1, (wx._rs, wx._drag, closed))
wx._rs = None


# 保存的缩放倍数
w2 = mk(zoom=1.5)
want_z = min(1.5, w2._max_zoom())  # 离屏测试屏幕只有 800 宽,放不下 1.5 倍时按屏幕夹
check("zoom 参数: 按保存的倍数开窗(放不下就夹)", abs(w2.zoom - want_z) < 0.02 and abs(w2.width() - 640 * want_z) <= 1, (w2.width(), w2.zoom))
w2.close()
w3 = mk(zoom=99.0)
check("保存的倍数太大: 夹到屏幕放得下的最大", w3.width() <= av.width() and w3.height() <= av.height(), (w3.size(), av))
w3.close()
w4 = mk(zoom=0.3)
check("保存的倍数太小 / 乱写: 夹到 1.0", abs(w4.zoom - 1.0) < 1e-6, w4.zoom)
w4.close()
w5 = mk(zoom="x")
check("保存的倍数不是数字: 当 1.0", abs(w5.zoom - 1.0) < 1e-6)
w5.close()

# 放大后 game over 撑高: 比例不乱,仍在屏内
w6 = mk(zoom=1.5)
w6.move(10, 10)
w6.show()
w6.mode = lw.MODE_END
w6._end_kind = "gameover"
try:
    w6.render_frame()
except Exception as e:  # noqa: BLE001
    check("放大后进 game over 画面不报错", False, e)
check("放大后窗口宽高比 = 当前画面的逻辑比例", abs(w6.width() / float(w6.height()) - 320.0 / w6._canvas_h()) < 0.01, (w6.size(), w6._canvas_h()))
w6.close()

# 附着布局(不再用)保持固定大小
a = mk(attached=True, zoom=2.0)
check("附着布局固定大小、不吃 zoom", a.minimumSize() == a.maximumSize() and a.width() == 640)
a.close()

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

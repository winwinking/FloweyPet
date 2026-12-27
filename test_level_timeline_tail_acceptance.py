# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 9 轮: 时间线(选关画面)—— 关卡列表从 level_data 读;没解锁的灰色、红心跳过、点了没反应;
最下面一行灰色 "* ……待续" 选不了。
Run:  QT_QPA_PLATFORM=offscreen python test_level_timeline_tail_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_timelinetail_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PyQt6.QtCore import QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_data as D  # noqa: E402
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


def make(unlocked):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = unlocked
    win = lw.LevelWindow(progress=pr)
    win._click_grace_s = 0.0
    win._enter_timeline()
    win.show()
    app.processEvents()
    return win


def click(win, x, y):
    ev = QMouseEvent(QMouseEvent.Type.MouseButtonPress, QPointF(x, y), QPointF(x, y), Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    win.mousePressEvent(ev)


def key(win, k):
    from PyQt6.QtGui import QKeyEvent
    from PyQt6.QtCore import QEvent
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def px(img, x, y):
    c = img.pixelColor(int(x), int(y))
    return c.red(), c.green(), c.blue()


def band_has(img, r, base_off, pred, tail=False):
    """行 r 文字所在的横带里有没有满足 pred 的像素(物理)。"""
    oy = lw.PREVIEW_TOP
    y0 = int((r.y() + oy + 13) * 2 - 17) if not tail else int((base_off + oy) * 2 - 17)
    y1 = y0 + 20  # 只取这一行自己的墨迹(基线上 17 ~ 下 3 物理像素),不碰上下相邻行
    return any(pred(px(img, x, y)) for y in range(y0, y1) for x in range(int((r.x() + 2) * 2), int((r.x() + 100) * 2)))


gray = lambda c: 60 < c[0] < 110 and abs(c[0] - c[1]) < 6 and abs(c[1] - c[2]) < 6  # noqa: E731
white = lambda c: c[0] > 200 and c[1] > 200 and c[2] > 200  # noqa: E731

# ---- 数据: 关卡列表只从 level_data 来
check("level_data.timeline_entries() = 按关号排序的 (关号, 名字)", D.timeline_entries() == [(1, "第 1 关"), (2, "第 2 关"), (3, "第 3 关")], D.timeline_entries())
check("level_save.LEVEL_COUNT 从 LEVELS 算出来", level_save.LEVEL_COUNT == len(D.LEVELS))
src = (Path(__file__).resolve().parent / "src" / "level_window.py").read_text(encoding="utf-8")
check("时间线画面代码里没写死 '第 %d 关' 和关数", '"第 %d 关"' not in src and "range(1, 4)" not in src)

# ---- 只解锁第 1 关
win = make(1)
rows = win._rows()
check("只解锁第 1 关: 第 1 关能选、第 2、3 关置灰(不能选)", [ok for _, ok in rows] == [True, False, False] and win._row_sel == 0)
img = win.render_frame()
r = win._row_rects()
check("第 1 关白字、第 2 / 3 关灰字", band_has(img, r[0], 0, white) and not band_has(img, r[1], 0, white) and band_has(img, r[1], 0, gray) and band_has(img, r[2], 0, gray))
tail_base = win._timeline_baseline(len(rows))
tail_r = r[-1]
check("最下面一行灰色的 '* ……待续'(灰字、没有白字)", band_has(img, tail_r, tail_base, gray, tail=True) and not band_has(img, tail_r, tail_base, white, tail=True))
check("待续行在框里面(基线 + 下沿 <= 框高 70)", tail_base + 3 <= lw.TEXT_BOX[3], tail_base)
key(win, Qt.Key.Key_Down)
check("按下: 红心跳过灰色的关和待续行,停在原地", win._row_sel == 0)
key(win, Qt.Key.Key_Up)
check("按上: 同样停在原地", win._row_sel == 0)
before = (win._rows_kind, win.mode)
click(win, r[1].x() + 10, r[1].y() + 5)
check("点灰色的第 2 关: 没反应(还在时间线、红心没挪)", (win._rows_kind, win.mode) == before and win._row_sel == 0)
click(win, tail_r.x() + 10, tail_base - 13 + 5)
check("点 '待续' 行: 没反应", (win._rows_kind, win.mode) == before and win._row_sel == 0)
win.close()

# ---- 解锁到 2: 红心只在 1、2 之间走
win = make(2)
check("解锁到 2: 初始红心在最后一个解锁的关(第 2 关)", win._row_sel == 1)
key(win, Qt.Key.Key_Down)
check("按下: 第 3 关灰、待续不是选项,绕回第 1 关", win._row_sel == 0)
win.close()

# ---- 数据驱动: 加第 4 关只改数据
import copy  # noqa: E402

orig_levels, orig_titles = dict(D.LEVELS), dict(D.LEVEL_TITLES)
D.LEVELS[4] = D.LEVELS[3]
level_save.LEVEL_COUNT = len(D.LEVELS)  # 真实运行里它在 import 时就按 LEVELS 算好了;这里是运行中改数据,手动同步
D.LEVEL_TITLES[4] = "第 4 关·测试"
win = make(4)
rows = win._rows()
check("数据里加第 4 关: 时间线自动多一行,名字取自 LEVEL_TITLES", [l for l, _ in rows] == ["第 1 关", "第 2 关", "第 3 关", "第 4 关·测试"] and all(ok for _, ok in rows), rows)
tb = win._timeline_baseline(len(rows))
check("4 关 + 待续仍塞在框里(行距收紧)", tb + 3 <= lw.TEXT_BOX[3] and win._timeline_baseline(1) - win._timeline_baseline(0) >= 10, tb)
picked = []
win._pick_from_timeline = lambda n: picked.append(n)
win._row_sel = 3
win._confirm_row()
check("选第 4 项 -> 进的是关号 4(关号取自数据,不是行号 + 1 写死)", picked == [4], picked)
win.close()
D.LEVELS.clear()
D.LEVELS.update(orig_levels)
D.LEVEL_TITLES.clear()
D.LEVEL_TITLES.update(orig_titles)
level_save.LEVEL_COUNT = len(D.LEVELS)

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

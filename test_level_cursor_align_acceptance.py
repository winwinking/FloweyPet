# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 9 轮: 选项前的红心和同一行文字垂直居中(差 <= 1 逻辑像素)。
测的是真正画出来的像素: 红心(纯红)的竖直中心 vs 同一行文字(白 / 黄 / 灰)墨迹的竖直中心。
Run:  QT_QPA_PLATFORM=offscreen python test_level_cursor_align_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelcursor_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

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


def is_red(c):
    return c.red() > 200 and c.green() < 60 and c.blue() < 60


def is_text(c):
    return (c.red() > 60 or c.green() > 60) and not is_red(c)


def measure(win, r, label):
    """返回 (红心竖直中心, 文字竖直中心),单位逻辑像素;找不到返回 None。"""
    img = win.render_frame()
    oy = 0 if win._gameover_view() else win._view_oy()
    base = (r.y() + oy + 13) * 2  # 文字基线(物理)
    top, bot = int(base - 20), int(base + 5)
    if win._gameover_view():
        tw = win._text_width(label)
        hx0, hx1 = int((160 - tw / 2.0 - 24) * 2), int((160 - tw / 2.0 - 2) * 2)
        tx0, tx1 = int((160 - tw / 2.0) * 2), int((160 + tw / 2.0) * 2) + 2
    else:
        hx0, hx1 = int((r.x() - 16) * 2), int(r.x() * 2)
        tx0, tx1 = int((r.x() + 2) * 2), int((r.x() + r.width()) * 2)
    hy = [y for y in range(top - 8, bot + 8) for x in range(hx0, hx1) if is_red(img.pixelColor(x, y))]
    ty = [y for y in range(top, bot) for x in range(tx0, tx1) if is_text(img.pixelColor(x, y))]
    if not hy or not ty:
        return None
    return ((min(hy) + max(hy) + 1) / 4.0, (min(ty) + max(ty) + 1) / 4.0)


def setup(kind):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 3
    win = lw.LevelWindow(progress=pr)
    win._new_state(1)
    win._reset_window_state()
    if kind == "timeline":
        win._enter_timeline()
        return win
    mode = {"act": lw.MODE_ACT, "item": lw.MODE_ITEM, "over": lw.MODE_OVER, "bored": lw.MODE_END, "clear": lw.MODE_END, "tut_over": lw.MODE_OVER}[kind]
    win._rows_kind = kind
    win.mode = mode
    win._set_narr("")
    return win


for kind in ("act", "item", "timeline", "over", "tut_over", "bored", "clear"):
    win = setup(kind)
    rows = win._rows()
    rects = win._row_rects()
    ok_all, details = True, []
    for i, ((label, enabled), r) in enumerate(zip(rows, rects)):
        if not enabled:
            continue
        win._row_sel = i
        m = measure(win, r, label)
        if m is None or abs(m[0] - m[1]) > 1.0:
            ok_all = False
        details.append((label, m))
    check("%s: 每一行红心中心和文字中心竖直差 <= 1 逻辑像素(共 %d 行)" % (kind, len(rows)), ok_all and details, details)
    win.close()

# 四个按钮上的红心没动过(本来就对的别动)
win = setup("act")
check("按钮上的红心位置还是 (BTN_PHYS_X+12, BTN_PHYS_Y+13)", "BTN_PHYS_X[i] + 12, BTN_PHYS_Y + 13" in (Path(__file__).resolve().parent / "src" / "level_window.py").read_text(encoding="utf-8"))
win.close()
print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

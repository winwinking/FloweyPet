# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 9 轮: 关卡窗口里小花的默认表情 = 桌面待机微笑(第 10 轮: 改成 get_face("smile"),不再用 idle_frames —— idle 第 0 帧是待机动画里往上拉伸的一帧,脸被拉长)。
Run:  QT_QPA_PLATFORM=offscreen python test_level_idle_face_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelidle_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QRect  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_save  # noqa: E402
import level_window as lw  # noqa: E402
from pet_fx import body_center_x  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


def make():
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 1
    win = lw.LevelWindow(progress=pr)
    win.show()
    app.processEvents()
    return win


def flowey_crop(win):
    """窗口里小花图所在那一块的像素(物理)。"""
    img = win.render_frame()
    x0, y0, w, h = lw.FLOWEY_BOX
    return img.copy(QRect(int((win._flowey_x0f()) * 2) - 4, y0 * 2, w * 2 + 8, h * 2))


def ref(win, pm):
    """把某张图画到和窗口一样的位置(黑底)得到的参考像素。"""
    from PyQt6.QtGui import QColor, QImage, QPainter
    x0, y0, w, h = lw.FLOWEY_BOX
    img = QImage(int(w * 2 + 8), int(h * 2), QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    p.drawPixmap(4 + int(win._flowey_x0f() * 2) - int(win._flowey_x0f() * 2), 0, pm)
    p.end()
    return img


win = make()
sprites = win._preview_sprites()
idle0 = sprites.get_face("smile", 0)  # 第 9 轮是 idle_frames[0];第 10 轮改成 smile
neutral = sprites.get_face("neutral", 0)
check("默认表情画的是 smile 帧(它和 neutral 帧不是同一张图)", idle0.toImage() != neutral.toImage())
check("默认表情字符串仍是 neutral(其它逻辑 / 测试照旧)", win._flowey_face == "neutral")
c0 = flowey_crop(win)
x0 = int(win._flowey_x0f() * 2)
fx, fy, fw, fh = lw.FLOWEY_BOX


def matches(crop, pm):
    """crop(窗口画面里的小花区域)和 pm 画在黑底上完全一样(逐像素,透明处 = 黑底,位置按 x0 对齐;半透明边缘不比)。"""
    im = pm.toImage()
    for y in range(im.height()):
        for x in range(im.width()):
            c = im.pixelColor(x, y)
            if 0 < c.alpha() < 250:
                continue
            want = (c.red(), c.green(), c.blue()) if c.alpha() >= 250 else (0, 0, 0)
            got = crop.pixelColor(x + 4, y)
            if (got.red(), got.green(), got.blue()) != want:
                return False
    return True


check("窗口刚打开的那一帧起,窗口里画的小花 = smile", matches(c0, idle0))
check("不是 neutral 那张", not matches(c0, neutral))

# 台词指定了别的表情: 换;说完回待机微笑
win._speak("哼哼", "angry", "open_first_lv1")
win.advance(0.05)
c1 = flowey_crop(win)
check("台词指定了 angry: 画的是 angry 脸(不是 smile)", matches(c1, sprites.get_face("angry", 0)) and not matches(c1, idle0))
# 说完
win._bubble = [win._bubble[0], 0.0] if win._bubble else None
for _ in range(5):
    win.advance(0.05)
c2 = flowey_crop(win)
check("这句说完、没有别的台词指定表情: 回到 smile", win._flowey_face == "neutral" and matches(c2, idle0), win._flowey_face)
win._speak("嗯", "smile", "open_first_lv1")
win.advance(0.05)
check("台词指定 smile: 画的就是 smile(和默认一样)", matches(flowey_crop(win), sprites.get_face("smile", 0)))
win._speak("嗯", "neutral", "open_first_lv1")
win.advance(0.05)
check("台词里写 neutral: 也画 smile(Jo 定的)", matches(flowey_crop(win), sprites.get_face("smile", 0)) and not matches(flowey_crop(win), neutral))

# 身体中心仍按 neutral 帧算,不跟着换
bc_neutral = body_center_x(neutral) / 2.0
x0f = win._flowey_x0f()
check("_flowey_x0f 仍按 neutral 帧的身体中心算(窗口里小花的身体中心 = BOX_CX)", abs(x0f + bc_neutral - 160.0) < 1e-6, (x0f, bc_neutral))
bc_idle = body_center_x(idle0) / 2.0
print("smile 帧和 neutral 帧的身体中心差(逻辑像素): %.2f" % (bc_idle - bc_neutral))
check("smile 帧身体中心 = neutral 帧身体中心(差 <= 1 逻辑像素,开窗对位不受影响)", abs(bc_idle - bc_neutral) <= 1.0)
check("默认帧不再用 idle_frames(没有拉长的那帧)", not matches(c0, sprites.idle_frames[0]))
win.close()

# 预览窗口同样生效(预览就是同一个 LevelWindow 类、同一段画法)
check("预览(attached=False)和正式窗口是同一套画法: _draw_flowey_preview 里按 neutral -> smile 映射", "get_face(\"smile\", 0)" in (ROOT / "src" / "level_window.py").read_text(encoding="utf-8"))
print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

# -*- coding: utf-8 -*-
"""Acceptance tests for src/level_bubble.py (关卡模式战斗中小花说话用的白色对话气泡):
白底黑边黑字 + 侧面正中一个指向小花的尖角(和 assets/level/bubble/ 里的原版素材同一个样子),大小跟着文字和小花的大小档走,
DialogueBox 的子类(打字/分页/说完 finished 都沿用),摆在小花旁边不挡小花、不挡关卡窗口。offscreen。

Run:  QT_QPA_PLATFORM=offscreen python test_level_bubble_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_bubble_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QPointF, QRect, QRectF  # noqa: E402
from PyQt6.QtGui import QImage, QPainter  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_bubble as lb  # noqa: E402
import paths  # noqa: E402
import undertale_ui  # noqa: E402
from dialogue_box import DialogueBox  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


class _Audio:
    def __getattr__(self, name):
        return lambda *a, **k: None


def make(w=180, scale=1.0):
    return lb.LevelBubble(w, 1.75, _Audio(), True, pet_scale=scale, min_font_px=15)


# ---------------------------------------------------------------- 素材 / 形状
sizes = {"spr_blconsm_0.png": (105, 108), "spr_blconwd_0.png": (210, 216), "spr_blconsm2_0.png": (123, 108), "spr_blcontiny_0.png": (105, 40)}
from PyQt6.QtGui import QImage as _QI  # noqa: E402

ok = True
for n, wh in sizes.items():
    im = _QI(str(paths.LEVEL_ASSETS_DIR / "bubble" / n))
    ok = ok and (im.width(), im.height()) == wh
check("assets/level/bubble/ 里的原版气泡素材在、尺寸对", ok)
body = QRectF(40, 10, 200, 100)
pl = lb.bubble_path(body, "left", 2.0)
pr = lb.bubble_path(body, "right", 2.0)
check("形状: 左尖角的路径比主体宽出一个尖角(12 素材像素 x 2),右尖角同理", abs(pl.boundingRect().left() - (40 - 24)) < 0.01 and abs(pl.boundingRect().right() - 240) < 0.01
      and abs(pr.boundingRect().right() - (240 + 24)) < 0.01 and abs(pr.boundingRect().left() - 40) < 0.01)
check("形状: 尖角在竖直正中(尖角尖的 y = 主体中线)", pl.contains(QPointF(40 - 20, 60)) and not pl.contains(QPointF(40 - 20, 30)) and not pl.contains(QPointF(40 - 20, 90)))
check("形状: 圆角(主体的角上没有颜色)", not pl.contains(QPointF(41, 11)) and pl.contains(QPointF(60, 11 + 1)))
img = QImage(300, 140, QImage.Format.Format_ARGB32)
img.fill(0)
p = QPainter(img)
lb.paint_bubble(p, QRectF(40, 10, 200, 100), "left", 2.0)
p.end()
check("paint_bubble: 里面白、边是黑的、尖角里面白", img.pixelColor(140, 60).name() == "#ffffff" and img.pixelColor(40, 30).name() == "#000000" and img.pixelColor(30, 60).name() == "#ffffff"
      and img.pixelColor(40, 60).name() == "#ffffff")  # 尖角根部是通的(没有一道黑线隔开尖角和主体)
check("paint_bubble: 角外面是透明的(圆角)", img.pixelColor(41, 11).alpha() == 0 and img.pixelColor(140, 60).alpha() == 255)

# ---------------------------------------------------------------- 大小 / 子类
b = make()
check("LevelBubble 是 DialogueBox 的子类(打字/分页/换表情/说完回调沿用)", issubclass(lb.LevelBubble, DialogueBox) and isinstance(b, DialogueBox))
check("气泡正文宽 = 小花宽 x 1.8、窗口宽 = 正文 + 尖角", b.box_width == round(180 * 1.8) and b.width() == b.box_width + b._tail_len)
b2 = make(w=90, scale=0.5)
check("跟着小花的大小档缩放(50% 档比 100% 档窄、尖角短)", b2.width() < b.width() and b2._tail_len < b._tail_len)
check("黑框没变(DialogueBox 的宽度倍数还是 2.75)", DialogueBox(180, 1.75, _Audio(), True, pet_scale=1.0, min_font_px=15).box_width == round(180 * 2.75))
b.set_tail_side("right")
check("set_tail_side: 右尖角时主体在窗口左边、左尖角时主体在右边", b.body_rect().x() == 0 and (b.set_tail_side("left"), b.body_rect().x())[1] == b._tail_len)
b.set_tail_side("nope")
check("不认识的尖角侧忽略", b.tail_side == "left")
b.set_tail_side("left")
b.show()
b.grab()
im = b.grab().toImage()
body_r = b.body_rect()
check("气泡自己画出来: 主体白底、尖角那一侧窗口边缘正中有颜色、最上角透明", im.pixelColor(int(body_r.x() + body_r.width() / 2), int(body_r.height() - 6)).name() == "#ffffff"
      and im.pixelColor(2, int(body_r.height() / 2)).alpha() > 0 and im.pixelColor(2, 2).alpha() == 0)
b.hide()

# ---------------------------------------------------------------- 打字 / 说完
done = []
b = make()
faces = []
b.finished.connect(lambda: done.append(1))
b.start([{"text": "你好", "face": "smile"}], faces.append)
check("start: 显示、第一段的表情交给回调", b.isVisible() and faces == ["smile"])
QTest.qWait(300)
check("在打字(沿用 DialogueBox 的打字机)", b._revealed > 0 or b._full_page_text == "你好")
QTest.qWait(2200)
check("说完: finished 发出一次、气泡收起", done == [1] and not b.isVisible())
done.clear()
b.start([{"text": "第一段", "face": "smile"}, {"text": "第二段", "face": "grin"}], faces.append)
QTest.qWait(4200)
check("多段: 各段表情依次交给回调,最后只发一次 finished", faces[-2:] == ["smile", "grin"] and done == [1], str((faces, done)))
b.start([{"text": "很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长很长", "face": "neutral"}], faces.append)
check("长句自动换行分页(气泡高度固定,一页最多 3 行)", len(b._pages) >= 2 and all(len(pg) <= 3 for pg in b._pages), str(len(b._pages)))
b.stop_immediately()
done.clear()
b.start([{"text": "被打断", "face": "neutral"}], faces.append)
b.stop_immediately()
QTest.qWait(2500)
check("stop_immediately 之后过期的延时回调不会再发 finished(都走 _later)", done == [] and not b.isVisible())

# ---------------------------------------------------------------- 摆位
SCREEN = QRect(0, 0, 1920, 1040)
orig = undertale_ui.screen_available_rect
lb.screen_available_rect = lambda *a, **k: SCREEN
try:
    b = make()
    pet = QRect(900, 300, 180, 212)
    side = b.place_beside(pet)
    r = QRect(b.x(), b.y(), b.width(), b.height())
    check("小花在屏幕右半: 气泡放左边,尖角朝右(朝小花)", side == "right" and r.right() < pet.left() and b.tail_side == "right", str(r))
    check("气泡竖直方向对着小花的头(气泡中线在小花头部一带)", abs((r.y() + r.height() / 2) - (pet.y() + pet.height() * lb.HEAD_FRACTION)) <= 2)
    pet = QRect(200, 300, 180, 212)
    side = b.place_beside(pet)
    r = QRect(b.x(), b.y(), b.width(), b.height())
    check("小花在屏幕左半: 气泡放右边,尖角朝左", side == "left" and r.left() > pet.right() and b.tail_side == "left", str(r))
    win = QRect(pet.center().x() - 320, pet.bottom(), 640, 472)  # 关卡窗口贴在小花脚下
    b.place_beside(pet, [win])
    r = QRect(b.x(), b.y(), b.width(), b.height())
    check("不挡小花、不挡关卡窗口、在屏内", not r.intersects(pet) and not r.intersects(win) and SCREEN.contains(r), str(r))
    pet = QRect(1730, 20, 180, 212)
    b.place_beside(pet)
    r = QRect(b.x(), b.y(), b.width(), b.height())
    check("小花贴着右上角: 气泡放左边,夹在屏幕里(留边距)", r.right() < pet.left() and r.y() >= 8 and SCREEN.contains(r), str(r))
    pet = QRect(0, 400, 180, 212)
    b.place_beside(pet)
    r = QRect(b.x(), b.y(), b.width(), b.height())
    check("小花贴着左边: 气泡放右边", r.left() > pet.right() and b.tail_side == "left")
finally:
    lb.screen_available_rect = orig

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("白色对话气泡用例全部通过")
sys.exit(0)

# -*- coding: utf-8 -*-
"""Acceptance tests for src/level_bubble.py 里剩下的画气泡部分(预览窗口里小花说话的白色对话气泡):
白底黑边 + 侧面正中一个指向小花的尖角(和 assets/level/bubble/ 里的原版素材同一个样子)。offscreen。
(3.6.0 发布前清理: 桌面上的 LevelBubble 窗口已删,它的用例(大小 / 子类 / 打字 / 说完 / 摆位)一起删了。)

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

from PyQt6.QtCore import QPointF, QRectF  # noqa: E402
from PyQt6.QtGui import QImage, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_bubble as lb  # noqa: E402
import paths  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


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

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("白色对话气泡用例全部通过")
sys.exit(0)

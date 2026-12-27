# -*- coding: utf-8 -*-
"""Acceptance tests for src/pet_fx.py 里剩下的工具函数: whitened(白色剪影)、钻土帧的节奏(burrow_frame_index / 常量)。
(3.6.0 发布前清理: PetFx / DamageNumber(桌面小花挨刀的抖 / 闪白 / 钻土 / 飘字 / 坏笑)和它们接进 PetWindow 的几处已删,对应用例一起删。)
offscreen。

Run:  QT_QPA_PLATFORM=offscreen python test_pet_fx_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_petfx_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QColor, QPixmap  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import pet_fx  # noqa: E402
import pet_window  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def pm_solid(w, h, color):
    pm = QPixmap(w, h)
    pm.fill(QColor(color))
    return pm


w = pet_fx.whitened(pm_solid(10, 10, "#ff0000"))
c = w.toImage().pixelColor(5, 5)
check("whitened: 同样轮廓的纯白", (c.red(), c.green(), c.blue()) == (255, 255, 255))
tp = QPixmap(10, 10)
tp.fill(Qt.GlobalColor.transparent)
check("whitened: 透明处仍是透明", pet_fx.whitened(tp).toImage().pixelColor(5, 5).alpha() == 0)
check("钻土帧时间常量: 每帧 = PetWindow.EXIT_FRAME_MS(125ms)、停 0.4 秒、总长 2.65 秒",
      pet_fx.BURROW_FRAME_S == pet_window.EXIT_FRAME_MS / 1000.0 and pet_fx.BURROW_HOLD_S == 0.4 and abs(pet_fx.BURROW_TOTAL_S - 2.65) < 1e-9)
n = 9
seq = []
t = 0.0
while True:
    k = pet_fx.burrow_frame_index(t, n)
    if k is None:
        break
    seq.append(k)
    t += 0.016
down = [k for k in seq[:int(n * pet_fx.BURROW_FRAME_S / 0.016)]]
check("burrow_frame_index: 总长约 2.65 秒", abs(t - 2.65) < 0.05, t)
check("burrow_frame_index: 先倒放钻下去(8 -> 0)、停在土里(0)、再正放钻出来(0 -> 8)", seq[0] == 8 and seq[-1] == 8 and min(seq) == 0 and all(a >= b for a, b in zip(down, down[1:])))
check("burrow_frame_index: 总时长之外返回 None", pet_fx.burrow_frame_index(-0.1, n) is None and pet_fx.burrow_frame_index(3.0, n) is None)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("pet_fx 工具函数用例全部通过")
sys.exit(0)

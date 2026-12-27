# -*- coding: utf-8 -*-
"""第 12 轮提交 5: evil 的静止表情用最后一帧(第 0 帧和 smile 是同一张图)。桌面小花和关卡窗口共用 SpriteBank.get_face。
Run:  QT_QPA_PLATFORM=offscreen python test_evil_frame_acceptance.py
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))
from PyQt6.QtWidgets import QApplication  # noqa: E402
app = QApplication(sys.argv)
import compositor  # noqa: E402
PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    PASS += bool(ok); FAIL += (not ok)
    print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok or detail == "" else "  -- " + str(detail)))


bank = compositor.SpriteBank(1.0)
n = len(bank.manifest["evil"])
img = lambda e, i: bank.get_face(e, i).toImage()  # noqa: E731
check("evil 有 8 帧", n == 8)
still = img("evil", 0)
check("现在 get_face('evil', 0) = 最后一帧(第 7 帧)", still == img("evil", n - 1))
check("现在 get_face('evil', 0) 不再等于 smile", still != img("smile", 0))
check("别的帧不受影响: evil 第 3 帧还是第 3 帧", img("evil", 3) != still and img("evil", 3) == bank.get_face("evil", 3).toImage())
check("别的表情的第 0 帧不变(smile / neutral / grin 的第 0 帧仍是第 0 帧)", all(bank.get_face(e, 0).toImage() == bank.get_face(e, len(bank.manifest[e])).toImage() for e in ("smile", "neutral", "grin")))
# 旧: calm 的第 0 帧不变(= neutral 同一张图); 新(提交 0): calm 的第 0 帧 = 最后一帧(第 1 帧)、不等于 neutral
check("calm: 静止 = 最后一帧(共 2 帧的第 1 帧)、不再等于 neutral 的第 0 帧", len(bank.manifest["calm"]) == 2 and img("calm", 0) == img("calm", 1) and img("calm", 0) != img("neutral", 0))
print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

# -*- coding: utf-8 -*-
"""Acceptance tests for the battle assets (3.5.0 commit 1): every expected
png/wav is in assets/battle and assets/sounds/battle, png sizes and wav
parameters match the inventory taken from the exported originals, the two
path constants exist, and tools/build_release.py REQUIRED carries the three
sentinels (so a build with a missing battle folder fails loudly).

Run:  QT_QPA_PLATFORM=offscreen python test_battle_assets_acceptance.py
"""
import os
import sys
import wave
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtGui import QImage  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


PNG_SIZES = {
    "miss.png": (124, 38),
    "pellet.png": (12, 12),
    "soul/heart.png": (16, 16),
    "soul/heart_broken.png": (20, 16),
    "target/cursor_0.png": (14, 128),
    "target/cursor_1.png": (14, 128),
    "target/target.png": (562, 128),
}
for i in range(4):
    PNG_SIZES[f"soul/shard_{i}.png"] = (10, 10)
for i in range(6):
    PNG_SIZES[f"slash/slash_{i}.png"] = (26, 110)
for folder in ("normal_soul", "dark_soul"):
    for color in ("aqua", "blue", "green", "orange", "purple", "yellow"):
        PNG_SIZES[f"soul/{folder}/heart_{color}.png"] = (16, 16)
for name in ("act", "fight", "item"):
    PNG_SIZES[f"buttons/btn_{name}.png"] = (110, 42)
    PNG_SIZES[f"buttons/btn_{name}_selected.png"] = (110, 42)
    PNG_SIZES[f"buttons/btn_{name}_broken.png"] = (110, 42)
    PNG_SIZES[f"buttons/btn_{name}_broken_selected.png"] = (110, 42)
# the two "act" broken frames are 112x44 in the originals
PNG_SIZES["buttons/btn_act_broken.png"] = (112, 44)
PNG_SIZES["buttons/btn_act_broken_selected.png"] = (112, 44)
PNG_SIZES["buttons/btn_mercy.png"] = (110, 42)
PNG_SIZES["buttons/btn_mercy_selected.png"] = (110, 42)
for i in range(11):
    PNG_SIZES[f"buttons/btn_mercy_shatter_{i}.png"] = (110, 42)

WAV_PARAMS = {
    # name: (seconds, rate, channels, bits)
    "damage.wav": (0.451, 44100, 2, 16),
    "gameover.wav": (46.357, 22050, 1, 16),
    "heal.wav": (0.435, 44100, 2, 16),
    "heart_crack.wav": (0.710, 44100, 1, 16),
    "heart_shatter.wav": (0.710, 44100, 1, 16),
    "hurt.wav": (0.594, 44100, 1, 16),
    "slash.wav": (0.551, 44100, 2, 16),
    "soul_blue_fall.wav": (0.334, 44100, 1, 16),
}

import paths  # noqa: E402

check("paths.BATTLE_ASSETS_DIR = assets/battle", paths.BATTLE_ASSETS_DIR == paths.ASSETS_DIR / "battle")
check("paths.BATTLE_SOUNDS_DIR = assets/sounds/battle", paths.BATTLE_SOUNDS_DIR == paths.SOUNDS_DIR / "battle")

check("54 张 png 清单", len(PNG_SIZES) == 54, str(len(PNG_SIZES)))
for rel, (w, h) in sorted(PNG_SIZES.items()):
    p = paths.BATTLE_ASSETS_DIR / rel
    ok = p.is_file()
    check(f"存在: battle/{rel}", ok)
    if ok:
        im = QImage(str(p))
        check(f"尺寸: battle/{rel} = {w}x{h}", (not im.isNull()) and (im.width(), im.height()) == (w, h),
              f"{im.width()}x{im.height()}")

on_disk = sorted(
    str(q.relative_to(paths.BATTLE_ASSETS_DIR)).replace("\\", "/")
    for q in paths.BATTLE_ASSETS_DIR.rglob("*")
    if q.is_file()
)
check("assets/battle 里没有清单之外的文件(也没有带空格的旧目录名)", on_disk == sorted(PNG_SIZES), str(set(on_disk) ^ set(PNG_SIZES)))

for name, (secs, rate, ch, bits) in sorted(WAV_PARAMS.items()):
    p = paths.BATTLE_SOUNDS_DIR / name
    ok = p.is_file()
    check(f"存在: sounds/battle/{name}", ok)
    if ok:
        with wave.open(str(p), "rb") as w:
            got = (round(w.getnframes() / w.getframerate(), 3), w.getframerate(), w.getnchannels(), w.getsampwidth() * 8)
        check(f"参数: {name} = {secs}s/{rate}Hz/{ch}ch/{bits}bit", got == (secs, rate, ch, bits), str(got))
wavs_on_disk = sorted(q.name for q in paths.BATTLE_SOUNDS_DIR.glob("*") if q.is_file())
check("sounds/battle 恰好 8 个 wav", wavs_on_disk == sorted(WAV_PARAMS), str(wavs_on_disk))

rel_text = (ROOT / "tools" / "build_release.py").read_text(encoding="utf-8")
for sentinel in ("assets/battle/soul/heart.png", "assets/battle/pellet.png", "assets/sounds/battle/hurt.wav"):
    check(f"build_release.py 的 REQUIRED 含 {sentinel}", f'"{sentinel}"' in rel_text)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗素材用例全部通过")
sys.exit(0)

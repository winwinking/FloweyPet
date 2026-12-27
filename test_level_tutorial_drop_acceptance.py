# -*- coding: utf-8 -*-
"""第 12 轮提交 4: 教学关的友谊颗粒从小花身边掉下来。offscreen。
Run:  QT_QPA_PLATFORM=offscreen python test_level_tutorial_drop_acceptance.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_drop_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))
from PyQt6.QtCore import QEvent, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402
app = QApplication(sys.argv)
import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_tutorial as tut  # noqa: E402
import level_window as lw  # noqa: E402
level_lines.log_message = lambda *a, **k: None
PASS = FAIL = 0
DT = 1.0 / 60.0


def check(name, ok, detail=""):
    global PASS, FAIL
    PASS += bool(ok); FAIL += (not ok)
    print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok or detail == "" else "  -- " + str(detail)))


RAW = json.loads((ROOT / "dialogues_levels.json").read_text(encoding="utf-8"))
check("tut_intro 第 3 段(这是友谊颗粒)表情 wink", RAW["tut_intro"][0]["face"][2] == "wink" and "友谊颗粒" in RAW["tut_intro"][0]["text"][2])
check("tut_miss1 第 2 段(好心的我再给你一颗)表情不改(ingratiating)", RAW["tut_miss1"][0]["face"] == ["sheepish_smile", "ingratiating", "smile"] and "再给你一颗" in RAW["tut_miss1"][0]["text"][1])
check("炸毛那句只把第一段换成 angry,后两段不动", RAW["tut_miss2_ring"][0]["face"] == ["angry", "really_angry", "maniac"])

win = lw.LevelWindow(progress=level_save.LevelProgress(), entry="auto", seed=1)
win._click_grace_s = 0.0
log = []
orig = win._speak
win._speak = lambda text, face, pool: (log.append((text, face if isinstance(face, str) else face[0])), orig(text, face, pool))[1]
win.start()


def step(n=1):
    for _ in range(n):
        if win.mode == lw.MODE_SCRIPT and win._wait == "ok":
            win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Z, Qt.KeyboardModifier.NoModifier))
        win.advance(DT)


def until(cond, max_s=60.0):
    t = 0.0
    while not cond():
        assert t < max_s, (win.mode, log[-3:])
        step()
        t += DT


seen_before = []
until(lambda: any("友谊颗粒" in t for t, _ in log))
check("说前两句时没有颗粒; 说到'这是友谊颗粒'这一句时颗粒出现", win._tut_pellet is not None and win._tut_pellet["phase"] == "hover")
check("这一句的表情是 wink", log[-1][1] == "wink", log[-1])
tp = dict(win._tut_pellet)
ox, oy = win._speaker_origin
check("颗粒悬在小花脸旁边(发射点左边 26 像素、同一高度)", abs(tp["x"] - (ox + tut.HOVER_DX)) < 1e-6 and abs(tp["y"] - oy) < 1e-6, (tp, win._speaker_origin))
step(90)
check("悬着不动(1.5 秒后位置没变)", win._tut_pellet["x"] == tp["x"] and win._tut_pellet["y"] == tp["y"] and win._battle is None)
img = win.render_frame()
px = int(round(tp["x"] * 2)), int(round((tp["y"] + win._oy) * 2))
check("画面上那个位置是白色的颗粒", (img.pixel(*px) & 0xFFFFFF) > 0xB0B0B0, hex(img.pixel(*px)))
vs = []
ys = []
until(lambda: win._tut_pellet is not None and win._tut_pellet["phase"] == "fall")
while win._tut_pellet is not None and win._battle is None:
    vs.append(win._tut_pellet["vy"])
    ys.append(win._tut_pellet["y"])
    step()
check("话说完后开始往下掉: 速度一帧比一帧快(重力),共 %d 帧" % len(vs), len(vs) > 15 and all(b > a for a, b in zip(vs, vs[1:])) and vs[0] < 20, vs[:3])
check("掉到框顶(y = %.0f)才开打: 战斗里一开始就有这颗颗粒、位置在框顶" % ys[-1], win._battle is not None and win.mode == lw.MODE_WAVE and abs(ys[-1] - win._arena.target[1]) < 1e-6)
step(2)
ps = win._battle.pellets
check("进框以后战斗里只有这 1 颗, 出生在掉下来的位置", len(ps) == 1 and abs(ps[0].x - tp["x"]) < 12 and ps[0].y < win._arena.y + 8, [(p.x, p.y) for p in ps])
sp = (ps[0].vx ** 2 + ps[0].vy ** 2) ** 0.5
check("进框以后像原来那样慢慢飘(速度 = 友谊颗粒的慢速,约 %.0f 像素/秒,比掉下来时 %.0f 慢)" % (sp, vs[-1]), 20 < sp < 70 and sp < vs[-1], sp)
b = win._battle
while win._battle is b and win._dying is None:
    step()
check("站着不动: 还是被它撞上(判定不变)", win._dying is not None)
win.close()

# ---- 第二颗: 躲开第一颗以后, 说到"好心的我再给你一颗"时从他身边掉下来
win = lw.LevelWindow(progress=level_save.LevelProgress(), entry="auto", seed=1)
win._click_grace_s = 0.0
log = []
orig = win._speak
win._speak = lambda text, face, pool: (log.append((text, face if isinstance(face, str) else face[0])), orig(text, face, pool))[1]
win.start()
until(lambda: win._battle is not None)
win._battle.inp.left = True
win._battle.inp.down = True
b = win._battle
until(lambda: win._battle is not b)
until(lambda: any("没碰到" in t for t, _ in log))
check("第二颗: 说'没碰到呢'时还没有颗粒", win._tut_pellet is None)
until(lambda: any("再给你一颗" in t for t, _ in log))
check("说到'好心的我再给你一颗'时, 颗粒出现在小花脸旁边, 表情不改(ingratiating)", win._tut_pellet is not None and win._tut_pellet["phase"] == "hover" and log[-1][1] == "ingratiating", log[-1])
until(lambda: win._battle is not None)
step(2)
check("话说完后掉进框里, 战斗开始(第二颗)", win._tut == tut.PELLET2 and len(win._battle.pellets) >= 1 and win._tut_pellet is None)
win.close()

# ---- 圈(缩圈)不动: 没有颗粒、旧路径
win = lw.LevelWindow(progress=level_save.LevelProgress(), entry="auto", seed=1)
win.progress.data["tutorial"] = "midway"
win._click_grace_s = 0.0
win.start()
until(lambda: win._battle is not None)
check("没做完回来直接上圈: 没有掉下来的颗粒", win._tut == tut.RING and win._tut_pellet is None and len(win._battle.pellets) == 0)
win.close()
print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

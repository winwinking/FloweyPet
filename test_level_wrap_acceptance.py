# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 8 轮: 关卡窗口白气泡 / 叙述的英文按词换行,不劈词;中文逐字换。
Run:  QT_QPA_PLATFORM=offscreen python test_level_wrap_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelwrap_"))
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


win = lw.LevelWindow(progress=level_save.LevelProgress())
tw = win._text_width
text = "Howdy! I'm FLOWEY."
# 找一个宽度: 刚好放不下整句、但放得下 "Howdy! I'm" 之后加一个字母(逐字法会劈成 FLOWE / Y)
full = tw(text)
for w in range(int(tw("Howdy! I'm F")), int(full)):
    lines = win._wrap(text, w)
    if len(lines) > 1:
        break
check("整句放不下时在空格处换: FLOWEY 不被拆开", lines == ["Howdy! I'm", "FLOWEY."], (w, lines))
check("每行都不超宽", all(tw(l) <= w for l in lines))
lines = win._wrap(text, int(full) + 2)
check("放得下就一行", lines == [text], lines)
lines = win._wrap("Supercalifragilisticexpialidocious ok", int(tw("Supercalifragil")))
check("单个词比一行还长: 才硬拆(拆开后拼回去还是原词),后面的词照常", "".join(lines[:-1]).startswith("Supercalifragil") and lines[-1].endswith("ok") and "".join(lines).replace(" ", "") == "Supercalifragilisticexpialidociousok", lines)
check("折行后行首没有空格、行尾没有空格", all(l == l.strip() for l in win._wrap("a bb ccc dddd eeeee ffffff ggggggg hhhhhhhh", int(tw("ccc dddd")))))
cn = "你好呀我是小花花今天天气真不错啊"
lines = win._wrap(cn, int(tw("你好呀我是")))
check("中文逐字换行(不留空,拼回去等于原文)", len(lines) > 1 and "".join(lines) == cn and all(tw(l) <= tw("你好呀我是") for l in lines), lines)
mixed = "你好 Howdy 小花"
lines = win._wrap(mixed, int(tw("你好 Howdy")))
check("中英混排: Howdy 不被拆开", any("Howdy" in l for l in lines), lines)
lines = win._wrap("第一行\nsecond line here", int(tw("second line here")) + 2)
check("显式换行保留", lines == ["第一行", "second line here"], lines)
check("空串 -> 一个空行(和以前一样)", win._wrap("", 100) == [""])
win.close()
print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

# -*- coding: utf-8 -*-
"""时间线画面和打开关卡模式时的开场判断(level_window.py + tools/battle_preview.py)。offscreen。

Run:  QT_QPA_PLATFORM=offscreen python test_level_timeline_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_timeline_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import battle_preview  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402

level_lines.log_message = lambda *a, **k: None

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def seg(text):
    return {"text": text, "face": "neutral"}


POOLS = {name: [seg("<%s>" % name)] for name in D.POOLS}
for n in D.NARRATION_POOLS:
    POOLS[n] = [seg("* <%s>" % n)]
POOLS["open_replay"] = [seg("replay0"), seg("replay1"), seg("replay2")]


def progress(**kw):
    p = level_save.LevelProgress()
    p.data.update(tutorial="done", unlocked=1)
    p.data.update(kw)
    return p


def make(prog, pools=None, **kw):
    kw.setdefault("god", True)
    kw.setdefault("seed", 1)
    win = lw.LevelWindow(progress=prog, entry="auto", lines=level_lines.LevelLines(pools=dict(pools or POOLS)), **kw)
    win._click_grace_s = 0.0
    saves = []
    win.progress_changed.connect(lambda: saves.append(dict(prog.data)))
    win.saves = saves
    return win


def key(win, k):
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def click(win, rect):
    pos = QPointF((rect.x() + 10) * win.width() / 320.0, (rect.y() + 5 + win._view_oy()) * win.height() / float(win._canvas_h()))
    b = Qt.MouseButton.LeftButton
    win.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, b, b, Qt.KeyboardModifier.NoModifier))


def run_until(win, cond, max_s=60.0):
    t = 0.0
    while not cond():
        if t > max_s:
            raise AssertionError("超时 mode=%s wait=%r bubble=%r" % (win.mode, win._wait, win._bubble))
        if win.mode == lw.MODE_SCRIPT and win._wait == "ok":
            key(win, Qt.Key.Key_Z)
        win.advance(DT)
        t += DT


def said(win):
    return win._bubble[0] if win._bubble else None


def press(win, i):
    win._sel = i
    key(win, Qt.Key.Key_Z)


def kill(win):
    b = win._battle
    b.hp = 1
    b.add(b.soul.x, b.soul.y, 0, 0)
    win.advance(DT)


# ===================================================================== 时间线画面
prog = progress()
win = make(prog)
win.start()
check("教学做完、没有打到一半的关: 打开是时间线", win.mode == lw.MODE_TIMELINE)
check("一行一关,没解锁的置灰", win._rows() == [("第 1 关", True), ("第 2 关", False), ("第 3 关", False)], str(win._rows()))
check("光是打开时间线不写盘、不开挑战", win.saves == [] and prog.run_level == 0)
img = win.render_frame()
check("时间线不画 LV/HP 行、按钮(文本框以下全黑;预览窗口上方那一条是小花图,不看)",
      all(img.pixel(x, y + win._oy * 2) == 0xFF000000 for y in range(lw.TEXT_BOX[1] * 2 + lw.TEXT_BOX[3] * 2 + 8, lw.LH * 2, 3) for x in range(0, 640, 3)))
key(win, Qt.Key.Key_Down)
check("↓ 不会停在置灰的行上", win._row_sel == 0)
click(win, win._row_rects()[1])
check("点置灰的关没反应", win.mode == lw.MODE_TIMELINE and prog.run_level == 0)
win.event(QEvent(QEvent.Type.WindowDeactivate))
check("时间线上失焦不盖暂停层", not win.paused)
key(win, Qt.Key.Key_Z)
check("选第 1 关: 开挑战(midrun、run_level=1)并立即写盘", prog.run_level == 1 and prog.last_exit == "midrun" and len(win.saves) == 1)
run_until(win, lambda: said(win) is not None)
check("没通关过: 开场 open_first_lv1", said(win) == "<open_first_lv1>", str(said(win)))
run_until(win, lambda: win.mode == lw.MODE_MENU)
win.close()

prog = progress(unlocked=3, clears={"1": 3, "2": 0, "3": 0}, run_level=2, deaths_run=4, last_exit="clean")
win = make(prog)
win.start()
check("解锁到 3: 三行都能选;通关过的标 ★ 和次数", win._rows() == [("第 1 关  ★ 3", True), ("第 2 关", True), ("第 3 关", True)], str(win._rows()))
win._row_sel = 0
key(win, Qt.Key.Key_Z)
run_until(win, lambda: said(win) is not None)
check("通关过 3 次: open_replay 取第 1 条(2~4 次)", said(win) == "replay1", str(said(win)))
check("换了关: deaths_run 清零", prog.deaths_run == 0 and win.ls.deaths_run == 0)
run_until(win, lambda: win.mode == lw.MODE_MENU)
win.ls.phase = 3
press(win, 3)
run_until(win, lambda: said(win) is not None)
check("重打已通关的关,饶恕用 spare_replay", said(win) == "<spare_replay>", str(said(win)))
check("通关立即写盘: 次数 +1、clean、run_level 清零", prog.clear_count(1) == 4 and prog.last_exit == "clean" and prog.run_level == 0 and win.saves[-1]["last_exit"] == "clean")
win.close()

for count, want in ((1, "replay0"), (5, "replay2")):
    prog = progress(clears={"1": count, "2": 0, "3": 0})
    win = make(prog)
    win.start()
    key(win, Qt.Key.Key_Z)
    run_until(win, lambda: said(win) is not None)
    check("通关过 %d 次: open_replay 取 %s" % (count, want), said(win) == want, str(said(win)))
    win.close()
pools = dict(POOLS, open_replay=[seg("only")])
win = make(progress(clears={"1": 9, "2": 0, "3": 0}), pools=pools)
win.start()
key(win, Qt.Key.Key_Z)
run_until(win, lambda: said(win) is not None)
check("条数不够就随机", said(win) == "only")
win.close()

# ===================================================================== 第 10 轮: 教学关做完以后每次打开都先进时间线(哪怕只解锁第 1 关)
for kw_ in ({}, {"run_level": 1, "last_exit": "midrun"}, {"run_level": 1, "last_exit": "after_death", "deaths_run": 2}):
    prog = progress(unlocked=1, **kw_)
    win = make(prog)
    win.start()
    check("教学做完、只解锁第 1 关、存档 %s: 打开先进时间线(不直接进战斗)" % (kw_ or "全新"), win.mode == "timeline" and win._rows_kind == "timeline" and win._battle is None)
    win.close()
for tut in ("new", "midway"):
    prog = progress(unlocked=0)
    prog.data["tutorial"] = tut
    win = make(prog)
    win.start()
    check("教学关没做完(%s): 照旧进教学关" % tut, win.mode != "timeline")
    win.close()

# ===================================================================== 直接回到打到一半的关
for exit_state in ("midrun", "after_death"):
    prog = progress(unlocked=2, run_level=2, deaths_run=3, last_exit=exit_state, deaths_total=8)
    win = make(prog)
    win.start()
    check("%s 且 run_level=2: 打开先进时间线(不再直接进第 2 关),存档里的 deaths_run 没丢" % exit_state, win.mode == "timeline" and prog.deaths_run == 3 and prog.last_exit == exit_state)
    win._pick_from_timeline(2)
    check("%s: 从时间线选回存档里那一关: deaths_run 保留(放水照旧)" % exit_state, win.ls.level == 2 and win.ls.deaths_run == 3 and win.ls.counters.deaths_total == 8 and prog.last_exit == "midrun")
    run_until(win, lambda: said(win) is not None)
    check("开场用 open_return(死过几次也一样)", said(win) == "<open_return>", str(said(win)))
    win.close()
    prog = progress(unlocked=2, run_level=2, deaths_run=3, last_exit=exit_state, deaths_total=8)
    win = make(prog)
    win.start()
    win._pick_from_timeline(1)
    check("%s: 选了别的关(第 1 关)按那一关自己的状态开场: deaths_run 清零、不走 open_return" % exit_state, win.ls.level == 1 and win.ls.deaths_run == 0 and prog.run_level == 1)
    run_until(win, lambda: said(win) is not None)
    check("选别的关: 开场不是 open_return", said(win) != "<open_return>", str(said(win)))
    win.close()

# ===================================================================== 写盘时机
prog = progress()
win = make(prog, god=False)
win.start()
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win.mode == lw.MODE_MENU)
press(win, 2)
key(win, Qt.Key.Key_Z)
check("吃派: pies_ever +1 立即写盘", prog.pies_ever == 1 and win.saves[-1]["pies_ever"] == 1)
run_until(win, lambda: said(win) is not None)
check("有生以来第一次吃派: item_pie_first", said(win) == "<item_pie_first>", str(said(win)))
run_until(win, lambda: win.mode == lw.MODE_WAVE)
kill(win)
check("死亡立即写盘: after_death、两个死亡计数 +1", prog.last_exit == "after_death" and prog.deaths_total == 1 and prog.deaths_run == 1 and win.saves[-1]["last_exit"] == "after_death")
run_until(win, lambda: win.mode == lw.MODE_OVER)
for _ in range(12):
    for _ in range(120):
        win.advance(DT)
    if win._go_options_visible():
        break
    key(win, Qt.Key.Key_Z)  # 第 10 轮: 先把 game over 的话翻完
key(win, Qt.Key.Key_Z)
check("再来一次立即写盘: midrun", prog.last_exit == "midrun" and win.saves[-1]["last_exit"] == "midrun")
win.close()
check("打到一半关窗: 存档停在 midrun(下次打开先进时间线,再选回这一关)", prog.last_exit == "midrun" and prog.opening() == ("timeline", 0))
win = make(prog)
win.start()
win._pick_from_timeline(1)
run_until(win, lambda: win.mode == lw.MODE_MENU)
press(win, 2)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: said(win) is not None)
check("以前吃过派: item_pie(不是 first)", said(win) == "<item_pie>", str(said(win)))
win.close()

prog = progress()
win = make(prog)
win.start()
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win.mode == lw.MODE_MENU)
win.ls.knives = 7
press(win, 0)
check("腻了结局: clean,下次打开是时间线", prog.last_exit == "clean" and prog.opening() == ("timeline", 0))
win.close()

# ===================================================================== 通关画面的"回时间线"
prog = progress()
win = make(prog)
win.start()
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win.mode == lw.MODE_MENU)
win.ls.phase = 3
press(win, 3)
run_until(win, lambda: win.mode == lw.MODE_END)
check("通关第 1 关解锁第 2 关", prog.unlocked == 2)
win._row_sel = 1
key(win, Qt.Key.Key_Z)
check("回时间线: 第 1 关标 ★ 1、第 2 关可选、红心停在最新一关", win.mode == lw.MODE_TIMELINE
      and win._rows() == [("第 1 关  ★ 1", True), ("第 2 关", True), ("第 3 关", False)] and win._row_sel == 1, str(win._rows()))
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("从时间线进第 2 关", win.ls.level == 2 and win.ls.hp == 30 and prog.run_level == 2)
win.close()
win = make(progress())
win.start()
closed = []
win.closed.connect(lambda: closed.append(1))
key(win, Qt.Key.Key_Escape)
check("时间线上 Esc 关窗", closed == [1])

# ===================================================================== 预览参数
def pv(*argv):
    w = battle_preview.make_level_window(battle_preview.parse_args(["--mode", "levels", "--seed", "3"] + list(argv)))
    w._click_grace_s = 0.0
    w.start()
    return w


w = pv()
check("预览 --mode levels: 时间线(内存存档: 教学做完、只解锁第 1 关)", w.mode == lw.MODE_TIMELINE and w.progress.unlocked == 1 and w.progress.tutorial == "done")
w.close()
w = pv("--level", "2")
check("预览 --level 2: 直接进第 2 关", w.ls.level == 2 and w.mode == lw.MODE_SCRIPT and w.progress.run_level == 2)
w.close()
w = pv("--phase", "2")
check("预览只给 --phase: 直接进第 1 关那个阶段", w.ls.level == 1 and w.ls.phase == 2 and w.mode == lw.MODE_SCRIPT)
w.close()
check("--fresh 参数存在,默认关", battle_preview.parse_args(["--fresh"]).fresh and not battle_preview.parse_args([]).fresh)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("时间线用例全部通过")
sys.exit(0)

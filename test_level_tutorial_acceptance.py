# -*- coding: utf-8 -*-
"""教学关:level_tutorial.py(纯逻辑)+ level_window.py 里的流程。offscreen。

Run:  QT_QPA_PLATFORM=offscreen python test_level_tutorial_acceptance.py
"""
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_tutorial_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from PyQt6.QtCore import QEvent, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import battle_preview  # noqa: E402
import check_levels as cl  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_tutorial as tut  # noqa: E402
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
POOLS["tut_hit"] = [{"text": ["没错", "不长教训么"], "face": ["grin", "evil"]}]


# ===================================================================== 规则
check("开场: 第一次 tut_intro + 第一颗;没做完回来 tut_quit_return + 圈", tut.opening(False) == ("tut_intro", tut.PELLET1) and tut.opening(True) == ("tut_quit_return", tut.RING))
want = {(tut.PELLET1, True): ("tut_hit", None, "level1"), (tut.PELLET1, False): ("tut_miss1", tut.PELLET2, None),
        (tut.PELLET2, True): ("tut_hit", None, "level1"), (tut.PELLET2, False): ("tut_miss2_ring", tut.RING, None),
        (tut.RING, True): ("tut_ring_death", None, "gameover"), (tut.RING, False): ("tut_ring_escape", None, "level1")}
check("六种结局走向", all(tuple(tut.after_wave(w, h)) == v for (w, h), v in want.items()))


def play(wave, move=None, seed=1):
    b = tut.make_battle(wave, random.Random(seed))
    b.start()
    spawned = 0
    while b.running and b.el < 30:
        if move:
            b.inp.left, b.inp.up = move(b)
        b.step(DT)
        spawned = max(spawned, b.spawn_count)
    return b, spawned


b, n = play(tut.PELLET1)
check("友谊颗粒: 只有 1 颗,站着不动一下归零(HP 20 -> 0)", n == 1 and b.over and b.hp == 0 and b.max_hp == 20)
b, n = play(tut.PELLET2, move=lambda b: (b.el < 1.0, b.el < 1.0))
check("友谊颗粒: 躲开就打不中,波自己结束", not b.over and b.hit_count == 0 and n == 1)
b, n = play(tut.RING)
check("圈: 缺口 5 颗(16-5=11 颗),站着不动会死", n == 11 and b.over and b.el > 2.0, "%d %.2f" % (n, b.el))
check("圈: 速度慢(speed_mult 0.6 x 1.2 提速)、伤害 20、发射点在框顶上方", tut.make_battle(tut.RING, random.Random(1)).mult() == 0.6 * 1.2
      and tut.make_battle(tut.RING, random.Random(1)).diff["dmg"] == 20 and tut.make_battle(tut.RING, random.Random(1)).speakers[0].origin == (160.0, -11.0))
esc = [cl.run_bot(tut.make_battle(tut.RING, random.Random(sd))) for sd in range(1, 9)]
check("圈: 机器人(键盘速度、0.15 秒反应)8 个 seed 全钻得出去", all(r["hits"] == 0 and r["ended"] for r in esc), str([r["hits"] for r in esc]))


# ===================================================================== 窗口流程
def make(prog=None, **kw):
    prog = prog if prog is not None else level_save.LevelProgress()
    kw.setdefault("seed", 1)
    win = lw.LevelWindow(progress=prog, entry="auto", lines=level_lines.LevelLines(pools=dict(POOLS)), **kw)
    win._click_grace_s = 0.0
    win.log = []
    win.saves = []
    win.progress_changed.connect(lambda: win.saves.append(prog.tutorial))
    orig = win._speak
    win._speak = lambda text, face, pool: (win.log.append(text), orig(text, face, pool))[1]
    orig_narr = win._set_narr
    win._set_narr = lambda text: (win.log.append(text) if text else None, orig_narr(text))[1]
    return win


def key(win, k):
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def run_until(win, cond, max_s=60.0):
    t = 0.0
    while not cond():
        if t > max_s:
            raise AssertionError("超时 mode=%s wait=%r log=%r" % (win.mode, win._wait, win.log))
        if win.mode == lw.MODE_SCRIPT and win._wait == "ok":
            key(win, Qt.Key.Key_Z)
        win.advance(DT)
        t += DT


def in_wave(win):
    return win.mode == lw.MODE_WAVE


def dodge_pellet(win):
    """把红心挪到左下角等这一波结束。"""
    run_until(win, lambda: in_wave(win))
    win._battle.inp.left = True
    win._battle.inp.down = True
    b = win._battle
    run_until(win, lambda: win._battle is not b or win._dying is not None)
    return b


def get_hit(win):
    run_until(win, lambda: in_wave(win))
    b = win._battle
    b.add(b.soul.x, b.soul.y, 0, 0)
    win.advance(DT)
    return b


# ---- 第一颗就撞上
win = make()
win.start()
prog = win.progress
check("全新存档: 打开就是教学关,立即存 midway", win._tut == tut.PELLET1 and prog.tutorial == "midway" and win.saves == ["midway"])
img = win.render_frame()
_oyp = win._oy * 2  # 预览窗口上方多出来的那一条(物理像素)
check("教学关没有四个按钮(按钮那一带全黑),有 LV/HP 行", all(img.pixel(x, y + _oyp) == 0xFF000000 for y in range(lw.BTN_PHYS_Y, lw.BTN_PHYS_Y + 42, 2) for x in range(0, 640, 3))
      and any(img.pixel(x, y + _oyp) != 0xFF000000 for y in range(lw.STATUS_Y * 2 - 22, lw.STATUS_Y * 2 + 4) for x in range(0, 400)))
run_until(win, lambda: in_wave(win))
check("开场 tut_intro 后放第一颗", win.log == ["<tut_intro>"])
run_until(win, lambda: win._dying is not None)
check("站着不动: 颗粒撞上,定住(碎心图),存档 done、解锁第 1 关", prog.tutorial == "done" and prog.unlocked == 1 and win._dying["stage"] == "crack")
el = win._battle.el
run_until(win, lambda: "没错" in win.log)
check("第一段话时血条还是 20", win._shown_hp() == 20 and win._battle.el == el)
run_until(win, lambda: "不长教训么" in win.log)
check("第二段话时血条归零", win._shown_hp() == 0)
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("直接进第一关: 满血,开场 open_first_lv1,midrun", win._tut is None and win.ls.level == 1 and win.ls.hp == 20 and "<open_first_lv1>" in win.log
      and prog.run_level == 1 and prog.last_exit == "midrun")
check("教学关不计死亡、不吃派", prog.deaths_total == 0 and prog.deaths_run == 0 and win.ls.pie == 1)
win.close()

# ---- 躲开第一颗,撞第二颗
win = make()
win.start()
dodge_pellet(win)
run_until(win, lambda: in_wave(win))
check("第一颗没撞: tut_miss1,再来一颗", win.log[-1] == "<tut_miss1>" and win._tut == tut.PELLET2)
get_hit(win)
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("第二颗撞了: tut_hit -> 第一关", "没错" in win.log and "<open_first_lv1>" in win.log and win.progress.deaths_total == 0)
win.close()

# ---- 两颗都躲开 -> 圈 -> 钻出去
win = make(god=True)
win.start()
dodge_pellet(win)
dodge_pellet(win)
run_until(win, lambda: in_wave(win))
check("两颗都没撞: tut_miss2_ring -> 圈", win.log[-1] == "<tut_miss2_ring>" and win._tut == tut.RING)
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("圈没碰到: tut_ring_escape -> 第一关", "<tut_ring_escape>" in win.log and "<open_first_lv1>" in win.log and win.progress.tutorial == "done")
win.close()

# ---- 圈里被碰到
sfx = []
win = make(sfx_play=sfx.append)
win.start()
dodge_pellet(win)
dodge_pellet(win)
get_hit(win)
prog = win.progress
check("被圈碰到: 存档立即 done、解锁第 1 关、没开挑战", prog.tutorial == "done" and prog.unlocked == 1 and prog.run_level == 0)
run_until(win, lambda: win.mode == lw.MODE_DYING)
check("先心碎,台词还没说", "<tut_ring_death>" not in win.log and "heart_shatter" in sfx)
run_until(win, lambda: win.mode == lw.MODE_OVER)
check("tut_ring_death -> game over: gameover_narr,选项 回时间线 / 退出", "<tut_ring_death>" in win.log and win.log[-1] == "* <gameover_narr>"
      and win._rows() == [("回时间线", True), ("退出", True)] and "gameover" in sfx)
check("不算死亡,第一关不自动开", prog.deaths_total == 0 and "<open_first_lv1>" not in win.log)
key(win, Qt.Key.Key_Z)
check("回时间线: 第 1 关可点", win.mode == lw.MODE_TIMELINE and win._rows()[0] == ("第 1 关", True) and win._tut is None)
win.close()

# ---- 没做完就关窗
for quit_when in ("开场台词", "第一波"):
    win = make()
    win.start()
    if quit_when == "第一波":
        run_until(win, lambda: in_wave(win))
    win.close()
    prog = win.progress
    check("教学中途关窗(%s): 存档停在 midway" % quit_when, prog.tutorial == "midway" and prog.opening() == ("tutorial", 0))
    again = make(prog)
    again.start()
    run_until(again, lambda: in_wave(again))
    check("再打开: tut_quit_return -> 直接上圈", again.log == ["<tut_quit_return>"] and again._tut == tut.RING)
    again.close()

# ---- 预览参数
for argv in (["--tutorial"], ["--fresh"], ["--tutorial", "--level", "2"]):
    w = battle_preview.make_level_window(battle_preview.parse_args(["--mode", "levels"] + argv))
    w.start()
    check("预览 %s: 进教学关" % " ".join(argv), w._tut == tut.PELLET1)
    w.close()

# ---- 预览 --tutorial-return: 从"教学关没做完就关了、这次又打开"开始
pa = battle_preview.parse_args(["--mode", "levels", "--tutorial-return"])
check("--tutorial-return 参数存在、默认关", pa.tutorial_return is True and battle_preview.parse_args(["--mode", "levels"]).tutorial_return is False)
w = battle_preview.make_level_window(pa)
check("--tutorial-return: 内存存档是 midway(教学没做完)", w.progress.tutorial == "midway" and w.progress.opening() == ("tutorial", 0))
logged = []
_orig_pool = w._pool_steps
w._pool_steps = lambda pool: (logged.append(pool), _orig_pool(pool))[1]
w.start()
check("--tutorial-return: 先说 tut_quit_return,直接上圈(不是第一颗友谊颗粒)", logged[:1] == ["tut_quit_return"] and w._tut == tut.RING, str((logged, w._tut)))
run_until(w, lambda: in_wave(w))
check("--tutorial-return: 打的就是圈", w._tut == tut.RING and w._battle is not None)
w.close()
for argv in (["--tutorial-return", "--fresh"], ["--tutorial-return", "--level", "2"], ["--tutorial-return", "--tutorial"]):
    w = battle_preview.make_level_window(battle_preview.parse_args(["--mode", "levels"] + argv))
    w.start()
    check("预览 %s: --tutorial-return 优先,仍是没做完又打开(直接上圈)" % " ".join(argv), w._tut == tut.RING and w.progress.tutorial == "midway")
    w.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("教学关用例全部通过")
sys.exit(0)

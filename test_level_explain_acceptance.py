# -*- coding: utf-8 -*-
"""第 12 轮提交 2: 蓝 / 橙 / 绿子弹的讲解只讲一次(按整个存档)。
Run:  QT_QPA_PLATFORM=offscreen python test_level_explain_acceptance.py
"""
import os, random, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_ex_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))
from PyQt6.QtWidgets import QApplication  # noqa: E402
app = QApplication(sys.argv)
import level_rules as lr  # noqa: E402
import level_save  # noqa: E402
PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    PASS += bool(ok); FAIL += (not ok)
    print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok or detail == "" else "  -- " + str(detail)))


def say(st, types):
    st.pre_say_types = types
    st._pending_warn = st._pending_back_to_2 = False
    r = st._pre_say(set(types))
    return r if r in ("new_pellet_blue", "new_pellet_orange", "new_pellet_green", "explain_again") else None  # 别的出手前台词(随机调情之类)不算


met = {"blue": 0, "orange": 0, "green": 0}


def fresh(level, m):
    st = lr.LevelState(level, seed=1)
    st.met = m
    return st


for color, lv, first in (("blue", 2, "new_pellet_blue"), ("orange", 3, "new_pellet_orange"), ("green", 1, "new_pellet_green")):
    m = {"blue": 0, "orange": 0, "green": 0}
    a = say(fresh(lv, m), [color])
    b = say(fresh(lv, m), [color])
    c = say(fresh(lv, m), [color])
    d = say(fresh(lv, m), [color])
    check("%s: 第 1 次遇到 = %s、第 2 次 = explain_again、第 3 次起不说" % (color, first), (a, b, c, d) == (first, "explain_again", None, None), (a, b, c, d))
    check("%s: 存档计数 0 -> 1 -> 2 并封顶 2" % color, m[color] == 2)
    st = fresh(lv, {"blue": 0, "orange": 0, "green": 0})
    say(st, [color])
    check("%s: 同一次挑战里同一种颜色只算一次" % color, say(st, [color]) is None and st.met[color] == 1)

m = {"blue": 0, "orange": 0, "green": 0}
say(fresh(2, m), ["blue"])
check("第 2 关讲过蓝子弹,第 3 关再见到蓝子弹: 不再讲解(按存档算第 2 次 = 吐槽 explain_again)", say(fresh(3, m), ["blue"]) == "explain_again")
check("第 3 次再见(不管哪关)什么都不说", say(fresh(3, m), ["blue"]) is None)
m = {"blue": 0, "orange": 0, "green": 0}
check("蓝心重力 soul 不讲解、不吐槽、不计数", say(fresh(1, m), ["soul"]) is None and m == {"blue": 0, "orange": 0, "green": 0})
m = {"blue": 2, "orange": 2, "green": 2}
check("三色都见过 2 次以上: 低血混绿等也不再说 new_pellet_*", say(fresh(2, m), ["blue", "green"]) is None)
check("旧存档没有这些字段 = 都没遇到过(清洗补 0)", level_save.clean({"tutorial": "done"})["pellets_met"] == {"blue": 0, "orange": 0, "green": 0}
      and level_save.clean({"pellets_met": {"blue": 9, "orange": "x", "green": 1}})["pellets_met"] == {"blue": 0, "orange": 0, "green": 1})

# 窗口: 计数写进存档,关窗再开接着算
import random as _r  # noqa: E402
import level_window as lw  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from level_assets import LevelAssets  # noqa: E402
from level_lines import LevelLines  # noqa: E402
pr = level_save.LevelProgress()
pr.data.update({"tutorial": "done", "unlocked": 3})
w = lw.LevelWindow(progress=pr, god=False, seed=1, assets=LevelAssets(), battle_assets=BattleAssets(), lines=LevelLines(rng=_r.Random(1)), level=2)
check("窗口: ls.met 就是存档里的 pellets_met(改了就是改存档)", w.ls.met is pr.data["pellets_met"])
say(w.ls, ["blue"])
check("窗口: 见过蓝子弹后存档 pellets_met.blue = 1", pr.data["pellets_met"]["blue"] == 1)
w._new_state(3)
check("换关(新 LevelState)仍接着存档算", w.ls.met is pr.data["pellets_met"] and say(w.ls, ["blue"]) == "explain_again")
check("explain_again 池有台词", len(w._lines.pools.get("explain_again") or []) >= 1)
print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

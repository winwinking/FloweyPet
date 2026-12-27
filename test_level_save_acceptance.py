# -*- coding: utf-8 -*-
"""关卡模式存档:level_save.py(纯逻辑)和它在 stats.json 里的落盘。

Run:  python test_level_save_acceptance.py
"""
import copy
import json
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelsave_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_save as ls  # noqa: E402
import paths  # noqa: E402
import stats as stats_mod  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


DEF = {"tutorial": "new", "unlocked": 0, "clears": {"1": 0, "2": 0, "3": 0}, "deaths_total": 0, "run_level": 0,
       "deaths_run": 0, "last_exit": "clean", "pies_ever": 0,
       # 第 12 轮新字段(旧存档没有 = 都没遇到过)
       "fight_first_done": 0, "pellets_met": {"blue": 0, "orange": 0, "green": 0}, "phases_seen": {"p2_1": 0, "p2_2": 0, "p2_3": 0, "p3_1": 0, "p3_2": 0, "p3_3": 0}}

# ================================================================ 默认值和清洗
check("默认值", ls.DEFAULT_PROGRESS == DEF and stats_mod.DEFAULTS["level_progress"] == DEF)
for junk in (None, "oops", 3, [], {}):
    check("清洗 %r -> 默认" % (junk,), ls.clean(junk) == DEF)
bad = {"tutorial": "x", "unlocked": 9, "clears": {"1": -1, "2": True, "3": "4"}, "deaths_total": 1.5, "run_level": [],
       "deaths_run": None, "last_exit": 3, "pies_ever": -2, "extra": 1}
check("类型或取值坏了逐项退回默认,不认识的键丢掉", ls.clean(bad) == DEF, str(ls.clean(bad)))
good = {"tutorial": "done", "unlocked": 2, "clears": {"1": 3, "2": 0, "3": 0}, "deaths_total": 7, "run_level": 2,
        "deaths_run": 4, "last_exit": "after_death", "pies_ever": 2,
        "fight_first_done": 1, "pellets_met": {"blue": 2, "orange": 1, "green": 0}, "phases_seen": {"p2_1": 1, "p2_2": 0, "p2_3": 0, "p3_1": 1, "p3_2": 0, "p3_3": 0}}
check("好的数据原样保留", ls.clean(good) == good)
p = ls.LevelProgress()
p.data["clears"]["1"] = 5
check("新建的内存存档不共用 DEFAULT_PROGRESS", ls.DEFAULT_PROGRESS["clears"]["1"] == 0)

# ================================================================ 开场判断和写盘时机
p = ls.LevelProgress()
check("全新: 先教学", p.opening() == ("tutorial", 0))
p.begin_tutorial()
check("教学开始 = midway,下次还是进教学", p.tutorial == "midway" and p.opening() == ("tutorial", 0))
p.finish_tutorial()
check("教学做完: done、解锁第 1 关、时间线", p.tutorial == "done" and p.unlocked == 1 and p.opening() == ("timeline", 0))
p.start_run(1)
check("开挑战: midrun(存档里记着这一关),下次打开先进时间线", p.last_exit == "midrun" and p.run_level == 1 and p.opening() == ("timeline", 0))
p.record_death()
check("死亡: 总数和本次挑战各 +1,after_death,下次打开先进时间线", (p.deaths_total, p.deaths_run, p.last_exit) == (1, 1, "after_death") and p.opening() == ("timeline", 0))
p.retry()
check("再来一次: midrun", p.last_exit == "midrun")
p.start_run(1)
check("同一关继续: deaths_run 保留", p.deaths_run == 1)
p.leave_run()
check("腻了结局: clean -> 时间线;再选同一关 deaths_run 还在", p.opening() == ("timeline", 0) and (p.start_run(1), p.deaths_run)[1] == 1)
p.start_run(2)
check("从时间线换关: deaths_run 清零", p.deaths_run == 0 and p.run_level == 2)
p.record_death()
got = p.record_clear(1)
check("通关第 1 关: 解锁第 2 关、clears+1、本次挑战结束", got == 2 and p.unlocked == 2 and p.clear_count(1) == 1 and (p.run_level, p.deaths_run, p.last_exit) == (0, 0, "clean"))
check("再通关第 1 关: 没有新解锁", p.record_clear(1) == 0 and p.unlocked == 2 and p.clear_count(1) == 2)
p.record_clear(2)
check("通关第 3 关: 解锁不超过 3", p.record_clear(3) == 0 and p.unlocked == 3)
p.record_pie()
check("吃派计数", p.pies_ever == 1)
check("open_replay 取第几条: 1 次 -> 0,2~4 -> 1,5+ -> 2", [ls.replay_index(n) for n in (1, 2, 4, 5, 9)] == [0, 1, 1, 2, 2])

# ================================================================ 落盘
path = paths.STATS_PATH
path.parent.mkdir(parents=True, exist_ok=True)
cfg = {"day_boundary_hour": 6, "session_gap_minutes": 90}


def read():
    return json.loads(path.read_text(encoding="utf-8"))


path.write_text(json.dumps({"companion_minutes": 3}), encoding="utf-8")
s = stats_mod.Stats(cfg)
check("旧 stats.json 没有 level_progress: 补默认值并写回", s.data["level_progress"] == DEF and read()["level_progress"] == DEF and s.data["companion_minutes"] == 3)
prog = s.level_progress()
prog.finish_tutorial()
prog.start_run(1)
check("改 LevelProgress 就是改 stats.data;不改 DEFAULTS", s.data["level_progress"]["run_level"] == 1 and stats_mod.DEFAULTS["level_progress"] == DEF)
s.save()
check("save 之后写进文件", read()["level_progress"]["run_level"] == 1 and read()["level_progress"]["tutorial"] == "done")
prog2 = s.level_progress()
prog2.record_death()
check("前后拿到的两个对象改的是同一份", prog.deaths_total == 1)
s2 = stats_mod.Stats(cfg)
check("重新加载还在", s2.level_progress().tutorial == "done" and s2.level_progress().run_level == 1)
for junk in ("oops", [1], {"tutorial": 5, "clears": 7}):
    path.write_text(json.dumps({"level_progress": junk}), encoding="utf-8")
    s3 = stats_mod.Stats(cfg)
    check("level_progress 被写坏 %r: 退回默认,不崩" % (junk,), s3.data["level_progress"] == DEF and read()["level_progress"] == DEF)
path.write_text(json.dumps({"level_progress": {"tutorial": "done"}}), encoding="utf-8")
s4 = stats_mod.Stats(cfg)
s4.level_progress().record_clear(1)
check("只有部分键的旧数据: 补齐,且改它不污染 DEFAULTS", s4.level_progress().clear_count(1) == 1 and stats_mod.DEFAULTS["level_progress"] == DEF)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡存档用例全部通过")
sys.exit(0)

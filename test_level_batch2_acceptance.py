# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 12 轮提交 1: 第二批台词入库 + 台词选择规矩。
Run:  QT_QPA_PLATFORM=offscreen python test_level_batch2_acceptance.py
"""
import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_b2_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from level_assets import LevelAssets  # noqa: E402
from level_lines import LevelLines  # noqa: E402

level_lines.log_message = lambda *a, **k: None
PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


RAW = json.loads((ROOT / "dialogues_levels.json").read_text(encoding="utf-8"))
POOLS = {k: v for k, v in RAW.items() if not k.startswith("_")}
FACES = {p.name for p in (ROOT / "assets" / "faces").iterdir() if p.is_dir()}
ASSETS, BASSETS = LevelAssets(), BattleAssets()
NEW = ("fight_first", "explain_again", "phase2_enter_lv1_again", "phase2_enter_lv2_again", "phase2_enter_lv3_again",
       "phase3_enter_lv1_again", "phase3_enter_lv2_again", "phase3_enter_lv3_again")


def texts(pool):
    return ["".join(e["text"]) for e in POOLS[pool]]


# ---------------------------------------------------------------- 数据
check("新池都在 level_data.POOLS 和 dialogues_levels.json 里", all(n in D.POOLS and n in POOLS for n in NEW))
used = {f for v in POOLS.values() for e in v for f in e["face"]}
check("所有台词用到的表情名在 assets/faces 里都有", used <= FACES, sorted(used - FACES))
check("每条 text / face 等长", all(len(e["text"]) == len(e["face"]) for v in POOLS.values() for e in v))
check("fight_first 只有候选 1(……你真砍了？ / 你居然真的砍我了？),没有候选 2", len(POOLS["fight_first"]) == 1 and POOLS["fight_first"][0]["text"] == ["……你真砍了？", "你居然真的砍我了？"]
      and POOLS["fight_first"][0]["face"] == ["shocked", "frown"])
check("turn_narr_p3 没有'* 弹幕的速度明显放慢了。'", not any("放慢" in t for t in texts("turn_narr_p3")) and len(POOLS["turn_narr_p3"]) == 4 + 3)
check("turn_narr_p1 / p2 各加了 4 条(原来 4 条)", len(POOLS["turn_narr_p1"]) == 8 and len(POOLS["turn_narr_p2"]) == 8)
check("fight_reload 加了 5 条、fight_crit 加了 2 条、flirt_p1 / p2 各 3 条、flirt_immune 3 条、after_death 3 条",
      len(POOLS["fight_reload"]) == 3 + 5 and len(POOLS["fight_crit"]) == 1 + 2 and len(POOLS["flirt_p1"]) == 3 + 3 and len(POOLS["flirt_p2"]) == 3 + 3
      and len(POOLS["flirt_immune"]) == 2 + 3 and len(POOLS["after_death"]) == 2 + 3)
check("open_retry 加了 4 条、open_retry_many 加了 3 条", len(POOLS["open_retry"]) == 3 + 4 and len(POOLS["open_retry_many"]) == 2 + 3)
check("原来的固定句还在(phaseN_enter 各 1 条、原来的 fight_reload 第一条)", all(len(POOLS["phase%d_enter_lv%d" % (p, l)]) == 1 for p in (2, 3) for l in (1, 2, 3)) and POOLS["fight_reload"][0]["text"][0].startswith("* Flowey 读取了存档"))
check("phase2_enter_lv1_again 两条、lv2 一条(原稿只写了一条)、lv3 两条;phase3 每关两条",
      [len(POOLS["phase2_enter_lv%d_again" % l]) for l in (1, 2, 3)] == [2, 1, 2] and [len(POOLS["phase3_enter_lv%d_again" % l]) for l in (1, 2, 3)] == [2, 2, 2])
check("原稿照抄(抽查: fight_reload 第 5 条、flirt_p2 第 3 条、after_death 第 3 条)",
      POOLS["fight_reload"][-1] == {"text": ["你看到我掉血了吗？", "你再看。", "满的。"], "face": ["sheepish_smile", "sneaky_grin", "grin"]}
      and POOLS["flirt_p2"][-1]["text"] == ["我没有因为你说的话手软！", "是这回合本来就简单！"] and POOLS["after_death"][-1]["text"] == ["不打了？", "也对，这种水平确实不用打了。"])
check("同一句话两个表情的按句号拆成两段(又到这了。 / 这次不装了。 = calm → serious)", POOLS["phase2_enter_lv1_again"][0] == {"text": ["又到这了。", "这次不装了。"], "face": ["calm", "serious"]})


# ---------------------------------------------------------------- 洗牌: 一轮说完再洗,不连续两次一样
def lines_with(pools, seed=1):
    return LevelLines(pools=pools, rng=random.Random(seed))


ll = lines_with(POOLS)
n = len(POOLS["flirt_p1"])
seq = [ll.pick("flirt_p1")["text"][0] for _ in range(n * 6)]
rounds = [seq[i:i + n] for i in range(0, len(seq), n)]
check("洗牌袋: 每一轮把池里每条恰好说一次(flirt_p1 6 条 x 6 轮)", all(sorted(r) == sorted(e["text"][0] for e in POOLS["flirt_p1"]) for r in rounds))
check("任何相邻两次都不重复,轮与轮交界也是", all(a != b for a, b in zip(seq, seq[1:])))
one = lines_with({"p": [{"text": ["a"], "face": ["neutral"]}]})
check("池里只有一条: 照样能说(每次都是它)", all(one.pick("p")["text"] == ["a"] for _ in range(5)))
ll2 = lines_with(POOLS, seed=5)
check("不同池各有各的洗牌袋", ll2.pick("flirt_p1") is not None and ll2.pick("flirt_p2") is not None and set(ll2._bags) == {"flirt_p1", "flirt_p2"})


# ---------------------------------------------------------------- 窗口: 只说一次的台词
def make(pools=None, **kw):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 3
    saves = []
    w = lw.LevelWindow(progress=pr, god=False, seed=1, assets=ASSETS, battle_assets=BASSETS, lines=LevelLines(pools=dict(pools or POOLS), rng=random.Random(2)), level=kw.get("level", 1))
    w.saved = saves
    w.progress_changed.connect(lambda *_: saves.append(1))
    return w


w = make()
check("新存档: fight_first_done = 0、phases_seen 全 0", not w.progress.fight_first_done and not any(w.progress.data["phases_seen"].values()))
steps = w._pool_steps("fight_reload")
check("玩家第一次砍中他: 说 fight_first(代替 fight_reload)", [s for s in steps if s[0] == "say"][0][1] == "……你真砍了？" and w.progress.fight_first_done)
steps2 = w._pool_steps("fight_crit")
check("之后: 回到 fight_reload / fight_crit(fight_first 只说一次)", all(s[1] != "……你真砍了？" for s in steps2 if s[0] == "say") and steps2 and w._resolve_pool("fight_reload") == "fight_reload")
check("fight_first 记进存档(写盘信号发过)", w.saved and w.progress.data["fight_first_done"] == 1)

for lv in (1, 2, 3):
    for ph in (2, 3):
        pool = "phase%d_enter_lv%d" % (ph, lv)
        s1 = w._pool_steps(pool)
        check("第 %d 阶段 第 %d 关 第一次到: 说原来那句固定的" % (ph, lv), [x[1] for x in s1 if x[0] == "say"] == POOLS[pool][0]["text"] and w.progress.phase_seen(ph, lv))
        got = {tuple(x[1] for x in w._pool_steps(pool) if x[0] == "say") for _ in range(30)}
        again = {tuple(e["text"]) for e in POOLS[pool + "_again"]}
        check("第 %d 阶段 第 %d 关 之后再到: 只从新写的 %d 条里随机,不再说原来那句" % (ph, lv, len(again)), got <= again and tuple(POOLS[pool][0]["text"]) not in got and got == again, got)
other = make()
other.progress.mark_phase_seen(2, 1)
check("按整个存档、按关分开: 第 1 关第 2 阶段见过,第 2 关第 2 阶段还是第一次", other._resolve_pool("phase2_enter_lv1") == "phase2_enter_lv1_again" and other._resolve_pool("phase2_enter_lv2") == "phase2_enter_lv2")
reopen = lw.LevelWindow(progress=level_save.LevelProgress(dict(w.progress.data)), god=False, seed=1, assets=ASSETS, battle_assets=BASSETS, lines=LevelLines(pools=dict(POOLS)), level=1)
check("关窗再开(存档带着记号): fight_first 和各阶段的'首次'都不再说", reopen._resolve_pool("fight_reload") == "fight_reload" and reopen._resolve_pool("phase3_enter_lv3") == "phase3_enter_lv3_again")

# ---------------------------------------------------------------- {n} = 本关这次挑战的死亡次数
w = make()
w.ls.deaths_run = 5
w.progress.data["deaths_total"] = 40
pools_n = {"open_retry_many": [{"text": ["第 {n} 次了。你真有耐心。"], "face": ["calm"]}], "gameover_narr": [{"text": ["* 总共 {n} 次"], "face": ["neutral"]}]}
w2 = make(pools_n)
w2.ls.deaths_run = 5
w2.progress.data["deaths_total"] = 40
sy = [s for s in w2._pool_steps("open_retry_many") if s[0] == "say"]
check("open_retry_many 里的 {n} = deaths_run(5),不是总死亡次数(40)", sy and sy[0][1] == "第 5 次了。你真有耐心。", sy)
w2._sync_lines_context()
check("说完以后 {n} 的值还原(game over 那边仍是总死亡次数 40)", w2._lines.context.get("n") == 40)
check("真实台词池: open_retry_many 带 {n} 的那条抽到时已经换成数字", all("{" not in "".join(sy_[1] for sy_ in make()._pool_steps("open_retry_many") if sy_[0] == "say") for _ in range(10)))

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

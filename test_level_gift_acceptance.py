# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 10 轮: 派的数量(第 1 / 2 / 3 关 = 1 / 2 / 2 个)和调情送 Papyrus 的意面。
Run:  QT_QPA_PLATFORM=offscreen python test_level_gift_acceptance.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_gift_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))

import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


GIFT = ("gift_pasta_say_p1", "gift_pasta_say_p2", "gift_pasta_say_p3", "gift_pasta_narr")

# ---- 派的数量
check("派的数量: 第 1 / 2 / 3 关 = 1 / 2 / 2 个", [lr.LevelState(n, seed=1).pie for n in (1, 2, 3)] == [1, 2, 2])
s = lr.LevelState(2, seed=1)
s.hp = 5
o1 = s.item()
o2 = s.item()
o3 = s.item()
check("第 2 关能吃 2 次派(回满血、用掉回合),第 3 次 item_empty 不消耗回合", o1.turn and o2.turn and o3.lines == ["item_empty"] and not o3.turn and s.pie == 0 and s.hp == s.max_hp)
s.restart()
check("再来一次: 派补回成本关的数量", s.pie == 2)
check("level_data.pie_count 没配的关按 1 个", D.pie_count(99) == 1)

# ---- 送意面: 第 3~5 次调情之一,只送一次
seen_at, first_ok, once_ok = set(), True, True
for seed in range(200):
    s = lr.LevelState(1, seed=seed)
    at = s.pasta_at
    seen_at.add(at)
    gifts = []
    for i in range(1, 8):
        out = s.act_flirt()
        has = any(l in GIFT for l in out.lines)
        if has:
            gifts.append(i)
            # 先走这次调情原来的结果,再说送面的话,再出叙述
            first_ok &= (out.lines[-2] == "gift_pasta_say_p1" and out.lines[-1] == "gift_pasta_narr" and out.lines[0].startswith("flirt_"))
    once_ok &= gifts == [at]
check("每次挑战的送面时机在第 3、4、5 次调情里随机(200 个种子三个值都出现)", seen_at == {3, 4, 5}, seen_at)
check("每关只送一次,且正好在抽中的那一次调情", once_ok)
check("送的时候: 先是这次调情原来的台词池,再是送面的话,再是送面叙述", first_ok)
s = next(x for x in (lr.LevelState(1, seed=k) for k in range(500)) if x.pasta_at == 5)
for _ in range(3):
    s.act_flirt()
check("抽中第 5 次但只调情 3 次: 这把没有送面(ITEM 栏也没有)", s.pasta == 0 and not s.pasta_given)

# ---- 三个阶段都算,按当前阶段选话
for phase, pool in ((1, "gift_pasta_say_p1"), (2, "gift_pasta_say_p2"), (3, "gift_pasta_say_p3")):
    s = next(x for x in (lr.LevelState(1, seed=k) for k in range(500)) if x.pasta_at == 3)
    s.phase = phase
    outs = [s.act_flirt() for _ in range(3)]
    check("第 %d 阶段调情第 3 次送面,话用 %s" % (phase, pool), outs[2].lines[-2:] == [pool, "gift_pasta_narr"] and not any(l in GIFT for o in outs[:2] for l in o.lines) and s.pasta == 1)
s = next(x for x in (lr.LevelState(1, seed=k) for k in range(500)) if x.pasta_at == 4)
s.act_flirt()
s.phase = 3
s.act_flirt()
s.act_flirt()
o = s.act_flirt()
check("三个阶段合计算次数(一、二阶段各调情,第三阶段也算)", s.flirts_all == 4 and o.lines[-1] == "gift_pasta_narr")
check("原来的调情逻辑不变: 第三阶段只有台词、flirts_total 不涨", s.flirts_total == 1)

# ---- 重打重新随机
s = lr.LevelState(1, seed=3)
ats = set()
for _ in range(60):
    s.act_flirt()
    s.on_death()
    s.restart()
    ats.add(s.pasta_at)
    assert s.pasta == 0 and not s.pasta_given and s.flirts_all == 0
check("再来一次: 送面状态清空、时机重新随机(60 次里 3、4、5 都出现过)", ats == {3, 4, 5}, ats)

# ---- 吃面: 回 15 不超上限、用掉回合
s = lr.LevelState(1, seed=1)
s.pasta = 1
s.hp = 2
o = s.item_pasta()
check("吃面: 回 15 血、用掉回合、叙述池 item_pasta_eat、面没了", s.hp == 2 + 15 and o.turn and o.lines == ["item_pasta_eat"] and s.pasta == 0 and o.fx and o.fx[0][0] == "heal")
s.pasta = 1
s.hp = s.max_hp - 3
s.item_pasta()
check("吃面回血不超过上限", s.hp == s.max_hp)
o = s.item_pasta()
check("没有面再吃 = item_empty,不消耗回合", o.lines == ["item_empty"] and not o.turn)

# ---- 台词池: 一字不差、表情都存在
raw = json.loads((ROOT / "dialogues_levels.json").read_text(encoding="utf-8"))
faces = {p.name for p in (ROOT / "assets" / "faces").iterdir() if p.is_dir()}
check("新池都在 level_data.POOLS 和 dialogues_levels.json 里", all(n in D.POOLS and n in raw for n in GIFT + ("item_pasta_eat",)))
check("送面的话每个阶段 2 条、叙述 3 条、吃面叙述 3 条", [len(raw[n]) for n in GIFT] == [2, 2, 2, 3] and len(raw["item_pasta_eat"]) == 3)
used = {f for n in GIFT + ("item_pasta_eat",) for e in raw[n] for f in e["face"]}
check("台词里用到的表情名在 assets/faces 里都有", used <= faces, sorted(used - faces))
check("叙述池每一段都以 * 开头", all(t.startswith("*") for n in ("gift_pasta_narr", "item_pasta_eat") for e in raw[n] for t in e["text"]))
check("text / face 等长", all(len(e["text"]) == len(e["face"]) for n in GIFT + ("item_pasta_eat",) for e in raw[n]))
check("原稿台词照抄(抽查: p1 第一条第二句 / p3 第二条第三句)", raw["gift_pasta_say_p1"][0]["text"][1] == "一个骷髅做的意大利面~据说很好吃哦~嘻嘻~" and raw["gift_pasta_say_p3"][1]["text"][2] == "……据说能回血。")
check("原稿叙述里的 HP 文字照原稿(程序吃派时不会自己显示回了多少血)", "HP 恢复了 15。" in raw["item_pasta_eat"][1]["text"][0] and raw["item_pasta_eat"][2]["text"][0].endswith("HP+15"))

# ---- 窗口: ITEM 栏
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
import level_save  # noqa: E402
import level_window as lw  # noqa: E402

pr = level_save.LevelProgress()
pr.data["tutorial"] = "done"
pr.data["unlocked"] = 1
win = lw.LevelWindow(progress=pr)
win._new_state(1)
win._rows_kind = "item"
check("没有面时 ITEM 栏只有派", [r for r, _ in win._rows()] == ["* 派"])
win.ls.pasta = 1
rows = win._rows()
check("有面时 ITEM 栏多一行 '* Papyrus的意面'(和 '* 派' 一样带 '* ')", [r for r, _ in rows] == ["* 派", "* Papyrus的意面"] and D.PASTA_ROW == "* Papyrus的意面")
check("名字放得下(行宽 150 逻辑像素)", win._text_width(D.PASTA_ROW) + 8 <= 150, win._text_width(D.PASTA_ROW))
win.close()

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

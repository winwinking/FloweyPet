# -*- coding: utf-8 -*-
"""Acceptance tests for the battle line pools (dialogues_battle.json) and how
Flowey says them: the file parses, the 8 pools match battle_rules' say events,
every face is in faces_manifest.json (multi-face entries are arrays), packaging
lists the file, BattleLines never picks the same line twice in a row, PetWindow
says a line from the pool through the dialogue box (start/death/record queue,
the rest are dropped while Flowey is talking), and the preview window's inline
bubble reads the same pools (falling back to the placeholder text).

Run:  QT_QPA_PLATFORM=offscreen python test_battle_lines_acceptance.py
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

TMP = Path(tempfile.mkdtemp(prefix="floweypet_battlelines_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import error_log  # noqa: E402

error_log.LOG_PATH = TMP / "error.log"

import battle_lines  # noqa: E402
import paths  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from battle_lines import POOL_NAMES, BattleLines  # noqa: E402
from battle_window import SAY_PLACEHOLDER, BattleWindow  # noqa: E402
from dialogue_manager import DialogueManager  # noqa: E402
from pet_window import PetWindow  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


# ===================================================================== 1
# 文件本身
path = ROOT / "dialogues_battle.json"
check("dialogues_battle.json 在仓库根目录、paths.DIALOGUE_BATTLE_PATH 指向它", path.is_file() and paths.DIALOGUE_BATTLE_PATH == paths.APP_DIR / "dialogues_battle.json")
raw = json.loads(path.read_text(encoding="utf-8"))
check("JSON 能解析、顶层是对象", isinstance(raw, dict))
check("有 _readme", isinstance(raw.get("_readme"), str) and raw["_readme"])
pools = {k: v for k, v in raw.items() if not k.startswith("_")}
check("恰好 8 个池:start/hit/soul/m1/m5/m10/death/record", sorted(pools) == sorted(POOL_NAMES) and len(pools) == 8, str(sorted(pools)))
check("8 个池都是非空数组", all(isinstance(v, list) and v for v in pools.values()))
check("每个池的条数(4/3/2/2/2/2/4/2)", [len(pools[k]) for k in POOL_NAMES] == [4, 3, 2, 2, 2, 2, 4, 2], str([len(pools[k]) for k in POOL_NAMES]))
manifest = json.loads((ROOT / "assets" / "faces_manifest.json").read_text(encoding="utf-8"))
bad_shape, bad_face, not_list = [], [], []
for name, entries in pools.items():
    for e in entries:
        if not (isinstance(e, dict) and set(e) == {"text", "face"} and isinstance(e["text"], str) and e["text"]):
            bad_shape.append((name, e))
            continue
        faces = e["face"]
        if not isinstance(faces, list):
            not_list.append((name, e))
            faces = [faces]
        for f in faces:
            if f not in manifest:
                bad_face.append((name, f))
check("每条都是 {text, face},text 非空", not bad_shape, str(bad_shape[:2]))
check("所有表情名都在 faces_manifest.json 里", not bad_face, str(bad_face))
check("多表情时 face 是数组(打字过程中依次切换)", not not_list and all(len(e["face"]) >= 2 for v in pools.values() for e in v), str(not_list[:2]))
check("'n_left_glance' 在 manifest 里就是这个确切名字", "n_left_glance" in manifest)

# 池名和规则层的 say 事件一一对应
rules_src = (ROOT / "src" / "battle_rules.py").read_text(encoding="utf-8")
said = set(re.findall(r'\.say\("(\w+)"\)', rules_src))
check("池名 == battle_rules 里所有 say('...') 的名字", said == set(POOL_NAMES), str(said ^ set(POOL_NAMES)))

# 打包
spec = (ROOT / "FloweyPet.spec").read_text(encoding="utf-8")
rel = (ROOT / "tools" / "build_release.py").read_text(encoding="utf-8")
check("FloweyPet.spec 的 datas 含 dialogues_battle.json", "('dialogues_battle.json', '.')" in spec)
check("build_release.py 的 REQUIRED 含 dialogues_battle.json", '"dialogues_battle.json"' in rel)

# ===================================================================== 2
# 读取:坏文件、坏条目(error_log 会把日志也打到 stderr,其中坏 JSON 那条带 Traceback;
# runner 把 stderr 里的 Traceback 也数成失败,所以这一段把 stderr 吞掉)
_quiet = contextlib.redirect_stderr(io.StringIO())
_quiet.__enter__()
check("文件不存在 -> 空池", battle_lines.load_pools(TMP / "nope.json") == {})
(TMP / "bad.json").write_text("{not json", encoding="utf-8")
check("不是合法 JSON -> 空池", battle_lines.load_pools(TMP / "bad.json") == {})
(TMP / "list.json").write_text("[1,2]", encoding="utf-8")
check("顶层不是对象 -> 空池", battle_lines.load_pools(TMP / "list.json") == {})
(TMP / "mixed.json").write_text(json.dumps({
    "_readme": "x", "hit": [{"text": "ok", "face": "smile"}, {"text": "", "face": "smile"}, {"text": "t", "face": []},
                            {"text": "t", "face": [1]}, "str", {"text": "ok2", "face": ["a", "b"]}],
    "soul": "not a list", "death": [{"bad": 1}],
}), encoding="utf-8")
mixed = battle_lines.load_pools(TMP / "mixed.json")
check("坏条目被跳过、好条目留下、下划线键和非数组池忽略、全坏的池丢掉",
      list(mixed) == ["hit"] and [e["text"] for e in mixed["hit"]] == ["ok", "ok2"], str(mixed))
_quiet.__exit__(None, None, None)
real = battle_lines.load_pools()
check("默认读的就是仓库里的 dialogues_battle.json(8 个池)", sorted(real) == sorted(POOL_NAMES))

# ===================================================================== 3
# 抽取
import random  # noqa: E402

bl = BattleLines(rng=random.Random(5))
for name in POOL_NAMES:
    texts = [e["text"] for e in pools[name]]
    seq = [bl.pick(name) for _ in range(300)]
    ok_member = all(s is not None and s["text"] in texts for s in seq)
    check(f"{name}: 抽到的都是池里的句子", ok_member)
    if len(texts) > 1:
        check(f"{name}: 连续两次不会抽到同一句(300 次)", all(seq[i]["text"] != seq[i + 1]["text"] for i in range(len(seq) - 1)))
        check(f"{name}: 池里的每一句都抽得到", {s["text"] for s in seq} == set(texts))
one = BattleLines(pools={"hit": [{"text": "only", "face": "smile"}]})
check("池里只有一句:每次都是它(不会卡死)", [one.pick("hit")["text"] for _ in range(5)] == ["only"] * 5)
check("没有这个池 -> None", bl.pick("nope") is None and BattleLines(pools={}).pick("hit") is None)
e1 = bl.pick("start")
e1["text"] = "changed"
e1["face"].append("zzz")
check("返回的是拷贝(改它不会改池)", all(x["text"] != "changed" and "zzz" not in x["face"] for x in bl.pools["start"]))
a = [BattleLines(rng=random.Random(9)).pick("death")["text"] for _ in range(3)]
check("注入随机数: 同 seed 同结果", len(set(a)) == 1)

# ===================================================================== 4
# 小花用对话框说


def make_pet(**kw):
    pet = MagicMock()
    pet._pending_quit = False
    for k, v in kw.items():
        setattr(pet, k, v)
    pet._on_battle_say = PetWindow._on_battle_say.__get__(pet)
    return pet


pet = make_pet()  # _battle_lines 是 MagicMock 自动属性:产品代码要自己换成真的
pet.dm = DialogueManager({"total_clicks": 0}, lambda cfg: None, stats=None)
shown = []
pet.dm.show_requested.connect(lambda segs, cat: shown.append((cat, segs)))
for name in POOL_NAMES:
    pet.dm.busy = False
    pet.dm._queue.clear()
    shown.clear()
    pet._on_battle_say(name)
    texts = {e["text"]: e["face"] for e in pools[name]}
    ok = (len(shown) == 1 and shown[0][0] == "battle_" + name and len(shown[0][1]) == 1
          and shown[0][1][0]["text"] in texts and shown[0][1][0]["face"] == texts[shown[0][1][0]["text"]])
    check(f"{name}: 小花说的是池里的一句(文字和表情一起),category=battle_{name}", ok, str(shown))
check("_battle_lines 被换成了真的 BattleLines", isinstance(pet._battle_lines, BattleLines))
for name in POOL_NAMES:
    if len(pools[name]) < 2:
        continue
    seen = []
    for _ in range(60):
        pet.dm.busy = False
        pet.dm._queue.clear()
        shown.clear()
        pet._on_battle_say(name)
        seen.append(shown[0][1][0]["text"])
    check(f"{name}: 小花连续两次不说同一句(60 次)", all(seen[i] != seen[i + 1] for i in range(len(seen) - 1)))

# "忙就丢、start/death/record 排队"的策略没变
pet.dm.busy = True
pet.dm._queue.clear()
shown.clear()
for name in ("hit", "soul", "m1", "m5", "m10"):
    for _ in range(10):
        pet._on_battle_say(name)
check("小花正在说话时 hit/soul/m1/m5/m10 全部丢掉,不排队", shown == [] and pet.dm._queue == [])
for name in ("start", "death", "record"):
    pet._on_battle_say(name)
check("start/death/record 排队(各一条)", [q[1] for q in pet.dm._queue] == ["battle_start", "battle_death", "battle_record"])

# 台词池读不到:安静
quiet = make_pet(_battle_lines=BattleLines(pools={}))
quiet.dm = MagicMock()
quiet._on_battle_say("hit")
check("台词池是空的(文件缺失/损坏): 小花不说话也不报错", not quiet.dm.speak.called)
q2 = make_pet(_battle_lines=BattleLines(pools={"hit": [{"text": "x", "face": "smile"}]}))
q2.dm = MagicMock()
q2._on_battle_say("death")
check("没有这个池: 不说话", not q2.dm.speak.called)
q3 = make_pet(_pending_quit=True)
q3.dm = MagicMock()
q3._on_battle_say("hit")
check("退出锁定时不说", not q3.dm.speak.called)

# 临时占位的 API 已经从 pet_window.py 去掉了
pw = (ROOT / "src" / "pet_window.py").read_text(encoding="utf-8")
check("pet_window.py 不再用 SAY_PLACEHOLDER、没有 BATTLE_SAY_FACES 那张临时表、没有占位字面量",
      "SAY_PLACEHOLDER" not in pw and "BATTLE_SAY_FACES" not in pw and "【占位】" not in pw)

# ===================================================================== 5
# 预览窗口里的气泡也读这个 JSON
assets = BattleAssets()
pv = BattleWindow(assets=assets, god=True, seed=1, lines=BattleLines(rng=random.Random(3)))
pv.start_game()
start_texts = [e["text"] for e in pools["start"]]
check("预览窗口(未附着)的气泡: 开局抽 start 池的一句", pv._bubble is not None and pv._bubble[0] in start_texts, str(pv._bubble))
pv.close()
pv = BattleWindow(assets=assets, god=True, seed=1, lines=BattleLines(pools={}))
pv.start_game()
check("读不到台词池: 气泡退回占位文字", pv._bubble is not None and pv._bubble[0] == SAY_PLACEHOLDER % "start", str(pv._bubble))
pv.close()
pv = BattleWindow(assets=assets, god=True, seed=1)
pv.start_game()
check("没传台词池(默认): 仍是占位文字", pv._bubble is not None and pv._bubble[0] == SAY_PLACEHOLDER % "start")
pv.close()
prev_src = (ROOT / "tools" / "battle_preview.py").read_text(encoding="utf-8")
check("预览脚本给窗口传了 BattleLines", "lines=BattleLines()" in prev_src)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗台词池用例全部通过")
sys.exit(0)

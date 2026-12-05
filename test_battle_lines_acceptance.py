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
def _ok_part(v):
    return (isinstance(v, str) and bool(v)) or (isinstance(v, list) and bool(v) and all(isinstance(x, str) and x for x in v))


bad_shape, bad_face, bad_len = [], [], []
for name, entries in pools.items():
    for e in entries:
        if not (isinstance(e, dict) and set(e) == {"text", "face"} and _ok_part(e["text"]) and _ok_part(e["face"])):
            bad_shape.append((name, e))
            continue
        if isinstance(e["text"], list) and isinstance(e["face"], list) and len(e["text"]) != len(e["face"]):
            bad_len.append((name, e))
        faces = e["face"] if isinstance(e["face"], list) else [e["face"]]
        for f in faces:
            if f not in manifest:
                bad_face.append((name, f))
check("每条都是 {text, face},text / face 都是非空字符串或非空字符串数组", not bad_shape, str(bad_shape[:2]))
check("text 和 face 都是数组时长度相等(第 N 段配第 N 个表情)", not bad_len, str(bad_len[:2]))
check("所有表情名都在 faces_manifest.json 里", not bad_face, str(bad_face))
check("21 条全是'一句一个表情'的新格式(text/face 都是数组、至少 2 段)",
      all(isinstance(e["text"], list) and isinstance(e["face"], list) and len(e["text"]) >= 2 for v in pools.values() for e in v))
ORIG = {"start": ["Howdy~准备好了吗？看你的样子好像没有呢~没关系~我等你~", "嘻嘻~在这个世界里，可是杀或被杀哦~你选哪个？", "来吧来吧~让我看看你是什么水平的人类~", "好久没运动了~你来当我的沙包吧~开玩笑的~……大概~"], "hit": ["我都已经把弹幕放慢了你还被打中？你是不是在玩我？", "你在发抖吗？别怕嘛~我会温柔的~……才怪。", "加油哦~你死了我就没得玩了~撑久一点嘛~"], "soul": ["变蓝了~现在你只能跳。", "重力是个好东西。对我来说。"], "m1": ["噢？全躲了？……有点意思。那这样呢？", "嘿。你比我想的厉害。但也就到此为止了。"], "m5": ["你没有别的事做吗？比如……不要这么擅长躲我的子弹？", "不错不错。你让我想认真一下了。这是夸奖。也是警告。"], "m10": ["嘁——你怎么还没死？我明明加了三倍的量了。", "好啊好啊~越来越有意思了~那我也加点料~"], "death": ["又死了？你真的有在躲吗？", "倒了。真快。我还没热身呢。", "啊~又碎了~你的灵魂真脆啊~", "你的躲避能力和你的审美一样糟糕。"], "record": ["新纪录？哼。下次我就不放水了。", "……比上次久。我记住了。"]}
ORIGF = {"start": [["smile", "ingratiating", "creepy"], ["grin", "creepy", "smirk"], ["grin", "wink"], ["sheepish_smile", "sneaky_grin", "creepy"]], "hit": [["gritted_teeth", "worry"], ["ingratiating", "creepy", "evil"], ["smile", "frown", "wink"]], "soul": [["sneaky_grin", "wink"], ["calm", "smirk"]], "m1": [["shocked", "smirk", "creepy"], ["serious", "sneaky_grin", "evil"]], "m5": [["frown", "gritted_teeth", "angry"], ["calm", "serious", "evil"]], "m10": [["gritted_teeth", "shocked", "angry"], ["grin", "maniac", "creepy"]], "death": [["smirk", "frown"], ["neutral", "sheepish_smile"], ["grin", "sneaky_grin"], ["smirk", "frown"]], "record": [["shocked", "gritted_teeth", "lie"], ["neutral", "smirk"]]}
check("切段只是切开:每条各段拼起来 == Jo 的原句,一个字没改", all("".join(e["text"]) == ORIG[k][i] for k, v in pools.items() for i, e in enumerate(v)),
      str([(k, "".join(e["text"])) for k, v in pools.items() for i, e in enumerate(v) if "".join(e["text"]) != ORIG[k][i]][:2]))
check("表情的顺序没变", all(e["face"] == ORIGF[k][i] for k, v in pools.items() for i, e in enumerate(v)))
check("每一段都非空(不会有一段打不出字)", all(all(s.strip() for s in e["text"]) for v in pools.values() for e in v))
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
    texts = [tuple(e["text"]) for e in pools[name]]
    seq = [bl.pick(name) for _ in range(300)]
    ok_member = all(s is not None and tuple(s["text"]) in texts for s in seq)
    check(f"{name}: 抽到的都是池里的句子", ok_member)
    if len(texts) > 1:
        check(f"{name}: 连续两次不会抽到同一句(300 次)", all(seq[i]["text"] != seq[i + 1]["text"] for i in range(len(seq) - 1)))
        check(f"{name}: 池里的每一句都抽得到", {tuple(s["text"]) for s in seq} == set(texts))
one = BattleLines(pools={"hit": [{"text": "only", "face": "smile"}]})
check("池里只有一句:每次都是它(不会卡死)", [one.pick("hit")["text"] for _ in range(5)] == ["only"] * 5)
check("没有这个池 -> None", bl.pick("nope") is None and BattleLines(pools={}).pick("hit") is None)
e1 = bl.pick("start")
e1["text"].append("changed")
e1["face"].append("zzz")
check("返回的是拷贝(改它不会改池)", all("changed" not in x["text"] and "zzz" not in x["face"] for x in bl.pools["start"]))
a = [tuple(BattleLines(rng=random.Random(9)).pick("death")["text"]) for _ in range(3)]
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
    expected = [[{"text": t_, "face": f_} for t_, f_ in zip(e["text"], e["face"])] for e in pools[name]]
    ok = len(shown) == 1 and shown[0][0] == "battle_" + name and shown[0][1] in expected
    check(f"{name}: 小花说的是池里的一句(每一段各配各的表情),category=battle_{name}", ok, str(shown))
    check(f"{name}: 交给对话框的是 N 段(每段文字一段、每段一个字符串表情)",
          len(shown[0][1]) >= 2 and all(isinstance(s["text"], str) and isinstance(s["face"], str) for s in shown[0][1]))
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
        seen.append("".join(s["text"] for s in shown[0][1]))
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
start_texts = ["".join(e["text"]) for e in pools["start"]]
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

# ===================================================================== 6
# 新格式的校验:text / face 都是数组时长度必须相等,否则这条当坏条目跳过
_quiet = contextlib.redirect_stderr(io.StringIO())
_quiet.__enter__()
(TMP / "fmt.json").write_text(json.dumps({"hit": [
    {"text": ["a", "b", "c"], "face": ["smile", "frown", "wink"]},   # ok:3 段 3 个表情
    {"text": ["a", "b", "c"], "face": ["smile", "frown"]},           # 坏:3 段 2 个表情
    {"text": ["a", "b"], "face": ["smile", "frown", "wink"]},        # 坏:2 段 3 个表情
    {"text": ["a", ""], "face": ["smile", "frown"]},                 # 坏:有空段
    {"text": ["a", 1], "face": ["smile", "frown"]},                  # 坏:段不是字符串
    {"text": [], "face": []},                                        # 坏:空数组
    {"text": ["a", "b"], "face": "smile"},                           # ok:每段都用这一个表情
    {"text": "one piece", "face": "smile"},                          # ok:单表情字符串
    {"text": "one piece", "face": ["a", "b"]},                       # ok:老格式(一段话,表情按字数平均切)
]}), encoding="utf-8")
fmt = battle_lines.load_pools(TMP / "fmt.json")["hit"]
_quiet.__exit__(None, None, None)
check("长度不等 / 有空段 / 段不是字符串 / 空数组的条目被跳过,其余留下(共 4 条)", len(fmt) == 4, str(fmt))
check("留下的是:3 段3 表情、2 段1 个表情字符串、单表情字符串、老格式",
      [e["text"] for e in fmt] == [["a", "b", "c"], ["a", "b"], "one piece", "one piece"], str(fmt))
check("to_segments: 3 段 3 表情 -> 3 个独立的段,第 N 段配第 N 个表情",
      battle_lines.to_segments(fmt[0]) == [{"text": "a", "face": "smile"}, {"text": "b", "face": "frown"}, {"text": "c", "face": "wink"}])
check("to_segments: 表情是字符串 -> 每段都用它", battle_lines.to_segments(fmt[1]) == [{"text": "a", "face": "smile"}, {"text": "b", "face": "smile"}])
check("to_segments: 单表情字符串 -> 一段", battle_lines.to_segments(fmt[2]) == [{"text": "one piece", "face": "smile"}])
check("to_segments: 老格式(一段话+表情数组)照旧是一段、face 仍是数组", battle_lines.to_segments(fmt[3]) == [{"text": "one piece", "face": ["a", "b"]}])
check("join_text: 各段拼起来", battle_lines.join_text(fmt[0]) == "abc" and battle_lines.join_text(fmt[2]) == "one piece")

# ===================================================================== 7
# 真的驱动 DialogueBox 打字:第 N 段打字期间一直是第 N 个表情,换段那一刻才换
import dialogue_box as dbx  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402


class _Audio:
    def __getattr__(self, name):
        return lambda *a, **k: None


def drive(segments, timeout_ms=15000):
    """用真的 DialogueBox 把 segments 打完。返回 (表情切换记录, 每个 tick 的记录)。
    切换记录 = [(第几段, 表情名, 该段已经打出的字数)];tick 记录 = [(第几段, 当时的表情)]。"""
    box = dbx.DialogueBox(180, 1.75, _Audio(), True, pet_scale=1.0, min_font_px=15)
    switches, ticks, log = [], [], []
    state = {"face": None}

    def on_face(face):
        state["face"] = face
        switches.append((box._seg_idx, face, box._revealed))
        log.append(("face", box._seg_idx, face))

    orig_tick = box._tick

    def tick():
        before = box._revealed
        orig_tick()
        ticks.append((box._seg_idx, state["face"], box._revealed, before))
        log.append(("tick", box._seg_idx, state["face"]))

    box._tick = tick
    box._typing_timer.timeout.disconnect()
    box._typing_timer.timeout.connect(tick)
    done = []
    box.finished.connect(lambda: done.append(1))
    box.start(segments, on_face)
    waited = 0
    while not done and waited < timeout_ms:
        QTest.qWait(10)
        waited += 10
    box.close()
    drive.log = log
    return switches, ticks, bool(done)


# 把打字和停顿调快(只在这个测试里;DialogueBox 的真实节奏是 38ms/字、页间 1100ms、段间 400ms)
_saved = (dbx.TYPE_INTERVAL_MS, dbx.PAGE_PAUSE_MS, dbx.SEGMENT_END_PAUSE_MS)
dbx.TYPE_INTERVAL_MS, dbx.PAGE_PAUSE_MS, dbx.SEGMENT_END_PAUSE_MS = 2, 25, 25
try:
    n_checked = 0
    for name in POOL_NAMES:
        for e in pools[name]:
            segs = battle_lines.to_segments(e)
            switches, ticks, finished = drive(segs)
            faces = e["face"]
            ok_sequence = [s[1] for s in switches] == faces
            log = drive.log
            # 第 N 个表情在"第 N 段刚开始"那一刻换:此前没有第 N 段的字,此后没有第 N-1 段的字
            ok_when = [s[0] for s in switches] == list(range(len(faces)))
            for n in range(len(faces)):
                fi = next(i for i, ev in enumerate(log) if ev[0] == "face" and ev[1] == n)
                before_ok = not any(ev[0] == "tick" and ev[1] == n for ev in log[:fi])
                after_ok = not any(ev[0] == "tick" and ev[1] == n - 1 for ev in log[fi:])
                ok_when = ok_when and before_ok and after_ok
            ok_ticks = bool(ticks) and all(f == faces[i] for i, f, _, _ in ticks)
            ok_all_typed = {i for i, _, _, _ in ticks} == set(range(len(faces)))
            n_checked += 1
            check(f"{name} / {''.join(e['text'])[:8]}…: 打完了,表情按 {faces} 的顺序各用一次",
                  finished and ok_sequence, f"finished={finished} switches={switches}")
            check(f"{name} / {''.join(e['text'])[:8]}…: 第 N 个表情是在第 N 段开始打字之前、第 N-1 段打完之后才换的", ok_when, str(switches))
            check(f"{name} / {''.join(e['text'])[:8]}…: 第 N 段打字的每一个字都是第 N 个表情(中途不会换)", ok_ticks and ok_all_typed, str(ticks[:4]))
    check("21 条战斗台词全部驱动过", n_checked == 21, str(n_checked))

    # 对照:J 之前的做法(整句一段 + 表情数组)会在一段话打字的过程中按字数平均切表情,切得很快
    e0 = pools["start"][0]
    switches, ticks, finished = drive([{"text": "".join(e0["text"]), "face": e0["face"]}])
    check("对照(J 之前的做法):整句一段+表情数组 -> 三个表情全挤在同一段的打字过程里切换(所以显得快)",
          finished and [s[0] for s in switches] == [0, 0, 0] and [s[1] for s in switches] == e0["face"], str(switches))
    # 平时手写台词的老做法没有变:一段话 + 表情数组 -> 按字数平均、打字过程中依次切换
    seg = [{"text": "一二三四五六七八九十一二三四五六", "face": ["a", "b", "c"]}]  # 16 个字
    switches, ticks, finished = drive(seg)
    check("(没变)手写台词: 一段话+表情数组 -> 起手 a,打到 round(16*1/3)=5 个字时换 b,round(16*2/3)=11 个字时换 c",
          finished and [(s[1], s[2]) for s in switches] == [("a", 0), ("b", 5), ("c", 11)], str(switches))
    seg = [{"text": "第一段", "face": "x"}, {"text": "第二段", "face": "y"}]
    switches, ticks, finished = drive(seg)
    check("(没变)手写台词: 多段各配各的表情字符串 -> 每段开始时换一次", finished and [(s[0], s[1]) for s in switches] == [(0, "x"), (1, "y")], str(switches))
finally:
    dbx.TYPE_INTERVAL_MS, dbx.PAGE_PAUSE_MS, dbx.SEGMENT_END_PAUSE_MS = _saved
check("DialogueBox 的节奏常量已还原(38 / 1100 / 400)", (dbx.TYPE_INTERVAL_MS, dbx.PAGE_PAUSE_MS, dbx.SEGMENT_END_PAUSE_MS) == (38, 1100, 400))

# 小花说战斗台词走的是和别的池同一条路:dm.speak -> show_requested -> PetWindow._on_show_requested -> dialogue_box.start(segments, ...)
pw_src = (ROOT / "src" / "pet_window.py").read_text(encoding="utf-8")
check("战斗台词和手写台词走同一条路(没有给战斗另开一个对话框入口)", "def _on_show_requested" in pw_src and "self.dialogue_box.start(" in pw_src
      and "dialogue_box.start" not in pw_src.split("def _on_battle_say")[1].split("\n    def ")[0])
db_src = (ROOT / "src" / "dialogue_box.py").read_text(encoding="utf-8")
check("这一步没动 DialogueBox(源码里没有任何战斗相关的东西)", "battle" not in db_src.lower())

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗台词池用例全部通过")
sys.exit(0)

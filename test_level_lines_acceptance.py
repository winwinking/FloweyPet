# -*- coding: utf-8 -*-
"""Acceptance tests for the level (关卡模式/时间线) line pools: dialogues_levels.json 的池名集合
和规则清单(level_data.POOLS)一字不差、格式合法、表情都存在、叙述类池全是叙述、
打包清单(build_release.py REQUIRED / FloweyPet.spec datas)包含该文件、LevelLines 缺池时安静跳过。
不钉死每个池的条数、也不钉死具体文字(正式台词入库时会替换占位句)。

Run:  python test_level_lines_acceptance.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levellines_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import battle_lines  # noqa: E402
import error_log  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import paths  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


# ---------------------------------------------------------------- 文件
check("paths.DIALOGUE_LEVELS_PATH 指向仓库根目录的 dialogues_levels.json", paths.DIALOGUE_LEVELS_PATH == paths.APP_DIR / "dialogues_levels.json")
raw = json.loads((ROOT / "dialogues_levels.json").read_text(encoding="utf-8"))
pool_names = {k for k in raw if not k.startswith("_")}
check("文件有 _readme", isinstance(raw.get("_readme"), str) and raw["_readme"])
check("池名集合 == 规则清单(level_data.POOLS)", pool_names == set(D.POOLS), str(pool_names ^ set(D.POOLS)))
check("清单没有重复、一共 93 个(76 + 第 10 轮的 9 个 + 第 12 轮的 8 个:fight_first / explain_again / 六个 phaseN_enter_lvM_again)", len(D.POOLS) == len(set(D.POOLS)) == 93)
check("每个池都是非空数组", all(isinstance(raw[n], list) and raw[n] for n in pool_names))
check("每条都合法(text/face 格式、数组等长)", all(battle_lines._valid_entry(e) for n in pool_names for e in raw[n]))
manifest = json.loads((ROOT / "assets" / "faces_manifest.json").read_text(encoding="utf-8"))
faces = set()
for n in pool_names:
    for e in raw[n]:
        f = e["face"]
        faces.update(f if isinstance(f, list) else [f])
check("每个表情名都在 faces_manifest.json 里", faces <= set(manifest), str(faces - set(manifest)))


def segs_of(entry):
    return [s["text"] for s in battle_lines.to_segments(entry)]


check("叙述类池(8 个)的每一段都以 * 开头", all(level_lines.is_narration(t) for n in D.NARRATION_POOLS for e in raw[n] for t in segs_of(e)))
check("其它池里没有叙述专用池名混进来", set(D.NARRATION_POOLS) <= pool_names and len(set(D.NARRATION_POOLS)) == 8)

# ---------------------------------------------------------------- 打包清单
rel = (ROOT / "tools" / "build_release.py").read_text(encoding="utf-8")
spec = (ROOT / "FloweyPet.spec").read_text(encoding="utf-8")
check("build_release.py 的 REQUIRED 含 dialogues_levels.json", '"dialogues_levels.json"' in rel)
check("FloweyPet.spec datas 含 dialogues_levels.json", "('dialogues_levels.json', '.')" in spec)
check("dialogues_battle.json 还在打包清单里(没被误改)", '"dialogues_battle.json"' in rel and "('dialogues_battle.json', '.')" in spec)

# ---------------------------------------------------------------- LevelLines
ll = level_lines.LevelLines()
check("默认读的就是仓库里的 dialogues_levels.json(池名一致)", set(ll.pools) == pool_names)
check("has(): 有的池 True,没有的池 False", ll.has("turn_narr_p1") and not ll.has("nope"))
e = ll.pick("open_retry")
check("pick(): 返回 {text, face}", isinstance(e, dict) and set(e) == {"text", "face"})
segs = ll.segments("turn_narr_p1")
check("segments(): 叙述池拆成段落,段落以 * 开头", segs and all(level_lines.is_narration(s["text"]) for s in segs))
check("is_narration 只认 * 开头", level_lines.is_narration("* x") and level_lines.is_narration("  *x") and not level_lines.is_narration("哈哈") and not level_lines.is_narration(None))

# 缺池 / 空池: 返回 None / [],每个池只记一次日志,不生成占位文字
logged = []
orig = level_lines.log_message
level_lines.log_message = lambda m: logged.append(m)
try:
    ll2 = level_lines.LevelLines(pools={"a": [{"text": "x", "face": "neutral"}], "b": []})
    check("缺池: pick 返回 None、segments 返回 []", ll2.pick("zzz") is None and ll2.segments("zzz") == [])
    check("空池: pick 返回 None", ll2.pick("b") is None and not ll2.has("b"))
    ll2.pick("zzz")
    ll2.pick("zzz")
    check("每个缺的池只记一次日志(zzz 一次、b 一次)", len(logged) == 2 and sum("zzz" in m for m in logged) == 1, str(logged))
    check("有的池正常抽", ll2.pick("a") == {"text": "x", "face": "neutral"} and len(logged) == 2)
finally:
    level_lines.log_message = orig

# 文件缺失 / 损坏: 整个当空,不抛异常(故意制造的错误:日志函数换成空函数,免得 Traceback 进 stderr 被 runner 当失败)
bad = TMP / "bad.json"
bad.write_text("{not json", encoding="utf-8")
_saved = (battle_lines.log_message, battle_lines.log_exception, level_lines.log_message)
battle_lines.log_message = battle_lines.log_exception = level_lines.log_message = lambda *a, **k: None
try:
    llb = level_lines.LevelLines(path=bad)
    check("文件损坏: 池是空的,不抛异常", llb.pools == {} and llb.pick("open_retry") is None)
    llm = level_lines.LevelLines(path=TMP / "missing.json")
    check("文件缺失: 池是空的,不抛异常", llm.pools == {} and llm.segments("open_retry") == [])
finally:
    battle_lines.log_message, battle_lines.log_exception, level_lines.log_message = _saved

# 不连续抽到同一句(多条时)
multi = level_lines.LevelLines(pools={"p": [{"text": "a", "face": "neutral"}, {"text": "b", "face": "neutral"}, {"text": "c", "face": "neutral"}]})
seq = [multi.pick("p")["text"] for _ in range(60)]
check("池里多于一句时不会连续两次抽到同一句", all(x != y for x, y in zip(seq, seq[1:])))

# ---------------------------------------------------------------- 源码里不生成占位文字
src_all = "".join((ROOT / "src" / n).read_text(encoding="utf-8") for n in ("level_lines.py", "level_rules.py", "level_data.py", "level_director.py"))
check("关卡源码里没有字面量【占位】(占位句只写在 json 里)", "【占位】" not in src_all)
check("battle_lines 的 8 个池没被动(dialogues_battle.json 仍是原来的 8 个)",
      set(k for k in json.loads((ROOT / "dialogues_battle.json").read_text(encoding="utf-8")) if not k.startswith("_")) == set(battle_lines.POOL_NAMES))


# ---------------------------------------------------------------- 正式台词入库(Jo 定稿的 145 条)之后的规则
_all_text = (ROOT / "dialogues_levels.json").read_text(encoding="utf-8")
check("json 里没有任何'（占位：'", "（占位：" not in _all_text and "(占位:" not in _all_text)
_bad_len = [(n, e) for n in pool_names for e in raw[n] if isinstance(e["text"], list) and len(e["text"]) != len(e["face"])]
check("每条 text / face 都是等长数组", not _bad_len and all(isinstance(e["text"], list) and isinstance(e["face"], list) for n in pool_names for e in raw[n]), str(_bad_len[:2]))
check("没有空的段落、没有只剩叙述记号的段落", all(t_.strip() not in ("", "*") for n in pool_names for e in raw[n] for t_ in e["text"]))
check("叙述段落的表情栏是 neutral 占位(叙述不画表情)", all(f_ == "neutral" for n in pool_names for e in raw[n] for t_, f_ in zip(e["text"], e["face"]) if level_lines.is_narration(t_)))
check("叙述类池的每一条都只有叙述", all(level_lines.is_narration(t_) for n in D.NARRATION_POOLS for e in raw[n] for t_ in e["text"]))
check("池名集合仍然和 level_data.POOLS 一字不差(93 个)", pool_names == set(D.POOLS) and len(pool_names) == 93)
check("每个池至少一条", all(raw[n] for n in pool_names))
_multi = [n for n in pool_names if any(len(e["text"]) > 1 for e in raw[n])]
check("多段台词是一条里的多段(一句一个表情),不是一句里塞斜杠", not any(" / " in t_ for n in pool_names for e in raw[n] for t_ in e["text"]))
check("没有句子里夹着没拆开的表情箭头", not any("→" in t_ for n in pool_names for e in raw[n] for t_ in e["text"]))
# Jo 同意的 4 处修正
def _entries(n):
    return [e["text"] for e in raw[n]]


check("修正: open_first_lv1 的按钮介绍拆成 3 句(smile → smirk → wink),问号前没有空格",
      any(e["text"][-3:] == ["好！游戏开始~", "下面有四个按钮——", "我为什么要告诉你是什么意思？"] and e["face"][-3:] == ["smile", "smirk", "wink"] for e in raw["open_first_lv1"]))
check("修正: fight_dodge 拆成 太慢了~ / 我在下面呢~~(wink → sneaky_grin)",
      any(e["text"][-2:] == ["太慢了~", "我在下面呢~~"] and e["face"][-2:] == ["wink", "sneaky_grin"] for e in raw["fight_dodge"]))
check("修正: fight_take 是两条(每条先出叙述 * ……Flowey 没有躲开。): [叙述, ……砍吧。](neutral, neutral)和 [叙述, ……, ……](neutral, serious, calm)",
      raw["fight_take"] == [{"text": ["* ……Flowey 没有躲开。", "……砍吧。"], "face": ["neutral", "neutral"]},
                            {"text": ["* ……Flowey 没有躲开。", "……", "……"], "face": ["neutral", "serious", "calm"]}], str(raw["fight_take"]))
check("fight_take 每条都带叙述、不是三条一模一样", all(level_lines.is_narration(e["text"][0]) for e in raw["fight_take"]) and len({str(e) for e in raw["fight_take"]}) == 2)
check("修正: mercy_reject 拆成 饶恕？嘻嘻~ / 你在开玩笑吧~？(grin → creepy)",
      any(e["text"][-2:] == ["饶恕？嘻嘻~", "你在开玩笑吧~？"] and e["face"][-2:] == ["grin", "creepy"] for e in raw["mercy_reject"]))
check("同一个池里叙述 + 小花的话 -> 每句小花的话一条,前面带它上方的叙述(threat_p1 每条第一段是叙述)",
      len(raw["threat_p1"]) >= 2 and all(level_lines.is_narration(e["text"][0]) and len(e["text"]) > 1 for e in raw["threat_p1"]))
_fr = [e for e in raw["fight_reload"] if e["text"][0].startswith("*")]
check("fight_reload: 带叙述的每条都先出同一句叙述再出回话(第 12 轮: 池里另外加了 5 条 Jo 写的、没有叙述的纯小花台词,旧: 每条都带叙述)",
      len(_fr) >= 2 and len({e["text"][0] for e in _fr}) == 1 and all(len(e["text"]) > 1 for e in raw["fight_reload"]) and len(raw["fight_reload"]) == len(_fr) + 5)

# {n} = 总死亡次数: < 2 不抽含 {n} 的那条,>= 2 才可能抽到并替换
_n_entries = [e for e in raw["gameover_narr"] if any("{n}" in t_ for t_ in e["text"])]
check("gameover_narr 里有含 {n} 的条目,也有不含的", _n_entries and len(_n_entries) < len(raw["gameover_narr"]))
real = level_lines.LevelLines()
for deaths in (None, 0, 1):
    real.context.clear()
    if deaths is not None:
        real.context["n"] = deaths
    got = [real.pick("gameover_narr") for _ in range(300)]
    check("总死亡次数 %s < 2: 300 次抽 gameover_narr 都不含 {n}、也不含没替换的花括号" % deaths, all(g is not None and "{" not in "".join(g["text"]) for g in got))
real.context["n"] = 2
got = ["".join(real.pick("gameover_narr")["text"]) for _ in range(400)]
check("总死亡次数 = 2: 抽得到含数字的那条,{n} 已替换成 2", any("第 2 次" in g for g in got) and not any("{" in g for g in got))
real.context["n"] = 17
got = ["".join(real.pick("gameover_narr")["text"]) for _ in range(400)]
check("总死亡次数 = 17: 替换成 17", any("第 17 次" in g for g in got))
real.context["n"] = True
check("n 不是整数(布尔)当没有: 不抽含 {n} 的", all("{" not in "".join(real.pick("gameover_narr")["text"]) for _ in range(100)))
only_n = level_lines.LevelLines(pools={"p": [{"text": ["* 第 {n} 次"], "face": ["neutral"]}]})
check("池里只有含 {n} 的条目且死亡 < 2: 抽不到(None、不抛异常)", only_n.pick("p") is None and only_n.segments("p") == [])
only_n.context["n"] = 5
check("死亡 >= 2 了就抽得到", only_n.pick("p")["text"] == ["* 第 5 次"])
check("替换不改原池(再改 context 又变)", (only_n.context.__setitem__("n", 9), only_n.pick("p")["text"])[1] == ["* 第 9 次"])
check("segments_at(按序号取)也替换 {n}、含 {n} 但死亡不够时退回随机抽", only_n.segments_at("p", 0)[0]["text"] == "* 第 9 次")
twice = level_lines.LevelLines(pools={"p": [{"text": "a", "face": "neutral"}, {"text": "b", "face": "neutral"}]}, rng=__import__("random").Random(1))
seq = [twice.pick("p")["text"] for _ in range(40)]
check("LevelLines 自己的抽取: 同一个池不连续抽到同一条", all(a != b for a, b in zip(seq, seq[1:])))

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡台词用例全部通过")
sys.exit(0)

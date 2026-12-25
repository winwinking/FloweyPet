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
check("清单没有重复、一共 76 个", len(D.POOLS) == len(set(D.POOLS)) == 76)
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

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡台词用例全部通过")
sys.exit(0)

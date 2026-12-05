# -*- coding: utf-8 -*-
"""战斗台词池(dialogues_battle.json)的读取和抽取。不依赖 Qt,也不依赖
PetWindow:读文件、校验格式、"随机抽一句且不连续两次抽到同一句"。

池名和 battle_rules 的 say 事件一一对应(POOL_NAMES)。每条是 {"text", "face"}:
- text 和 face 都是数组 -> 长度必须相等,第 N 段文字配第 N 个表情。小花把它们当成
  同一个气泡里依次打的 N 段话(见 to_segments):第 N 段打字期间一直是第 N 个表情,
  一段打完、下一段开始时才换;
- 都是字符串 -> 一段话一个表情;
- text 是数组、face 是字符串 -> 每一段都用这一个表情;
- text 是字符串、face 是数组 -> 老格式:一段话,表情在打字过程中按字数平均切换
  (DialogueBox 手写台词的老做法,战斗台词不再用,但读得进来)。
文件缺失/损坏时池是空的:抽不到句子(返回 None),调用方安静地不说话,战斗照常进行。
"""
import json
import random

from error_log import log_exception, log_message
from paths import DIALOGUE_BATTLE_PATH

POOL_NAMES = ("start", "hit", "soul", "m1", "m5", "m10", "death", "record")


def _str_or_str_list(v):
    """非空字符串,或者非空的"非空字符串"数组。"""
    if isinstance(v, str):
        return bool(v)
    return isinstance(v, list) and bool(v) and all(isinstance(x, str) and x for x in v)


def _valid_entry(entry):
    if not isinstance(entry, dict):
        return False
    text, face = entry.get("text"), entry.get("face")
    if not (_str_or_str_list(text) and _str_or_str_list(face)):
        return False
    if isinstance(text, list) and isinstance(face, list):
        return len(text) == len(face)  # 一段话配一个表情,长度必须相等
    return True


def to_segments(entry):
    """池里的一条 -> DialogueBox / dm.speak 用的段落列表 [{"text", "face"}, ...]。
    text 是数组时每个元素是独立的一段(同一个气泡里依次打字,各配各的表情)。"""
    text, face = entry["text"], entry["face"]
    if isinstance(text, list):
        faces = face if isinstance(face, list) else [face] * len(text)
        return [{"text": t, "face": f} for t, f in zip(text, faces)]
    return [{"text": text, "face": list(face) if isinstance(face, list) else face}]


def join_text(entry):
    """整句话拼起来(预览窗口里的气泡把各段拼起来显示)。"""
    text = entry["text"]
    return "".join(text) if isinstance(text, list) else text


def load_pools(path=None):
    """{池名: [{"text", "face"}, ...]};坏条目跳过并记日志,坏文件整个当空。"""
    path = path if path is not None else DIALOGUE_BATTLE_PATH
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except FileNotFoundError:
        log_message(f"dialogues_battle: {path} not found, Flowey will stay quiet during battles")
        return {}
    except (OSError, ValueError):
        log_exception(f"dialogues_battle: could not load {path}")
        return {}
    if not isinstance(raw, dict):
        log_message("dialogues_battle: top level must be a JSON object")
        return {}
    pools = {}
    for name, entries in raw.items():
        if name.startswith("_") or not isinstance(entries, list):
            continue
        good = [e for e in entries if _valid_entry(e)]
        if len(good) != len(entries):
            log_message(f"dialogues_battle: pool {name!r}: {len(entries) - len(good)} malformed entries skipped")
        if good:
            pools[name] = good
    return pools


class BattleLines(object):
    def __init__(self, pools=None, rng=None):
        self.pools = load_pools() if pools is None else pools
        self._rng = rng if rng is not None else random.Random()
        self._last = {}  # 池名 -> 上一次抽到的下标

    def pick(self, pool):
        """池里随机抽一句(池里多于一句时不会和上一次抽到的相同)。返回
        {"text", "face"} 的拷贝;没有这个池/池是空的 -> None。"""
        entries = self.pools.get(pool)
        if not entries:
            return None
        if len(entries) == 1:
            idx = 0
        else:
            idx = self._rng.choice([i for i in range(len(entries)) if i != self._last.get(pool)])
        self._last[pool] = idx
        entry = entries[idx]
        return {k: (list(v) if isinstance(v, list) else v) for k, v in (("text", entry["text"]), ("face", entry["face"]))}

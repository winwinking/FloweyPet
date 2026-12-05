# -*- coding: utf-8 -*-
"""战斗台词池(dialogues_battle.json)的读取和抽取。不依赖 Qt,也不依赖
PetWindow:读文件、校验格式、"随机抽一句且不连续两次抽到同一句"。

池名和 battle_rules 的 say 事件一一对应(POOL_NAMES);格式同其他
dialogues_*.json:每条是 {"text", "face"},face 是表情名或表情名数组(打字
过程中依次切换)。文件缺失/损坏时池是空的:抽不到句子(返回 None),调用方
安静地不说话,战斗照常进行。
"""
import json
import random

from error_log import log_exception, log_message
from paths import DIALOGUE_BATTLE_PATH

POOL_NAMES = ("start", "hit", "soul", "m1", "m5", "m10", "death", "record")


def _valid_entry(entry):
    if not isinstance(entry, dict):
        return False
    text, face = entry.get("text"), entry.get("face")
    if not isinstance(text, str) or not text:
        return False
    if isinstance(face, str):
        return bool(face)
    return isinstance(face, list) and bool(face) and all(isinstance(f, str) and f for f in face)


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
        face = entry["face"]
        return {"text": entry["text"], "face": list(face) if isinstance(face, list) else face}

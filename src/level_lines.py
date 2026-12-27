# -*- coding: utf-8 -*-
"""关卡台词(dialogues_levels.json)的读取和抽取。不依赖 Qt。

格式和 dialogues_battle.json 完全一样({"池名": [{"text", "face"}, ...]},text 和 face 等长数组 = 一句一个表情),
所以直接复用 battle_lines 的读取/校验/抽取(BattleLines:随机抽一句、不连续两次抽到同一句)。
关卡里 text 以 "*" 开头的段落是叙述框的文字(不画表情、不走小花气泡),其它段落是小花说的话。

占位符: 台词里的 {n}(gameover_narr 里"这是第 {n} 次了")= 总死亡次数(教学关不算),由关卡层替换:
调用方把数放进 lines.context["n"],总死亡次数 < 2(或没给)时抽不到含 {n} 的那条,>= 2 时替换成数字。

缺池或空池时安静跳过:pick/segments 返回 None / [],每个缺的池只记一次日志,流程照走;
代码里不生成任何占位文字(占位句只写在 dialogues_levels.json 里)。
"""
import random
import re

from battle_lines import BattleLines, load_pools, to_segments
from error_log import log_message
from paths import DIALOGUE_LEVELS_PATH


def is_narration(text):
    """叙述框的文字:以 "*" 开头。"""
    return isinstance(text, str) and text.lstrip().startswith("*")


class LevelLines(object):
    def __init__(self, pools=None, rng=None, path=None):
        if pools is None:
            pools = load_pools(path if path is not None else DIALOGUE_LEVELS_PATH)
        self._lines = BattleLines(pools=pools, rng=rng)
        self._rng = rng if rng is not None else random.Random()
        self._last = {}  # 池名 -> 上一次抽到的那一条的序号(换一轮洗牌时第一条不和它重复)
        self._bags = {}  # 池名 -> 洗牌袋(还没抽的条目序号;一轮抽完才重新洗,不写进存档)
        self._logged = set()
        self.context = {}  # 台词里 {n} 这类占位符的值,见模块说明

    @property
    def pools(self):
        return self._lines.pools

    def has(self, pool):
        """这个池里有没有台词(给"取第一个池里有台词的"这类选择用)。"""
        return bool(self._lines.pools.get(pool))

    def _texts(self, entry):
        t = entry["text"]
        return t if isinstance(t, list) else [t]

    def _usable(self, entry):
        """台词里的占位符都有值才能抽: {n} 要总死亡次数 >= 2,别的占位符要在 context 里。"""
        for t in self._texts(entry):
            for key in re.findall(r"\{(\w+)\}", t):
                v = self.context.get(key)
                if key == "n":
                    if not isinstance(v, int) or isinstance(v, bool) or v < 2:
                        return False
                elif v is None:
                    return False
        return True

    def _fill(self, entry):
        """返回拷贝,占位符换成 context 里的值。"""
        def sub(s):
            return re.sub(r"\{(\w+)\}", lambda m: str(self.context.get(m.group(1), m.group(0))), s)

        text = entry["text"]
        text = [sub(t) for t in text] if isinstance(text, list) else sub(text)
        face = entry["face"]
        return {"text": text, "face": list(face) if isinstance(face, list) else face}

    def pick(self, pool):
        """随机抽一条 {"text", "face"}(占位符已替换,抽不到含没值占位符的条目);缺池/空池/没有能抽的条目返回 None
        (并且每个池只记一次日志)。池里多于一条可抽时不会连续两次抽到同一条。"""
        all_entries = self._lines.pools.get(pool) or []
        usable = [i for i, e in enumerate(all_entries) if self._usable(e)]
        entries = [all_entries[i] for i in usable]
        if not entries:
            if pool not in self._logged:
                self._logged.add(pool)
                log_message("dialogues_levels: 池 %r 不存在或是空的(或没有能抽的条目),这一句安静跳过" % (pool,))
            return None
        # 第 12 轮: 洗牌袋 -- 一轮把池里能抽的条目都说一遍才重新洗(刚说过的不会马上又说;新一轮的第一条也不和上一轮最后一条相同)。
        bag = [i for i in self._bags.get(pool, []) if i in usable]
        if not bag:
            bag = list(usable)
            self._rng.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self._last.get(pool):
                bag[0], bag[-1] = bag[-1], bag[0]
        idx = bag.pop()
        self._bags[pool] = bag
        self._last[pool] = idx
        return self._fill(all_entries[idx])

    def segments_at(self, pool, index):
        """按序号取池里的第 index 条(从 0 起)并拆成段落;条数不够就退回随机抽。"""
        entries = self._lines.pools.get(pool) or []
        if 0 <= index < len(entries) and self._usable(entries[index]):
            return to_segments(self._fill(entries[index]))
        return self.segments(pool)

    def segments(self, pool):
        """抽一条并拆成段落 [{"text", "face"}, ...](to_segments);缺池返回 []。"""
        entry = self.pick(pool)
        return to_segments(entry) if entry is not None else []

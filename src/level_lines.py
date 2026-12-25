# -*- coding: utf-8 -*-
"""关卡台词(dialogues_levels.json)的读取和抽取。不依赖 Qt。

格式和 dialogues_battle.json 完全一样({"池名": [{"text", "face"}, ...]},text 和 face 等长数组 = 一句一个表情),
所以直接复用 battle_lines 的读取/校验/抽取(BattleLines:随机抽一句、不连续两次抽到同一句)。
关卡里 text 以 "*" 开头的段落是叙述框的文字(不画表情、不走小花气泡),其它段落是小花说的话。

缺池或空池时安静跳过:pick/segments 返回 None / [],每个缺的池只记一次日志,流程照走;
代码里不生成任何占位文字(占位句只写在 dialogues_levels.json 里)。
"""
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
        self._logged = set()

    @property
    def pools(self):
        return self._lines.pools

    def has(self, pool):
        """这个池里有没有台词(给"取第一个池里有台词的"这类选择用)。"""
        return bool(self._lines.pools.get(pool))

    def pick(self, pool):
        """随机抽一条 {"text", "face"};缺池/空池返回 None(并且每个池只记一次日志)。"""
        entry = self._lines.pick(pool)
        if entry is None and pool not in self._logged:
            self._logged.add(pool)
            log_message("dialogues_levels: 池 %r 不存在或是空的,这一句安静跳过" % (pool,))
        return entry

    def segments_at(self, pool, index):
        """按序号取池里的第 index 条(从 0 起)并拆成段落;条数不够就退回随机抽。"""
        entries = self._lines.pools.get(pool) or []
        if 0 <= index < len(entries):
            return to_segments(entries[index])
        return self.segments(pool)

    def segments(self, pool):
        """抽一条并拆成段落 [{"text", "face"}, ...](to_segments);缺池返回 []。"""
        entry = self.pick(pool)
        return to_segments(entry) if entry is not None else []

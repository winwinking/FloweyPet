# -*- coding: utf-8 -*-
"""关卡模式的存档(时间线)—— 纯逻辑,不依赖 Qt,也不碰磁盘。

数据就是 stats.json 里的 "level_progress" 这个 dict。LevelProgress 直接改这个 dict,
写盘由拿着它的人负责(LevelWindow 改完发 progress_changed,PetWindow 调 stats.save();
预览里是内存里的 dict)。LevelWindow 不 import stats。

读的时候一律清洗:缺的键补默认值,类型或取值坏了退回默认。
"""
import copy

import level_data

LEVEL_COUNT = len(level_data.LEVELS)  # 关卡数从 level_data.LEVELS 来(加一关不用改这里)

TUTORIAL_NEW = "new"
TUTORIAL_MIDWAY = "midway"  # 教学关没做完就关了
TUTORIAL_DONE = "done"

EXIT_CLEAN = "clean"
EXIT_MIDRUN = "midrun"
EXIT_AFTER_DEATH = "after_death"

# opening() 的结果
OPEN_TUTORIAL = "tutorial"
OPEN_RESUME = "resume"
OPEN_TIMELINE = "timeline"

DEFAULT_PROGRESS = {
    "tutorial": TUTORIAL_NEW,
    "unlocked": 0,  # 已解锁到第几关(0 = 还没有关卡,只有教学)
    "clears": {"1": 0, "2": 0, "3": 0},
    "deaths_total": 0,  # 教学关不算
    "run_level": 0,  # 正在挑战哪一关(0 = 没有)
    "deaths_run": 0,  # 这一关这次挑战死了几次(通关或从时间线换关时清零)
    "last_exit": EXIT_CLEAN,
    "pies_ever": 0,  # 有生以来吃过几次派(第一次说 item_pie_first)
    # 第 12 轮(旧存档没有这些字段 = 都没遇到过): 整个存档里
    "fight_first_done": 0,  # 玩家第一次砍中他时说 fight_first(代替 fight_reload / fight_crit),只说一次
    "pellets_met": {"blue": 0, "orange": 0, "green": 0},  # 整个存档里见过几次蓝 / 橙 / 绿子弹(第 1 次讲解、第 2 次吐槽、之后不说;最大记到 2)
    "phases_seen": {"p2_1": 0, "p2_2": 0, "p2_3": 0, "p3_1": 0, "p3_2": 0, "p3_3": 0},  # 每关第一次到第 2 / 3 阶段 = 原来那句固定的;之后再到 = phaseN_enter_lvM_again 里随机
}


def _count(v, hi=None):
    """非负整数;别的(布尔、小数、字符串、负数、超过 hi)一律 0。"""
    if type(v) is not int or v < 0 or (hi is not None and v > hi):
        return 0
    return v


def _choice(v, allowed, default):
    return v if isinstance(v, str) and v in allowed else default


def clean(raw):
    """任意东西 -> 一份完整、类型正确的新 dict。"""
    raw = raw if isinstance(raw, dict) else {}
    clears = raw.get("clears")
    clears = clears if isinstance(clears, dict) else {}
    met = raw.get("pellets_met")
    met = met if isinstance(met, dict) else {}
    seen = raw.get("phases_seen")
    seen = seen if isinstance(seen, dict) else {}
    return {
        "tutorial": _choice(raw.get("tutorial"), (TUTORIAL_NEW, TUTORIAL_MIDWAY, TUTORIAL_DONE), TUTORIAL_NEW),
        "unlocked": _count(raw.get("unlocked"), LEVEL_COUNT),
        "clears": {str(n): _count(clears.get(str(n))) for n in range(1, LEVEL_COUNT + 1)},
        "deaths_total": _count(raw.get("deaths_total")),
        "run_level": _count(raw.get("run_level"), LEVEL_COUNT),
        "deaths_run": _count(raw.get("deaths_run")),
        "last_exit": _choice(raw.get("last_exit"), (EXIT_CLEAN, EXIT_MIDRUN, EXIT_AFTER_DEATH), EXIT_CLEAN),
        "pies_ever": _count(raw.get("pies_ever")),
        "fight_first_done": _count(raw.get("fight_first_done"), 1),
        "pellets_met": {k: _count(met.get(k), 2) for k in DEFAULT_PROGRESS["pellets_met"]},
        "phases_seen": {k: _count(seen.get(k), 1) for k in DEFAULT_PROGRESS["phases_seen"]},
    }


def replay_index(clear_count):
    """重打已通关的关时 open_replay 取第几条:通关过 1 次 -> 0,2~4 次 -> 1,5 次以上 -> 2。"""
    if clear_count >= 5:
        return 2
    return 1 if clear_count >= 2 else 0


class LevelProgress(object):
    def __init__(self, data=None):
        """data:要直接改的那个 dict(应当已经 clean 过)。不给 = 一份全新的内存存档。"""
        self.data = data if data is not None else copy.deepcopy(DEFAULT_PROGRESS)
        fixed = clean(self.data)
        if fixed != self.data:
            self.data.clear()
            self.data.update(fixed)

    # --- 读 ---
    @property
    def tutorial(self):
        return self.data["tutorial"]

    @property
    def unlocked(self):
        return self.data["unlocked"]

    @property
    def deaths_total(self):
        return self.data["deaths_total"]

    @property
    def deaths_run(self):
        return self.data["deaths_run"]

    @property
    def run_level(self):
        return self.data["run_level"]

    @property
    def last_exit(self):
        return self.data["last_exit"]

    @property
    def pies_ever(self):
        return self.data["pies_ever"]

    def clear_count(self, level):
        return self.data["clears"][str(level)]

    def opening(self):
        """打开关卡模式时去哪:(OPEN_TUTORIAL, 0) / (OPEN_RESUME, 第几关) / (OPEN_TIMELINE, 0)。"""
        if self.tutorial != TUTORIAL_DONE:
            return (OPEN_TUTORIAL, 0)
        # 第 10 轮: 教学关做完以后每次打开都先进时间线(以前上次在某一关中途关掉会直接回到那一关 = OPEN_RESUME)。
        # 存档里的 run_level / deaths_run / last_exit 还照旧记着(挑战中途的死亡次数不丢,从时间线再进同一关会接着算)。
        return (OPEN_TIMELINE, 0)

    # --- 写 ---
    def begin_tutorial(self):
        self.data["tutorial"] = TUTORIAL_MIDWAY

    def finish_tutorial(self):
        self.data["tutorial"] = TUTORIAL_DONE
        self.data["unlocked"] = max(self.unlocked, 1)
        self.data["last_exit"] = EXIT_CLEAN

    def start_run(self, level):
        """开(或继续)第 level 关的挑战:换了关,本次挑战的死亡次数清零。"""
        if level != self.run_level:
            self.data["deaths_run"] = 0
        self.data["run_level"] = level
        self.data["last_exit"] = EXIT_MIDRUN

    def record_death(self):
        self.data["deaths_total"] += 1
        self.data["deaths_run"] += 1
        self.data["last_exit"] = EXIT_AFTER_DEATH

    def retry(self):
        self.data["last_exit"] = EXIT_MIDRUN

    def record_clear(self, level):
        """通关:次数 +1、这次挑战结束、解锁下一关。返回新解锁的关号,没有新解锁返回 0。"""
        self.data["clears"][str(level)] += 1
        self.data["run_level"] = 0
        self.data["deaths_run"] = 0
        self.data["last_exit"] = EXIT_CLEAN
        nxt = level + 1
        if nxt <= LEVEL_COUNT and nxt > self.unlocked:
            self.data["unlocked"] = nxt
            return nxt
        return 0

    def leave_run(self):
        """挑战没通关就结束了(腻了结局):下次打开先到时间线。同一关再选进来,死亡次数还在。"""
        self.data["last_exit"] = EXIT_CLEAN

    def record_pie(self):
        self.data["pies_ever"] += 1

    # --- 第 12 轮: 整个存档只发生一次的台词记号 ---
    @property
    def fight_first_done(self):
        return bool(self.data["fight_first_done"])

    def mark_fight_first(self):
        self.data["fight_first_done"] = 1

    def phase_seen(self, phase, level):
        return bool(self.data["phases_seen"].get("p%d_%d" % (phase, level), 0))

    def mark_phase_seen(self, phase, level):
        if "p%d_%d" % (phase, level) in self.data["phases_seen"]:
            self.data["phases_seen"]["p%d_%d" % (phase, level)] = 1

# -*- coding: utf-8 -*-
"""关卡模式(回合制)的弹幕导演 -- 纯逻辑,不依赖 Qt。

ScriptedDirector 是 battle_rules.Director 的另一个实现:不像 EndlessDirector 那样
按时间解锁/随机抽花样,而是照一张时间表(cues)在指定时刻放指定花样,到了
硬时长就结束这一波:清掉场上所有颗粒/延迟任务/警告线、让缩框回到原位、发一个
"wave_end" 事件(带这一波被打中几次、是不是完美回合)、把 battle.running 置 False。

一波 = 一个新的 battle_rules.Battle(director=ScriptedDirector(...), endless=False, ...),
血量由调用方用 hp= 带进来。EndlessDirector 和 battle_rules 里的 PAT 一点没动。

另外在这里注册关卡专用的 "drift"(教学关的"友谊颗粒"):不进 PAT(17 种被测试钉死),
只往 battle_rules.PATTERN_STARTERS / TASK_HANDLERS 里加一项。
"""
import math

import battle_rules as br

EV_WAVE_END = "wave_end"

DRIFT_SPEED_K = 0.45  # 友谊颗粒:比普通颗粒慢得多,一颗一颗飘过来
DRIFT_INTERVAL = 0.8  # 每颗之间的间隔(秒)
DRIFT_COUNT = 4


def _start_drift(bt):
    for i in range(bt.count(DRIFT_COUNT)):
        bt.schedule(i * DRIFT_INTERVAL, "drift")


def _task_drift(bt, p):
    ox, oy = getattr(bt, "drop_from", None) or bt.speakers[0].origin  # 教学关(第 12 轮): 友谊颗粒从小花脸旁边掉下来,进框的位置
    a = math.atan2(bt.soul.y - oy, bt.soul.x - ox)
    sp = bt.v() * DRIFT_SPEED_K
    bt.add(ox, oy, math.cos(a) * sp, math.sin(a) * sp)


br.PATTERN_STARTERS["drift"] = _start_drift
br.TASK_HANDLERS["drift"] = _task_drift

# 可以出现在时间表里的花样:PAT 的 17 种 + heal/healDrop + drift
VALID_KEYS = tuple(p.key for p in br.PAT) + ("heal", "healDrop", "drift")
HEAL_KEYS = ("heal", "healDrop")


# 放的时候数量倍率当 1.0 的花样(关卡层的例外,不改 battle_rules 里的花样本身):
# burst 的 10 颗是围着红心的一圈,同时向内收,缝隙在交会点只有约 22px(红心判定直径 17px);
# 乘 k=1.2 变成 12 颗缝隙更窄,检查表里机器人躲不过去,所以数量固定 10,速度照常乘。和 ring/orbit 不乘数量同理。
COUNT_FIXED = ("burst",)


class Cue(object):
    """时间表里的一项:t 秒时放 key;opts 目前只认 {"gap": n}(ring/orbit 的缺口颗数覆盖,只对这一次生效)。"""

    __slots__ = ("t", "key", "opts", "fired")

    def __init__(self, t, key, opts=None):
        if key not in VALID_KEYS:
            raise ValueError("unknown pattern key: %r" % (key,))
        if t < 0:
            raise ValueError("cue time must be >= 0")
        opts = dict(opts) if opts else {}
        for k in opts:
            if k != "gap":
                raise ValueError("unknown cue option: %r" % (k,))
        self.t = float(t)
        self.key = key
        self.opts = opts
        self.fired = False


def _as_cue(c):
    if isinstance(c, Cue):
        return Cue(c.t, c.key, c.opts)
    return Cue(*c)


class ScriptedDirector(br.Director):
    """cues: [(t, key)] 或 [(t, key, {"gap": 5})] 或 Cue 对象;duration: 这一波的硬时长(秒)。"""

    def __init__(self, cues, duration):
        if duration <= 0:
            raise ValueError("duration must be positive")
        self.cues = sorted((_as_cue(c) for c in cues), key=lambda c: c.t)  # sorted 是稳定排序:同一时刻按给的顺序
        self.duration = float(duration)
        self.finished = False
        self.hits = 0
        self.perfect = None  # 结束后才有值
        self._active = []

    # --- Director 接口 ---
    def active_keys(self):
        """还没过 Pattern.dur 的 cue(只报 battle_rules 认得的 key,snapshot 要用)。"""
        return list(self._active)

    def active_cost(self):
        return sum(br.BY[k].cost for k in self._active if k in br.BY)

    def is_breather(self):
        return False

    def update(self, battle, dt):
        if self.finished:
            return
        el = battle.el
        for c in self.cues:
            if not c.fired and el >= c.t:
                c.fired = True
                self._fire(battle, c)
        self._active = [c.key for c in self.cues if c.fired and c.key in br.BY and el < c.t + br.BY[c.key].dur]
        if el >= self.duration:
            self._finish(battle)

    def _fire(self, battle, cue):
        old_gap = battle.diff.get("gap")
        old_count = battle.count_mult
        if "gap" in cue.opts:
            battle.diff["gap"] = cue.opts["gap"]
        if cue.key in COUNT_FIXED:
            battle.count_mult = 1.0
        try:
            if cue.key in br.BY:
                battle.begin_pattern(br.BY[cue.key])
            else:  # heal / healDrop / drift:和 EndlessDirector 放回血一样,不发 new_pattern
                battle.start_pattern(cue.key)
        finally:
            battle.count_mult = old_count
            if "gap" in cue.opts:
                battle.diff["gap"] = old_gap

    def _finish(self, battle):
        self.finished = True
        self._active = []
        self.hits = battle.hit_count
        self.perfect = self.hits == 0
        battle.pellets = []
        battle.tasks = []
        battle.warnings = []
        battle.arena.reset_target()
        battle.emit(EV_WAVE_END, hits=self.hits, perfect=self.perfect, hp=battle.hp, duration=self.duration)
        battle.running = False

# -*- coding: utf-8 -*-
"""关卡模式(回合制)的规则层 -- 纯逻辑,不依赖 Qt。

LevelState 是一关的全部"小花心里的数":阶段、回合、动摇值、慌乱、刀数、难度系数、
玩家 HP、派、MERCY 的外观……窗口层把玩家的选择(FIGHT/ACT/ITEM/MERCY)翻译成对它的调用,
它返回 Outcome(要播哪些台词池、哪些演出、是不是用掉这一回合、是不是结束);
每一波弹幕之前调 plan_wave() 得到 WavePlan(花样时间表 + 数量/速度倍率 + 出手前那句话),
make_battle() 把计划变成 battle_rules.Battle;波结束后调 finish_wave() 结算。

随机数分两路(R8):
- 花样怎么排(挑哪几种花样)用调用方传进来的 script_rng,Battle 自己也用同一个 rng;
- 难度/绿颗粒放在哪个时刻/主动撩你的 50% 用 LevelState 自己的 self.rng。

规则细节以 level_data.py 的常量为准;每条带数字的规则在 test_level_rules_acceptance.py 里都有对应用例。
"""
import random

import battle_rules as br
import level_data as D
from level_director import ScriptedDirector
import level_patterns  # noqa: F401  (注册关卡模式小框里重新摆的招式)

PHASE_1, PHASE_2, PHASE_3 = 1, 2, 3

RESTART_NARR = "* 你充满了决心。"


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def round_half_up(x):
    return int(x + 0.5)


# ------------------------------------------------------------------ FIGHT:攻击条
def cursor_x(t, width):
    """光标位置:t 秒时走到哪(0 在最左,width 在最右;走完 BAR_SECONDS 就到了右端,再往后是 MISS 区)。"""
    return width * (t / D.BAR_SECONDS)


def attack_damage(x, width, rng):
    """按下时光标在 x(条宽 width,中心 width/2)。返回 (伤害, 是不是暴击);光标走出右端(x > width)= MISS = None。
    暴击区 = 中心 ±CRIT_FRAC*width,暴击一刀打光小花的 FLOWEY_HP;
    否则 伤害 = DMG_BASE*(1-d/半宽),±DMG_JITTER 随机,最低 DMG_MIN。"""
    if x > width:
        return None
    half = width / 2.0
    d = abs(x - half)
    if d <= D.CRIT_FRAC * width:
        return (D.FLOWEY_HP, True)
    raw = D.DMG_BASE * max(0.0, 1.0 - d / half)
    dmg = int(round(raw * rng.uniform(1.0 - D.DMG_JITTER, 1.0 + D.DMG_JITTER)))
    return (max(D.DMG_MIN, dmg), False)


# ------------------------------------------------------------------ 台词池选择函数
def pick_open_pool(level, deaths_run=0, returning=False, replay=False):
    """开场台词池。死了点"再来一次"优先(本关这次挑战第 1、2 次死 -> open_retry,3 次以上 -> open_retry_many);
    其次"关窗后再打开"(open_return)、"重打已通关"(open_replay);否则第一次打 open_first_lvN。
    returning / replay 第 3 轮接存档时才会为 True。"""
    if deaths_run >= 3:
        return "open_retry_many"
    if deaths_run >= 1:
        return "open_retry"
    if returning:
        return "open_return"
    if replay:
        return "open_replay"
    return "open_first_lv%d" % level


def pick_spare_pool(level, deaths_run=0, replay=False):
    """饶恕台词池:重打已通关 spare_replay;本关这次挑战 0 次死 spare_first_try;1~4 次 spare_lvN;5 次以上 spare_finally。"""
    if replay:
        return "spare_replay"
    if deaths_run <= 0:
        return "spare_first_try"
    if deaths_run >= 5:
        return "spare_finally"
    return "spare_lv%d" % level


# ------------------------------------------------------------------ 结构
class Counters(object):
    """跨"一次挑战"的计数(本轮只在内存里,第 3 轮接存档)。"""

    def __init__(self):
        self.deaths_total = 0  # 总死亡次数(教学关不算)
        self.clears = {1: 0, 2: 0, 3: 0}  # 每关通关次数
        self.pies_eaten = 0  # 这个窗口里吃过几次派(第一次说 item_pie_first)


class Outcome(object):
    """玩家一个选择的结果。lines = 要依次播放的台词池名(池里的条目自己决定哪段是叙述 "*"、哪段是小花说话);
    narr_fixed = 固定的叙述文字(不走池);fx = 演出指令 [(名字, 参数...)];
    turn = True 表示用掉了这一回合(接着是小花出手);end = None / "clear" / "bored"。"""

    __slots__ = ("lines", "narr_fixed", "fx", "turn", "end")

    def __init__(self, lines=(), narr_fixed=None, fx=(), turn=True, end=None):
        self.lines = list(lines)
        self.narr_fixed = narr_fixed
        self.fx = list(fx)
        self.turn = turn
        self.end = end

    def __repr__(self):
        return "Outcome(lines=%r, narr_fixed=%r, fx=%r, turn=%r, end=%r)" % (self.lines, self.narr_fixed, self.fx, self.turn, self.end)


class WavePlan(object):
    """一波弹幕的计划(纯数据)。"""

    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __repr__(self):
        return "WavePlan(%s)" % ", ".join("%s=%r" % kv for kv in sorted(self.__dict__.items()))


class RoundEnd(object):
    """一波结算后的结果:say = 马上要播的台词池(阶段切换);phase_changed = (旧, 新) 或 None。"""

    def __init__(self, perfect, say=(), phase_changed=None):
        self.perfect = perfect
        self.say = list(say)
        self.phase_changed = phase_changed


def make_battle(plan, rng, arena_box=None, speakers=None, god=False):
    """把 WavePlan 变成这一波的 Battle(每波一个新 Battle,hp 继承;Battle 里 say 事件一律由关卡层忽略)。
    plan.seed 不为 None(固定连招)时花样内部的随机数用它,不用传进来的 rng。"""
    if plan.seed is not None:
        rng = random.Random(plan.seed)
    if arena_box is None:
        arena_box = plan.arena_box  # 这一波的框形状(见 level_data.wave_box)
    director = ScriptedDirector(plan.cues, plan.duration)
    if speakers is None:
        speakers = [br.Speaker(D.SPEAKER_ORIGIN)]
    return br.Battle(
        "normal", rng=rng, god=god, speakers=speakers, director=director, arena_box=arena_box,
        diff={"dmg": plan.dmg}, max_hp=plan.max_hp, hp=plan.hp, speed_mult=plan.speed * D.LEVEL_SPEED_MULT, count_mult=plan.count,
        aim_bias=plan.aim_bias, endless=False, heal_amount=plan.heal_amount, tune=D.LEVEL_TUNE,
    )


# 颗粒在场时间很长、会和下一次重叠成没法躲的一团的花样:一波里只放一次(ring 的颗粒穿过圈心之后还要往外飞很久)
ONCE_ONLY = ("ring", "orbit")
# 随机抽花样时单独成一波的:soul(红心变蓝,和无尽模式一样不和别的花样混)、ring / orbit(要走到两排颗粒之间的
# 窄缝里,和别的花样叠着躲不干净)。第 3 关第二阶段的固定连招不受这条限制。
# §2.5 的例外: "颗粒数量 x k" 对 burst 不适用(固定 10 颗,速度照常 x(1+(k-1)/2)),见 level_director.COUNT_FIXED 的理由。
EXCLUSIVE = ("soul", "ring", "orbit", "burst")  # burst(红心周围一圈闪烁后瞄着红心冲出)叠别的花样,k=1.2 时机器人躲不干净(见下面 INCOMPATIBLE 的说明),也单独成波
# 不放在同一波里的花样对:burst(红心周围一圈闪烁后瞄着红心射出)叠上 homing(四个角追踪红心),
# 两种都瞄准"现在的红心",躲 burst 的横向冲刺正好撞进 homing 的追踪线(tools/check_levels.py 第 2 关第二阶段 k=1.2 实测 1/20 的波受伤 2 次)。
# 检查表实测:k=1.2 时 burst+homing 叠着 1/20 的波受伤 2 次;拆开后 homing+fan 还剩 1 次受伤,所以也错开;burst 干脆单独成波(见 EXCLUSIVE)。
INCOMPATIBLE = tuple(frozenset(p) for p in (("burst", "homing"), ("homing", "fan")))


def _compatible(k, chosen):
    return all(frozenset((k, c)) not in INCOMPATIBLE for c in chosen)


# 重复间隔单独指定的花样(秒):burst 一波里放 2 次而不是 3 次(检查表里 seed 17 在 3 次时受伤 2 次)
STEP_OVERRIDE = {"burst": 3.2}


MIN_STEP = 0.3  # 叠着打时两次之间最短的间隔
WALL_KEYS = ("blueWall", "orangeWall")


def _step_for(start, d, n, cap, base):
    """n 次连放: 默认每隔 base 秒一次;最后一次(开始 + dur)放不进 cap 时把间隔压短(叠着打),不砍次数。"""
    if n <= 1:
        return base
    return min(base, max(MIN_STEP, (cap - start - d) / float(n - 1)))


def build_cues(streams, cap=None):
    """连放: streams = [(开始时刻, 花样, 次数)] -> 时间表 [(t, key)](按时刻排好)。
    每个招式连着放"次数"次,一次放完紧接着下一次(间隔 = Pattern.dur),一波最长 cap(默认 D.WAVE_MAX)秒:放不下时间隔压短、
    下一次提前开始和上一次叠着打。蓝墙和橙墙同时出现时不能叠(蓝要站着、橙要动): 合并成一条蓝橙交替的连放。"""
    cap = D.WAVE_MAX if cap is None else cap
    streams = [(float(t), key, int(n)) for t, key, n in streams]
    cues = []
    walls = [s for s in streams if s[1] in WALL_KEYS]
    if len(walls) == 2 and {s[1] for s in walls} == set(WALL_KEYS):
        streams = [s for s in streams if s[1] not in WALL_KEYS]
        first = min(walls, key=lambda s: s[0])
        other = [s for s in walls if s is not first][0]
        total = first[2] + other[2]
        d = max(br.BY[k].dur for k in WALL_KEYS)
        step = _step_for(first[0], d, total, cap, D.WALL_STEP or d)
        order = [first[1], other[1]]
        left = {first[1]: first[2], other[1]: other[2]}
        t = first[0]
        i = 0
        while left[first[1]] or left[other[1]]:
            k = order[i % 2]
            i += 1
            if not left[k]:
                continue
            left[k] -= 1
            cues.append((round(t, 3), k))
            t += step
    for t0, key, n in streams:
        d = br.BY[key].dur
        base = (D.WALL_STEP or d) if key in WALL_KEYS else D.REPEAT_STEP.get(key, d)
        step = _step_for(t0, d, n, cap, base)
        for j in range(n):
            cues.append((round(t0 + j * step, 3), key))
    cues.sort(key=lambda c: c[0])
    return cues


def wave_end(cues):
    """这些 cue 里最晚的一个放完的时刻(开始 + Pattern.dur)。"""
    return max((t + br.BY[k].dur for t, k in cues if k in br.BY), default=0.0)


def layout_cues(kinds, level, cap=None):
    """随机抽出来的一组花样: 第 i 种从 0.3 + i*0.7 秒起各自连放(次数见 level_data.repeats)。"""
    return build_cues([(0.3 + i * 0.7, key, D.repeats(level, key)) for i, key in enumerate(kinds)], cap)


def combo_cues(combo, level, duration_cap=None):
    """第 3 关第二阶段固定连招(顺序不变): 连招表里每一项按它的次数连放;同一个花样在连招里出现几次就连放几倍,
    合成一条从它第一次出现的时刻开始的连放(不让两条一样的叠在一起)。"""
    first, count = {}, {}
    for t, key in D.L3_COMBO[combo - 1]:
        first.setdefault(key, t)
        count[key] = count.get(key, 0) + 1
    return build_cues([(first[k], k, D.repeats(level, k) * count[k]) for k in first], duration_cap)


def fits(key, duration):
    return True  # 第 11 轮起每个花样都放得下(放不下就叠着打,不砍次数)


# ------------------------------------------------------------------ 状态机
class LevelState(object):
    def __init__(self, level=1, seed=None, counters=None):
        if level not in D.LEVELS:
            raise ValueError("unknown level: %r" % (level,))
        self.level = level
        self.spec = D.LEVELS[level]
        self.rng = random.Random(seed)  # 难度/绿颗粒时刻/主动撩你(和花样用的 rng 分开)
        self.counters = counters if counters is not None else Counters()
        self.deaths_run = 0  # 本关这次挑战的死亡次数(再来一次不清零;换新 LevelState = 新挑战)
        self.k_override = None  # 预览/检查工具用:不为 None 时 difficulty_k() 直接返回它(仍然夹在 0.7~1.3)
        self.replay = False  # 重打已通关的关(开场 open_replay、饶恕 spare_replay);再来一次不改它
        # 送意面抽签用单独的随机数(不碰 self.rng,难度 / 绿颗粒的序列和以前一样)
        self._pasta_rng = random.Random(None if seed is None else seed * 31 + 7)
        self._reset_run()

    def _reset_run(self):
        """本关从头开始(第一次进入或死了再来一次)。"""
        spec = self.spec
        self.phase = PHASE_1
        self.round_in_phase = 0  # 本阶段已经打完的回合数
        self.round_total = 0
        self.sway = 0  # 动摇值
        self.panic = 0  # 慌乱
        self.knives = 0  # 本场刀数
        self.hp = spec.hp
        self.max_hp = spec.hp
        self.pie = D.pie_count(self.level)
        self.pasta = 0  # 手里有没有 Papyrus 的意面(送了、还没吃 = 1)
        self.pasta_given = False  # 这次挑战已经送过一次(每关只送一次)
        self.flirts_all = 0  # 本次挑战战斗里的调情总次数(三个阶段都算,送面看它)
        self.pasta_at = self._pasta_rng.choice(D.PASTA_FLIRT_CHOICES)  # 第几次调情时送面;每次开始挑战 / 再来一次重新抽
        self.flowey_hp = D.FLOWEY_HP
        self.mercy_look = "normal"  # "normal" | "broken"
        self.flirts_total = 0  # 第一、二阶段的调情次数(第 4 次起免疫)
        self.flirts_p2 = 0
        self.checks_p2 = 0
        self.threats_p2 = 0
        self.flirted_p1 = False
        self.perfect_streak = 0
        self.just_loaded = False
        self.mercy_bonus = False
        self.threat_extra = 0
        self.rounds_since_act = 0
        self.p3_no_mercy = 0
        self.last_kinds = ()
        self.last_wave_green = False
        self.heal_turn = 0
        self.seen_blue = self.seen_orange = self.seen_green = False
        # 第 12 轮: 整个存档里每种颜色见过几次(0 = 讲解 new_pellet_X, 1 = 吐槽 explain_again, 2 以上 = 不说)。
        # 窗口把它换成存档里的那个 dict(改了就是改存档);单独用 LevelState 时是一份空的。每次挑战(每个 LevelState)里每种颜色最多算一次。
        self.met = {"blue": 0, "orange": 0, "green": 0}
        self.strong_said_last = False
        self._acted = False
        self._flirted_now = False
        self._flirted_last = False
        self._pending_counter = False
        self._pending_back_to_2 = False
        self._pending_warn = False
        self.last_plan = None

    # --- 属性 ---
    @property
    def lowhp(self):
        return self.hp * 4 <= self.max_hp

    def jump_to(self, phase, round_no=1):
        """预览/检查工具用:直接跳到某阶段的第 round_no 回合(那一回合还没打)。其它数(动摇/慌乱/刀数/血)不动。
        跳到第三阶段时第二阶段的回合数记成"最少回合"(以后被砍退回第二阶段,只差动摇值);round_no 在第三阶段表示
        已经连续几回合没点 MERCY + 1。"""
        if phase not in (PHASE_1, PHASE_2, PHASE_3):
            raise ValueError("phase must be 1, 2 or 3: %r" % (phase,))
        if round_no < 1:
            raise ValueError("round_no must be >= 1: %r" % (round_no,))
        spec = self.spec
        self.phase = phase
        self.mercy_look = "normal"
        self.rounds_since_act = 0
        self.p3_no_mercy = 0
        if phase == PHASE_1:
            self.round_in_phase = round_no - 1
            self.round_total = round_no - 1
        elif phase == PHASE_2:
            self.round_in_phase = round_no - 1
            self.round_total = spec.p1_rounds + round_no - 1
        else:
            self.round_in_phase = spec.p2_min_rounds
            self.p3_no_mercy = round_no - 1
            self.round_total = spec.p1_rounds + spec.p2_min_rounds + round_no - 1

    def open_outcome(self, returning=False, replay=False):
        """开一次挑战的开场白:关窗后回来 open_return(死过几次都一样);重打已通关 open_replay;否则 open_first_lvN。
        (死了点"再来一次"的台词在 restart() 里。)"""
        if returning:
            pool = "open_return"
        else:
            pool = pick_open_pool(self.level, replay=replay)
        return Outcome(lines=[pool], turn=False)

    def restart(self):
        """死了点"再来一次":本关从头重打(deaths_run 保留),先旁白"* 你充满了决心。",再说开场台词。"""
        self._reset_run()
        return Outcome(lines=[pick_open_pool(self.level, self.deaths_run)], narr_fixed=RESTART_NARR, turn=False)

    # --- 玩家回合 ---
    def begin_turn(self):
        """这一回合叙述框用哪个池:血 ≤25% -> lowhp_narr;第二阶段连续 4 回合没用 ACT -> phase2_stuck_hint;否则 turn_narr_pN。"""
        if self.lowhp:
            return "lowhp_narr"
        if self.phase == PHASE_2 and self.rounds_since_act >= D.STUCK_ACT_ROUNDS:
            return "phase2_stuck_hint"
        return "turn_narr_p%d" % self.phase

    def fight_start(self):
        """按下 FIGHT:算一刀(不管后面中没中)。第 4、6 刀出手前说 fight_warn;第 8 刀直接腻了结局(返回 Outcome),否则返回 None(去打攻击条)。"""
        self.knives += 1
        if self.knives in D.KNIVES_WARN:
            self._pending_warn = True
        if self.knives >= D.KNIVES_BORED:
            return Outcome(lines=["ending_bored"], turn=False, end="bored")
        return None

    def fight_resolve(self, damage=None, crit=False):
        """攻击条打完了:damage=None 表示没按准(MISS);否则是 attack_damage 算出来的伤害。"""
        if self.phase == PHASE_2:
            self.sway = max(0, self.sway - 1)
        if damage is None:
            return Outcome(lines=["fight_miss_self"], fx=[("miss",)])
        if self.phase == PHASE_1:
            shown = max(0, D.FLOWEY_HP - damage)
            self.just_loaded = True  # 读档回满血:下一波时长 ×0.7
            fx = [("slash",), ("damage", damage), ("shake",), ("flash",), ("hp_drop", D.FLOWEY_HP, shown), ("reload",), ("grin",)]
            return Outcome(lines=["fight_crit" if crit else "fight_reload"], fx=fx)
        if self.phase == PHASE_2:
            return Outcome(lines=["fight_dodge"], fx=[("dodge",)])
        # 第三阶段:站着挨刀 -> 退回第二阶段,动摇值减半,MERCY 重新碎一次
        self.phase = PHASE_2
        self.sway //= 2
        self.mercy_look = "broken"
        self.p3_no_mercy = 0
        self.rounds_since_act = 0
        self._pending_back_to_2 = True
        fx = [("slash",), ("damage", damage), ("shake",), ("flash",), ("shatter",)]
        return Outcome(lines=["fight_take"], fx=fx)

    def act_check(self, has_pool=None):
        """查看:固定第一行 + 第二行(刚被调情/慌乱>0 -> check_flustered;HP ≤25% -> check_lowhp;当前阶段 check_pN,
        从上往下取第一个池里有台词的)+ 小花回 check_reply。第二阶段第 1 次 +1 动摇。"""
        has = has_pool if has_pool is not None else (lambda name: True)
        self._acted = True
        if self.phase == PHASE_2:
            if self.checks_p2 == 0:
                self.sway += 1
            self.checks_p2 += 1
        second = None
        for name, cond in (
            ("check_flustered", self.panic > 0 or self._flirted_last or self._flirted_now),
            ("check_lowhp", self.lowhp),
            ("check_p%d" % self.phase, True),
        ):
            if cond and has(name):
                second = name
                break
        lines = ([second] if second else []) + ["check_reply"]
        return Outcome(lines=lines, narr_fixed=D.CHECK_LINE % self.level)

    def act_threat(self):
        """威胁:第一阶段他不当回事(没效果);第二阶段第 1 次 +1 动摇、每次下一波额外加一组 aimed;第三阶段只有台词。"""
        self._acted = True
        if self.phase == PHASE_2:
            if self.threats_p2 == 0:
                self.sway += 1
            self.threats_p2 += 1
            self.threat_extra += 1
        return Outcome(lines=["threat_p%d" % self.phase])

    def act_flirt(self):
        """调情:第一、二阶段合计的第 1~3 次各 慌乱+1(最多 3);第 4 次起免疫(慌乱不涨、台词换 flirt_immune)。
        免疫只管慌乱和台词:第二阶段动摇按"第二阶段自己的次数"算(第 1 次 +2,第 2、3 次各 +1,之后 0)。
        第三阶段只有台词。第一阶段调过一次,他本关就不再主动撩,并说 flirt_counter。"""
        self._acted = True
        out = self._act_flirt_core()
        self.flirts_all += 1
        if not self.pasta_given and self.flirts_all == self.pasta_at:
            # 先走这次调情原来的结果和台词,再说送面的话(按阶段),再出送面叙述;物品进 ITEM 栏
            self.pasta_given = True
            self.pasta = 1
            out.lines += ["gift_pasta_say_p%d" % self.phase, "gift_pasta_narr"]
        return out

    def _act_flirt_core(self):
        if self.phase == PHASE_3:
            return Outcome(lines=["flirt_p3"])
        self._flirted_now = True
        self.flirts_total += 1
        if self.phase == PHASE_2:
            self.flirts_p2 += 1
            self.sway += 2 if self.flirts_p2 == 1 else (1 if self.flirts_p2 <= 3 else 0)
        if self.flirts_total >= D.FLIRT_IMMUNE_FROM:
            return Outcome(lines=["flirt_immune"])
        self.panic = min(D.PANIC_MAX, self.panic + 1)
        if self.phase == PHASE_1 and not self.flirted_p1:
            self.flirted_p1 = True
            self._pending_counter = True
        return Outcome(lines=["flirt_p%d" % self.phase])

    def item(self):
        """ITEM:派(每次挑战一个),回满血,用掉回合;没了再点 item_empty 不消耗回合。本窗口第一次吃说 item_pie_first。"""
        if self.pie <= 0:
            return Outcome(lines=["item_empty"], turn=False)
        self.pie -= 1
        self.hp = self.max_hp
        first = self.counters.pies_eaten == 0
        self.counters.pies_eaten += 1
        return Outcome(lines=["item_pie_first" if first else "item_pie"], fx=[("heal", self.hp)])

    def item_pasta(self):
        """ITEM: Papyrus 的意面: 回 15 血(不超过上限),用掉回合,没了。吃的叙述从 item_pasta_eat 里随机。"""
        if self.pasta <= 0:
            return Outcome(lines=["item_empty"], turn=False)
        self.pasta -= 1
        self.hp = min(self.max_hp, self.hp + D.PASTA_HEAL)
        return Outcome(lines=["item_pasta_eat"], fx=[("heal", self.hp)])

    def mercy(self):
        """MERCY:第一阶段拒绝(下一波 +0.10);第二阶段本关第一次点 -> 碎裂(用掉回合),之后 broken 点了只出叙述(不消耗回合);第三阶段通关。"""
        if self.phase == PHASE_1:
            self.mercy_bonus = True
            return Outcome(lines=["mercy_reject"])
        if self.phase == PHASE_2:
            if self.mercy_look == "normal":
                self.mercy_look = "broken"
                return Outcome(lines=["mercy_shatter_first"], fx=[("shatter",)])
            return Outcome(lines=["mercy_broken_press"], turn=False)
        self.counters.clears[self.level] += 1
        return Outcome(lines=[pick_spare_pool(self.level, self.deaths_run, self.replay)], turn=False, end="clear")

    # --- 小花的回合 ---
    def difficulty_k(self):
        """本波的难度系数(加法叠加,封顶 0.7~1.3)。"""
        if self.k_override is not None:
            return round(clamp(float(self.k_override), D.K_MIN, D.K_MAX), 4)
        k = D.K_BASE + D.K_PANIC[min(self.panic, D.PANIC_MAX)]
        if self.deaths_run >= 2:
            k += max(D.K_DEATH_MAX, D.K_DEATH_STEP * (self.deaths_run - 1))
        if self.perfect_streak >= 2:
            k += D.K_PERFECT_2
        elif self.perfect_streak == 1:
            k += D.K_PERFECT_1
        if self.mercy_bonus:
            k += D.K_MERCY_P1
        if self.phase == PHASE_3:
            k += D.K_PHASE3
        return round(clamp(k, D.K_MIN, D.K_MAX), 4)

    def _duration(self):
        spec = self.spec
        return D.WAVE_MAX  # 第 11 轮起波长由连放决定(最长 WAVE_MAX 秒),(LevelDef 里原来的 p*_duration 已删)

    def _combo(self):
        """现在是第 3 关第二阶段的话,返回连招表里的序号(从 1 起),否则 None。"""
        if self.level == 3 and self.phase == PHASE_2:
            return D.combo_index(self.round_in_phase + 1)
        return None

    def _choose_kinds(self, rng, duration):
        spec = self.spec
        combo = self._combo()
        if combo is not None:  # 固定连招:不抽
            return list(dict.fromkeys(k for t, k in D.L3_COMBO[combo - 1] if t < duration))
        if self.phase == PHASE_1:
            script = spec.p1_script
            return list(script[min(self.round_in_phase, len(script) - 1)])
        pool = [k for k in spec.patterns if fits(k, duration)]
        if self.phase == PHASE_3:
            n = 1
        else:
            base, from_round, high = spec.p2_kinds
            n = base if (self.round_in_phase + 1) < from_round else (high[0] if len(high) == 1 else rng.choice(high))
        chosen = []
        avoid = set(self.last_kinds)  # 同一种不连续两回合出现
        for _ in range(n):
            cand = [k for k in pool if k not in avoid and k not in chosen and (k not in EXCLUSIVE or not chosen) and _compatible(k, chosen)]
            if not cand:
                cand = [k for k in pool if k not in chosen and (k not in EXCLUSIVE or not chosen) and _compatible(k, chosen)]
            pick = rng.choice(cand)
            chosen.append(pick)
            if pick in EXCLUSIVE:  # 这些花样那一波只放它自己
                break
        return chosen

    def plan_wave(self, script_rng):
        """出手前:算这一波的计划,并消耗一次性标记(刚读档/第一阶段 MERCY/威胁/绿颗粒/出手前那句话)。"""
        spec = self.spec
        phase = self.phase
        duration = self._duration()  # 先是上限 WAVE_MAX,连放排好以后改成真正的波长
        k = self.difficulty_k()
        speed = 1.0 + (k - 1.0) * D.SPEED_HALF
        count = k
        if self.panic >= D.PANIC_SLOW_FROM:
            speed *= D.PANIC_SPEED
        if phase == PHASE_1:
            speed *= D.PHASE1_SPEED
            count *= D.PHASE1_COUNT
        # 第 3 关第二阶段:固定连招(时刻和随机数都固定)
        combo = self._combo()
        seed = None if combo is None else D.COMBO_SEED + combo
        timing_rng = self.rng if combo is None else random.Random(seed)  # 额外 aimed / 绿颗粒放在什么时刻
        kinds = self._choose_kinds(script_rng, duration)
        if combo is None:
            cues = layout_cues(kinds, self.level, duration)
        else:
            cues = combo_cues(combo, self.level, duration)
        duration = min(duration, round(wave_end(cues) + 0.2, 2))  # 波长 = 最后一个放完的时刻(最长 WAVE_MAX 秒)
        if self.just_loaded:
            duration = round(duration * D.JUST_LOADED_DURATION, 4)
            cues = [c for c in cues if c[0] < duration - 0.3]  # 刚读档时长变短,后面的不放
        # 威胁:每个下一波额外加一组 aimed(不算进 k,不带偏移)
        for _ in range(self.threat_extra):
            t = round(timing_rng.uniform(0.5, max(0.5, duration - 1.7)), 2)
            cues.append((t, "aimed"))
        extra_aimed = self.threat_extra
        # 绿颗粒:一律是不带护卫的 healDrop(剧情上是小花"手滑漏给你的",不该有护卫;带护卫的 heal 花样关卡模式不用)。
        # 第三阶段每波一组;低血(出手前 HP ≤25%)且上一波没混过 -> 一组
        green = None
        if phase == PHASE_3:
            green = "healDrop"
        elif self.lowhp and not self.last_wave_green:
            green = "healDrop"
        if green:
            cues.append((round(timing_rng.uniform(*D.GREEN_WINDOW), 2), green))
        cues.sort(key=lambda c: c[0])
        aim_bias = spec.p1_aim_bias if (phase == PHASE_1 and "aimed" in kinds) else 0.0
        heal_amount = {"heal": round_half_up(br.HEAL_WITH_GUARDS * spec.heal_scale),
                       "healDrop": round_half_up(br.DEFAULT_HEAL * spec.heal_scale)}
        types = set()
        if "blueWall" in kinds:
            types.add("blue")
        if "orangeWall" in kinds:
            types.add("orange")
        if green:
            types.add("green")
        pre = self._pre_say(types)
        plan = WavePlan(
            phase=phase, round_in_phase=self.round_in_phase + 1, level=self.level, kinds=kinds, cues=cues,
            duration=duration, k=k, speed=round(speed, 4), count=round(count, 4), aim_bias=aim_bias, dmg=spec.dmg,
            hp=self.hp, max_hp=self.max_hp, heal_amount=heal_amount, green=green, extra_aimed=extra_aimed,
            pre_say=pre, loaded=self.just_loaded, seed=seed, combo=combo, arena_box=D.wave_box(kinds),
        )
        # 一次性标记用掉了
        self.just_loaded = False
        if phase == PHASE_1:
            self.mercy_bonus = False
        self.threat_extra = 0
        self.last_wave_green = green is not None
        self.last_kinds = tuple(kinds)
        self.last_plan = plan
        return plan

    def _explain_pool(self, color):
        """这种颜色按整个存档算: 第一次 = 原来的讲解,第二次 = explain_again 吐槽一句,第三次起 = 不说。"""
        n = self.met.get(color, 0)
        return ("new_pellet_" + color, "explain_again")[n] if n < 2 else None

    def _pre_say(self, types):
        """小花出手前最多再说一句。优先级:退回第二阶段 > 第 4/6 刀警告 > 第三阶段等你点 MERCY > 新颗粒讲规则 >
        状态台词(连续 2 波完美) > 第三阶段混绿颗粒 > 第一阶段(调情反击 / 50% 主动撩你)。"""
        said = None
        if self._pending_back_to_2:
            said = "phase_back_to_2"
        elif self._pending_warn:
            said = "fight_warn"
        elif self.phase == PHASE_3 and self.p3_no_mercy >= D.P3_WAITING_ROUNDS:
            said = "phase3_waiting"
        if said is None:
            for color in ("blue", "orange", "green"):
                if color in types and not getattr(self, "seen_" + color):
                    say_it = self._explain_pool(color)
                    if say_it:
                        said = say_it
                        break
        # 出手前"见过"的颗粒类型就算遇到过了(不管这次说的是不是它);存档里的次数 +1(第 3 次起不再说)
        for color in ("blue", "orange", "green"):
            if color in types and not getattr(self, "seen_" + color):
                setattr(self, "seen_" + color, True)
                self.met[color] = min(2, self.met.get(color, 0) + 1)
        if said is None and self.perfect_streak >= 2 and not self.strong_said_last:
            said = "state_strong"
            self.strong_said_last = True
        elif said != "state_strong":
            self.strong_said_last = False
        if said is None and self.phase == PHASE_3:
            said = "p3_green"
        if said is None and self.phase == PHASE_1:
            if self._pending_counter:
                said = "flirt_counter"
            elif not self.flirted_p1 and self.rng.random() < D.FLOWEY_FLIRT_CHANCE:
                said = "flowey_flirts"
        self._pending_counter = False
        self._pending_back_to_2 = False
        self._pending_warn = False
        return said

    def finish_wave(self, hits, hp):
        """一波放完(没死)后结算。hits = 这一波被打中几次;hp = 剩下的血。"""
        spec = self.spec
        perfect = hits == 0
        self.hp = hp
        self.panic = max(0, self.panic - 1)  # 每放完一波 -1
        self.perfect_streak = self.perfect_streak + 1 if perfect else 0
        self.round_total += 1
        say = []
        changed = None
        if self.phase == PHASE_1:
            self.round_in_phase += 1
            if self.round_in_phase >= spec.p1_rounds:
                changed = (PHASE_1, PHASE_2)
        elif self.phase == PHASE_2:
            self.round_in_phase += 1
            if perfect:
                self.sway += 1
            if self.round_in_phase > spec.p2_min_rounds + D.TIRED_AFTER:
                self.sway += 1  # 打累了(防卡死)
            self.rounds_since_act = 0 if self._acted else self.rounds_since_act + 1
            if self.round_in_phase >= spec.p2_min_rounds and self.sway >= spec.sway_gate:
                changed = (PHASE_2, PHASE_3)
        else:
            self.p3_no_mercy += 1
        if changed:
            self.phase = changed[1]
            if changed[1] == PHASE_2:
                self.round_in_phase = 0
                self.rounds_since_act = 0
                say.append("phase2_enter_lv%d" % self.level)
            else:
                self.mercy_look = "normal"  # MERCY 修好了
                self.p3_no_mercy = 0
                say.append("phase3_enter_lv%d" % self.level)
        self._flirted_last = self._flirted_now
        self._flirted_now = False
        self._acted = False
        return RoundEnd(perfect, say, changed)

    def on_death(self):
        """致命一击之后:处决台词按死在第几阶段;计死亡次数(总数 + 本关这次挑战)。"""
        self.counters.deaths_total += 1
        self.deaths_run += 1
        return Outcome(lines=["execute_p%d" % self.phase], turn=False)

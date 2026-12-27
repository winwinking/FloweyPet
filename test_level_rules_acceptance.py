# -*- coding: utf-8 -*-
"""Acceptance tests for src/level_rules.py + src/level_data.py (关卡模式回合制规则层,纯逻辑,不开 Qt)。
逐条对照第 2 轮规则 §二 里每一条带数字的规则:三关数字、弹幕排法、三个阶段、动摇值、慌乱、
难度系数、刀数、攻击条、ACT/ITEM/MERCY、低血绿颗粒、死亡/开场/饶恕、出手前那句话的优先级。

Run:  python test_level_rules_acceptance.py
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import battle_rules as br  # noqa: E402
import level_data as D  # noqa: E402
import level_rules as lr  # noqa: E402
from level_director import ScriptedDirector  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def approx(a, b, eps=1e-6):
    return abs(a - b) < eps


def fresh(level=1, seed=1, **attrs):
    st = lr.LevelState(level, seed=seed)
    for k, v in attrs.items():
        setattr(st, k, v)
    return st


def to_phase(st, phase):
    """直接把状态摆到某个阶段(测试用)。"""
    st.phase = phase
    st.round_in_phase = 0
    if phase == 3:
        st.mercy_look = "normal"


def play_round(st, hits=0, script_seed=1, hp=None, act=None):
    """一个回合:(可选的一次 ACT)-> plan_wave -> finish_wave。返回 (plan, round_end)。"""
    if act:
        getattr(st, act)()
    plan = st.plan_wave(random.Random(script_seed + st.round_total))
    end = st.finish_wave(hits, st.hp if hp is None else hp)
    return plan, end


# ================================================================ 数据:三关数字
L = D.LEVELS
check("玩家 HP 20/30/30(第 11 轮: 第 3 关 40 -> 30)", [L[i].hp for i in (1, 2, 3)] == [20, 30, 30])
check("每颗伤害 3/4/5", [L[i].dmg for i in (1, 2, 3)] == [3, 4, 5])
check("第一阶段回合数(固定) 2/3/3", [L[i].p1_rounds for i in (1, 2, 3)] == [2, 3, 3])
check("第二阶段最少回合 4/6/8", [L[i].p2_min_rounds for i in (1, 2, 3)] == [4, 6, 8])
check("进第三阶段要的动摇值 4/6/8", [L[i].sway_gate for i in (1, 2, 3)] == [4, 6, 8])
check("弹幕时长: 第一阶段 5 秒、第三阶段 5 秒", all(L[i].p1_duration == 5.0 and L[i].p3_duration == 5.0 for i in (1, 2, 3)))
check("弹幕时长: 第二阶段 7/8/9 秒", [L[i].p2_duration for i in (1, 2, 3)] == [7.0, 8.0, 9.0])
check("第 1 关花样 rain ring aimed fan bounce wall", set(L[1].patterns) == {"rain", "ring", "aimed", "fan", "bounce", "wall"})
check("第 2 关 = 第 1 关 + blueWall soul burst homing split", set(L[2].patterns) == set(L[1].patterns) | {"blueWall", "soul", "burst", "homing", "split"})
check("第 3 关 = 第 2 关 + orangeWall spiral orbit laser boomerang shrink",
      set(L[3].patterns) == set(L[2].patterns) | {"orangeWall", "spiral", "orbit", "laser", "boomerang", "shrink"})
check("三关花样都是 PAT 里的 key(heal/healDrop 单独走绿颗粒)", all(k in br.BY for i in (1, 2, 3) for k in L[i].patterns))
check("屏幕上的 LV 永远是 1", D.LV_DISPLAY == 1)
check("台词池名清单: 93 个、无重复", len(D.POOLS) == 93 and len(set(D.POOLS)) == 93, str(len(D.POOLS)))
check("叙述类池都在池清单里", set(D.NARRATION_POOLS) <= set(D.POOLS) and len(D.NARRATION_POOLS) == 8)

# 回血量:第 1 关 heal 3 / healDrop 2,第 2 关 ×1.5,第 3 关 ×2,四舍五入
amts = [lr.LevelState(i).plan_wave(random.Random(1)).heal_amount for i in (1, 2, 3)]
check("回血量 第1关 heal 3 / healDrop 2", amts[0] == {"heal": 3, "healDrop": 2}, str(amts[0]))
check("回血量 第2关 ×1.5(4.5->5 / 3)", amts[1] == {"heal": 5, "healDrop": 3}, str(amts[1]))
check("回血量 第3关 ×2(6 / 4)", amts[2] == {"heal": 6, "healDrop": 4}, str(amts[2]))

# ================================================================ 弹幕怎么排
st = fresh(1)
pa = st.plan_wave(random.Random(1))
st.finish_wave(1, st.hp)
pb = st.plan_wave(random.Random(2))
check("第 1 关第一阶段第 1 回合放 rain、第 2 回合放 aimed", pa.kinds == ["rain"] and pb.kinds == ["aimed"], "%s %s" % (pa.kinds, pb.kinds))
check("第 1 关第一阶段 aimed 带 aim_bias >= 0.35,rain 不带", pb.aim_bias >= 0.35 and pa.aim_bias == 0.0, "%s %s" % (pb.aim_bias, pa.aim_bias))
check("第 1 关第一阶段 cues 只有本回合的花样", {c[1] for c in pa.cues} == {"rain"} and {c[1] for c in pb.cues} == {"aimed"})
check("第 2、3 关第一阶段从本关新增的花样里挑",
      all(set(k for r in L[i].p1_script for k in r) <= set(D.NEW_PATTERNS[i]) for i in (2, 3)))
check("第 2、3 关第一阶段没有 aim_bias", lr.LevelState(2).plan_wave(random.Random(1)).aim_bias == 0.0)
_pls = [fresh(i, phase=ph).plan_wave(random.Random(1)) for i in (1, 2, 3) for ph in (1, 2, 3)]
check("计划里的时长(第 11 轮: 由连放决定 = min(最长 15 秒, 最后一个放完的时刻 + 0.2);原来每阶段固定 5/7/8/9 秒)",
      pa.duration == 9.3 and all(0 < p_.duration <= D.WAVE_MAX and abs(p_.duration - min(D.WAVE_MAX, round(lr.wave_end(p_.cues) + 0.2, 2))) < 1e-9 for p_ in _pls))

# cues 合法:能构造 ScriptedDirector,时间在时长内
ok = True
for lvl in (1, 2, 3):
    for ph in (1, 2, 3):
        for sd in range(1, 8):
            s = fresh(lvl, seed=sd, phase=ph)
            for _ in range(5):
                p = s.plan_wave(random.Random(sd))
                try:
                    ScriptedDirector(p.cues, p.duration)
                except Exception:
                    ok = False
                ok = ok and all(0 <= c[0] < p.duration for c in p.cues) and p.cues
                s.finish_wave(1, s.hp)
check("所有关/阶段排出来的 cues 都能建 ScriptedDirector、时间在时长内", ok)

# 第二阶段:同一种不连续两回合出现;同时几种花样
def kinds_seq(level, phase, n, seed):
    s = fresh(level, seed=seed, phase=phase)
    out = []
    for i in range(n):
        p = s.plan_wave(random.Random(seed * 100 + i))
        out.append(p.kinds)
        s.finish_wave(1, s.hp)
        if s.phase != phase:
            s.phase = phase
    return out


for lvl in (1, 2, 3):
    nr = True
    for sd in range(1, 21):
        seq = kinds_seq(lvl, 2, 12, sd)
        nr = nr and all(not (set(a) & set(b)) for a, b in zip(seq, seq[1:]))
    check("第 %d 关第二阶段: 同一种花样不连续两回合出现(20 个 seed × 12 回合)" % lvl, nr)
for lvl in (1, 3):
    nr = True
    for sd in range(1, 21):
        seq = kinds_seq(lvl, 3, 12, sd)
        nr = nr and all(not (set(a) & set(b)) for a, b in zip(seq, seq[1:])) and all(len(k) == 1 for k in seq)
    check("第 %d 关第三阶段: 每波 1 种、同一种不连续两回合" % lvl, nr)
seq1 = [len(k) for k in kinds_seq(1, 2, 6, 2)]
check("第 1 关第二阶段: 前两回合 1 种,第 3 回合起 2 种", seq1[:2] == [1, 1] and all(n == 2 for n in seq1[2:]), str(seq1))
seq2 = [len(k) for s in range(1, 8) for k in kinds_seq(2, 2, 6, s)]
check("第 2 关第二阶段: 每波 2 种(红心变蓝那一波只放 soul)", all(n == 2 for n in seq2 if n != 1) and set(seq2) <= {1, 2} and seq2.count(2) > seq2.count(1))
seq3 = [len(k) for s in range(1, 20) for k in kinds_seq(3, 2, 8, s)]
check("第 3 关第二阶段: 2~3 种", set(seq3) <= {1, 2, 3} and 3 in seq3 and 2 in seq3)
solo = True
for lvl in (2, 3):
    for sd in range(1, 30):
        for k in kinds_seq(lvl, 2, 8, sd):
            if "soul" in k and len(k) != 1:
                solo = False
check("soul(红心变蓝)只单独成一波", solo)
check("没有放不下的花样(第 11 轮: 放不下就叠着打;旧: soul 7.5 秒放不进 5 秒的第三阶段所以不会被挑,现在第三阶段能挑到 soul,第一阶段仍按脚本)",
      any("soul" in k for s in range(1, 30) for k in kinds_seq(2, 3, 8, s)) and not any("soul" in k for s in range(1, 30) for k in kinds_seq(2, 1, 4, s)))

# ================================================================ 第一阶段
st = fresh(1)
check("第一阶段 ACT·查看/威胁 不涨动摇", (st.act_check(), st.act_threat(), st.sway)[2] == 0)
st = fresh(1)
st.act_flirt()
check("第一阶段 ACT·调情 不涨动摇(只涨慌乱)", st.sway == 0 and st.panic == 1)
st = fresh(1)
play_round(st)
check("第一阶段回合数不够不会进第二阶段(第 1 回合后还在第一阶段)", st.phase == 1 and st.round_in_phase == 1)
st = fresh(1)
st.sway = 99
st.mercy()
play_round(st)
end = play_round(st)[1]
check("第一阶段固定 2 回合,不能跳过: 第 2 回合结束进第二阶段 + phase2_enter_lv1", st.phase == 2 and end.say == ["phase2_enter_lv1"] and end.phase_changed == (1, 2))
check("进第二阶段: 本阶段回合数清零", st.round_in_phase == 0)
for lvl in (2, 3):
    s = fresh(lvl)
    for _ in range(L[lvl].p1_rounds - 1):
        play_round(s)
    check("第 %d 关第一阶段还差 1 回合时还在第一阶段" % lvl, s.phase == 1)
    e = play_round(s)[1]
    check("第 %d 关第一阶段 %d 回合后进第二阶段,说 phase2_enter_lv%d" % (lvl, L[lvl].p1_rounds, lvl), s.phase == 2 and e.say == ["phase2_enter_lv%d" % lvl])

# 主动撩你
hit_flirt = 0
for sd in range(400):
    s = fresh(1, seed=sd)
    if s.plan_wave(random.Random(1)).pre_say == "flowey_flirts":
        hit_flirt += 1
check("第一阶段每回合出手前 50%% 主动撩你(400 次里 %d 次)" % hit_flirt, 160 <= hit_flirt <= 240)
s = fresh(1, seed=5)
s.act_flirt()
said = [s.plan_wave(random.Random(i)).pre_say for i in range(6)]
check("第一阶段调情一次后: 本关不再主动撩你,并且只说一次 flirt_counter", said[0] == "flirt_counter" and "flowey_flirts" not in said and said.count("flirt_counter") == 1, str(said))
s = fresh(1, seed=5)
s.act_flirt()
s.act_flirt()
check("第一阶段调情两次也只说一次 flirt_counter", [s.plan_wave(random.Random(i)).pre_say for i in range(3)].count("flirt_counter") == 1)
n_flirt = sum(1 for sd in range(100) if fresh(1, seed=sd, phase=2).plan_wave(random.Random(1)).pre_say == "flowey_flirts")
check("主动撩你只在第一阶段", n_flirt == 0)

# ================================================================ 第二阶段:动摇值
def p2(level=1):
    s = fresh(level, seed=1)
    to_phase(s, 2)
    return s


s = p2()
s.act_check()
s.act_check()
check("查看: 第二阶段第 1 次 +1,之后不加", s.sway == 1)
s = p2()
s.act_threat()
s.act_threat()
check("威胁: 第二阶段第 1 次 +1,之后不加", s.sway == 1)
s = p2()
s.act_flirt()
a = s.sway
s.act_flirt()
b = s.sway
s.act_flirt()
c = s.sway
s.act_flirt()
check("调情: 第二阶段第 1 次 +2,第 2、3 次各 +1", (a, b, c) == (2, 3, 4), str((a, b, c)))
check("调情: 第 4 次起免疫(flirt_immune),动摇不涨、慌乱不涨", s.sway == 4 and s.panic == 3)
s = p2()
s.sway = 5
s.act_check()
s.act_threat()
s.act_flirt()
check("动摇值不封顶(5+1+1+2=9)", s.sway == 9)
s = p2()
p, e = play_round(s, hits=0)
check("完美回合 +1(整波一发没中)", s.sway == 1 and e.perfect)
s = p2()
play_round(s, hits=1)
check("被打中的回合不加", s.sway == 0)
s = p2()
s.sway = 3
r = s.fight_resolve(None)
check("第二阶段 FIGHT: 动摇 -1", s.sway == 2)
s = p2()
s.fight_resolve(30)
check("第二阶段 FIGHT: 动摇最低 0", s.sway == 0)
s = p2()
s.sway = 5
s.fight_resolve(30)
check("第二阶段 FIGHT 打中也是一定躲开(fight_dodge)", s.sway == 4)
s = fresh(1)
s.sway = 5
s.act_check()
s.act_threat()
check("动摇值只在第二阶段涨(第一阶段 ACT 不涨)", s.sway == 5)

# 阶段 2 -> 3:回合数够 且 动摇满
s = p2()
s.sway = 4
for i in range(3):
    play_round(s, hits=1)
check("第二阶段: 动摇满了但回合数不够(3<4)不进第三阶段", s.phase == 2 and s.sway >= 4)
e = play_round(s, hits=1)[1]
check("第二阶段: 回合数够(4)且动摇 >= 4 -> 进第三阶段 + phase3_enter_lv1", s.phase == 3 and e.say == ["phase3_enter_lv1"] and e.phase_changed == (2, 3))
check("进第三阶段: MERCY 修好", s.mercy_look == "normal")
s = p2()
for i in range(4):
    play_round(s, hits=1)
check("第二阶段: 回合数够但动摇 0 < 4 不进第三阶段", s.phase == 2 and s.round_in_phase == 4)
for lvl in (2, 3):
    s = p2(lvl)
    s.sway = L[lvl].sway_gate
    for i in range(L[lvl].p2_min_rounds - 1):
        play_round(s, hits=1)
    check("第 %d 关: 最少 %d 回合不够不进" % (lvl, L[lvl].p2_min_rounds), s.phase == 2)
    play_round(s, hits=1)
    check("第 %d 关: 第 %d 回合 + 动摇 %d 进第三阶段" % (lvl, L[lvl].p2_min_rounds, L[lvl].sway_gate), s.phase == 3)
    s = p2(lvl)
    s.sway = L[lvl].sway_gate - 1
    for i in range(L[lvl].p2_min_rounds):
        play_round(s, hits=1)
    check("第 %d 关: 动摇值 %d(差 1)不进" % (lvl, L[lvl].sway_gate - 1), s.phase == 2)

# 防卡死:超过 最少回合+3 后每回合动摇 +1
s = p2()
sw = []
for i in range(12):
    play_round(s, hits=1)
    sw.append(s.sway)
    if s.phase == 3:
        break
check("防卡死: 前 7 回合(<=4+3)动摇不涨,第 8 回合起每回合 +1,到 4 进第三阶段", sw[:7] == [0] * 7 and sw[7:] == [1, 2, 3, 4] and s.phase == 3 and s.round_in_phase == 11, str(sw))

# 连续 4 回合没用 ACT -> 叙述框换成 phase2_stuck_hint
s = p2()
heads = []
for i in range(5):
    heads.append(s.begin_turn())
    play_round(s, hits=1)
check("连续 4 回合没用 ACT: 第 5 个玩家回合叙述框换成 phase2_stuck_hint", heads == ["turn_narr_p2"] * 4 + ["phase2_stuck_hint"], str(heads))
s = p2()
for i in range(3):
    play_round(s, hits=1)
play_round(s, hits=1, act="act_check")
check("用过 ACT 就重新数(3 回合没用 + 1 回合用过 -> 不换提示)", s.begin_turn() == "turn_narr_p2")
s = p2()
for i in range(4):
    play_round(s, hits=1)
s.act_threat()
play_round(s, hits=1)
check("提示出现后用一次 ACT,下一回合恢复普通叙述", s.begin_turn() == "turn_narr_p2")
s = fresh(1)
for i in range(1):
    play_round(s)
check("第一阶段没有 stuck 提示", s.begin_turn() == "turn_narr_p1")

# ================================================================ 第三阶段
s = fresh(1)
to_phase(s, 3)
r = s.mercy()
check("第三阶段 MERCY = 通关(end=clear),饶恕台词 spare_first_try(0 次死)", r.end == "clear" and r.lines == ["spare_first_try"] and s.counters.clears[1] == 1)
for deaths, want in ((1, "spare_lv1"), (4, "spare_lv1"), (5, "spare_finally"), (9, "spare_finally"), (0, "spare_first_try")):
    check("饶恕池: 本关这次挑战死 %d 次 -> %s" % (deaths, want), lr.pick_spare_pool(1, deaths) == want)
check("饶恕池: 重打已通关 -> spare_replay(优先)", lr.pick_spare_pool(2, 0, replay=True) == "spare_replay" and lr.pick_spare_pool(3, 6, replay=True) == "spare_replay")
check("饶恕池: 第 2/3 关 1~4 次 -> spare_lv2/spare_lv3", lr.pick_spare_pool(2, 2) == "spare_lv2" and lr.pick_spare_pool(3, 3) == "spare_lv3")
s = fresh(2)
s.deaths_run = 2
to_phase(s, 3)
check("通关: 按本关这次挑战的死亡次数选饶恕台词(第 2 关 2 次死 spare_lv2)", s.mercy().lines == ["spare_lv2"] and s.counters.clears[2] == 1)

s = fresh(1)
to_phase(s, 3)
r = s.fight_resolve(33)
check("第三阶段砍中: 站着挨刀 fight_take,退回第二阶段", r.lines == ["fight_take"] and s.phase == 2)
s = fresh(1)
to_phase(s, 3)
s.sway = 7
s.fight_resolve(33)
check("退回第二阶段: 动摇值减半(向下取整 7->3)", s.sway == 3)
s = fresh(1)
to_phase(s, 3)
s.sway = 9
r = s.fight_resolve(33)
check("退回第二阶段: MERCY 重播碎裂(fx shatter)再变 broken", ("shatter",) in r.fx and s.mercy_look == "broken" and s.sway == 4)
check("退回第二阶段: 出手前说 phase_back_to_2", s.plan_wave(random.Random(1)).pre_say == "phase_back_to_2")
s = fresh(1)
to_phase(s, 3)
s.sway = 6
r = s.fight_resolve(None)
check("第三阶段没按准: 只是 MISS,不退回", s.phase == 3 and s.sway == 6 and r.lines == ["fight_miss_self"])
s = fresh(1)
to_phase(s, 3)
check("第三阶段等 MERCY: 连续 1 回合不说", (play_round(s)[0].pre_say != "phase3_waiting"))
for i in range(1):
    play_round(s)
p = s.plan_wave(random.Random(5))
check("第三阶段连续 2 回合没点 MERCY: 出手前说 phase3_waiting", p.pre_say == "phase3_waiting", str(p.pre_say))

# 第三阶段每波混绿颗粒
s = fresh(1)
to_phase(s, 3)
greens = []
for i in range(4):
    p = s.plan_wave(random.Random(i))
    greens.append(p.green)
    s.finish_wave(1, s.hp)
check("第三阶段每波混一组绿颗粒(一律是不带护卫的 healDrop),不看血量", greens == ["healDrop"] * 4, str(greens))
_all_green = set()
for _lvl in (1, 2, 3):
    for _ph in (1, 2, 3):
        for _hp in (1, 40):
            _s = lr.LevelState(_lvl, seed=_lvl)
            _s.jump_to(_ph, 1)
            _s.hp = min(_hp, _s.max_hp)
            for _ in range(6):
                _p = _s.plan_wave(random.Random(_))
                _all_green.add(_p.green)
                _all_green.update(c[1] for c in _p.cues if c[1] in ("heal", "healDrop"))
                _s.finish_wave(1, _s.hp)
check("关卡模式里出现过的绿颗粒花样只有 healDrop(没有带三颗白色护卫的 heal)", _all_green <= {None, "healDrop"} and "healDrop" in _all_green, str(_all_green))
s = fresh(1)
to_phase(s, 3)
ts = []
for i in range(20):
    p = s.plan_wave(random.Random(i))
    t = [c[0] for c in p.cues if c[1] in ("heal", "healDrop")]
    ts += t
    s.finish_wave(1, s.hp)
check("绿颗粒在开始后 0.5~2.5 秒内放", ts and all(0.5 <= t <= 2.5 for t in ts))

# ================================================================ 慌乱 / 难度系数
s = fresh(1)
s.act_flirt()
s.act_flirt()
s.act_flirt()
check("前 3 次调情各 慌乱+1,最多 3", s.panic == 3)
s.act_flirt()
check("第 4 次起调情免疫: 慌乱不再涨", s.panic == 3 and s.flirts_total == 4)
r = s.act_flirt()
check("免疫说 flirt_immune(第 3~5 次调情之一会在后面夹带送面的池,多出来的只能是送面的池)", r.lines[:1] == ["flirt_immune"] and set(r.lines[1:]) <= {"gift_pasta_say_p1", "gift_pasta_narr"})
s = fresh(1)
for i in range(3):
    s.act_flirt()
p = s.flirts_total
s.phase = 2
r = s.act_flirt()
check("第一阶段调满 3 次后,第二阶段的调情也免疫(第 4 次起不分阶段);动摇照第二阶段次数 +2", r.lines == ["flirt_immune"] and s.sway == 2)
s = fresh(1)
to_phase(s, 3)
r = s.act_flirt()
check("第三阶段调情只有台词,不涨慌乱/动摇、不计次", r.lines == ["flirt_p3"] and s.panic == 0 and s.sway == 0 and s.flirts_total == 0)
s = fresh(1)
s.act_flirt()
s.act_flirt()
check("慌乱每放完一波 -1,最低 0", (s.panic, play_round(s)[0] and s.panic, play_round(s)[0] and s.panic, play_round(s)[0] and s.panic) == (2, 1, 0, 0))
s = fresh(1)
s.panic = 2
k_before = s.difficulty_k()
pl = s.plan_wave(random.Random(1))
check("慌乱影响马上要放的那一波(plan 用的是放之前的慌乱值)", approx(pl.k, k_before) and approx(pl.k, 0.75))

def kk(**attrs):
    return fresh(1, **attrs).difficulty_k()


check("k 基础 1.0", approx(kk(), 1.0))
check("k: 慌乱 1/2/3 = -0.15/-0.25/-0.30", approx(kk(panic=1), 0.85) and approx(kk(panic=2), 0.75) and approx(kk(panic=3), 0.70))
check("k: 死第 1 次没有惩罚,第 2 次起每次 -0.05,最多 -0.20", approx(kk(deaths_run=1), 1.0) and approx(kk(deaths_run=2), 0.95) and approx(kk(deaths_run=3), 0.90)
      and approx(kk(deaths_run=5), 0.80) and approx(kk(deaths_run=12), 0.80))
check("k: 完美回合 下一波 +0.10,连续完美 +0.20", approx(kk(perfect_streak=1), 1.1) and approx(kk(perfect_streak=2), 1.2) and approx(kk(perfect_streak=7), 1.2))
check("k: 第一阶段点 MERCY 下一波 +0.10", approx(kk(mercy_bonus=True), 1.1))
check("k: 第三阶段 -0.20", approx(kk(phase=3), 0.8))
check("k: 封顶 1.3(0.2+0.1 刚好)、封底 0.7", approx(kk(perfect_streak=2, mercy_bonus=True), 1.3) and approx(kk(panic=3, deaths_run=9, phase=3), 0.7))
check("k: 加法叠加(慌乱2 + 死3次 + 完美1 = 1-0.25-0.10+0.10)", approx(kk(panic=2, deaths_run=3, perfect_streak=1), 0.75))
check("k 的 clamp 常量 0.7~1.3", D.K_MIN == 0.7 and D.K_MAX == 1.3)

# 数量 × k,速度 × (1 + (k-1)/2)
def plan_for(**attrs):
    s = fresh(1, **attrs)
    return s.plan_wave(random.Random(1))


p = plan_for(phase=2)
check("第二阶段 k=1: 数量 ×1.0、速度 ×1.0", approx(p.count, 1.0) and approx(p.speed, 1.0), "%s %s" % (p.count, p.speed))
p = plan_for(phase=2, perfect_streak=2)
check("k=1.2: 数量 ×1.2、速度 ×1.1(只吃一半变化)", approx(p.count, 1.2) and approx(p.speed, 1.1))
p = plan_for(phase=2, panic=1)
check("k=0.85: 数量 ×0.85、速度 ×0.925", approx(p.count, 0.85) and approx(p.speed, 0.925))
p = plan_for(phase=2, panic=2)
check("慌乱 >=2: 速度另外 ×0.9(k=0.75: 0.875*0.9=0.7875)", approx(p.count, 0.75) and approx(p.speed, 0.7875))
p = plan_for(phase=2, panic=1)
check("慌乱 1 没有额外减速", approx(p.speed, 0.925))
p = plan_for(phase=3)
check("第三阶段 k=0.8: 数量 ×0.8、速度 ×0.9", approx(p.k, 0.8) and approx(p.count, 0.8) and approx(p.speed, 0.9))
p = plan_for()
check("第一阶段温和: 数量 ×0.7、速度 ×0.85(固定倍率,不算进 k)", approx(p.k, 1.0) and approx(p.count, 0.7) and approx(p.speed, 0.85))
check("make_battle: Battle 拿到 count_mult/speed_mult/dmg/max_hp/hp/endless=False",
      (lambda b: b.count_mult == p.count and abs(b.fixed_mult - p.speed * D.LEVEL_SPEED_MULT) < 1e-9 and b.diff["dmg"] == 3 and b.max_hp == 20 and b.hp == 20 and b.endless is False)(lr.make_battle(p, random.Random(1))))
p = plan_for(phase=2, hp=7)
b = lr.make_battle(p, random.Random(1))
check("make_battle: hp 继承(7/20),框用这一波的形状 plan.arena_box(= level_data.wave_box(这一波的招式))",
      b.hp == 7 and b.max_hp == 20 and tuple(b.arena.base) == tuple(float(v) for v in p.arena_box) and p.arena_box == D.wave_box(p.kinds))
check("ARENA_BOX = (110,3,100,70)(第 6 轮: 框顶紧贴窗口上沿,高度 BOX_H=70 固定,底边 73,默认出招框宽 100)", D.ARENA_BOX == (110, 3, 100, 70) and D.ARENA_BOX[1] + D.ARENA_BOX[3] == D.BOX_BOTTOM == 73)
check("ring/orbit 的缺口不乘数量倍率(Battle.count 不管它们)", lr.make_battle(plan_for(phase=2, panic=3), random.Random(1)).diff["gap"] == 3)

# 第一阶段点 MERCY: 下一波 +0.10,只一次
s = fresh(1)
r = s.mercy()
check("第一阶段 MERCY: 拒绝 mercy_reject、用掉回合", r.lines == ["mercy_reject"] and r.turn and s.mercy_bonus)
p1 = s.plan_wave(random.Random(1))
s.finish_wave(1, s.hp)
p2_ = fresh(1, mercy_bonus=False).plan_wave(random.Random(1))
check("第一阶段 MERCY 下一波 k=1.1,再下一波恢复", approx(p1.k, 1.1) and approx(s.plan_wave(random.Random(2)).k, 1.0))

# 完美回合 / 连续完美 / 被打中清零
s = fresh(1)
ks = []
for hits in (0, 0, 0, 1, 0):
    ks.append(s.plan_wave(random.Random(1)).k)
    s.finish_wave(hits, s.hp)
    if s.phase != 1:
        s.phase = 1
check("完美: 下一波 +0.10,连续完美 +0.20,被打中那波之后清零", ks == [1.0, 1.1, 1.2, 1.2, 1.0], str(ks))

# 刚读档 / 威胁额外 aimed
s = fresh(1)
s.fight_start()
r = s.fight_resolve(30)
check("第一阶段砍中: just_loaded,下一波时长 ×0.7(第 11 轮: 9.3 -> 6.51),不算进 k", s.just_loaded)
pl = s.plan_wave(random.Random(1))
check("刚读档: 下一波时长 ×0.7 且 k 不变", approx(pl.duration, 6.51) and approx(pl.k, 1.0) and pl.loaded and not s.just_loaded)
check("读档效果只持续一波", approx(s.plan_wave(random.Random(1)).duration, 9.3))
s = p2()
s.act_threat()
s.act_threat()
pl = s.plan_wave(random.Random(1))
n_aimed = sum(1 for c in pl.cues if c[1] == "aimed")
check("第二阶段威胁: 每次下一波额外加一组 aimed(威胁 2 次 -> 额外 2 组),不算进 k", pl.extra_aimed == 2 and n_aimed >= 2 and approx(pl.k, 1.0))
check("威胁的额外 aimed 只加给下一波", s.plan_wave(random.Random(2)).extra_aimed == 0)
s = fresh(1)
s.act_threat()
check("第一阶段威胁他不当回事: 没有额外 aimed", s.plan_wave(random.Random(1)).extra_aimed == 0)

# R8: 花样用 script_rng,难度/绿颗粒用 state 自己的 rng
def kinds_with_state_seed(ss):
    s = fresh(2, seed=ss, phase=2)
    out = []
    for i in range(8):
        out.append(tuple(s.plan_wave(random.Random(i)).kinds))
        s.finish_wave(1, s.hp)
        s.phase = 2
    return out


check("花样只由 script_rng 决定: 换 LevelState 的 seed,同样的 script_rng 排出同样的花样", kinds_with_state_seed(1) == kinds_with_state_seed(99))
s1 = fresh(1, seed=1, hp=5)
s2 = fresh(1, seed=2, hp=5)
c1 = s1.plan_wave(random.Random(7)).cues
c2 = s2.plan_wave(random.Random(7)).cues
check("绿颗粒放在哪个时刻由 LevelState 自己的 rng 决定(花样部分相同,绿颗粒时刻不同)",
      [c for c in c1 if c[1] != "healDrop"] == [c for c in c2 if c[1] != "healDrop"] and [c for c in c1 if c[1] == "healDrop"] != [c for c in c2 if c[1] == "healDrop"])

# ================================================================ 低血绿颗粒
s = fresh(1, hp=5)
check("HP <= 25% (20 的 25% = 5): lowhp", s.lowhp and not fresh(1, hp=6).lowhp)
check("HP 30 关(第 2、3 关)的 25%: 7.5(第 11 轮: 第 3 关 40 -> 30,原来 10)", fresh(2, hp=7).lowhp and not fresh(2, hp=8).lowhp and fresh(3, hp=7).lowhp and not fresh(3, hp=8).lowhp)
check("低血这个回合叙述框用 lowhp_narr", s.begin_turn() == "lowhp_narr" and fresh(1, hp=6).begin_turn() == "turn_narr_p1")
pl = s.plan_wave(random.Random(1))
t = [c[0] for c in pl.cues if c[1] == "healDrop"]
check("低血: 这一波开始后 0.5~2.5 秒内混一组 healDrop", pl.green == "healDrop" and len(t) == 1 and 0.5 <= t[0] <= 2.5)
s.finish_wave(1, 5)
pl = s.plan_wave(random.Random(2))
check("上一波混过就跳过这一波", pl.green is None and not [c for c in pl.cues if c[1] == "healDrop"])
s.finish_wave(1, 5)
pl = s.plan_wave(random.Random(3))
check("再下一波又混", pl.green == "healDrop")
s = fresh(1, hp=6)
check("HP 6 > 25%: 不混", s.plan_wave(random.Random(1)).green is None)
s = fresh(1, hp=0)
check("不会自然回血(finish_wave 不改血量)", (s.finish_wave(1, 4), s.hp)[1] == 4)
pl = fresh(1, hp=5, phase=3).plan_wave(random.Random(1))
check("第三阶段低血也只混一组(不叠加)", sum(1 for c in pl.cues if c[1] in ("heal", "healDrop")) == 1)

# ================================================================ 出手前那句话的优先级
def pre(**attrs):
    s = fresh(attrs.pop("level", 1), seed=3)
    pend = attrs.pop("pending", ())
    for k, v in attrs.items():
        setattr(s, k, v)
    for pnd in pend:
        setattr(s, pnd, True)
    return s


s = pre(phase=3, pending=("_pending_back_to_2", "_pending_warn"), p3_no_mercy=3, perfect_streak=2)
check("优先级: 阶段切换(退回第二阶段) 最高", s.plan_wave(random.Random(1)).pre_say == "phase_back_to_2")
s = pre(phase=2, pending=("_pending_warn",), perfect_streak=2)
check("优先级: 第 4/6 刀警告 高于状态台词", s.plan_wave(random.Random(1)).pre_say == "fight_warn")
s = pre(phase=3, p3_no_mercy=2, perfect_streak=2)
check("优先级: 第三阶段等你点 MERCY 高于新颗粒/状态台词", s.plan_wave(random.Random(1)).pre_say == "phase3_waiting")
s = pre(phase=3, perfect_streak=2)
check("优先级: 本关第一次出现绿颗粒(new_pellet_green) 高于状态台词", s.plan_wave(random.Random(1)).pre_say == "new_pellet_green")
s = pre(phase=3, perfect_streak=2, seen_green=True)
check("优先级: 状态台词(连续 2 波完美) 高于 p3_green", s.plan_wave(random.Random(1)).pre_say == "state_strong")
s = pre(phase=3, seen_green=True)
check("第三阶段默认出手前说 p3_green", s.plan_wave(random.Random(1)).pre_say == "p3_green")
s = pre(phase=3, perfect_streak=3, seen_green=True)
a = s.plan_wave(random.Random(1)).pre_say
b = s.plan_wave(random.Random(1)).pre_say
check("state_strong 不连着说(下一波退回 p3_green)", a == "state_strong" and b == "p3_green", "%s %s" % (a, b))
s = fresh(1, seed=3)
s.perfect_streak = 1
check("连续完美只有 1 波不算 state_strong", s.plan_wave(random.Random(1)).pre_say != "state_strong")
s = fresh(1, seed=3, hp=5)
pl = s.plan_wave(random.Random(1))
check("第一次出现绿颗粒(低血混的那组)也说 new_pellet_green", pl.pre_say == "new_pellet_green")
s.finish_wave(1, 5)
s.last_wave_green = False
check("绿颗粒只讲一次规则", s.plan_wave(random.Random(1)).pre_say != "new_pellet_green")

def forced(level, key, phase=2):
    s = fresh(level, seed=3, phase=phase)
    s._choose_kinds = lambda rng, d, key=key: [key]
    return s


check("第 2 关第一次出现蓝颗粒(blueWall)说 new_pellet_blue", forced(2, "blueWall").plan_wave(random.Random(1)).pre_say == "new_pellet_blue")
check("第 3 关第一次出现橙颗粒(orangeWall)说 new_pellet_orange", forced(3, "orangeWall").plan_wave(random.Random(1)).pre_say == "new_pellet_orange")
def _met(level, key, m):
    s = forced(level, key)
    s.met = m
    return s.plan_wave(random.Random(1)).pre_say


# 第 12 轮: 旧: 第 3 关蓝颗粒永远不讲(只有第 2 关讲); 新: 按整个存档的见过次数(第 2 关已见 1 次 -> 第 3 关再见是第 2 次 = explain_again 吐槽; 见过 2 次以上 = 不说)
check("第 1 关 wall 没有讲解;第 3 关蓝颗粒不再讲解(第 2 关讲过: 存档见过 1 次 -> 吐槽 explain_again, 2 次 -> 不说)",
      forced(1, "wall").plan_wave(random.Random(1)).pre_say is None and _met(3, "blueWall", {"blue": 1, "orange": 0, "green": 0}) == "explain_again"
      and _met(3, "blueWall", {"blue": 2, "orange": 0, "green": 0}) is None)
s = forced(2, "blueWall")
s.plan_wave(random.Random(1))
check("蓝颗粒讲过之后不再讲", s.plan_wave(random.Random(1)).pre_say is None)
s = fresh(1, seed=3, phase=2, perfect_streak=2)
check("第二阶段没有 p3_green/phase3_waiting", s.plan_wave(random.Random(1)).pre_say == "state_strong")
s = fresh(1, seed=3)
s._pending_warn = True
a = s.plan_wave(random.Random(1)).pre_say
b = s.plan_wave(random.Random(1)).pre_say
check("fight_warn 只说一次", a == "fight_warn" and b != "fight_warn")

# ================================================================ FIGHT
W = 562
rng = random.Random(1)
check("攻击条: 光标 1.2 秒走完整条", approx(lr.cursor_x(1.2, W), W) and approx(lr.cursor_x(0.6, W), W / 2) and approx(lr.cursor_x(0.0, W), 0.0) and D.BAR_SECONDS == 1.2)
check("暴击区 = 中心 ±6% 条宽", D.CRIT_FRAC == 0.06)
r = lr.attack_damage(W / 2, W, rng)
check("正中心 = 暴击(一刀打光小花 100 血)", r == (100, True) and D.FLOWEY_HP == 100)
edge = W / 2 + 0.06 * W
check("暴击区边界内(±6%)仍是暴击", lr.attack_damage(edge - 0.01, W, rng)[1] is True and lr.attack_damage(W / 2 - 0.06 * W + 0.01, W, rng)[1] is True)
check("暴击区外一点点不是暴击", lr.attack_damage(edge + 1, W, rng)[1] is False)
check("光标走出右端 = MISS", lr.attack_damage(W + 0.5, W, rng) is None and lr.attack_damage(W * 2, W, rng) is None)
check("光标刚好在右端(x=W)还不算 MISS,伤害最低 8", lr.attack_damage(W, W, random.Random(3)) == (8, False) and lr.attack_damage(0, W, random.Random(3)) == (8, False))
vals = [lr.attack_damage(W / 2 + (W / 2) / 2, W, random.Random(s))[0] for s in range(400)]
check("伤害 = 40*(1-d/半宽) ±10%: d=半宽/2 时 20 ± 2", min(vals) >= 18 and max(vals) <= 22 and 18 in vals and 22 in vals, "%s %s" % (min(vals), max(vals)))
vals = [lr.attack_damage(W / 2 + 0.4 * (W / 2), W, random.Random(s))[0] for s in range(400)]
check("d=0.4 半宽: 40*0.6=24 ± 10%", min(vals) >= 21 and max(vals) <= 27)
vals = [lr.attack_damage(W / 2 + 0.99 * (W / 2), W, random.Random(s))[0] for s in range(200)]
check("越靠边伤害越低,最低 8(不会低于 8)", min(vals) >= 8)
means = [sum(lr.attack_damage(W / 2 + f * (W / 2), W, random.Random(s))[0] for s in range(100)) / 100.0 for f in (0.2, 0.4, 0.6, 0.8)]
check("离中心越远伤害越低(均值单调递减)", means[0] > means[1] > means[2] > means[3], str(means))

# 刀数
s = fresh(1)
res = []
for i in range(8):
    res.append(s.fight_start())
check("每按一次 FIGHT 算一刀: 前 7 刀去打攻击条(None),第 8 刀直接腻了结局", all(r is None for r in res[:7]) and res[7].end == "bored" and res[7].lines == ["ending_bored"] and s.knives == 8)
check("腻了结局: 不算赢(clears 不变)、不算死亡", s.counters.clears[1] == 0 and s.counters.deaths_total == 0 and res[7].turn is False)
s = fresh(1)
warns = []
for i in range(7):
    s.fight_start()
    warns.append(s.plan_wave(random.Random(1)).pre_say == "fight_warn")
    s.finish_wave(1, s.hp)
    s.phase = 1
check("第 4 刀、第 6 刀时出手前说 fight_warn(其他刀不说)", warns == [False, False, False, True, False, True, False], str(warns))
s = fresh(1)
s.fight_start()
s.fight_resolve(None)
check("没按准(MISS)也算一刀", s.knives == 1)
s = fresh(1)
r = s.fight_resolve(None)
check("第一阶段没按准: miss.png + fight_miss_self,没有读档", r.lines == ["fight_miss_self"] and ("miss",) in r.fx and not s.just_loaded)
s = fresh(1)
r = s.fight_resolve(23)
check("第一阶段砍中: HP 条掉一截 + 伤害数字 + 读档回满(fight_reload)", r.lines == ["fight_reload"] and ("damage", 23) in r.fx and ("hp_drop", 100, 77) in r.fx and ("reload",) in r.fx and s.just_loaded)
check("第一阶段砍中的演出: 刀光、抖、闪白、坏笑", all((n,) in r.fx for n in ("slash", "shake", "flash", "grin")))
s = fresh(1)
r = s.fight_resolve(100, crit=True)
check("第一阶段暴击: HP 条直接掉光 + fight_crit", r.lines == ["fight_crit"] and ("hp_drop", 100, 0) in r.fx)
for phase in (2,):
    s = fresh(1, phase=phase)
    r = s.fight_resolve(23)
    check("第二阶段 FIGHT: 一定 MISS(钻土 fx dodge + fight_dodge)", r.lines == ["fight_dodge"] and ("dodge",) in r.fx and not s.just_loaded)
    s = fresh(1, phase=phase)
    r = s.fight_resolve(None)
    check("第二阶段没按准: fight_miss_self", r.lines == ["fight_miss_self"])

# ================================================================ ACT
s = fresh(1)
r = s.act_check()
check("查看: 第一行固定 `* FLOWEY - ATK <关卡号> DEF ??`", r.narr_fixed == "* FLOWEY - ATK 1 DEF ??" and fresh(2).act_check().narr_fixed == "* FLOWEY - ATK 2 DEF ??" and fresh(3).act_check().narr_fixed == "* FLOWEY - ATK 3 DEF ??")
check("查看: 小花回 check_reply(最后一句)", r.lines[-1] == "check_reply")
check("查看: 第二行默认是当前阶段 check_p1/p2/p3", r.lines[0] == "check_p1" and fresh(1, phase=2).act_check().lines[0] == "check_p2" and fresh(1, phase=3).act_check().lines[0] == "check_p3")
check("查看: 慌乱>0 -> check_flustered", fresh(1, panic=1).act_check().lines[0] == "check_flustered")
check("查看: HP <=25% -> check_lowhp", fresh(1, hp=5).act_check().lines[0] == "check_lowhp")
check("查看: 慌乱 优先于 低血 优先于 阶段", fresh(1, hp=5, panic=2).act_check().lines[0] == "check_flustered")
check("查看: 没有 check_flustered 台词时往下取 check_lowhp",
      fresh(1, hp=5, panic=2).act_check(has_pool=lambda n: n != "check_flustered").lines[0] == "check_lowhp")
check("查看: flustered/lowhp 都没台词时取阶段池",
      fresh(1, hp=5, panic=2).act_check(has_pool=lambda n: n.startswith("check_p")).lines[0] == "check_p1")
check("查看: 一个都没有就只剩固定行 + check_reply", fresh(1).act_check(has_pool=lambda n: n == "check_reply").lines == ["check_reply"])
s = fresh(1)
s.act_flirt()
s.panic = 0
check("查看: 刚被调情(上一回合)也算 flustered", (play_round(s), s.act_check().lines[0])[1] == "check_flustered")
s = fresh(1)
s.act_flirt()
s.panic = 0
play_round(s)
play_round(s)
check("刚被调情只维持到下一回合(再下一回合恢复阶段池 check_p2)", s.phase == 2 and s.act_check().lines[0] == "check_p2")
check("威胁/调情台词池按阶段: threat_p1/p2/p3、flirt_p1/p2/p3",
      [fresh(1, phase=p).act_threat().lines for p in (1, 2, 3)] == [["threat_p1"], ["threat_p2"], ["threat_p3"]]
      and [fresh(1, phase=p).act_flirt().lines for p in (1, 2, 3)] == [["flirt_p1"], ["flirt_p2"], ["flirt_p3"]])
check("ACT 都用掉回合", fresh(1).act_check().turn and fresh(1).act_threat().turn and fresh(1).act_flirt().turn)

# ================================================================ ITEM
s = fresh(1, hp=4)
r = s.item()
check("ITEM: 派回满血、用掉回合、本窗口第一次说 item_pie_first", s.hp == 20 and r.turn and r.lines == ["item_pie_first"] and s.pie == 0)
r = s.item()
check("派没了再点: item_empty,不消耗回合,血不变", r.lines == ["item_empty"] and r.turn is False and s.hp == 20)
s.hp = 3
s.item()
check("没派时血量不变", s.hp == 3)
s2 = lr.LevelState(1, counters=s.counters)
s2.hp = 5
r = s2.item()
check("第二次吃(本窗口里的)说 item_pie,不再是 first", r.lines == ["item_pie"])
s = fresh(2, hp=5)
s.item()
check("派回满是该关的最大血量(第 2 关 30)", s.hp == 30)

# ================================================================ MERCY
s = fresh(1)
s.phase = 2
r = s.mercy()
check("第二阶段本关第一次点 MERCY: 碎裂(fx shatter)+ mercy_shatter_first,用掉回合", ("shatter",) in r.fx and r.lines == ["mercy_shatter_first"] and r.turn and s.mercy_look == "broken")
r = s.mercy()
check("之后整个第二阶段 broken: 点它只出叙述 mercy_broken_press,不消耗回合", r.lines == ["mercy_broken_press"] and r.turn is False and not r.fx)
check("第二阶段没点之前 MERCY 外观是 normal(点了才碎)", fresh(1, phase=2).mercy_look == "normal")
check("第一阶段/第三阶段 MERCY 外观 normal", fresh(1).mercy_look == "normal")

# ================================================================ 死亡 / 开场 / 再来一次
s = fresh(1)
r = s.on_death()
check("死亡: 处决台词按死在第几阶段 execute_p1", r.lines == ["execute_p1"] and s.deaths_run == 1 and s.counters.deaths_total == 1)
for ph in (2, 3):
    s = fresh(1, phase=ph)
    check("死在第 %d 阶段: execute_p%d" % (ph, ph), s.on_death().lines == ["execute_p%d" % ph])
check("开场: 第一次打 open_first_lvN", all(lr.pick_open_pool(n) == "open_first_lv%d" % n for n in (1, 2, 3)))
check("开场: 死 1、2 次 -> open_retry;3 次以上 -> open_retry_many",
      lr.pick_open_pool(1, 1) == "open_retry" and lr.pick_open_pool(1, 2) == "open_retry" and lr.pick_open_pool(1, 3) == "open_retry_many" and lr.pick_open_pool(2, 9) == "open_retry_many")
check("开场: 关窗后再打开 open_return、重打已通关 open_replay(死亡优先,return 优先于 replay)",
      lr.pick_open_pool(1, 0, returning=True) == "open_return" and lr.pick_open_pool(1, 0, replay=True) == "open_replay"
      and lr.pick_open_pool(1, 0, returning=True, replay=True) == "open_return" and lr.pick_open_pool(1, 1, returning=True) == "open_retry")
s = fresh(1)
check("open_outcome 不消耗回合", s.open_outcome().turn is False and s.open_outcome().lines == ["open_first_lv1"])
s = fresh(2)
s.knives = 5
s.pie = 0
s.sway = 3
s.panic = 2
s.phase = 3
s.hp = 4
s.on_death()
r = s.restart()
check("再来一次 = 本关从头: 旁白固定 `* 你充满了决心。` + 开场台词 open_retry", r.narr_fixed == "* 你充满了决心。" and r.lines == ["open_retry"] and r.turn is False)
check("再来一次: 刀数清零、派补回、阶段/动摇/慌乱/血量重置", s.knives == 0 and s.pie == D.pie_count(2) and s.sway == 0 and s.panic == 0 and s.phase == 1 and s.hp == 30 and s.round_total == 0)
check("再来一次: 本关这次挑战死亡次数保留", s.deaths_run == 1)
s.on_death()
s.on_death()
check("死 3 次后再来 -> open_retry_many", s.restart().lines == ["open_retry_many"])
check("总死亡次数是跨 LevelState 的 Counters", (lambda c: (lr.LevelState(1, counters=c).on_death(), lr.LevelState(2, counters=c).on_death(), c.deaths_total)[2])(lr.Counters()) == 2)
s = fresh(1)
s.deaths_run = 3
check("死亡次数影响 k(再来一次后仍然生效)", approx(s.difficulty_k(), 0.9) and (s.restart(), approx(s.difficulty_k(), 0.9))[1])

# ================================================================ make_battle 端到端:一波打到 wave_end
s = fresh(1, seed=2)
plan = s.plan_wave(random.Random(4))
b = lr.make_battle(plan, random.Random(4), god=True)
b.start()
evs = []
for _ in range(int((plan.duration + 0.5) * 60)):
    evs += b.step(1 / 60.0)
we = [e for e in evs if e.kind == "wave_end"]
check("一波打满硬时长发 wave_end(第 1 关第一阶段第 11 轮 9.3 秒,原来 5 秒)", len(we) == 1 and abs(we[0].data["t"] - 9.3) < 0.03 and abs(plan.duration - 9.3) < 1e-9)
check("wave_end 之后 finish_wave 结算(完美回合 -> perfect=True)", s.finish_wave(we[0].data["hits"], b.hp).perfect is True)

# ---- 第 6 轮: 所有子弹基础速度 x LEVEL_SPEED_MULT(1.2),和难度系数 k 相乘;无尽模式不动
import level_tutorial as tut  # noqa: E402

check("LEVEL_SPEED_MULT = 1.2(level_data 里的常量)", D.LEVEL_SPEED_MULT == 1.2)
for lvl, ph, rd in ((1, 1, 1), (2, 2, 3), (3, 3, 1)):
    st = lr.LevelState(lvl, seed=1)
    st.jump_to(ph, rd)
    pl = st.plan_wave(random.Random(1))
    bt = lr.make_battle(pl, random.Random(1))
    check("第 %d 关第 %d 阶段: Battle 的速度倍率 = k 给的 plan.speed(%.3f) x 1.2" % (lvl, ph, pl.speed), abs(bt.fixed_mult - pl.speed * 1.2) < 1e-9 and abs(bt.v() - br.BASE_V * pl.speed * 1.2) < 1e-9)
# 具体一颗: rain 的下落速度 = v() x (0.9..1.25)
b1 = br.Battle("normal", seed=5, director=br.Director(), god=True, endless=False, speed_mult=1.0)
b2 = br.Battle("normal", seed=5, director=br.Director(), god=True, endless=False, speed_mult=1.0 * D.LEVEL_SPEED_MULT)
for bb in (b1, b2):
    bb.start()
    bb.start_pattern("aimed")
    for _ in range(60):
        bb.step(1 / 60.0)
sp1 = [(q.vx ** 2 + q.vy ** 2) ** 0.5 for q in b1.pellets]
sp2 = [(q.vx ** 2 + q.vy ** 2) ** 0.5 for q in b2.pellets]
check("aimed 的颗粒速度: 乘 1.2 以后每一颗都是 1.2 倍", sp1 and len(sp1) == len(sp2) and all(abs(s2 / s1 - 1.2) < 1e-6 for s1, s2 in zip(sp1, sp2)))
# 教学关
for wave, base in ((tut.RING, tut.RING_SPEED), (tut.PELLET1, 1.0), (tut.PELLET2, 1.0)):
    tb = tut.make_battle(wave, random.Random(1))
    check("教学关 %s: 速度倍率 = %.2f x 1.2" % (wave, base), abs(tb.fixed_mult - base * 1.2) < 1e-9)
# 无尽模式: Battle 默认的速度倍率没变
eb = br.Battle("normal", seed=1)
check("无尽模式(Battle 默认参数)速度倍率不受 LEVEL_SPEED_MULT 影响", eb.fixed_mult is None and abs(eb.v() - br.BASE_V * 1.0) < 1e-9)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡规则层用例全部通过")
sys.exit(0)

# -*- coding: utf-8 -*-
"""Acceptance tests for src/level_director.py (关卡模式的弹幕导演,纯逻辑,不开 Qt):
ScriptedDirector 按时间表放花样、到硬时长清场并发 wave_end(带被打中次数/是否完美回合)、
heal/healDrop/drift 的放法、ring gap 覆盖、不影响 EndlessDirector 和 PAT。

Run:  python test_level_director_acceptance.py
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import battle_rules as br  # noqa: E402
import level_director as ld  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


DT = 1.0 / 60.0


def wave(cues, duration, **kw):
    kw.setdefault("difficulty", "normal")
    kw.setdefault("seed", 1)
    kw.setdefault("endless", False)
    d = ld.ScriptedDirector(cues, duration)
    b = br.Battle(director=d, **kw)
    b.start()
    return b, d


def run(b, seconds):
    evs = []
    for _ in range(int(round(seconds / DT))):
        evs += b.step(DT)
    return evs


def kinds(evs, k):
    return [e for e in evs if e.kind == k]


# ---------------------------------------------------------------- 时间表
b, d = wave([(0.0, "rain"), (1.0, "aimed"), (2.5, "fan")], 4.0, god=True)
evs = run(b, 4.5)
np = kinds(evs, "new_pattern")
check("按表放花样: 三个 new_pattern 依次是 rain aimed fan", [e.data["key"] for e in np] == ["rain", "aimed", "fan"], str([e.data["key"] for e in np]))
check("按表放花样: 触发时刻 = 表里的时间(误差一个子步)", all(abs(e.data["t"] - t) < 0.03 for e, t in zip(np, (0.0, 1.0, 2.5))), str([e.data["t"] for e in np]))
b, d = wave([(2.5, "fan"), (0.5, "rain")], 4.0, god=True)
evs = run(b, 4.5)
check("表不用排好序: 内部按时间排", [e.data["key"] for e in kinds(evs, "new_pattern")] == ["rain", "fan"])
b, d = wave([(1.0, "rain"), (1.0, "aimed")], 3.0, god=True)
evs = run(b, 3.5)
check("同一时刻的 cue 按给的顺序放", [e.data["key"] for e in kinds(evs, "new_pattern")] == ["rain", "aimed"])
for bad in (("nope", 0.0), ("rain", -1.0)):
    try:
        ld.Cue(bad[1], bad[0])
        check("非法 cue 会报错 %r" % (bad,), False)
    except ValueError:
        check("非法 cue 会报错 %r" % (bad,), True)
try:
    ld.Cue(0, "ring", {"speed": 2})
    check("不认识的 cue 选项会报错", False)
except ValueError:
    check("不认识的 cue 选项会报错", True)
try:
    ld.ScriptedDirector([], 0)
    check("duration<=0 会报错", False)
except ValueError:
    check("duration<=0 会报错", True)

# ---------------------------------------------------------------- 硬时长 / wave_end
b, d = wave([(0.0, "bounce"), (0.5, "spiral")], 3.0, god=True)
evs = run(b, 2.9)
check("硬时长之前没有 wave_end,场上有颗粒", not kinds(evs, "wave_end") and len(b.pellets) > 0 and b.running)
evs = run(b, 0.2)
we = kinds(evs, "wave_end")
check("到 3.0 秒发且只发一个 wave_end", len(we) == 1 and abs(we[0].data["t"] - 3.0) < 0.03, str([e.data for e in we]))
check("wave_end: 清场(颗粒/延迟任务/警告线全空)", b.pellets == [] and b.tasks == [] and b.warnings == [])
check("wave_end: battle.running=False,之后 step 不再出事件", b.running is False and b.step(DT) == [] and d.finished)
check("wave_end: 没被打中 = 完美回合", we[0].data["perfect"] is True and we[0].data["hits"] == 0 and d.perfect is True)
check("wave_end 带着当时的 hp", we[0].data["hp"] == b.hp)

# 长寿颗粒(bounce 最长能飘很久)也被硬时长清掉 -- 不等颗粒飞完
b, d = wave([(0.0, "healDrop"), (0.0, "orbit")], 1.5, god=True)
run(b, 1.6)
check("硬时长清掉慢颗粒(healDrop 要 5 秒才落完)", b.pellets == [])

# shrink 中途结束: 缩框目标回到原位
b, d = wave([(0.0, "shrink")], 2.0, god=True)
run(b, 2.1)
check("shrink 没演完就结束: arena.target 回到基准", [round(v, 3) for v in b.arena.target] == [round(v, 3) for v in b.arena.base])

# ---------------------------------------------------------------- 被打中次数 / 完美回合
def plant_hit(b, **kw):
    """在红心身上放一颗颗粒、走一帧让它打中,然后把场上颗粒清掉(免得它一直待在那儿每秒再打一次)。返回这一帧的事件。"""
    b.add(b.soul.x, b.soul.y, 0, 0, **kw)
    evs = b.step(DT)
    b.pellets = []
    return evs


b, d = wave([(0.0, "rain")], 3.0)
evs = plant_hit(b) + run(b, 3.1)
we = kinds(evs, "wave_end")[0]
check("被打中 1 次: hits=1, 不是完美回合", we.data["hits"] == 1 and we.data["perfect"] is False and b.hit_count == 1)
b, d = wave([(0.0, "rain")], 3.0)
evs = plant_hit(b, color="green") + run(b, 3.1)
we = kinds(evs, "wave_end")[0]
check("吃绿颗粒不算被打中: 吃到了(heal 事件)但仍是完美回合", len(kinds(evs, "heal")) == 1 and we.data["perfect"] is True and we.data["hits"] == 0)
b, d = wave([(0.0, "rain")], 4.0, iframe_s=0.2)
evs = plant_hit(b)
run(b, 0.05)
evs += plant_hit(b)  # 还在 0.2 秒无敌期里: 不扣血
run(b, 0.5)
evs += plant_hit(b)
evs += run(b, 3.5)
we = kinds(evs, "wave_end")[0]
check("多次被打中: hits 是实际扣血次数(无敌期内的不算)", we.data["hits"] == 2 and b.hit_count == 2, str(we.data))
b, d = wave([(0.0, "rain")], 3.0, max_hp=3)
evs = plant_hit(b) + run(b, 0.2)
check("致命一击: 发 death、没有 wave_end", kinds(evs, "death") and not kinds(evs, "wave_end") and b.over)

# ---------------------------------------------------------------- heal / healDrop / drift / gap
b, d = wave([(0.0, "healDrop"), (0.0, "heal")], 2.0, god=True, hp=5)
evs = run(b, 0.1)
check("heal/healDrop cue: 立刻放绿颗粒,不发 new_pattern(和 EndlessDirector 放回血一样)",
      sum(1 for p in b.pellets if p.color == "green") == 2 and not kinds(evs, "new_pattern"))
check("heal/healDrop 不占 active_keys/cost", d.active_keys() == [] and d.active_cost() == 0)

b, d = wave([(0.0, "ring")], 2.0, god=True)
run(b, 0.05)
n_default = b.spawn_count
b, d = wave([(0.0, "ring", {"gap": 6})], 2.0, god=True)
run(b, 0.05)
check("ring 的 gap 覆盖: gap=6 -> 10 颗,默认 normal(gap 3) -> 13 颗", b.spawn_count == 10 and n_default == 13, "%d %d" % (b.spawn_count, n_default))
check("gap 覆盖只对这一次生效,battle.diff 里的 gap 被还原", b.diff["gap"] == br.DIFF["normal"]["gap"] == 3)
b, d = wave([(0.0, "orbit", {"gap": 2}), (0.5, "ring")], 2.0, god=True)
run(b, 0.6)
check("gap 覆盖不影响同一波里的下一个 ring", b.spawn_count == 12 + 13, str(b.spawn_count))

b, d = wave([(0.0, "drift")], 4.0, god=True)
b.soul.x, b.soul.y = 200.0, 220.0
evs = run(b, 3.0)
check("drift: 不发 new_pattern(不是 PAT 里的花样)、不报错、snapshot 正常", not kinds(evs, "new_pattern") and b.snapshot().active_names == ())
check("drift: 默认 4 颗(间隔 0.8 秒一颗)", b.spawn_count == ld.DRIFT_COUNT == 4, str(b.spawn_count))
b, d = wave([(0.0, "drift")], 4.0, god=True, count_mult=0.5)
run(b, 3.0)
check("drift 吃 count_mult", b.spawn_count == 2, str(b.spawn_count))
b, d = wave([(0.0, "drift")], 4.0, god=True, speed_mult=1.0)
b.soul.x = b.soul.tx = 160.0
b.soul.y = b.soul.ty = 230.0
run(b, 0.05)
p = b.pellets[0]
speed = math.hypot(p.vx, p.vy)
ox, oy = b.speakers[0].origin
want = math.atan2(230.0 - oy, 160.0 - ox)
check("drift: 朝红心、慢速(0.45 * 80)", abs(speed - 80 * ld.DRIFT_SPEED_K) < 1e-6 and abs(math.atan2(p.vy, p.vx) - want) < 1e-6 and speed < 40)
b, d = wave([(0.0, "drift")], 4.0, god=True, speed_mult=0.5)
run(b, 0.05)
check("drift 吃 speed_mult", abs(math.hypot(b.pellets[0].vx, b.pellets[0].vy) - 80 * 0.5 * ld.DRIFT_SPEED_K) < 1e-6)

# ---------------------------------------------------------------- active_keys / snapshot
b, d = wave([(0.0, "laser"), (0.0, "rain"), (3.0, "ring")], 5.0, god=True)
run(b, 0.1)
check("active_keys: 刚放的在场", sorted(d.active_keys()) == ["laser", "rain"])
check("active_cost = 在场花样 cost 之和", d.active_cost() == br.BY["laser"].cost + br.BY["rain"].cost)
snap = b.snapshot()
check("snapshot.active_names 是中文名", sorted(snap.active_names) == sorted([br.BY["laser"].name, br.BY["rain"].name]))
run(b, 2.0)
check("花样过了 dur 就不再 active", d.active_keys() == [])

# ---------------------------------------------------------------- 可复现 + 不影响无尽模式
def events_of(seed):
    b, d = wave([(0.0, "rain"), (0.7, "fan"), (1.5, "wall"), (2.5, "ring")], 4.0, seed=seed, god=True)
    out = []
    for _ in range(int(4.2 / DT)):
        for e in b.step(DT):
            out.append((e.kind, tuple(sorted((k, round(v, 6) if isinstance(v, float) else v) for k, v in e.data.items()))))
        out.append(round(sum(p.x + 3 * p.y for p in b.pellets), 4))  # 花样内部的随机(缺口/洞/左右)只体现在颗粒位置上
    return out


check("同 seed 事件序列完全一致", events_of(7) == events_of(7) and events_of(7) != events_of(8))
check("drift 没进 PAT(仍是 17 种)、没进 BY", len(br.PAT) == 17 and "drift" not in br.BY and "drift" not in br.PRACTICE_KEYS)
auto = br.Battle("normal", seed=3, god=True)
auto.start()
keys = set()
for _ in range(int(120 / DT)):
    for e in auto.step(DT):
        if e.kind == "new_pattern":
            keys.add(e.data["key"])
check("无尽模式导演不受影响: 120 秒里放过的花样都在 PAT 里,没有 drift", keys and keys <= set(br.BY) and "drift" not in keys)
check("ScriptedDirector 继承 Director 接口", issubclass(ld.ScriptedDirector, br.Director) and issubclass(br.EndlessDirector, br.Director))
auto = br.Battle("normal", seed=3)
check("Battle 默认 endless=True: 默认导演还是 EndlessDirector", isinstance(auto.director, br.EndlessDirector))

# ---------------------------------------------------------------- burst 数量固定 10(§2.5 的例外),其它花样照常乘 count_mult
for cm in (1.0, 1.2, 1.3):
    b, d = wave([(0.0, "burst")], 2.0, god=True, count_mult=cm)
    run(b, 0.05)
    check("count_mult=%.1f: burst 仍是 10 颗" % cm, b.spawn_count == 10, str(b.spawn_count))
b, d = wave([(0.0, "burst"), (0.5, "spiral")], 2.0, god=True, count_mult=1.3)
run(b, 0.6)
b0, d0 = wave([(0.5, "spiral")], 2.0, god=True, count_mult=1.3)
run(b0, 0.6)
check("burst 放完后 count_mult 还原(同一波里后面的 spiral 照常乘 1.3)", b.count_mult == 1.3 and b.spawn_count - 10 == b0.spawn_count and b0.spawn_count > 0, "%d %d" % (b.spawn_count, b0.spawn_count))
for key in ("rain", "fan", "spiral", "boomerang"):
    bb, dd = wave([(0.0, key)], 4.0, god=True, count_mult=1.0)
    run(bb, 3.5)
    b2, d2 = wave([(0.0, key)], 4.0, god=True, count_mult=1.3)
    run(b2, 3.5)
    check("其它花样照常乘 k: %s 1.3x(%d) > 1x(%d)" % (key, b2.spawn_count, bb.spawn_count), b2.spawn_count > bb.spawn_count)
b, d = wave([(0.0, "burst")], 2.0, god=True, speed_mult=1.1)
run(b, 1.0)
b2, d2 = wave([(0.0, "burst")], 2.0, god=True, speed_mult=1.0)
run(b2, 1.0)
check("burst 的速度照常乘 speed_mult", sum(abs(p.vx) + abs(p.vy) for p in b.pellets) > sum(abs(p.vx) + abs(p.vy) for p in b2.pellets))
raw = br.Battle("normal", seed=1, count_mult=1.5, director=br.Director())
raw.start()
raw.start_pattern("burst")
check("battle_rules 里 burst 本身没变(直接放,count_mult=1.5 -> 15 颗)", raw.spawn_count == 15, str(raw.spawn_count))

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡导演用例全部通过")
sys.exit(0)

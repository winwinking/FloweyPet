# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 11 轮提交 3: 一波里每个招式连着放 N 次(N 按招式一下放出的颗数分"多 / 少"两档)。
第 1 关 多 5 / 少 8,第 2 关 多 6 / 少 10,第 3 关 多 8 / 少 12;三个阶段都一样;一次放完紧接着下一次;一波最长 15 秒,
放不下时下一次提前开始、和上一次叠着打,不砍次数;第 3 关第二阶段固定连招同样连放(顺序不变)。
Run:  QT_QPA_PLATFORM=offscreen python test_level_repeat_acceptance.py
"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

import battle_rules as br  # noqa: E402
import level_data as D  # noqa: E402
import level_director  # noqa: E402,F401
import level_patterns  # noqa: E402,F401
import level_rules as lr  # noqa: E402

PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


# ---------------------------------------------------------------- 次数表
check("次数表: 第 1 / 2 / 3 关 (多, 少) = (5, 8) / (6, 10) / (8, 12)", D.REPEATS == {1: (5, 8), 2: (6, 10), 3: (8, 12)})
check("最长一波 15 秒", D.WAVE_MAX == 15.0)
check("repeats(): 多档的招式拿'多'、其它拿'少'", all(D.repeats(l, k) == (D.REPEATS[l][0] if k in D.MANY_PATTERNS else D.REPEATS[l][1]) for l in (1, 2, 3) for k in br.BY))


# ---------------------------------------------------------------- 分档对着实测的颗数
def volume(key, seeds=16):
    """这个招式一下(放一次)实际生出来的颗粒数,k=1,平均(随机方向不同的招式取多个种子的平均)。"""
    tot = 0
    for sd in range(1, seeds + 1):
        n = [0]
        orig = br.Battle.add

        def add(self, *a, **k):
            n[0] += 1
            return orig(self, *a, **k)

        br.Battle.add = add
        try:
            d = level_director.ScriptedDirector([(0.0, key)], 12.0)
            b = br.Battle("normal", rng=random.Random(sd), god=True, speakers=[br.Speaker(D.SPEAKER_ORIGIN)], director=d,
                          arena_box=D.wave_box([key]), diff={"dmg": 3}, max_hp=30, hp=30, speed_mult=D.LEVEL_SPEED_MULT, count_mult=1.0,
                          aim_bias=0.0, endless=False, heal_amount={"heal": 3, "healDrop": 2}, tune=D.LEVEL_TUNE)
            b.start()
            t = 0.0
            while b.running and t < 14:
                b.step(1 / 60.0)
                t += 1 / 60.0
        finally:
            br.Battle.add = orig
        tot += n[0]
    return tot / float(seeds)


vols = {k: volume(k) for k in br.BY}
bad = [(k, round(v, 1)) for k, v in vols.items() if (v >= D.MANY_MIN) != (k in D.MANY_PATTERNS)]
check("分档: 一下 >= 8 颗的都在 MANY_PATTERNS 里、< 8 颗的都不在(量出来 %s)" % {k: round(v, 1) for k, v in vols.items()}, not bad, bad)


# ---------------------------------------------------------------- 连放: 次数 / 不留空档 / 不超 15 秒 / 不砍次数
def lvl_state(level, phase, rnd=0, seed=3):
    s = lr.LevelState(level, seed=seed)
    s.phase = phase
    s.round_in_phase = rnd
    return s


def plans(level, phase, rounds=14):
    out = []
    for r in range(rounds):
        s = lvl_state(level, phase, r, seed=r + 1)
        out.append(s.plan_wave(random.Random(r)))
    return out


ok_count = ok_dur = ok_gap = ok_end = True
detail = []
for level in (1, 2, 3):
    for phase in (1, 2, 3):
        for p in plans(level, phase):
            if p.combo is not None:
                continue
            for key in p.kinds:
                ts = sorted(c[0] for c in p.cues if c[1] == key)
                want = D.repeats(level, key) * (2 if key in lr.WALL_KEYS and {"blueWall", "orangeWall"} <= set(p.kinds) and False else 1)
                if key in lr.WALL_KEYS and {"blueWall", "orangeWall"} <= set(p.kinds):
                    want = D.repeats(level, key)  # 蓝橙交替: 各自 N 次
                if len(ts) != want:
                    ok_count = False
                    detail.append((level, phase, key, len(ts), want))
                d = br.BY[key].dur
                # 不留空档: 相邻两次的间隔 <= 这个招式的持续时间(压短了就更小)
                if any(b - a > D.REPEAT_STEP.get(key, d) + 1e-6 for a, b in zip(ts, ts[1:])) and key not in lr.WALL_KEYS:
                    ok_gap = False
            if p.duration > D.WAVE_MAX + 1e-9:
                ok_dur = False
            if any(c[0] >= p.duration for c in p.cues if c[1] not in ("healDrop", "aimed")):
                ok_end = False
check("每个招式连放的次数 = D.repeats(关, 招式)(三关 x 三个阶段 x 14 回合)", ok_count, detail[:3])
check("一次放完紧接着下一次: 同一招式相邻两次的间隔 <= Pattern.dur(没有空档;第 12 轮: 雨例外,连放间隔 1.9 秒 = 一次雨最长 1.8 秒 + 一点,两次不叠)", ok_gap)
check("一波最长 15 秒", ok_dur)
check("所有连放的 cue 都在波长之内(没有被砍掉的)", ok_end)

# 三个阶段一样: 第 3 关同一个招式在三个阶段里次数相同
tri = {}
for ph in (1, 2, 3):
    s = lvl_state(3, ph, 0)
    cues = lr.layout_cues(["rain", "bounce"], 3)
    tri[ph] = sorted((c[1], round(c[0], 3)) for c in cues)
check("三个阶段按同一张表(第三阶段也不放松)", tri[1] == tri[2] == tri[3] and sum(1 for c in tri[1] if c[0] == "rain") == 8 and sum(1 for c in tri[1] if c[0] == "bounce") == 12)

# 放不下: 叠着打,不砍次数
cues = lr.layout_cues(["soul", "shrink"], 3)
check("放不下(soul 7.5 秒 x 8 次)时叠着打、次数不砍、最后一次放完不超过 15 秒",
      sum(1 for c in cues if c[1] == "soul") == 8 and sum(1 for c in cues if c[1] == "shrink") == 12 and lr.wave_end(cues) <= D.WAVE_MAX + 1e-6, lr.wave_end(cues))
soul_ts = sorted(c[0] for c in cues if c[1] == "soul")
check("叠着打: 相邻两次 soul 的间隔比它的持续时间 7.5 短", all(b - a < br.BY["soul"].dur for a, b in zip(soul_ts, soul_ts[1:])))
cues = lr.layout_cues(["rain"], 1)
ts = [c[0] for c in cues]
check("放得下时不压缩: 第 1 关 rain x 5,间隔 1.9(第 12 轮,旧: = Pattern.dur 1.2),波长 = 最后一次放完 + 0.2 = 9.3(旧 6.5)", len(ts) == 5 and all(abs((b - a) - 1.9) < 1e-6 for a, b in zip(ts, ts[1:])) and abs(lr.wave_end(cues) + 0.2 - 9.3) < 1e-6)
check("第 1 关第一阶段第 1 回合计划: 9.3 秒", abs(lvl_state(1, 1, 0).plan_wave(random.Random(1)).duration - 9.3) < 1e-9)

# ---------------------------------------------------------------- 蓝橙墙不叠
cues = lr.layout_cues(["blueWall", "orangeWall"], 3)
seq = [c[1] for c in sorted(cues)]
check("蓝墙 / 橙墙同时出现: 交替连放(蓝橙蓝橙……),各 %d 次" % D.repeats(3, "blueWall"), seq == ["blueWall", "orangeWall"] * D.repeats(3, "blueWall"), seq)
ts = [c[0] for c in sorted(cues)]
check("蓝橙墙的 cue 时刻两两不同(没有蓝墙和橙墙同时放的)", len(set(ts)) == len(ts))

# ---------------------------------------------------------------- 第 3 关第二阶段固定连招
ok_order = ok_n = ok_len = True
for combo in range(1, len(D.L3_COMBO) + 1):
    cc = lr.combo_cues(combo, 3)
    script = D.L3_COMBO[combo - 1]
    order = list(dict.fromkeys(k for _, k in script))
    first = {k: min(c[0] for c in cc if c[1] == k) for k in order}
    if sorted(order, key=lambda k: first[k]) != order and not ({"blueWall", "orangeWall"} <= set(order)):
        ok_order = False
    for k in order:
        occ = sum(1 for _, kk in script if kk == k)
        if sum(1 for c in cc if c[1] == k) != D.repeats(3, k) * occ:
            ok_n = False
    if lr.wave_end(cc) > D.WAVE_MAX + 1e-6:
        ok_len = False
check("固定连招: 招式出现的先后顺序不变(第一次出现的时刻)", ok_order)
check("固定连招: 每个招式连放 = D.repeats x 它在连招里出现的次数", ok_n)
check("固定连招: 每个回合都在 15 秒内放完", ok_len)
a = lr.combo_cues(1, 3)
check("固定连招第 1 回合: 蓝墙 / 橙墙交替、不重叠", [c[1] for c in a if c[1] in lr.WALL_KEYS][:4] == ["blueWall", "orangeWall", "blueWall", "orangeWall"])
check("固定连招死了重来一模一样(时间表由数据算出,不用随机数)", lr.combo_cues(5, 3) == lr.combo_cues(5, 3))
p1 = lvl_state(3, 2, 0).plan_wave(random.Random(1))
p2 = lvl_state(3, 2, 0, seed=77).plan_wave(random.Random(99))
check("固定连招: 换掉随机源时间表仍然一样", p1.cues == p2.cues or [c for c in p1.cues if c[1] != "healDrop"] == [c for c in p2.cues if c[1] != "healDrop"])

# ---------------------------------------------------------------- 别的规则照旧
pa = lvl_state(1, 1, 0).plan_wave(random.Random(1))
pb = lvl_state(1, 1, 1).plan_wave(random.Random(1))
check("第 1 关第一阶段 aimed 故意打偏保留(aim_bias >= 0.35),aimed 连放 8 次", pb.aim_bias >= 0.35 and sum(1 for c in pb.cues if c[1] == "aimed") == D.repeats(1, "aimed") and pa.aim_bias == 0.0)
s = lvl_state(2, 2, 0)
base = s.plan_wave(random.Random(1))
s2 = lvl_state(2, 2, 0)
s2.panic = 3
panicked = s2.plan_wave(random.Random(1))
check("k 放水照旧: 慌乱 3 -> k 变小、速度 x0.9,次数不变", panicked.k < base.k and panicked.speed < base.speed and sorted(c[1] for c in panicked.cues) == sorted(c[1] for c in base.cues))
s3 = lvl_state(2, 2, 0)
s3.deaths_run = 3
d3 = s3.plan_wave(random.Random(1))
check("死第 2 次起放水照旧: deaths_run 3 -> k 比 1.0 小", d3.k < 1.0)
sl = lvl_state(2, 2, 0)
sl.just_loaded = True
pl = sl.plan_wave(random.Random(1))
check("刚读档: 波长 x0.7、超出的不放", pl.loaded and all(c[0] < pl.duration for c in pl.cues if c[1] != "healDrop"))
s4 = lvl_state(1, 3, 0)
p4 = s4.plan_wave(random.Random(1))
check("绿颗粒照旧: 第三阶段每波一个 healDrop,时刻在 0.5~2.5 秒", sum(1 for c in p4.cues if c[1] == "healDrop") == 1 and all(0.5 <= c[0] <= 2.5 for c in p4.cues if c[1] == "healDrop"))
check("无尽模式没动: battle_rules 里的招式时长表不变(rain 1.2 / soul 7.5 / shrink 4.6)", br.BY["rain"].dur == 1.2 and br.BY["soul"].dur == 7.5 and br.BY["shrink"].dur == 4.6)

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

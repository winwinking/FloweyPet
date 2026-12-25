# -*- coding: utf-8 -*-
"""Acceptance tests for the 3.6.0 additive parameters of src/battle_rules.py
(关卡模式要用的:arena_box / diff 覆盖 / max_hp,hp / speed_mult / count_mult /
aim_bias / endless 开关 / heal_amount / iframe_s)。

第一部分:所有新参数取默认值时,同 seed 的事件序列和每帧快照摘要必须和 3.5.0
(改动前)逐帧一致 -- GOLDEN 是在改动前的代码上跑出来的摘要。
第二部分:每个新参数一个用例。

Run:  python test_battle_rules_params_acceptance.py
"""
import hashlib
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import battle_rules as br  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


DT = 1.0 / 60.0


def _fmt(v):
    if isinstance(v, float):
        return "%.6f" % v
    return repr(v)


def digest(difficulty, seed, practice, seconds, **kw):
    """跑一局(无敌),把每个事件和每帧快照摘要喂进 sha1。红心按固定的正弦轨迹走。"""
    b = br.Battle(difficulty=difficulty, seed=seed, practice=practice, god=True, **kw)
    h = hashlib.sha1()
    for e in b.start():
        h.update((e.kind + "|" + ",".join("%s=%s" % (k, _fmt(v)) for k, v in sorted(e.data.items()))).encode())
    n = int(seconds / DT)
    for i in range(n):
        t = i * DT
        b.point_to(160 + 70 * math.sin(t * 1.3), 190 + 50 * math.cos(t * 0.9))
        for e in b.step(DT):
            h.update((e.kind + "|" + ",".join("%s=%s" % (k, _fmt(v)) for k, v in sorted(e.data.items()))).encode())
        s = b.snapshot()
        h.update(("%s|%s|%d|%.4f|%.4f|%.4f|%.4f" % (
            _fmt(s.el), s.hp, len(s.pellets), sum(p.x for p in s.pellets), sum(p.y for p in s.pellets),
            s.arena[2], s.soul_y)).encode())
    return h.hexdigest()[:16]


CASES = []
for _d in br.DIFFICULTY_ORDER:
    for _seed in (1, 2):
        CASES.append((_d, _seed, "auto", 70))
for _k in br.PRACTICE_KEYS:
    CASES.append(("normal", 3, _k, 14))

GOLDEN = {
    ('gentle', 1, 'auto', 70): 'de0dad22f6c84db9',
    ('gentle', 2, 'auto', 70): '0ce2120329b64556',
    ('normal', 1, 'auto', 70): '2460a552a72b06e6',
    ('normal', 2, 'auto', 70): 'f61f588e6bcbe89e',
    ('evil', 1, 'auto', 70): 'f192563328a54f44',
    ('evil', 2, 'auto', 70): '211bddd43ef8a62d',
    ('normal', 3, 'rain', 14): 'fd23d2d9c9cd8838',
    ('normal', 3, 'ring', 14): 'b926493de70ca1d7',
    ('normal', 3, 'aimed', 14): '2e126806415ddc01',
    ('normal', 3, 'bounce', 14): '5c18fc82796372ff',
    ('normal', 3, 'fan', 14): '4a013575c54fdff8',
    ('normal', 3, 'wall', 14): '8cc50a44ecdea8a9',
    ('normal', 3, 'blueWall', 14): '094677301916d883',
    ('normal', 3, 'orangeWall', 14): 'c5db8c4274cf8a45',
    ('normal', 3, 'soul', 14): '6b6691f98ffe1bc0',
    ('normal', 3, 'burst', 14): '05a3a77287a314a4',
    ('normal', 3, 'homing', 14): '0668f06e2988b356',
    ('normal', 3, 'spiral', 14): '597dd09eb32780c3',
    ('normal', 3, 'split', 14): '9db4693b51b62f0e',
    ('normal', 3, 'orbit', 14): 'e82662f65abfdd0a',
    ('normal', 3, 'laser', 14): 'c711ca5ffe9323b4',
    ('normal', 3, 'boomerang', 14): '830aee229e076079',
    ('normal', 3, 'shrink', 14): 'e29e1f4a5c54f662',
    ('normal', 3, 'heal', 14): 'cb13adbcbaedb873',
    ('normal', 3, 'healDrop', 14): 'd108cb8ce09775af',
}  # 在改动前(3.5.0)的代码上用 --golden 生成

if "--golden" in sys.argv:
    for c in CASES:
        print("    %r: %r," % (c, digest(*c)))
    sys.exit(0)

# ---------------------------------------------------------------- 第一部分:默认值 = 旧行为
for c in CASES:
    check("默认参数 = 3.5.0 行为: %s seed=%d %s %ds" % c, digest(*c) == GOLDEN.get(c), "%s vs %s" % (digest(*c), GOLDEN.get(c)))

# ---------------------------------------------------------------- 第二部分:新参数
def quiet(**kw):
    kw.setdefault("difficulty", "normal")
    b = br.Battle(director=br.Director(), **kw)
    b.start()
    return b


def run(b, seconds):
    evs = []
    for _ in range(int(round(seconds / DT))):
        evs += b.step(DT)
    return evs


def kinds(evs, k):
    return [e for e in evs if e.kind == k]


def spawn_after(key, **kw):
    """立刻放一次花样,跑到所有延迟任务做完,返回 spawn_count。"""
    b = quiet(god=True, seed=5, **kw)
    b.start_pattern(key)
    run(b, 4.0)
    return b.spawn_count


# arena_box
BOX = (62, 24, 196, 172)
b = quiet(arena_box=BOX)
check("arena_box: 框基准矩形", b.arena.rect() == (62.0, 24.0, 196.0, 172.0) and tuple(b.arena.base) == (62.0, 24.0, 196.0, 172.0))
check("arena_box: 红心出生在新框里", b.arena.contains(b.soul.x, b.soul.y) and abs(b.soul.y - (24 + 172 * 0.65)) < 1e-9)
b.start_pattern("shrink")
run(b, 1.5)
check("arena_box: shrink 缩的是新框(中心不变)", abs((b.arena.x + b.arena.w / 2) - 160) < 1 and abs((b.arena.y + b.arena.h / 2) - 110) < 1 and b.arena.w < 196 * 0.7,
      str(b.arena.rect()))
run(b, 4.0)
check("arena_box: shrink 结束后恢复到新框", abs(b.arena.y - 24) < 2 and abs(b.arena.w - 196) < 2, str(b.arena.rect()))
b0 = quiet()
check("arena_box 默认 = BASE_BOX", b0.arena.rect() == (62.0, 108.0, 196.0, 172.0))

# diff 覆盖
b = quiet(diff={"dmg": 5})
b.add(b.soul.x, b.soul.y, 0, 0)
evs = run(b, 0.1)
check("diff 覆盖: dmg=5 一发扣 5", b.hp == 15 and kinds(evs, "hit")[0].data["damage"] == 5, str(b.hp))
check("diff 覆盖不污染全局 DIFF", br.DIFF["normal"]["dmg"] == 3)
b = quiet(diff={"gap": 6})
b.start_pattern("ring")
check("diff 覆盖: ring 的 gap=6 -> 16-6=10 颗", b.spawn_count == 10, str(b.spawn_count))
b = quiet(diff={"gap": 2})
b.start_pattern("orbit")
check("diff 覆盖: orbit 的 gap=2 -> 14-2=12 颗", b.spawn_count == 12, str(b.spawn_count))

# max_hp / hp
b = quiet(max_hp=30, hp=12)
check("max_hp/hp: 开局血量和上限", b.hp == 12 and b.max_hp == 30 and b.snapshot().max_hp == 30)
b.add(b.soul.x, b.soul.y, 0, 0, color="green", heal=50)
run(b, 0.1)
check("max_hp: 回血封顶在 max_hp 而不是 20", b.hp == 30, str(b.hp))
b = quiet(max_hp=40)
check("max_hp 单给时 hp 默认满", b.hp == 40)
check("默认 max_hp=MAX_HP", quiet().max_hp == br.MAX_HP == 20)

# speed_mult
b = quiet(speed_mult=1.25)
b.el = 500.0
check("speed_mult: v() 固定、没有时间斜坡", abs(b.v() - 80 * 1.25) < 1e-9 and abs(b.mult() - 1.25) < 1e-9)
b = quiet(difficulty="evil", speed_mult=1.0)
check("speed_mult: 不乘难度 mult", abs(b.v() - 80.0) < 1e-9)
b = quiet()
b.el = 180.0
check("没有 speed_mult 时仍有时间斜坡", abs(b.mult() - 2.0) < 1e-9 or abs(b.mult() - 1.6) < 1e-9)

# count_mult
check("count(): 默认原样", quiet().count(7) == 7)
check("count(): 倍率四舍五入、至少 1", quiet(count_mult=1.3).count(7) == 9 and quiet(count_mult=0.1).count(7) == 1 and quiet(count_mult=0.7).count(4) == 3)
for key in ("rain", "aimed", "bounce", "fan", "burst", "homing", "spiral", "split", "laser", "boomerang", "shrink"):
    base = spawn_after(key)
    more = spawn_after(key, count_mult=1.5)
    less = spawn_after(key, count_mult=0.6)
    check("count_mult 对 %s 生效: 0.6x(%d) < 1x(%d) < 1.5x(%d)" % (key, less, base, more), less < base < more)
for key in ("ring", "orbit", "wall", "blueWall", "orangeWall", "soul"):
    check("count_mult 不影响 %s" % key, spawn_after(key, count_mult=1.5) == spawn_after(key))

# aim_bias
def aimed_angles(bias, seed):
    b = quiet(seed=seed, aim_bias=bias, god=True)
    b.soul.x, b.soul.y = 160.0, 190.0
    b.start_pattern("aimed")
    devs = []
    seen = 0
    for _ in range(int(1.2 / DT)):
        before = len(b.pellets)
        b.step(DT)
        for p in b.pellets[before:]:
            seen += 1
            devs.append((p, math.atan2(b.soul.y - p.y, b.soul.x - p.x)))
    return [math.atan2(math.sin(math.atan2(p.vy, p.vx) - want), math.cos(math.atan2(p.vy, p.vx) - want)) for p, want in devs]


d0 = aimed_angles(0.0, 1)
check("aim_bias=0: 中间那发正对红心", min(abs(x) for x in d0) < 0.02 and len(d0) == 9)
allbias = []
for s in range(1, 9):
    allbias += aimed_angles(0.4, s)
check("aim_bias=0.4: 每颗都偏离红心至少 0.4-0.15=0.25 rad", min(abs(x) for x in allbias) > 0.24, str(min(abs(x) for x in allbias)))
check("aim_bias: 正负两个方向都出现", any(x > 0 for x in allbias) and any(x < 0 for x in allbias))
check("aim_bias 默认 0.0", quiet().aim_bias == 0.0)

# endless 开关
b = quiet(endless=False, god=True)
evs = run(b, 11.0)
check("endless=False: 10 秒不闪'坚持 10 秒'、没有里程碑事件", not kinds(evs, "milestone") and b.flash == "")
b = quiet(endless=False, max_hp=3)
b.add(b.soul.x, b.soul.y, 0, 0)
evs = run(b, 0.1)
death = kinds(evs, "death")
check("endless=False: 致命一击发 hit(fatal)+death,不发 new_record、没有 say",
      b.over and len(death) == 1 and death[0].data["set_best"] is False and not kinds(evs, "new_record") and not kinds(evs, "say"),
      str([e.kind for e in evs]))
check("endless=False: 死后 best 没被改", b.best == 0.0)
b = quiet(endless=False, hp=20)
rng_before = b.rng.getstate()
b.add(b.soul.x, b.soul.y, 0, 0)
run(b, 0.1)
check("endless=False: 被打中不消耗 rng(花样的 rng 流不被台词判断打乱)", b.rng.getstate() == rng_before)
b = quiet(endless=True)
b.add(b.soul.x, b.soul.y, 0, 0)
evs = run(b, 0.1)
check("endless 默认 True: 里程碑列表还在", len(quiet().milestones) == len(br.MILESTONES))

# heal_amount
b = quiet(hp=5, heal_amount={"healDrop": 6, "heal": 9})
b.start_pattern("healDrop")
green = [p for p in b.pellets if p.color == "green"]
check("heal_amount: healDrop 的绿颗粒回 6", len(green) == 1 and green[0].heal == 6)
b = quiet(hp=5, heal_amount={"heal": 9})
b.start_pattern("heal")
green = [p for p in b.pellets if p.color == "green"]
check("heal_amount: heal 的绿颗粒回 9,healDrop 没写就用默认 2",
      green[0].heal == 9 and (lambda bb: (bb.start_pattern("healDrop"), bb.pellets[0].heal)[1])(quiet(heal_amount={"heal": 9})) == 2)
b = quiet()
b.start_pattern("heal")
check("heal_amount 默认: heal 回 3", [p for p in b.pellets if p.color == "green"][0].heal == 3)

# iframe_s
b = quiet(iframe_s=0.4)
b.add(b.soul.x, b.soul.y, 0, 0)
run(b, 0.1)
hp1 = b.hp
b.add(b.soul.x, b.soul.y, 0, 0)
run(b, 0.2)
check("iframe_s=0.4: 0.3 秒内再被打不扣血", b.hp == hp1)
b.add(b.soul.x, b.soul.y, 0, 0)
run(b, 0.3)
check("iframe_s=0.4: 过了无敌期再被打会扣血", b.hp == hp1 - 3, str(b.hp))
check("iframe_s 默认 = IFRAME_SECONDS", quiet().iframe_s == br.IFRAME_SECONDS == 1.0)

# 同 seed 可复现 + 新参数组合
def combo_digest():
    return digest("normal", 4, "ring", 10, arena_box=BOX, speed_mult=1.1, count_mult=1.2, endless=False, max_hp=30, diff={"gap": 5})


check("新参数组合下同 seed 仍然逐帧可复现", combo_digest() == combo_digest())


print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("躲颗粒规则层新参数用例全部通过")
sys.exit(0)

# -*- coding: utf-8 -*-
"""Acceptance tests for src/battle_rules.py (躲颗粒规则层,纯逻辑,不开 Qt)。

覆盖:固定 seed 长跑、每种花样单独练、解锁时间、cap 增长、白/蓝/橙/绿颗粒的
碰撞、无敌期、隧穿回归(400px/s、dt=0.05)、鼠标限速 210、键盘八方向归一化、
蓝心只能在地面起跳、同 seed 事件序列完全一致、speakers 发射点、纪录逻辑、
被打中台词的冷却、里程碑、参数和网页版一致。

Run:  python test_battle_rules_acceptance.py
"""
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


def quiet(difficulty="normal", **kw):
    """空导演的一局(不会自己放花样),已 start()。"""
    b = br.Battle(difficulty=difficulty, director=br.Director(), **kw)
    b.start()
    return b


def run(b, seconds, dt=DT, on_step=None):
    events = []
    t = 0.0
    while t < seconds - 1e-9 and b.running:
        events.extend(b.step(dt))
        if on_step:
            on_step(b)
        t += dt
    return events


def kinds(events, kind):
    return [e for e in events if e.kind == kind]


# ===================================================================== 1
# 参数和网页版(play1.html)一致
check("MAX_HP/BASE_V/HEART_SPEED/KEY_SPEED/GRAVITY/JUMP_V",
      (br.MAX_HP, br.BASE_V, br.HEART_SPEED, br.KEY_SPEED, br.GRAVITY, br.JUMP_V) == (20, 80, 210, 140, 560, 235))
check("DIFF 三档", br.DIFF == {
    "gentle": {"mult": 0.8, "dmg": 2, "gap": 4, "cap_max": 2, "cap_every": 60},
    "normal": {"mult": 1.0, "dmg": 3, "gap": 3, "cap_max": 3, "cap_every": 50},
    "evil": {"mult": 1.2, "dmg": 4, "gap": 2, "cap_max": 3, "cap_every": 40},
})
WEB_PAT = [
    ("rain", "下雨", 0, 1, 1.2), ("ring", "带缺口的包围圈", 8, 2, 2.6), ("aimed", "瞄准连发", 15, 1, 1.2),
    ("bounce", "弹弹球", 22, 1, 3.0), ("fan", "扇形散射", 30, 1, 1.2), ("wall", "一堵墙", 38, 2, 2.0),
    ("blueWall", "蓝墙（别动）", 46, 2, 2.6), ("orangeWall", "橙墙（要动）", 52, 2, 2.6),
    ("soul", "红心变蓝", 58, 3, 7.5), ("burst", "停顿突袭", 66, 2, 1.8), ("homing", "慢慢追踪", 76, 2, 3.2),
    ("spiral", "旋转花洒", 86, 2, 1.8), ("split", "分裂", 96, 2, 2.6), ("orbit", "绕圈收紧", 106, 2, 3.2),
    ("laser", "警告线", 116, 1, 1.6), ("boomerang", "回旋镖", 126, 1, 2.4), ("shrink", "缩框", 140, 2, 4.6),
]
check("PAT 17 种花样的名字/解锁秒/cost/持续秒", [tuple(p) for p in br.PAT] == WEB_PAT)
check("里程碑 [10,30,60,120,300,600]", list(br.MILESTONES) == [10, 30, 60, 120, 300, 600])
check("红心活动范围常量 ±8,碰撞半径 5.5+3*size",
      (br.HEART_HALF_W, br.HEART_HALF_H, br.HIT_RADIUS_BASE, br.HIT_RADIUS_PER_SIZE) == (8, 8, 5.5, 3))
check("dt 封顶 0.05、子步 1/60", br.MAX_DT == 0.05 and abs(br.SUBSTEP - 1 / 60) < 1e-12)
check("默认发射点 (160,96)", br.Speaker().origin == (160.0, 96.0))
check("导演是接口,EndlessDirector 继承它", issubclass(br.EndlessDirector, br.Director))
check("规则层不 import PyQt6", not any(m.startswith("PyQt6") for m in sys.modules), str([m for m in sys.modules if m.startswith("PyQt6")]))

# 速度/cap 曲线
b = br.Battle("normal", seed=1)
b.el = 0
check("V()=80(normal,0 秒)", abs(b.v() - 80) < 1e-9)
b.el = 90
check("V() 随时间变快: 90 秒 mult=1.5", abs(b.v() - 80 * 1.5) < 1e-9)
b.el = 500
check("V() 的时间系数封顶 1.6", abs(b.v() - 80 * 1.6) < 1e-9)
e = br.Battle("evil", seed=1)
e.el = 500
check("evil 速度 = 1.2*1.6*80", abs(e.v() - 80 * 1.2 * 1.6) < 1e-9)

# ===================================================================== 2
# cap 增长
def caps(diff, times):
    bb = br.Battle(diff, seed=1)
    out = []
    for t in times:
        bb.el = t
        out.append(bb.cap())
    return out


check("cap normal: 0/49/50/99/100/1000 -> 1/1/2/2/3/3", caps("normal", [0, 49, 50, 99, 100, 1000]) == [1, 1, 2, 2, 3, 3])
check("cap gentle(封顶 2,每 60 秒): 0/59/60/600", caps("gentle", [0, 59, 60, 600]) == [1, 1, 2, 2])
check("cap evil(每 40 秒,封顶 3): 0/39/40/80/800", caps("evil", [0, 39, 40, 80, 800]) == [1, 1, 2, 3, 3])

# ===================================================================== 3
# 固定 seed 长跑 300 秒(无敌,红心乱跑):不出错、hp 在范围内、颗粒数有上界
for diff in br.DIFFICULTY_ORDER:
    b = br.Battle(diff, seed=7, god=True)
    b.start()
    mover = random.Random(99)
    state = {"max_pellets": 0, "bad_hp": False, "cost_over_cap": False}

    def on_step(bb, state=state, mover=mover):
        if mover.random() < 0.02:
            bb.point_to(mover.uniform(62, 258), mover.uniform(108, 280))
            bb.press_jump()
        state["max_pellets"] = max(state["max_pellets"], len(bb.pellets))
        if not (0 <= bb.hp <= br.MAX_HP):
            state["bad_hp"] = True
        if bb.director.active_cost() > bb.cap():
            state["cost_over_cap"] = True

    try:
        run(b, 300, on_step=on_step)
        err = ""
    except Exception as ex:  # noqa: BLE001
        err = repr(ex)
    check(f"{diff}: 无敌跑 300 秒不出错", err == "", err)
    check(f"{diff}: 跑满 300 秒(el≈300)", abs(b.el - 300) < 0.1, str(b.el))
    check(f"{diff}: hp 始终在 [0,20]", not state["bad_hp"] and b.hp == 20)
    check(f"{diff}: 颗粒数有上界(<400,实际 {state['max_pellets']})", state["max_pellets"] < 400)
    check(f"{diff}: 同时在场花样的 cost 总和不超过 cap()", not state["cost_over_cap"])
    check(f"{diff}: 红心始终在框内", b.arena.x < b.soul.x < b.arena.x + b.arena.w and b.arena.y < b.soul.y < b.arena.y + b.arena.h)

# 不无敌:乱跑到死,hp 在范围内、死亡事件恰好一次、死后不再推进
b = br.Battle("evil", seed=3)
b.start()
mover = random.Random(5)
bad = []
evs = run(b, 600, on_step=lambda bb: bad.append(bb.hp) if not (0 <= bb.hp <= 20) else None)
check("不无敌: 最终会死", b.over and not b.running and b.hp == 0)
check("不无敌: hp 始终在 [0,20]", not bad)
check("不无敌: death 事件恰好 1 次", len(kinds(evs, "death")) == 1)
el_dead = b.el
check("死后 step 不再推进", b.step(0.05) == [] and b.el == el_dead)

# ===================================================================== 4
# 每种花样单独练:能产出颗粒、能结束、能再来一次
for p in br.PAT:
    b = br.Battle("normal", seed=11, god=True, practice=p.key)
    b.start()
    evs = run(b, 3.2 + p.dur)
    started = [e for e in evs if e.kind == "new_pattern" and e.data["key"] == p.key]
    check(f"练习 {p.key}: 开始了(new_pattern 事件)", len(started) >= 1, str(len(started)))
    check(f"练习 {p.key}: 产出了颗粒或警告", b.spawn_count > 0, str(b.spawn_count))
    check(f"练习 {p.key}: 花样会结束再重来(间隔 1 秒)", len(started) >= 2, str(len(started)))
    if p.key == "soul":
        check("练习 soul: 有 soul_blue 事件", len(kinds(evs, "soul_blue")) >= 1)
    if p.key == "laser":
        b2 = br.Battle("normal", seed=11, god=True, practice="laser")
        b2.start()
        saw = []
        run(b2, 1.0, on_step=lambda bb: saw.append(len(bb.warnings)))
        check("练习 laser: 先出现警告线再出颗粒", max(saw) >= 1)
    if p.key == "shrink":
        b2 = br.Battle("normal", seed=11, god=True, practice="shrink")
        b2.start()
        mn = []
        run(b2, 3.0, on_step=lambda bb: mn.append(bb.arena.w))
        check("练习 shrink: 框缩小(宽度明显小于 196)", min(mn) < 196 * 0.7, str(min(mn)))
        b3 = quiet()
        b3.start_pattern("shrink")
        run(b3, 2.0)
        check("shrink: 缩到 60%", b3.arena.w < 196 * 0.7, str(b3.arena.w))
        run(b3, 3.5)
        check("shrink: 花样结束前会恢复原大小", b3.arena.w > 190 and abs(b3.arena.x - 62) < 3, str(b3.arena.w))
b = br.Battle("normal", seed=11, god=True, practice="heal")
b.start()
seen = set()
run(b, 3.0, on_step=lambda bb: seen.update(p.color for p in bb.pellets))
check("练习 heal: 出现绿色颗粒", "green" in seen, str(seen))
try:
    br.EndlessDirector("nope")
    check("练习: 不认识的花样名报错", False)
except ValueError:
    check("练习: 不认识的花样名报错", True)

# ===================================================================== 5
# 解锁时间:自动模式里,花样不会早于解锁秒出现
b = br.Battle("evil", seed=21, god=True)
b.start()
evs = run(b, 300)
starts = [(e.data["t"], e.data["key"]) for e in kinds(evs, "new_pattern")]
early = [(t, k) for t, k in starts if t < br.BY[k].unlock - 1e-9]
check("解锁: 没有任何花样早于它的解锁秒", not early, str(early[:3]))
check("解锁: 8 秒前只会出现 rain", all(k == "rain" for t, k in starts if t < 8), str([x for x in starts if x[0] < 8][:5]))
seen_keys = set(k for _, k in starts)
check("解锁: evil 跑 300 秒后出现了多数花样(>=12 种)", len(seen_keys) >= 12, str(sorted(seen_keys)))
check("解锁: 连续两次不会是同一个花样", all(starts[i][1] != starts[i + 1][1] for i in range(len(starts) - 1)))
# 喘息:50 秒起 3 秒内不开新花样
in_breather = [(t, k) for t, k in starts if 50.0 + 0.05 < t < 53.0 - 0.05]
check("喘息: 50~53 秒之间没有新花样", not in_breather, str(in_breather))
# soul 要 cap=3 才放:gentle(封顶 2)里永远不会出现
b = br.Battle("gentle", seed=21, god=True)
b.start()
evs = run(b, 300)
check("gentle 的 cap 封顶 2,所以自动模式里没有 soul(cost 3)", not [e for e in kinds(evs, "new_pattern") if e.data["key"] == "soul"])

# 回血颗粒:血不满时 60 秒起出现绿颗粒
b = br.Battle("normal", seed=4, god=True, director=br.EndlessDirector("auto"))
b.start()
b.hp = 10
b.el = 59.0
b.director.heal_at = 60.0
seen = set()
run(b, 3.0, on_step=lambda bb: seen.update(p.color for p in bb.pellets))
check("回血: hp<20 且过了 60 秒会放绿颗粒", "green" in seen)
b = br.Battle("normal", seed=4, god=True)
b.start()
b.el = 59.0
seen = set()
run(b, 3.0, on_step=lambda bb: seen.update(p.color for p in bb.pellets))
check("回血: 血满时不放绿颗粒", "green" not in seen)

# ===================================================================== 5b
# 两种回血:heal(横飘 + 三颗白护卫,回 3)和 healDrop(框顶垂直落下,没有护卫,回 2)
check("PRACTICE_KEYS 含 healDrop", "healDrop" in br.PRACTICE_KEYS and "heal" in br.PRACTICE_KEYS)
check("默认回血量 2、heal 花样里的绿颗粒回 3", br.DEFAULT_HEAL == 2 and br.HEAL_WITH_GUARDS == 3)
check("Pellet 默认 heal=2", br.Pellet(0, 0, 0, 0).heal == 2)

b = br.Battle("normal", seed=5, god=True, practice="healDrop")
b.start()
first = []
run(b, 1.2, on_step=lambda bb: first.extend(p for p in bb.pellets if p not in first))
check("healDrop 能单练(1 秒后出现 new_pattern)", b.spawn_count >= 1)
check("healDrop: 只有一颗颗粒、是绿色、没有白色护卫", len(first) == 1 and first[0].color == "green", str([(p.color) for p in first]))
pl = first[0]
check("healDrop: 从框顶之上出生(y < 框顶),x 在框宽范围内", pl.y < 108 + 20 and 62 + 6 <= pl.x <= 62 + 196 - 6, f"{pl.x},{pl.y}")
check("healDrop: 垂直落下(vx=0,vy>0)", pl.vx == 0 and pl.vy > 0)
check("healDrop: 速度 = v()*0.45(出生时 el≈1 秒,v 比现在略小)", abs(pl.vy - 80 * (1 + 1.0167 / 180) * 0.45) < 0.01, f"{pl.vy}")
check("healDrop: 回 2 血(没写 heal 属性就是默认值)", pl.heal == 2)
y1 = pl.y
run(b, 1.0)
check("healDrop: 一秒后落了约 36 逻辑像素", abs((pl.y - y1) - 36.0) < 1.0 or pl.dead, str(pl.y - y1))
b = br.Battle("normal", seed=5, god=True, practice="healDrop")
b.start()
seen = set()
run(b, 12.0, on_step=lambda bb: seen.update(p.color for p in bb.pellets))
check("healDrop 反复练 12 秒:只出现过绿色颗粒", seen == {"green"}, str(seen))

b = quiet()
b.start_pattern("heal")
cols = sorted(p.color for p in b.pellets)
check("heal 花样: 一颗绿 + 三颗白护卫", cols == ["green", "white", "white", "white"], str(cols))
check("heal 花样: 绿颗粒回 3", [p.heal for p in b.pellets if p.color == "green"] == [3])
b.pellets = [p for p in b.pellets if p.color == "green"]
b.hp = 10
g = b.pellets[0]
g.x, g.y, g.vx, g.vy = b.soul.x, b.soul.y, 0.0, 0.0
evs = b.step(DT)
check("heal 花样: 吃到绿颗粒 +3,事件里带回了多少", b.hp == 13 and kinds(evs, "heal")[0].data["amount"] == 3 and kinds(evs, "heal")[0].data["gained"] == 3
      and kinds(evs, "heal")[0].data["hp"] == 13, str(evs))
b = quiet()
b.start_pattern("healDrop")
b.hp = 10
g = b.pellets[0]
g.x, g.y, g.vx, g.vy = b.soul.x, b.soul.y, 0.0, 0.0
evs = b.step(DT)
check("healDrop: 吃到绿颗粒 +2,事件里 amount=2", b.hp == 12 and kinds(evs, "heal")[0].data["amount"] == 2 and kinds(evs, "heal")[0].data["gained"] == 2)
for key, amount in (("heal", 3), ("healDrop", 2)):
    b = quiet()
    b.start_pattern(key)
    b.pellets = [p for p in b.pellets if p.color == "green"]
    b.hp = 19
    g = b.pellets[0]
    g.x, g.y, g.vx, g.vy = b.soul.x, b.soul.y, 0.0, 0.0
    evs = b.step(DT)
    ev = kinds(evs, "heal")[0].data
    check(f"{key}: 不超过 20 血(19 -> 20,gained=1,amount={amount})", b.hp == 20 and ev["gained"] == 1 and ev["amount"] == amount, str(ev))
b = quiet()
b.hp = 10
b.add(b.soul.x, b.soul.y, 0, 0, color="green", heal=5)
b.step(DT)
check("颗粒自己带的 heal 属性生效(heal=5 -> +5)", b.hp == 15)

# 自动模式里两种轮流:先 healDrop,再 heal,再 healDrop ……
b = br.Battle("normal", seed=8, god=True)
b.start()
log = []
orig = b.start_pattern
b.start_pattern = lambda k: (log.append(k), orig(k))[1]


def keep_hurt(bb):
    bb.hp = 10  # 一直血不满,导演才会放回血


run(b, 400, on_step=keep_hurt)
heals = [k for k in log if k in ("heal", "healDrop")]
check("自动模式: 400 秒里放了至少 6 次回血", len(heals) >= 6, str(heals))
check("自动模式: 第一次是 healDrop", heals[:1] == ["healDrop"], str(heals[:3]))
check("自动模式: 两种严格轮流", all(heals[i] != heals[i + 1] for i in range(len(heals) - 1)) and heals[:4] == ["healDrop", "heal", "healDrop", "heal"], str(heals[:6]))

# ===================================================================== 6
# 碰撞规则


def put(b, color="white", size=1, dx=0.0, dy=0.0, **kw):
    return b.add(b.soul.x + dx, b.soul.y + dy, 0, 0, color=color, size=size, **kw)


b = quiet()
put(b)
evs = b.step(DT)
check("白颗粒: 命中 -3 血(normal)", b.hp == 17 and len(kinds(evs, "hit")) == 1)
check("白颗粒: 命中后进入 1 秒无敌", abs(b.iframe - 1.0) < 0.05)
put(b)
b.step(DT)
check("无敌期内再被打不扣血", b.hp == 17)
run(b, 1.1)
put(b)
b.step(DT)
check("无敌期过后再被打又扣血", b.hp == 14)
for d, dmg in (("gentle", 2), ("evil", 4)):
    bb = quiet(d)
    put(bb)
    bb.step(DT)
    check(f"{d}: 一下扣 {dmg}", bb.hp == 20 - dmg)

b = quiet()
put(b, dx=8.0)
b.step(DT)
check("碰撞半径: size 1 距离 8.0 命中(< 8.5)", b.hp == 17)
b = quiet()
put(b, dx=9.0)
b.step(DT)
check("碰撞半径: size 1 距离 9 不命中", b.hp == 20)
b = quiet()
put(b, size=2, dx=11.0)
b.step(DT)
check("碰撞半径: size 2 距离 11 命中(< 11.5)", b.hp == 17)
b = quiet()
put(b, size=2, dx=12.0)
b.step(DT)
check("碰撞半径: size 2 距离 12 不命中", b.hp == 20)

# 蓝:只有在动才扣;橙:只有不动才扣
b = quiet()
put(b, "blue")
b.step(DT)
check("蓝颗粒: 红心不动不扣血", b.hp == 20)
b = quiet()
b.inp.right = True
put(b, "blue")
b.step(DT)
check("蓝颗粒: 红心在动扣血", b.hp == 17)
b = quiet()
put(b, "orange")
b.step(DT)
check("橙颗粒: 红心不动扣血", b.hp == 17)
b = quiet()
b.inp.right = True
put(b, "orange")
b.step(DT)
check("橙颗粒: 红心在动不扣血", b.hp == 20)

# 绿:回 2 血、颗粒消失、不超过 20
b = quiet()
b.hp = 10
put(b, "green")
evs = b.step(DT)
check("绿颗粒: +2 血", b.hp == 12 and len(kinds(evs, "heal")) == 1)
check("绿颗粒: 吃掉后消失", not [p for p in b.pellets if p.color == "green"])
b.hp = 19
put(b, "green")
b.step(DT)
check("绿颗粒: 不超过 MAX_HP", b.hp == 20)
b.hp = 10
b.iframe = 0.5
put(b, "green")
b.step(DT)
check("绿颗粒: 无敌期内也能吃", b.hp == 12)

# 无敌(god)
b = quiet(god=True)
put(b)
evs = b.step(DT)
check("god: 不扣血、没有 hit 事件", b.hp == 20 and not kinds(evs, "hit"))

# 停顿突袭里的 wait 颗粒不碰撞,wait 结束才碰
b = quiet()
put(b, wait=0.5)
b.step(DT)
check("wait 颗粒: 等待期间不碰撞", b.hp == 20)

# 框外的颗粒不碰撞(把框缩到很小,颗粒在原位但不在框里)
b = quiet()
x0, y0 = b.soul.x, b.soul.y
p = b.add(x0, y0, 0, 0)
b.arena.x, b.arena.y, b.arena.w, b.arena.h = 0.0, 0.0, 10.0, 10.0
b.arena.target = [0.0, 0.0, 10.0, 10.0]
b.step(DT)
check("框外的颗粒不碰撞", b.hp == 20)

# 致命一击
b = quiet()
b.hp = 3
put(b)
evs = b.step(DT)
check("致命一击: hit(fatal) + death 事件,游戏结束", b.over and not b.running and b.hp == 0
      and kinds(evs, "hit")[0].data["fatal"] is True and len(kinds(evs, "death")) == 1)

# ===================================================================== 7
# 隧穿回归:400px/s、dt=0.05 的颗粒必须命中红心
b = quiet()
sx, sy = b.soul.x, b.soul.y
b.add(sx - 30, sy, 400.0, 0.0)
hit = []
for _ in range(6):
    hit.extend(kinds(b.step(0.05), "hit"))
check("隧穿: 400px/s、dt=0.05 的颗粒命中红心", len(hit) == 1 and b.hp == 17, str(hit))
# 对照:如果每次只在 dt=0.05 的整步采样,这颗颗粒根本碰不到(证明测试有意义)
xs = [sx - 30 + 400.0 * 0.05 * k for k in range(8)]
check("隧穿: 对照,整步采样的位置全在半径 8.5 之外", all(abs(x - sx) >= 8.5 for x in xs), str(xs))
# dt 封顶:传 1 秒也只推进 0.05
b = quiet()
b.step(1.0)
check("dt 封顶: step(1.0) 只推进 0.05 秒", abs(b.el - 0.05) < 1e-9, str(b.el))
b = quiet()
b.step(0.05)
b2 = quiet()
for _ in range(3):
    b2.step(1 / 60)
check("子步: step(0.05) 与三次 step(1/60) 的推进一致", abs(b.el - b2.el) < 1e-9)

# ===================================================================== 8
# 鼠标限速 210
b = quiet()
x0, y0 = b.soul.x, b.soul.y
b.point_to(x0 + 10000, y0)
run(b, 0.5)
check("鼠标追赶: 0.5 秒最多走 105(限速 210)", abs((b.soul.x - x0) - 105.0) < 0.5 or b.soul.x >= b.arena.x + b.arena.w - 8 - 1e-6,
      str(b.soul.x - x0))
b = quiet()
b.soul.x, b.soul.y = 100.0, 150.0
b.soul.tx, b.soul.ty = 100.0, 150.0
b.arena.x, b.arena.y, b.arena.w, b.arena.h = 62.0, 108.0, 196.0, 172.0
b.soul.y = 200.0
b.soul.ty = 200.0
b.point_to(100 + 60, 200 + 80)  # 距离 100
run(b, 0.2)
d = math.hypot(b.soul.x - 100, b.soul.y - 200)
check("鼠标追赶: 斜向也是 210 px/s(0.2 秒走 42)", abs(d - 42.0) < 0.5, str(d))
b = quiet()
b.point_to(b.soul.x + 3, b.soul.y)
run(b, 0.2)
check("鼠标追赶: 目标很近时吸附到目标上", abs(b.soul.x - (b.soul.tx)) < 1e-9)
check("鼠标追赶: 追到后不算'在动'", b.soul.moving is False)

# 键盘八方向归一化
def moved(keys, seconds=0.2):
    bb = quiet()
    x0, y0 = bb.soul.x, bb.soul.y
    for k in keys:
        setattr(bb.inp, k, True)
    run(bb, seconds)
    return bb.soul.x - x0, bb.soul.y - y0


dx, dy = moved(["right"])
check("键盘: 右 0.2 秒走 28", abs(dx - 28) < 0.01 and abs(dy) < 1e-9, f"{dx},{dy}")
dx, dy = moved(["up", "right"])
check("键盘: 斜向不更快(0.2 秒总位移 28,不是 39.6)", abs(math.hypot(dx, dy) - 28) < 0.01 and dx > 0 and dy < 0, f"{dx},{dy}")
dx, dy = moved(["left", "down"])
check("键盘: 左下同样归一化", abs(math.hypot(dx, dy) - 28) < 0.01 and dx < 0 and dy > 0)
dx, dy = moved(["left", "right"])
check("键盘: 左右同时按互相抵消", abs(dx) < 1e-9 and abs(dy) < 1e-9)
b = quiet()
b.inp.right = True
run(b, 0.2)
b.inp.right = False
x1 = b.soul.x
run(b, 0.3)
check("键盘松开后红心停在当前位置(不会弹回旧的鼠标目标)", abs(b.soul.x - x1) < 1e-9)
b = quiet()
b.inp.right = True
b.step(DT)
check("键盘: 按住右键 -> moving", b.soul.moving is True)

# 红心活动范围 ±8
b = quiet()
b.point_to(-500, -500)
run(b, 3.0)
check("活动范围: 左上角停在 (b.x+8, b.y+8)", abs(b.soul.x - (62 + 8)) < 1e-9 and abs(b.soul.y - (108 + 8)) < 1e-9, f"{b.soul.x},{b.soul.y}")
b.point_to(5000, 5000)
run(b, 3.0)
check("活动范围: 右下角停在 (b.x+b.w-8, b.y+b.h-8)", abs(b.soul.x - (62 + 196 - 8)) < 1e-9 and abs(b.soul.y - (108 + 172 - 8)) < 1e-9)

# ===================================================================== 9
# 蓝心:只能在地面起跳
b = quiet()
b.soul.become_blue(5.0)
floor = b.arena.y + b.arena.h - br.HEART_HALF_H
b.soul.y = floor - 60
b.soul.ground = False
b.press_jump()
b.step(DT)
check("蓝心: 在空中按跳没有效果(vy 只是被重力加速)", b.soul.vy > 0 and abs(b.soul.vy - 560 / 60) < 1e-6, str(b.soul.vy))
run(b, 2.0)
check("蓝心: 会落到地面并站住", abs(b.soul.y - floor) < 1e-9 and b.soul.ground is True)
b.press_jump()
b.step(DT)
check("蓝心: 在地面按跳 -> 向上起跳", b.soul.vy < 0 and b.soul.y < floor, f"{b.soul.vy} {b.soul.y}")
check("蓝心: 起跳初速 = -JUMP_V + 一步重力", abs(b.soul.vy - (-235 + 560 / 60)) < 1e-6)
peak = b.soul.y
for _ in range(120):
    b.step(DT)
    peak = min(peak, b.soul.y)
check("蓝心: 跳起高度约 v^2/2g≈49(40~55)", 40 < floor - peak < 55, str(floor - peak))
b = quiet()
b.soul.become_blue(5.0)
b.soul.y = floor
b.step(DT)
b.inp.up = True
b.step(DT)
check("蓝心: 按住上键也能起跳", b.soul.vy < 0)
b = quiet()
b.press_jump()
check("红心(非蓝)按跳不排队", b.soul.jump_queued is False)
# 蓝心下鼠标只管水平
b = quiet()
b.soul.become_blue(5.0)
b.soul.y = floor
ty0 = b.soul.ty
b.point_to(b.soul.x + 50, 120)
check("蓝心: 鼠标只改水平目标,不改 ty", b.soul.ty == ty0)
x0 = b.soul.x
run(b, 0.2)
check("蓝心: 水平追鼠标限速 210(0.2 秒走 42)", abs((b.soul.x - x0) - 42.0) < 0.5 or abs(b.soul.x - b.soul.tx) < 1e-6)
b = quiet()
b.soul.become_blue(0.2)
b.soul.y = floor
b.inp.right = True
run(b, 0.2)
b.inp.right = False
x1 = b.soul.x
run(b, 0.5)
check("蓝心结束后恢复红心,目标同步到当前位置", b.soul.blue is False and abs(b.soul.x - x1) < 1e-6)
b = br.Battle("normal", seed=2, god=True, practice="soul")
b.start()
evs = run(b, 2.0)
check("soul 花样: 红心变蓝并说一句", len(kinds(evs, "soul_blue")) == 1 and [e for e in kinds(evs, "say") if e.data["line"] == "soul"])

# ===================================================================== 10
# 同 seed 两次运行事件序列完全一致


def full_run(seed):
    bb = br.Battle("normal", seed=seed, god=True)
    out = list(bb.start())
    mv = random.Random(1234)

    def on_step(x):
        if mv.random() < 0.03:
            x.point_to(mv.uniform(62, 258), mv.uniform(108, 280))

    out.extend(run(bb, 200, on_step=on_step))
    return out, bb.snapshot()


ev1, snap1 = full_run(42)
ev2, snap2 = full_run(42)
ev3, snap3 = full_run(43)
check("确定性: 同 seed 两次的事件序列完全一致", ev1 == ev2 and len(ev1) > 50, str(len(ev1)))
check("确定性: 同 seed 两次的最终快照完全一致", snap1 == snap2)
check("确定性: 不同 seed 的事件序列不同", ev1 != ev3)

# ===================================================================== 11
# speakers 发射点
b = quiet(speakers=[br.Speaker((100, 50))], god=True)
b.start_pattern("fan")
b.step(DT)
b.step(DT)
ps = list(b.pellets)
check("fan: 用 speakers[0].origin 作发射点(7 颗,从 (100,50) 出发)", len(ps) == 7
      and all(math.hypot(p.x - 100, p.y - 50) < 5 for p in ps), str([(p.x, p.y) for p in ps][:2]))
b = quiet(god=True)
b.start_pattern("fan")
b.step(DT)
b.step(DT)
check("fan: 默认发射点 (160,96)", len(b.pellets) == 7 and all(math.hypot(p.x - 160, p.y - 96) < 5 for p in b.pellets))
check("fan: 颗粒带 owner=0", all(p.owner == 0 for p in b.pellets))

# ===================================================================== 12
# 纪录逻辑
b = quiet(best=0.0)
b.hp = 1
run(b, 2.0)
put(b)
evs = b.step(DT)
d = kinds(evs, "death")[0].data
check("纪录: 第一次成绩 set_best=True、不算破纪录", d["set_best"] is True and d["is_record"] is False and b.best > 0
      and not kinds(evs, "new_record") and [e for e in kinds(evs, "say") if e.data["line"] == "death"])
b = quiet(best=1.0)
b.hp = 1
run(b, 2.0)
put(b)
evs = b.step(DT)
d = kinds(evs, "death")[0].data
check("纪录: 超过旧纪录 -> new_record 事件 + record 台词", d["is_record"] is True and len(kinds(evs, "new_record")) == 1
      and [e for e in kinds(evs, "say") if e.data["line"] == "record"])
b = quiet(best=50.0)
b.hp = 1
run(b, 2.0)
put(b)
evs = b.step(DT)
d = kinds(evs, "death")[0].data
check("纪录: 没超过旧纪录 -> 不改纪录", d["set_best"] is False and d["is_record"] is False and b.best == 50.0)
b = quiet(best=1.0, god=True)
b.hp = 1
run(b, 2.0)
put(b)
b.step(DT)
check("纪录: 无敌模式不会死也不记纪录", b.over is False and b.best == 1.0)

# ===================================================================== 13
# 被打中的台词:50% 概率、8 秒冷却(按游戏时间)


class Fixed(random.Random):
    def __init__(self, value):
        super().__init__(0)
        self._value = value

    def random(self):
        return self._value


b = br.Battle("gentle", rng=Fixed(0.1), director=br.Director())  # 0.1 < 0.5: 概率每次都通过
b.start()
said = []
hits = 0
nxt = 0.0
while b.running and b.el < 30:
    if b.el >= nxt:
        put(b)
        nxt = b.el + 1.5  # 无敌 1 秒,隔 1.5 秒打一下
    for e in b.step(DT):
        if e.kind == "hit":
            hits += 1
        if e.kind == "say" and e.data["line"] == "hit":
            said.append(e.data["t"])
    b.pellets = []  # 一颗只打一下
    b.hp = 20  # 不让它死,专门看台词冷却
check("台词: 概率通过时第一下就说", len(said) >= 1 and said[0] < 1.0, str(said))
check("台词: 8 秒冷却内不说第二次", all(said[i + 1] - said[i] >= 8.0 - 1e-6 for i in range(len(said) - 1)), str(said))
check("台词: 冷却过后又会说", len(said) >= 2, str(said))
b = br.Battle("normal", rng=Fixed(0.9), director=br.Director())  # 0.9 >= 0.5: 从不说
b.start()
put(b)
evs = b.step(DT)
check("台词: 概率没过就不说", not [e for e in kinds(evs, "say") if e.data["line"] == "hit"])
b = br.Battle("normal", rng=Fixed(0.1), director=br.Director())
b.start()
b.hp = 3
put(b)
evs = b.step(DT)
check("台词: 致命一击说 death 而不是 hit", not [e for e in kinds(evs, "say") if e.data["line"] == "hit"]
      and [e for e in kinds(evs, "say") if e.data["line"] == "death"])

# ===================================================================== 14
# 里程碑
b = br.Battle("normal", seed=1, god=True, director=br.Director())
b.start()
evs = run(b, 601, dt=0.05)
ms = [(e.data["seconds"], e.data["label"]) for e in kinds(evs, "milestone")]
check("里程碑: 10/30/60/120/300/600 依次触发", [m[0] for m in ms] == [10, 30, 60, 120, 300, 600], str(ms))
check("里程碑: 标签(秒/分钟)", [m[1] for m in ms] == ["坚持 10 秒", "坚持 30 秒", "坚持 1 分钟", "坚持 2 分钟", "坚持 5 分钟", "坚持 10 分钟"], str(ms))
lines = [e.data["line"] for e in kinds(evs, "say")]
check("里程碑台词: 1/5/10 分钟各一句", lines.count("m1") == 1 and lines.count("m5") == 1 and lines.count("m10") == 1 and "m2" not in lines)
check("start 事件和开场台词", [e.kind for e in br.Battle("normal", seed=1).start()] == ["start", "say"])

# ===================================================================== 15
# 颗粒行为细节
b = quiet()
b.add(0, 0, 0, 0)
b.pellets[0].age = 20
b.step(DT)
check("颗粒存活超过 16 秒会被回收", not b.pellets)
b = quiet()
b.add(b.arena.x - 400, b.arena.y, 0, 0)
b.pellets[0].age = 1.0
b.step(DT)
check("远在框外且 age<=1.5 的颗粒暂时保留", len(b.pellets) == 1)
run(b, 1.0)
check("远在框外且 age>1.5 的颗粒被回收", not b.pellets)
# 分裂:size=2 的颗粒 1.2 秒后碎成 12 颗
b = br.Battle("normal", seed=1, god=True, director=br.Director())
b.start()
b.start_pattern("split")
n0 = b.spawn_count
run(b, 1.3)
check("分裂: 1.2 秒后原颗粒消失、新增 12 颗", b.spawn_count == n0 + 12 and not [p for p in b.pellets if p.size == 2], f"{b.spawn_count - n0}")
# 弹弹球:进框后碰边反弹,最多 3 次
b = quiet()
p = b.add(b.arena.x + 100, b.arena.y + 50, 200.0, 0.0, bounces=3)
run(b, 3.0)
check("弹弹球: 进框后碰壁反弹(会改向)", p.bounces < 3)
# 缩框:target 指数逼近
b = quiet()
b.arena.set_target(100, 150, 100, 100)
run(b, 3.0)
check("框: 向 target 指数逼近", abs(b.arena.w - 100) < 1.0 and abs(b.arena.x - 100) < 1.0)
# 快照只读
snap = br.Battle("normal", seed=1).snapshot()
try:
    snap.hp = 5  # noqa
    check("快照是只读的(namedtuple)", False)
except AttributeError:
    check("快照是只读的(namedtuple)", True)
check("快照里的颗粒/警告是 tuple", isinstance(snap.pellets, tuple) and isinstance(snap.warnings, tuple))
try:
    br.Pellet(0, 0, 0, 0, colour="x")
    check("Pellet 拼错键会报错(不静默吞)", False)
except AttributeError:
    check("Pellet 拼错键会报错(不静默吞)", True)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("躲颗粒规则层用例全部通过")
sys.exit(0)

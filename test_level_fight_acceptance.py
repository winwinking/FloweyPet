# -*- coding: utf-8 -*-
"""Acceptance tests for the FIGHT flow + one wave of 小花's turn in src/level_window.py:
攻击条(光标 1.2 秒走完、停刀、走出右端 = MISS)、刀光/伤害数字/抖/闪白/血条/读档/MISS/钻土 的预览占位演出和音效顺序、
出手前那句话 -> 文本框变形成弹幕框 -> 放一波(Battle + ScriptedDirector)-> wave_end 结算回玩家回合、
波里的键鼠/暂停/被打中台词/HP 条。offscreen,不弹真实窗口。

Run:  QT_QPA_PLATFORM=offscreen python test_level_fight_acceptance.py
"""
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelfight_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import battle_rules as rules  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_rules as lr  # noqa: E402
import level_window as lw  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from level_assets import LevelAssets  # noqa: E402
from level_lines import LevelLines  # noqa: E402

level_lines.log_message = lambda *a, **k: None

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


ASSETS = LevelAssets()
BASSETS = BattleAssets()

POOLS = {
    "turn_narr_p1": [{"text": "* 轮到你了", "face": "neutral"}],
    "turn_narr_p2": [{"text": "* 第二阶段", "face": "neutral"}],
    "fight_miss_self": [{"text": "哈哈你打偏了", "face": "grin"}],
    "fight_reload": [{"text": "读档读档~", "face": "grin"}],
    "fight_crit": [{"text": "暴击?!", "face": "shocked"}],
    "fight_warn": [{"text": "别再砍了哦", "face": "angry"}],
    "ending_bored": [{"text": "* 你砍腻了", "face": "neutral"}],
    "hit": [{"text": "哎呀被打中了", "face": "evil"}],
    "phase2_enter_lv1": [{"text": "好了不装了", "face": "evil"}],
}


def make(**kw):
    kw.setdefault("god", True)
    kw.setdefault("seed", 1)
    kw.setdefault("assets", ASSETS)
    kw.setdefault("battle_assets", BASSETS)
    kw.setdefault("lines", LevelLines(pools=dict(POOLS)))
    win = lw.LevelWindow(**kw)
    win._click_grace_s = 0.0
    return win


def key(win, k):
    win.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def key_up(win, k):
    win.keyReleaseEvent(QKeyEvent(QEvent.Type.KeyRelease, k, Qt.KeyboardModifier.NoModifier))


def mouse(win, kind, lx, ly):
    pos = QPointF(lx * win.width() / 320.0, (ly + win._view_oy()) * win.height() / float(win._canvas_h()))
    if kind == "move":
        win.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    else:
        b = Qt.MouseButton.LeftButton
        win.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, b, b, Qt.KeyboardModifier.NoModifier))


def adv(win, seconds):
    """推进 seconds 秒(按 1/60 一帧;advance 单次 dt 有封顶,大步长会被截断)。"""
    for _ in range(int(round(seconds / DT))):
        win.advance(DT)


def run_until(win, cond, max_s=30.0):
    """推进到 cond 成立;脚本在等 OK 时替玩家按 Z。返回用掉的秒数。"""
    t = 0.0
    while not cond():
        if t > max_s:
            raise AssertionError("超时 mode=%s wait=%r" % (win.mode, win._wait))
        if win.mode == lw.MODE_SCRIPT and win._wait == "ok":
            key(win, Qt.Key.Key_Z)
            key(win, Qt.Key.Key_Z)
        win.advance(DT)
        t += DT
    return t


def to_menu(win):
    win.start()
    run_until(win, lambda: win.mode == lw.MODE_MENU)


def start_fight(win):
    win._sel = 0
    key(win, Qt.Key.Key_Z)


def to_wave(**kw):
    """玩家点 FIGHT -> 没按准(让光标走出右端) -> 一直推进到弹幕开始。"""
    win = make(**kw)
    to_menu(win)
    start_fight(win)
    run_until(win, lambda: win.mode == lw.MODE_WAVE)
    return win


def phys(img, x, y):
    """(x, y) 是视图坐标(物理像素,不含预览窗口上方那条小花区域):预览窗口的画面比视图高出 img.height() - LH*2。"""
    c = img.pixelColor(int(x), int(y) + img.height() - lw.LH * 2)
    return (c.red(), c.green(), c.blue())


# ===================================================================== 1 攻击条
sfx = []
win = make(sfx_play=sfx.append)
fxs = []
win.fx.connect(lambda n, a: fxs.append(n))
chosen = []
win.choice_made.connect(chosen.append)
to_menu(win)
start_fight(win)
check("点 FIGHT: choice_made(fight)、进攻击条", chosen == ["fight"] and win.mode == lw.MODE_BAR and win._bar is not None)
check("FIGHT 算一刀", win.ls.knives == 1)
check("攻击条: 小花血条显示出来、叙述框清空", win._show_flowey_hp and win._narr_pages == [""])
adv(win, 0.3)
check("光标 1.2 秒走完整条: 0.3 秒走 1/4", abs(win._bar["t"] - 0.3) < 1e-6 and abs(lr.cursor_x(win._bar["t"], lw.BAR_W) - lw.BAR_W / 4) < 1e-6)
img = win.render_frame()
ox = lw.TEXT_BOX[0] * 2 + (lw.TEXT_BOX[2] * 2 - 562) // 2
oy = lw.TEXT_BOX[1] * 2 + (lw.TEXT_BOX[3] * 2 - 128) // 2 + (img.height() - lw.LH * 2)  # 加上预览窗口上方那一条
t_img = ASSETS.target
same = sum(1 for dx in range(0, 562, 31) for dy in range(0, 128, 9) if (img.pixel(ox + dx, oy + dy) & 0xFFFFFF) == (t_img.pixel(dx, dy) & 0xFFFFFF))
check("攻击条画在文本框正中(物理 1x):采样点和 target.png 一致(光标那一列除外)", same > 0.9 * (len(range(0, 562, 31)) * len(range(0, 128, 9))), str(same))
cx = ox + int(lw.BAR_W / 4)
check("光标画在当前位置(14 宽,中心在 x)", any(img.pixel(cx + d, oy + 60) != t_img.pixel(int(lw.BAR_W / 4) + d, 60) for d in range(-6, 7)))
b0 = win._bar["t"]
adv(win, 0.1)
key(win, Qt.Key.Key_Z)
bar = win._bar
check("按确认键停刀: 光标停住、闪一下(0.35 秒)", bar["stop"] is not None and abs(bar["stop"] - lr.cursor_x(b0 + 0.1, 562)) < 1e-3 and bar["flash"] > 0)
stop_t = bar["t"]
adv(win, 0.1)
check("停刀后光标不再走", win._bar["t"] == stop_t)
key(win, Qt.Key.Key_Z)
check("停刀后再按没用(不会重复结算)", win.mode == lw.MODE_BAR and win._bar is not None)
win.close()

# 暴击 / 普通命中 / MISS 的结算和演出顺序
def fight_with(t_stop, seed=3, **kw):
    sfx_ = []
    win = make(sfx_play=sfx_.append, **kw)
    fx_ = []
    win.fx.connect(lambda n, a: fx_.append((n, a)))
    win.ls.rng = random.Random(seed)
    to_menu(win)
    start_fight(win)
    if t_stop is None:
        run_until(win, lambda: win._bar is not None and win._bar["stop"] is not None)
    else:
        adv(win, t_stop)
        key(win, Qt.Key.Key_Z)
    return win, fx_, sfx_


win, fx_, sfx_ = fight_with(0.6)
res = win._bar["res"]
check("光标停在正中: 暴击(100 点 = 一刀打光)", res == (100, True), str(res))
run_until(win, lambda: win._bubble is not None and win._bubble[0] == "暴击?!")
check("暴击说 fight_crit(气泡里)", win._bubble[0] == "暴击?!")
run_until(win, lambda: win.mode == lw.MODE_MORPH or win.mode == lw.MODE_WAVE)
names = [n for n, a in fx_]
check("第一阶段暴击的演出顺序: 刀光 -> 伤害数字 -> 抖 -> 闪白 -> 血条掉光 -> 读档回满 -> 坏笑", names == ["slash", "damage", "shake", "flash", "hp_drop", "reload", "grin"], str(names))
check("演出指令的参数: 伤害 100、血条 100->0", ("damage", (100,)) in fx_ and ("hp_drop", (100, 0)) in fx_)
check("音效顺序: slash.wav 先、damage.wav 后", [s for s in sfx_ if s in ("slash", "damage")] == ["slash", "damage"], str(sfx_))
check("读档回满: 预览里小花血条又是 100", win._pfx["hp"] == 100.0 and win._pfx["hp_anim"] is None)
check("读档: 下一波时长 x0.7(第 11 轮: 6.5 -> 4.55)、plan.loaded", win._plan.loaded and abs(win._plan.duration - 4.55) < 1e-9)
win.close()

win, fx_, sfx_ = fight_with(0.35)
res = win._bar["res"]
check("光标停在中心偏左: 普通命中(不是暴击)", res is not None and res[1] is False and 8 <= res[0] < 100, str(res))
bubbles = []
run_until(win, lambda: win._bubble is not None and win._bubble[0] in ("读档读档~", "暴击?!"), 20)
check("普通命中说 fight_reload", win._bubble[0] == "读档读档~", str(win._bubble))
names = [n for n, a in fx_]
check("普通命中的 hp_drop 是 100 -> 100-伤害,小花血条先掉下去再回满", ("hp_drop", (100, 100 - res[0])) in fx_)
win.close()
win, fx_, sfx_ = fight_with(0.35)
run_until(win, lambda: win._pfx["hp_anim"] is not None and win._pfx["hp_anim"]["to"] < 100)
mid = []
for _ in range(40):
    win.advance(DT)
    mid.append(win._pfx["hp"])
check("小花血条动画: 掉下去(最低 = 100-伤害,伤害 8~44)再回满", 56 <= min(mid) <= 92 and mid[-1] > min(mid), str((min(mid), mid[-1])))
win.close()

win, fx_, sfx_ = fight_with(None)
check("光标走出右端没按: 自动 MISS(res=None)", win._bar["res"] is None and win._bar["stop"] > lw.BAR_W)
run_until(win, lambda: win._bubble is not None and win._bubble[0] == "哈哈你打偏了")
check("没按准: miss.png + fight_miss_self(气泡)", [n for n, a in fx_] == ["miss"] and win._pfx["miss"] > 0 and not win.ls.just_loaded)
check("MISS 没有刀光/伤害音效", not [s for s in sfx_ if s in ("slash", "damage")], str(sfx_))
img = win.render_frame()
check("MISS 图画在预览里的小花图上方(物理 1x,miss.png 的像素出现)", any(img.pixelColor(x, y).red() > 0 for x in range(lw.FLOWEY_BOX[0] * 2 - 20, (lw.FLOWEY_BOX[0] + lw.FLOWEY_BOX[2]) * 2 + 20, 3) for y in range(4, lw.FLOWEY_BOX[1] * 2 - 4, 3)))
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("没读档: 下一波时长是第一阶段这一波连放 5 次 rain 的 6.5 秒(第 11 轮,原来 5 秒)", abs(win._plan.duration - 6.5) < 1e-9 and not win._plan.loaded)
win.close()

# 钻土占位演出(第二阶段 FIGHT)
st = lr.LevelState(1)
st.phase = 2
win = make(state=st)
fx_ = []
win.fx.connect(lambda n, a: fx_.append(n))
to_menu(win)
st.sway = 3
start_fight(win)
adv(win, 0.6)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win._pfx["burrow"] is not None)
check("第二阶段 FIGHT: 钻土(dodge)演出", fx_ == ["dodge"], str(fx_))
idxs = []
for _ in range(200):  # 整个动画 2.65 秒
    win.advance(DT)
    idxs.append(win._flowey_burrow_index())
seq = [k for k in idxs if k is not None]
check("钻土: 预览里的小花图用真的钻土帧(倒放 8 -> 0、停在土里帧 0、正放 0 -> 8),演完恢复,整个动画 2.65 秒",
      seq[0] == 8 and 0 in seq and seq[-1] == 8 and idxs[-1] is None and min(seq) == 0 and abs(lw.FX_WAIT["dodge"] - 2.65) < 1e-9, str(seq[::15]))
check("第二阶段 FIGHT 动摇 -1(3 -> 2)", win.ls.sway == 2)
win.close()

# 抖动 / 闪白
win = make()
to_menu(win)
win._do_fx("shake", ())
dxs = []
for _ in range(40):
    win.advance(DT)
    dxs.append(win._flowey_dx())
check("抖动: 左右摆动、幅度 <= 4、之后停下", max(dxs) > 0 and min(dxs) < 0 and max(abs(d) for d in dxs) <= 4 and dxs[-1] == 0, str(dxs[:12]))
win._do_fx("flash", ())
win.advance(0.01)
img = win.render_frame()
_fx0, _fy0, _fw, _fh = lw.FLOWEY_BOX


def _white_count(im):
    return sum(1 for x in range(_fx0 * 2, (_fx0 + _fw) * 2, 2) for y in range(_fy0 * 2, (_fy0 + _fh) * 2, 2) if im.pixelColor(x, y).red() == 255 and im.pixelColor(x, y).green() == 255
               and im.pixelColor(x, y).blue() == 255)


base_white = _white_count(img)
max_white = 0
for _ in range(10):
    win.advance(0.01)
    max_white = max(max_white, _white_count(win.render_frame()))
check("闪白: 预览里的小花图短暂变成白色剪影(白色像素明显变多)", max_white > base_white * 1.5 + 20, "%d -> %d" % (base_white, max_white))
win.close()

# 飘伤害数字
win = make()
to_menu(win)
win._do_fx("damage", (37,))
adv(win, 0.3)
check("头上飘伤害数字: 有一个在飘", len(win._pfx["numbers"]) == 1 and win._pfx["numbers"][0]["text"] == "37")
adv(win, 1.0)
check("伤害数字飘完就消失", win._pfx["numbers"] == [])
win.close()

# ===================================================================== 2 第 8 刀 / 警告
win = make()
chosen = []
win.choice_made.connect(chosen.append)
events = []
win.run_event.connect(lambda k, d: events.append(k))
to_menu(win)
for i in range(7):
    start_fight(win)
    run_until(win, lambda: win._bar is not None and win._bar["stop"] is not None)  # 不按,走出右端 = MISS
    run_until(win, lambda: win.mode == lw.MODE_MENU, 60)
check("连着砍 7 刀都回到玩家回合", win.ls.knives == 7 and win.mode == lw.MODE_MENU)
start_fight(win)
run_until(win, lambda: win.mode == lw.MODE_END)
check("第 8 刀: 直接进'腻了'结局(不进攻击条)、发 bored 事件", win.ls.knives == 8 and events == ["bored"] and win._bar is None)
check("腻了结局: 不算赢/不算死亡", win.ls.counters.clears[1] == 0 and win.ls.counters.deaths_total == 0)
win.close()
win = make()
to_menu(win)
said = []
for i in range(4):
    start_fight(win)
    run_until(win, lambda: win._bar is not None and win._bar["stop"] is not None)
    run_until(win, lambda: win.mode in (lw.MODE_WAVE, lw.MODE_MORPH) or win._bubble is not None and win._bubble[0] == "别再砍了哦", 60)
    said.append(win._bubble is not None and win._bubble[0] == "别再砍了哦")
    run_until(win, lambda: win.mode == lw.MODE_MENU, 60)
check("第 4 刀出手前说 fight_warn(前 3 刀不说)", said == [False, False, False, True], str(said))

# ===================================================================== 3 一波弹幕
win = to_wave()
b = win._battle
check("放弹幕: Battle 是这一波的计划(第 1 关第一阶段第 1 回合 = rain,第 11 轮起连放 5 次 = 6.5 秒,原来 5 秒)", win._plan.kinds == ["rain"] and win._plan.duration == 6.5 and b.director.duration == 6.5)
check("放弹幕: 框是这一波的形状(第 1 关第一阶段第 1 回合 rain = 默认出招框 110,3,100,70)、endless=False、hp/max_hp 从 LevelState 来", tuple(b.arena.rect()) == (110.0, 3.0, 100.0, 70.0) and b.endless is False
      and b.hp == win.ls.hp == 20 and b.max_hp == 20 and b.diff["dmg"] == 3)
check("放弹幕: 数量/速度倍率来自计划(第一阶段 0.7 / 0.85,速度再乘 LEVEL_SPEED_MULT 1.2)", abs(b.count_mult - 0.7) < 1e-9 and abs(b.fixed_mult - 0.85 * D.LEVEL_SPEED_MULT) < 1e-9)
check("放弹幕: 鼠标指针隐藏", win.cursor().shape() == Qt.CursorShape.BlankCursor)
img = win.render_frame()
check("弹幕框白边在弹幕框位置", phys(img, (110 - 2) * 2, 40 * 2) == (255, 255, 255) and phys(img, (110 + 100 + 1) * 2, 40 * 2) == (255, 255, 255))
st_b = win.ls.round_in_phase
t_end = run_until(win, lambda: win.mode == lw.MODE_MENU, 20)
check("放满 6.5 秒硬时长后(第 11 轮,原来 5 秒): 结算(round_in_phase +1)、框变回文本框、回玩家回合", win.ls.round_in_phase == st_b + 1 and win._battle is None and win._last_wave is not None and win._last_wave["duration"] == 6.5)
check("wave_end 带结算数据: 完美回合(没被打中)", win._last_wave["perfect"] is True and win._last_wave["hits"] == 0)
check("完美回合: 连续完美数 +1", win.ls.perfect_streak == 1)
check("回到玩家回合: 光标恢复", win.cursor().shape() != Qt.CursorShape.BlankCursor)
adv(win, 2.0)
check("框变回文本框(16,3,288,70)", [round(v) for v in win.arena_rect] == [16, 3, 288, 70], str(win.arena_rect))
win.close()

# 被打中: HP、音效、结算
sfx2 = []
win = to_wave(god=False, sfx_play=sfx2.append)
b = win._battle
b.add(b.soul.x, b.soul.y, 0, 0)
win.advance(DT)
check("被打中: 扣 3 点血(第 1 关)、hurt 音效", b.hp == 17 and "hurt" in sfx2)
win._battle.pellets = []
win._battle.tasks = []
win._battle.director.cues = []  # 第 6 轮: 框只有 100 宽,站着不动会被后面的招式再打中,这里只验"被打中 1 次"
check("被打中: 弹幕期间 HP 条显示的是 Battle 里的血", win._shown_hp() == 17)
img = win.render_frame()
bar_w = int(round(20 * 1.5))
check("HP 条: 17/20", phys(img, (96 + bar_w - 2) * 2, (lw.STATUS_Y - 6) * 2) == (196, 22, 28) and phys(img, (96 + 5) * 2, (lw.STATUS_Y - 6) * 2) == (255, 225, 0))
run_until(win, lambda: win.mode == lw.MODE_MENU, 20)
check("结算: hp 带回 LevelState(17)、这一波被打中 1 次、不是完美回合", win.ls.hp == 17 and win._last_wave["hits"] == 1 and win._last_wave["perfect"] is False and win.ls.perfect_streak == 0)
win.close()

# 被打中台词: 50% + 8 秒冷却(按游戏时间);Battle 自己的 say 事件忽略
class FakeRng(object):
    def __init__(self, v):
        self.v = v
        self.calls = 0

    def random(self):
        self.calls += 1
        return self.v

    def uniform(self, a, b):
        return a


win = to_wave(god=False)
win.ls.rng = FakeRng(0.1)
b = win._battle
b.add(b.soul.x, b.soul.y, 0, 0)
win.advance(DT)
check("被打中 + 随机数 <0.5: 说一句 hit(气泡)", win._bubble is not None and win._bubble[0] == "哎呀被打中了")
win._bubble = None
b.pellets = []
for _ in range(80):
    win.advance(DT)
b.add(b.soul.x, b.soul.y, 0, 0)
win.advance(DT)
check("冷却 8 秒内再被打中不说话", win._bubble is None)
b.pellets = []
win2 = to_wave(god=False)
win2.ls.rng = FakeRng(0.9)
b2 = win2._battle
b2.add(b2.soul.x, b2.soul.y, 0, 0)
win2.advance(DT)
check("随机数 >=0.5: 不说话", win2._bubble is None)
win2.close()
win3 = to_wave(god=False)
before = win3._bubble
win3._handle_wave_event(rules.Event("say", {"line": "hit", "t": 0.0}))
win3._handle_wave_event(rules.Event("say", {"line": "start", "t": 0.0}))
check("Battle 自己发的 say 事件一律忽略", win3._bubble is before)
win3.close()
win.close()

# 波里的键鼠
win = to_wave()
b = win._battle
key(win, Qt.Key.Key_Left)
check("波里: 方向键进 battle.inp", b.inp.left and not b.inp.right)
key(win, Qt.Key.Key_D)
check("波里: WASD 也行", b.inp.right)
key_up(win, Qt.Key.Key_Left)
check("松开方向键: inp 清掉", not b.inp.left and b.inp.right)
x0 = b.soul.x
for _ in range(30):
    win.advance(DT)
check("按住 D: 红心往右走", b.soul.x > x0)
key_up(win, Qt.Key.Key_D)
mouse(win, "move", 100, 150)
check("鼠标移动: 红心追鼠标(point_to)", abs(b.soul.tx - 100) < 1.0 and abs(b.soul.ty - 150) < 1.0)
b.soul.become_blue(3.0)
b.soul.ground = True
key(win, Qt.Key.Key_Space)
check("波里空格 = 蓝心跳", b.soul.jump_queued)
mouse(win, "press", 120, 140)
check("波里点鼠标 = 跳 + 追鼠标", abs(b.soul.tx - 120) < 1.0)
key(win, Qt.Key.Key_Z)
check("波里 Z 不是'确认'(不会误触菜单)", win.mode == lw.MODE_WAVE)
win.close()

# 暂停
win = to_wave()
b = win._battle
key(win, Qt.Key.Key_Right)
key(win, Qt.Key.Key_Escape)
check("波里 Esc = 暂停(不是退出)、清键、鼠标指针恢复", win.paused and not win._closing and not b.inp.right and win.cursor().shape() != Qt.CursorShape.BlankCursor)
el0 = b.el
for _ in range(60):
    win.advance(DT)
check("暂停时弹幕不走", b.el == el0)
key(win, Qt.Key.Key_P)
check("暂停时 P 继续、指针又隐藏", not win.paused and win.cursor().shape() == Qt.CursorShape.BlankCursor)
win.event(QEvent(QEvent.Type.WindowDeactivate))
check("波里失焦: 暂停", win.paused and win._paused_by_focus)
win.close()

# 画面:颗粒/红心/警告线/被框裁掉
win = to_wave()
b = win._battle
b.pellets = []
b.tasks = []
b.director.cues = []
b.add(150.0, 30.0, 0, 0)
b.add(20.0, 30.0, 0, 0)
b.soul.x = b.soul.tx = 180.0
b.soul.y = b.soul.ty = 55.0
win.advance(0.001)
img = win.render_frame()
p_ = BASSETS.pellet("white")
check("颗粒画在框里(白色)", any(phys(img, 150 * 2 + dx, 30 * 2 + dy) == (255, 255, 255) for dx in range(-6, 7) for dy in range(-6, 7)))
check("不是从小花发出的颗粒在框外被裁掉(x=20 在框左边 110 之外)", all(phys(img, 20 * 2 + dx, 30 * 2 + dy) == (0, 0, 0) for dx in range(-6, 7, 2) for dy in range(-6, 7, 2)))
b.add(160.0, -6.0, 0, 0, from_speaker=True)  # 从小花发出、在小花和框顶之间(框顶 y=3 以上,视图坐标 -6 = 窗口里小花脚下偏上)
b.add(20.0, -6.0, 0, 0, from_speaker=True)  # 从小花发出、但在框左边之外: 左右两侧照旧裁掉
b.add(160.0, 140.0, 0, 0, from_speaker=True)  # 框下面照旧裁掉
win.advance(0.001)
img = win.render_frame()
check("从小花发出、在小花和框顶之间的颗粒画出来了(白色)", any(phys(img, 160 * 2 + dx, -6 * 2 + dy) == (255, 255, 255) for dx in range(-6, 7) for dy in range(-6, 7)))
check("从小花发出的颗粒左右两侧仍裁掉(x=20)、框下面仍裁掉(y=140)", all(phys(img, 20 * 2 + dx, -6 * 2 + dy) != (255, 255, 255) for dx in range(-6, 7, 2) for dy in range(-6, 7, 2)) and all(phys(img, 160 * 2 + dx, 140 * 2 + dy) == (0, 0, 0) for dx in range(-6, 7, 2) for dy in range(-6, 7, 2)))
b.pellets = [q for q in b.pellets if not q.from_speaker]
check("判定不变: 框外的颗粒不挂红心(snapshot 里 from_speaker 只是标记,红心位置没变)", abs(b.soul.x - 180.0) < 1e-6)
check("红心画在红心位置(红色)", any(phys(img, 180 * 2 + dx, 55 * 2 + dy) == (255, 0, 0) for dx in range(-8, 9) for dy in range(-8, 9)))
b.soul.become_blue(2.0)
win.advance(0.001)
img = win.render_frame()
check("蓝心画蓝色", any(phys(img, 180 * 2 + dx, 55 * 2 + dy)[2] > 200 and phys(img, 180 * 2 + dx, 55 * 2 + dy)[0] < 100 for dx in range(-8, 9) for dy in range(-8, 9)))
win.close()

# 阶段切换台词:第一阶段第 2 回合结束 -> 进第二阶段,说 phase2_enter_lv1
win = make()
to_menu(win)
for i in range(2):
    start_fight(win)
    run_until(win, lambda: win._bar is not None and win._bar["stop"] is not None)
    if i == 0:
        run_until(win, lambda: win.mode == lw.MODE_MENU, 60)
run_until(win, lambda: win._bubble is not None and win._bubble[0] == "好了不装了", 80)
check("第一阶段 2 回合后进第二阶段,小花说 phase2_enter_lv1", win.ls.phase == 2)
run_until(win, lambda: win.mode == lw.MODE_MENU, 30)
check("进第二阶段后玩家回合的叙述框换成 turn_narr_p2", win._narr_pages == ["* 第二阶段"])
win.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡 FIGHT / 弹幕用例全部通过")
sys.exit(0)

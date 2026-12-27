# -*- coding: utf-8 -*-
"""Acceptance tests for wiring the battle window into the pet (主菜单 -> 战斗):
single instance, "战斗" no longer plays the placeholder line, no ambient
chatter / AFK / click / drag / right-click while it is open, auto-close on
lock / hide / quit, the window is never off screen and keeps clear of the
pet and the dialogue bubble, the pellet source follows the pet's position,
TopmostKeeper / pin follow with the pet + bubble above the window in z-order,
and "say" events go out through Flowey's dialogue bubble without piling up.
PetWindow itself is a MagicMock with the real methods bound (same approach as
test_chat_pet_acceptance.py). Nothing is written outside a temp dir.

Run:  QT_QPA_PLATFORM=offscreen python test_battle_pet_integration_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

TMP = Path(tempfile.mkdtemp(prefix="floweypet_battlepet_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt  # noqa: E402
from PyQt6.QtGui import QContextMenuEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import error_log  # noqa: E402

error_log.LOG_PATH = TMP / "error.log"

import battle_rules  # noqa: E402
import pet_menu  # noqa: E402
import topmost_keeper  # noqa: E402
from battle_window import BattleWindow  # noqa: E402
from config import DEFAULT_PET_SIZE_TIERS  # noqa: E402
from dialogue_box import DialogueBox  # noqa: E402
from dialogue_manager import PRI_CHAT, PRI_CLICK, DialogueManager  # noqa: E402
from pet_window import PetWindow  # noqa: E402
from topmost_keeper import TopmostKeeper  # noqa: E402
from undertale_ui import screen_available_rect  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


class _Audio:
    def __getattr__(self, name):
        return lambda *a, **k: None


METHODS = (
    "_on_fight_clicked", "is_battling", "_open_battle", "_position_battle_window", "_on_battle_closed",
    "_on_battle_say", "_position_dialogue_box", "_on_idle_chat_tick", "_trigger_afk_unless_awaiting",
    "_apply_click_through", "_toggle_always_on_top", "_toggle_visible", "_begin_quit", "_apply_pet_scale",
    "mousePressEvent", "mouseMoveEvent", "contextMenuEvent", "_on_time_of_day_tick",
)

BASE_W, BASE_H = 180, 212  # the pet at the 100% tier


def make_pet(x=310, y=200, w=BASE_W, h=BASE_H):
    pet = MagicMock()
    pet.config = {"font_scale": 1.75, "bubble_min_font_size": 15, "bubble_screen_margin": 8, "battle_scale": 1}
    pet._always_on_top = True
    pet.pet_scale = 1.0
    pet.pet_display_width = w
    pet._pending_quit = False
    pet._locked = False
    pet._dragging = False
    pet._chat_box = None
    pet._battle_win = None
    pet._pomodoro_active = False
    pet.state = "idle"
    pet.isVisible.return_value = True
    pet.pomodoro_display.isVisible.return_value = False
    pet.x.return_value, pet.y.return_value = x, y
    pet.width.return_value, pet.height.return_value = w, h
    pet.pos.return_value = QPoint(x, y)
    pet.dialogue_box = DialogueBox(w, 1.75, _Audio(), True, pet_scale=1.0, min_font_px=15)
    pet.reminders.is_awaiting_response.return_value = False
    pet.flirt.is_confronting.return_value = False
    pet.game_detector.is_any_game_running.return_value = False
    for name in METHODS:
        setattr(pet, name, getattr(PetWindow, name).__get__(pet))
    return pet


def pump():
    for _ in range(3):
        app.processEvents()


def open_battle(pet):
    pet._on_fight_clicked()
    pump()
    return pet._battle_win


def close_battle(pet):
    win = pet._battle_win
    if win is not None:
        win.close()
    pump()


def press_event(pet):
    pos = QPointF(5, 5)
    return QMouseEvent(QEvent.Type.MouseButtonPress, pos, QPointF(pet.x() + 5, pet.y() + 5), Qt.MouseButton.LeftButton,
                       Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)


def screen_of(pet):
    return screen_available_rect(pet.x(), pet.y(), pet.width(), pet.height())


def rect_of(w):
    return QRect(w.x(), w.y(), w.width(), w.height())


def overlap(a, b):
    r = a.intersected(b)
    return max(0, r.width()) > 0 and max(0, r.height()) > 0


# ===================================================================== 1
# 菜单项没变,点了开战斗窗口
spec = pet_menu._build_menu_spec(make_pet())
fight_spec = spec[1]
check("主菜单第二项仍是'战斗',现在是分类,第二项'* 无限模式'(action,调 _on_fight_clicked)",
      fight_spec["label"] == "战斗" and fight_spec["type"] == "category"
      and fight_spec["items"][1]["label"] == "* 无限模式" and fight_spec["items"][1]["type"] == "action")

pet = make_pet()
check("开始时没有战斗窗口、is_battling() 为 False", pet._battle_win is None and pet.is_battling() is False)
pet._on_fight_clicked()
check("点'战斗'后窗口已创建(还没显示:推迟到下一轮事件循环)", isinstance(pet._battle_win, BattleWindow) and not pet._battle_win.isVisible())
check("窗口创建后、显示前这一拍 is_battling() 还是 False(只有真的显示出来才算)", pet.is_battling() is False)
pump()
win = pet._battle_win
check("事件循环转过之后窗口显示", win.isVisible())
check("显示之后 is_battling() 为 True", pet.is_battling() is True)
check("窗口是附着模式", win.attached is True)
check("窗口类型 Tool、不是 Popup", win.windowType() == Qt.WindowType.Tool and win.windowType() != Qt.WindowType.Popup)
check("不再播'fight'占位台词(arbiter / dm 没被调用)", not pet.arbiter.finish_feature.called and not pet.dm.trigger_menu_flavor.called)
check("点'战斗'算一次交互", pet.stats.record_interaction.call_count == 1)
check("开战斗时关掉当前菜单弹窗", pet._close_active_popup.called)

spy = MagicMock(wraps=win.open_and_focus)
win.open_and_focus = spy
pet._on_fight_clicked()
pump()
check("再点'战斗':还是同一个窗口", pet._battle_win is win)
check("再点'战斗':只是把它拉到前面(open_and_focus 被调一次)", spy.call_count == 1)
tops = [w for w in QApplication.topLevelWidgets() if isinstance(w, BattleWindow) and w.isVisible()]
check("屏幕上只有一个战斗窗口", tops == [win], str(len(tops)))
check("再点不重复计'战斗开始'(AFK 重置只做了一次)", pet._reschedule_afk_timers.call_count == 1 and pet.stats.record_activity.call_count == 1)

# 关闭
closed_win = win
win.close()
pump()
check("关闭窗口后 _battle_win 清空、is_battling() 为 False", pet._battle_win is None and pet.is_battling() is False)
check("战斗结束时也重置 AFK 计时、记一次活动", pet._reschedule_afk_timers.call_count == 2 and pet.stats.record_activity.call_count == 2)
pet._on_fight_clicked()
pump()
check("关闭之后可以再开一个新窗口", pet._battle_win is not None and pet._battle_win is not closed_win and pet._battle_win.isVisible())
close_battle(pet)

# 测试替身:_battle_win 是 MagicMock 自动属性时,当"没开"(照 _chat_visible 的写法)
from pet_window import _battle_visible, _close_battle  # noqa: E402

stand_in = MagicMock()
check("替身上 _battle_win 是 MagicMock 自动属性 -> 当'没开'", _battle_visible(stand_in) is False)
_close_battle(stand_in)
check("替身上的 _close_battle 不会去 close 那个 MagicMock", not stand_in._battle_win.close.called)
check("没有这个属性的替身 -> 当'没开'", _battle_visible(SimpleNamespace()) is False)
hidden = SimpleNamespace(_battle_win=BattleWindow(assets=win._assets))
check("真窗口但还没显示 -> 还不算'开着'", _battle_visible(hidden) is False)
_close_battle(hidden)
check("没显示的真窗口也能被 _close_battle 关掉", hidden._battle_win._closing is True)

# 不该开的时候不开
for label, setup in (("退出中", lambda p: setattr(p, "_pending_quit", True)),
                     ("锁定中", lambda p: setattr(p, "_locked", True)),
                     ("隐身中", lambda p: setattr(p.isVisible, "return_value", False))):
    p2 = make_pet()
    setup(p2)
    p2._on_fight_clicked()
    pump()
    check(f"{label}点'战斗'不开窗口", p2._battle_win is None and p2.is_battling() is False)

# ===================================================================== 2
# 战斗中小花安静
pet = make_pet()
open_battle(pet)
pet._on_idle_chat_tick()
check("战斗中随机闲聊不触发", not pet.dm.trigger_idle_random.called)
check("战斗中闲聊计时器照常续上(战斗结束后能恢复)", pet._schedule_idle_chat.called)
pet._trigger_afk_unless_awaiting(5)
check("战斗中 AFK 不触发", not pet.dm.trigger_afk.called)
pet._on_time_of_day_tick()
check("战斗中不说'深夜/早安'这类主动台词", not pet.dm.check_time_of_day_triggers.called)

n_popup, n_act = pet._close_active_popup.call_count, pet.stats.record_activity.call_count
pet.mousePressEvent(press_event(pet))
check("战斗中点小花身体: 不拖动、不算互动、不关菜单、不重置 AFK", pet._dragging is False and not pet.dm.record_interaction.called
      and pet._close_active_popup.call_count == n_popup and pet.stats.record_activity.call_count == n_act)
pet.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(9, 9), QPointF(pet.x() + 90, pet.y() + 90), Qt.MouseButton.NoButton,
                               Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
check("战斗中拖不动小花(move 没被调用)", not pet.move.called)
popup_calls = pet._close_active_popup.call_count
pet.contextMenuEvent(None)
pump()
check("战斗中右键: 不开菜单", not pet._show_context_menu.called and pet._close_active_popup.call_count == popup_calls)

close_battle(pet)
check("窗口关闭后拦截解除: is_battling() 为 False", pet.is_battling() is False)
pet._on_idle_chat_tick()
check("关闭后随机闲聊恢复", pet.dm.trigger_idle_random.called)
pet._trigger_afk_unless_awaiting(5)
check("关闭后 AFK 恢复", pet.dm.trigger_afk.called)
pet._on_time_of_day_tick()
check("关闭后主动台词恢复", pet.dm.check_time_of_day_triggers.called)
pet.mousePressEvent(press_event(pet))
check("关闭后点小花又能拖/算互动", pet._dragging is True and pet.dm.record_interaction.called)
pet.contextMenuEvent(None)
pump()
check("关闭后右键又能开菜单", pet._show_context_menu.called)

# ===================================================================== 3
# 锁定 / 隐身 / 退出 先关掉战斗窗口
pet = make_pet()
win = open_battle(pet)
pet._apply_click_through(True)
pump()
check("锁定: 先关掉战斗窗口", win._closing is True and pet._battle_win is None)
pet._apply_click_through(False)

pet = make_pet()
win = open_battle(pet)
pet._toggle_visible()
pump()
check("隐身: 先关掉战斗窗口", win._closing is True and pet._battle_win is None)

pet = make_pet()
win = open_battle(pet)
pet._begin_quit(lambda: [])
pump()
check("退出: 先关掉战斗窗口", win._closing is True and pet._battle_win is None)
check("退出: 之后(退出锁定中)再点战斗打不开", (pet._on_fight_clicked(), pump(), pet._battle_win is None)[-1])

# ===================================================================== 4
# TopmostKeeper 清单、置顶同步、z 序
pet = make_pet()
pet.is_exiting.return_value = False
pet.is_pinned_on_top.return_value = True
pet.pomodoro_display.is_pinned.return_value = True
keeper = TopmostKeeper.__new__(TopmostKeeper)  # 只用它的 _tick();真构造函数要一个真 QObject 当父对象
keeper._pet = pet
keeper._guard_active = lambda: False
recorded = []
orig_apply = topmost_keeper.apply_topmost
topmost_keeper.apply_topmost = lambda w, on: recorded.append((w, on))
try:
    keeper._tick()
    check("没有战斗窗口时,keeper 清单里没有它", not any(isinstance(w, BattleWindow) for w, _ in recorded))
    win = open_battle(pet)
    recorded.clear()
    keeper._tick()
    ws = [w for w, _ in recorded]
    check("TopmostKeeper 清单含战斗窗口(置顶)", win in ws and all(on for _, on in recorded))
    i_win, i_pet, i_box = ws.index(win), ws.index(pet), ws.index(pet.dialogue_box) if pet.dialogue_box in ws else -1
    check("z 序:战斗窗口排在小花本体前面(后 apply 的在上面,所以小花盖在战斗窗口上)", i_win < i_pet)
    pet.dialogue_box.isVisible = lambda: True  # 假装气泡显示着
    recorded.clear()
    keeper._tick()
    ws = [w for w, _ in recorded]
    check("z 序:小花的对话框也排在战斗窗口后面(盖在战斗窗口上)", pet.dialogue_box in ws and ws.index(win) < ws.index(pet.dialogue_box))
    del pet.dialogue_box.isVisible
finally:
    topmost_keeper.apply_topmost = orig_apply

check("战斗窗口默认跟随置顶设置(开着时 is_pinned)", win.is_pinned() is True)
pet.arbiter.begin_feature.return_value = True
pet._toggle_always_on_top(False)
check("取消'置顶'后战斗窗口也取消置顶", win.is_pinned() is False)
pet._toggle_always_on_top(True)
check("重新'置顶'后战斗窗口也置顶", win.is_pinned() is True)
close_battle(pet)
pet2 = make_pet()
pet2._always_on_top = False
w2 = open_battle(pet2)
check("置顶关着时开的战斗窗口不带置顶标志", not (w2.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) and w2.is_pinned() is False)
close_battle(pet2)

# ===================================================================== 5
# 位置:不出屏幕,不挡小花和他的对话框,对话框也不挡战斗框
TIERS = [t for t in DEFAULT_PET_SIZE_TIERS if t <= 1.0]  # 0.25 .. 1.0(办公屏 800x600 的 offscreen 上更大的档放不下并排)
scr = QRect(0, 0, 1, 1)
margin = 8
bad_inside, bad_pet, bad_bubble = [], [], []
cases = 0
for tier in sorted(TIERS):
    w, h = round(BASE_W * tier), round(BASE_H * tier)
    probe = make_pet(0, 0, w, h)
    scr = screen_of(probe)
    spots = {
        "左上角": (scr.x(), scr.y()), "右上角": (scr.right() + 1 - w, scr.y()),
        "左下角": (scr.x(), scr.bottom() + 1 - h), "右下角": (scr.right() + 1 - w, scr.bottom() + 1 - h),
        "左边中间": (scr.x(), scr.center().y() - h // 2), "右边中间": (scr.right() + 1 - w, scr.center().y() - h // 2),
        "上边中间": (scr.center().x() - w // 2, scr.y()), "下边中间": (scr.center().x() - w // 2, scr.bottom() + 1 - h),
    }
    for name, (x, y) in spots.items():
        pet = make_pet(x, y, w, h)
        win = open_battle(pet)
        cases += 1
        r = rect_of(win)
        pet._position_dialogue_box()
        bubble = pet.dialogue_box.geometry()
        pet_rect = QRect(x, y, w, h)
        tag = f"tier={tier} {name} 窗口={r.getRect()} 屏幕={scr.getRect()} 小花={pet_rect.getRect()}"
        if not scr.contains(r):
            bad_inside.append(tag)
        feasible_pet = name in ("左上角", "右上角", "左下角", "右下角", "左边中间", "右边中间") or tier <= 0.5
        if feasible_pet and overlap(r, pet_rect):
            bad_pet.append(tag)
        if tier <= 0.75 and (tier <= 0.5 or name.endswith("角")) and overlap(r, bubble):
            bad_bubble.append(tag + f" 气泡={bubble.getRect()}")
        close_battle(pet)
check(f"屏幕四角/四边 x 各档大小共 {cases} 种情况: 战斗窗口都完整在屏幕里", not bad_inside, str(bad_inside[:3]))
check("窗口不挡小花本体(四角、左右边中间所有档;上下边中间 <=50% 档)", not bad_pet, str(bad_pet[:3]))
check("窗口不挡小花的对话框(<=75% 档四角,<=50% 档所有位置)", not bad_bubble, str(bad_bubble[:3]))

# 位置摆好以后,对话框弹出来也不会盖住战斗框(对话框显示着时重新摆)
pet = make_pet(scr.right() + 1 - 90 - 20, scr.bottom() + 1 - 106 - 20, 90, 106)
win = open_battle(pet)
pet.dialogue_box.isVisible = lambda: True
pet._position_battle_window()
pet._position_dialogue_box()
check("对话框正显示时摆放: 战斗窗口仍不挡对话框", not overlap(rect_of(win), pet.dialogue_box.geometry()))
del pet.dialogue_box.isVisible
close_battle(pet)

# 小花换大小时:窗口跟着重新摆、发射点重新对准
pet = make_pet(560, 380, 180, 212)
pet.screen.return_value.availableGeometry.return_value = screen_of(pet)
pet.sprites.appear_frames = [SimpleNamespace(size=lambda: QSize(90, 106))]
pet.move.side_effect = lambda nx, ny: (setattr(pet.x, "return_value", nx), setattr(pet.y, "return_value", ny))
pet.save_config = MagicMock()
win = open_battle(pet)
origin0 = win.speaker_origin
rect0 = rect_of(win)
pet._apply_pet_scale(0.5)
pump()
check("换大小: 战斗窗口重新摆过(位置变了)且仍在屏幕内", rect_of(win) != rect0 and screen_of(pet).contains(rect_of(win)), f"{rect0} -> {rect_of(win)}")
check("换大小: 发射点重新对准了(变了)", win.speaker_origin != origin0, f"{origin0} -> {win.speaker_origin}")
check("换大小之后窗口仍不挡小花", not overlap(rect_of(win), QRect(pet.x(), pet.y(), pet.width(), pet.height())))
close_battle(pet)

# ===================================================================== 6
# 发射点换算
pet = make_pet(560, 340, 100, 120)  # 屏幕右下
win = open_battle(pet)
check("窗口摆在小花左边(小花在屏幕右半)", rect_of(win).right() < pet.x(), f"{rect_of(win)} vs {pet.x()}")
hx, hy = pet.x() + pet.width() / 2.0, pet.y() + pet.height() * 0.35
lx = (hx - win.x()) * 320.0 / win.width()
ly = (hy - win.y()) * 300.0 / win.height()
ex, ey = BattleWindow.clamp_speaker_origin(lx, ly)
check("发射点 = 小花头部的屏幕位置换算成窗口逻辑坐标,再夹进打得到框的范围",
      abs(win.speaker_origin[0] - ex) < 1e-6 and abs(win.speaker_origin[1] - ey) < 1e-6, f"{win.speaker_origin} vs {(ex, ey)}")
check("小花在窗口右边 -> 发射点在战斗框右边(fan 从右边打过来)", win.speaker_origin[0] > 62 + 196, str(win.speaker_origin))
b = battle_rules.BASE_BOX
check("发射点离框不超过 SPEAKER_REACH(颗粒飞得到)",
      b[0] - 110 - 1e-6 <= win.speaker_origin[0] <= b[0] + b[2] + 110 + 1e-6 and b[1] - 110 - 1e-6 <= win.speaker_origin[1] <= b[1] + b[3] + 110 + 1e-6)
win.start_game()
check("开局后 Battle 的 speakers[0].origin 就是这个发射点", win.battle.speakers[0].origin == win.speaker_origin)
win.battle.director = battle_rules.Director()
win.battle.start_pattern("fan")
win.advance(1 / 60.0)
win.advance(1 / 60.0)
ox, oy = win.speaker_origin
ps = win.battle.pellets
check("fan 花样的 7 颗从小花那个位置出发", len(ps) == 7 and all(abs(p.x - ox) < 6 and abs(p.y - oy) < 6 for p in ps), str([(p.x, p.y) for p in ps][:2]))
sx, sy = win.battle.soul.x, win.battle.soul.y
vx_sum = sum(p.vx for p in ps)
check("fan 往红心的方向飞(从右边来 -> 平均 vx 为负)", vx_sum < 0 and all((p.vx * (sx - ox) + p.vy * (sy - oy)) > 0 for p in ps))
check("战斗中发射点不会变(小花不能拖,窗口也不能拖)", win.speaker_origin == (ox, oy) and win.minimumSize() == win.maximumSize())
close_battle(pet)

# 小花在窗口左边
pet = make_pet(40, 340, 100, 120)
win = open_battle(pet)
check("窗口摆在小花右边(小花在屏幕左半)", rect_of(win).x() > pet.x() + pet.width(), f"{rect_of(win)}")
check("小花在窗口左边 -> 发射点在战斗框左边", win.speaker_origin[0] < 62, str(win.speaker_origin))
close_battle(pet)

# clamp:方向不变,距离收回
ox, oy = BattleWindow.clamp_speaker_origin(-2000, 194)
check("clamp: 太远的发射点沿同一方向收回到 reach 内(框中心 (160,194),半宽 98,reach 110 -> x=-48)", abs(ox - (-48.0)) < 1e-6 and abs(oy - 194.0) < 1e-6, f"{(ox, oy)}")
cx, cy = 62 + 196 / 2, 108 + 172 / 2
fx, fy = BattleWindow.clamp_speaker_origin(cx + 3000, cy + 1500)
check("clamp: 收回后仍在原来的方向上(与框中心的连线斜率不变)", abs((fy - cy) / (fx - cx) - 0.5) < 1e-9, f"{(fx, fy)}")
check("clamp: 已经在范围内的点原样返回", BattleWindow.clamp_speaker_origin(160, 96) == (160.0, 96.0))

# ===================================================================== 7
# say 事件:小花用对话框说,不堆积旧台词
pet = make_pet()
pet.dm = DialogueManager({"total_clicks": 0}, lambda cfg: None, stats=None)
shown = []
pet.dm.show_requested.connect(lambda segs, cat: shown.append((cat, segs)))
pet._on_battle_say("hit")
_hit_pool = __import__("json").load(open(ROOT / "dialogues_battle.json", encoding="utf-8"))["hit"]
check("say(hit): 小花说 dialogues_battle.json 里 hit 池的一句(各段文字和各段表情都来自池)",
      len(shown) == 1 and shown[0][0] == "battle_hit"
      and shown[0][1] in [[{"text": t_, "face": f_} for t_, f_ in zip(e["text"], e["face"])] for e in _hit_pool], str(shown))
for _ in range(30):
    pet._on_battle_say("hit")
check("连续被打中 30 次: 小花正说话时全部丢掉,不排队", len(shown) == 1 and len(pet.dm._queue) == 0, f"shown={len(shown)} queue={len(pet.dm._queue)}")
pet._on_battle_say("soul")
pet._on_battle_say("m1")
check("soul / 里程碑台词同样忙就丢", len(pet.dm._queue) == 0)
pet._on_battle_say("death")
check("death 台词排在后面(不丢),等当前这句说完再说", len(pet.dm._queue) == 1 and pet.dm._queue[0][1] == "battle_death")
pet._on_battle_say("record")
pet._on_battle_say("start")
check("start/death/record 这类少见的台词排队,最多几条", len(pet.dm._queue) == 3)
pet.dm.busy = False
pet.dm._queue.clear()
pet._on_battle_say("start")
check("不忙时 start 立即说", shown[-1][0] == "battle_start")
pet3 = make_pet()
pet3.dm = MagicMock()
pet3._on_battle_say("hit")
pet3._on_battle_say("death")
pri = [c.kwargs.get("priority") for c in pet3.dm.speak.call_args_list]
check("hit 走 PRI_CLICK,death 走 PRI_CHAT", pri == [PRI_CLICK, PRI_CHAT], str(pri))
pet4 = make_pet()
pet4._pending_quit = True
pet4.dm = MagicMock()
pet4._on_battle_say("hit")
check("退出锁定时不说战斗台词", not pet4.dm.speak.called)

# 窗口的 said 信号接到小花
pet = make_pet()
pet.dm = MagicMock()
win = open_battle(pet)
win.start_game()
check("开局 say(start) 通过 said 信号交给小花,窗口里不再画占位气泡", pet.dm.speak.called and win._bubble is None,
      str(pet.dm.speak.call_args_list))
check("附着模式下渲染不报错(没有占位框)", win.render_frame().width() == 320)
close_battle(pet)
# 预览(未附着)还保留占位气泡
pv = BattleWindow(assets=win._assets, god=True)
pv.start_game()
check("预览模式(未附着): 仍用窗口内的占位气泡", pv._bubble is not None and pv._bubble[0] == "【占位】start" and pv.attached is False)
pv.close()

# ===================================================================== 8
# 声音:PetWindow 把 AudioManager 的播放/停止回调传进窗口;窗口关了就释放战斗音效
pet = make_pet()
win = open_battle(pet)
check("PetWindow 把 play_battle_sfx / stop_battle_music 传给战斗窗口",
      win._sfx_play == pet.audio.play_battle_sfx and win._sfx_stop == pet.audio.stop_battle_music)
win.start_game()
win.battle.hp = 1
win.battle.director = battle_rules.Director()
win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
win.advance(1 / 60.0)
check("战斗里的声音走 AudioManager(hp 归零 -> play_battle_sfx('heart_crack'))", pet.audio.play_battle_sfx.call_args_list[-1].args == ("heart_crack",))
pet.audio.stop_battle_music.reset_mock()
pet.audio.release_battle_sounds.reset_mock()
pet._apply_click_through(True)
pump()
check("锁定关窗口: 立刻停音乐、释放战斗音效", pet.audio.stop_battle_music.called and pet.audio.release_battle_sounds.called)
for label, act_fn in (("隐身", lambda p: p._toggle_visible()), ("退出", lambda p: p._begin_quit(lambda: []))):
    p3 = make_pet()
    w3 = open_battle(p3)
    p3.audio.stop_battle_music.reset_mock()
    act_fn(p3)
    pump()
    check(f"{label}关窗口: 立刻停音乐", p3.audio.stop_battle_music.called and w3._closing is True)
check("PetWindow 把 play_menu_move / play_menu_select 当界面音效回调传给战斗窗口",
      win._ui_move == pet.audio.play_menu_move and win._ui_select == pet.audio.play_menu_select)
p5 = make_pet()
open_battle(p5)
p5.audio.play_battle_sfx.reset_mock()
check("还没起局时窗口不会自己放声音", not p5.audio.play_battle_sfx.called)
close_battle(p5)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗接入小花用例全部通过")
sys.exit(0)

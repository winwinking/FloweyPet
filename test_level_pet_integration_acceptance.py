# -*- coding: utf-8 -*-
"""Acceptance tests for wiring the 关卡模式窗口 (LevelWindow, 时间线) into the pet (照 test_battle_pet_integration 改写):
和躲颗粒共用同一个槽位 pet._battle_win(同一时间只有一个战斗窗口)、拦截闲聊/AFK/点击/拖动/右键、
锁定/隐身/退出关窗(并且关窗以后不说 after_*)、置顶和 z 序、摆位、发射点(落在弹幕框里就用 SPEAKER_ORIGIN)、
小花说话(said_line -> dm,说完回调 say_finished、弹幕中途的 hit 忙就丢)、演出信号接到 PetFx、
存档改了就写盘、关窗以后桌面上的小花说 after_win / unlock_next / after_death / after_bored / after_quit。
PetWindow 本体是 MagicMock 套上真方法(同 test_battle_pet_integration)。只在临时目录里写东西。

Run:  QT_QPA_PLATFORM=offscreen python test_level_pet_integration_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelpet_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, Qt  # noqa: E402
from PyQt6.QtGui import QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import error_log  # noqa: E402

error_log.LOG_PATH = TMP / "error.log"

import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402
import topmost_keeper  # noqa: E402
from battle_window import BattleWindow  # noqa: E402
from dialogue_box import DialogueBox  # noqa: E402
from dialogue_manager import PRI_CHAT, PRI_CLICK  # noqa: E402
from level_bubble import LevelBubble  # noqa: E402
from level_window import LevelWindow  # noqa: E402
from pet_window import PetWindow, _battle_visible, _close_battle  # noqa: E402
from topmost_keeper import TopmostKeeper  # noqa: E402
from undertale_ui import screen_available_rect  # noqa: E402

level_lines.log_message = lambda *a, **k: None

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


class _Audio:
    def __getattr__(self, name):
        return lambda *a, **k: None


METHODS = (
    "_position_level_window", "_level_body_cx", "_begin_level", "_screen_avail_at", "_hide_pet_for_level", "_replay_level_deferred", "_level_hidden_guard", "_on_pomodoro_tick", "_on_show_requested", "_on_level_zoom_changed", "_show_pet_after_level", "_show_level_bubble", "_position_level_bubble", "_on_level_bubble_finished",
    "_on_fight_clicked", "is_battling", "_open_battle", "_open_level", "_get_level_lines", "_on_level_said_line",
    "_say_level_after_close", "_position_battle_window", "_on_battle_closed", "_on_battle_say", "_position_dialogue_box",
    "_on_idle_chat_tick", "_trigger_afk_unless_awaiting", "_apply_click_through", "_toggle_always_on_top",
    "_toggle_visible", "_begin_quit", "_apply_pet_scale", "mousePressEvent", "mouseMoveEvent", "contextMenuEvent",
    "_on_time_of_day_tick", "_on_dialogue_finished",
)
BASE_W, BASE_H = 180, 212


def new_progress(tutorial="done", unlocked=1):
    p = level_save.LevelProgress()
    p.data["tutorial"] = tutorial
    p.data["unlocked"] = unlocked
    return p


def make_pet(x=310, y=200, w=BASE_W, h=BASE_H, progress=None):
    pet = MagicMock()
    pet.config = {"font_scale": 1.75, "bubble_min_font_size": 15, "bubble_screen_margin": 8}
    pet._always_on_top = True
    pet.pet_scale = 1.0
    pet.pet_display_width = w
    pet._pending_quit = False
    pet._pending_hide = False
    pet._locked = False
    pet._dragging = False
    pet._chat_box = None
    pet._battle_win = None
    pet._level_lines = None
    pet._level_silent_close = False
    pet._level_saved_pos = None
    pet._pomodoro_active = False
    pet._current_category = None
    pet.state = "idle"
    pet.isVisible.return_value = True
    pet.setVisible.side_effect = lambda v: setattr(pet.isVisible, "return_value", bool(v))
    pet._level_pet_hidden = False
    pet._level_deferred = []
    pet.pomodoro.is_running = False
    pet._pending_quit = False
    pet.pomodoro_display.isVisible.return_value = False
    pet.x.return_value, pet.y.return_value = x, y
    pet.width.return_value, pet.height.return_value = w, h
    pet.pos.return_value = QPoint(x, y)
    pet.dialogue_box = DialogueBox(w, 1.75, _Audio(), True, pet_scale=1.0, min_font_px=15)
    pet.reminders.is_awaiting_response.return_value = False
    pet.flirt.is_confronting.return_value = False
    pet.game_detector.is_any_game_running.return_value = False
    pet.dm.busy = False
    pet.level_bubble = LevelBubble(w, 1.75, _Audio(), True, pet_scale=1.0, min_font_px=15)
    pet._level_bubble_waiting = False
    pet.stats.level_progress.return_value = progress if progress is not None else new_progress()
    for name in METHODS:
        setattr(pet, name, getattr(PetWindow, name).__get__(pet))
    return pet


def pump():
    for _ in range(3):
        app.processEvents()


def open_level(pet):
    pet._open_level()
    pump()
    return pet._battle_win


def close_win(pet):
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


# ===================================================================== 1 开窗 / 单实例 / 共用槽位
pet = make_pet()
check("开始时没有战斗窗口", pet._battle_win is None and pet.is_battling() is False)
pet._open_level()
check("点'时间线'后窗口已创建(还没显示:推迟到下一轮事件循环)", isinstance(pet._battle_win, LevelWindow) and not pet._battle_win.isVisible())
check("创建后、显示前 is_battling() 还是 False", pet.is_battling() is False)
pump()
win = pet._battle_win
check("事件循环转过之后窗口显示、is_battling() 为 True", win.isVisible() and pet.is_battling() is True)
check("窗口是预览那套整块黑窗口布局(不是贴脚下的附着模式)、Tool 窗口不是 Popup", win.attached is False and win._oy == lw.PREVIEW_TOP and win.windowType() == Qt.WindowType.Tool)
check("存档来自 stats.level_progress()(同一个对象,写盘改的就是 stats 里那份)", win.progress is pet.stats.level_progress.return_value)
check("进时间线画面(教学做完、解锁第 1 关)", win.mode == lw.MODE_TIMELINE, win.mode)
check("点'时间线'算一次交互、关掉当前菜单弹窗", pet.stats.record_interaction.call_count == 1 and pet._close_active_popup.called)
check("音效/界面音效回调传给窗口", win._sfx_play == pet.audio.play_battle_sfx and win._sfx_stop == pet.audio.stop_battle_music
      and win._ui_move == pet.audio.play_menu_move and win._ui_select == pet.audio.play_menu_select)
check("窗口读的是关卡台词(LevelLines)", isinstance(win._lines, level_lines.LevelLines) and win._lines is pet._level_lines)
spy = MagicMock(wraps=win.open_and_focus)
win.open_and_focus = spy
pet._open_level()
pump()
check("再点'时间线': 还是同一个窗口、只拉到前面", pet._battle_win is win and spy.call_count == 1)
check("再点不重复计开始(AFK 重置只做一次)", pet._reschedule_afk_timers.call_count == 1 and pet.stats.record_activity.call_count == 1)
pet._on_fight_clicked()
pump()
check("时间线开着时点'躲颗粒': 不开第二个窗口(同一个槽位),只拉到前面", pet._battle_win is win
      and len([w for w in QApplication.topLevelWidgets() if isinstance(w, (BattleWindow, LevelWindow)) and w.isVisible()]) == 1)
win.close()
pump()
check("关闭后 _battle_win 清空、is_battling() 为 False,AFK 重置、记一次活动", pet._battle_win is None and not pet.is_battling()
      and pet._reschedule_afk_timers.call_count == 2 and pet.stats.record_activity.call_count == 2)

pet = make_pet()
pet._on_fight_clicked()
pump()
bwin = pet._battle_win
check("(前提)躲颗粒开着", isinstance(bwin, BattleWindow) and pet.is_battling())
spy = MagicMock(wraps=bwin.open_and_focus)
bwin.open_and_focus = spy
pet._open_level()
pump()
check("躲颗粒开着时点'时间线': 不开关卡窗口,只拉到前面", pet._battle_win is bwin and spy.call_count == 1)
bwin.close()
pump()

# 替身 / isinstance 元组
stand_in = MagicMock()
check("替身上 _battle_win 是 MagicMock 自动属性 -> 当'没开'", _battle_visible(stand_in) is False)
_close_battle(stand_in)
check("替身上的 _close_battle 不会去 close 那个 MagicMock", not stand_in._battle_win.close.called)
hidden = SimpleNamespace(_battle_win=LevelWindow(progress=new_progress()))
check("真的关卡窗口但还没显示 -> 还不算'开着'", _battle_visible(hidden) is False)
_close_battle(hidden)
check("没显示的真关卡窗口也能被 _close_battle 关掉", hidden._battle_win._closing is True)
check("没有这个属性的替身 -> 当'没开'", _battle_visible(SimpleNamespace()) is False)

for label, setup in (("退出中", lambda p: setattr(p, "_pending_quit", True)), ("锁定中", lambda p: setattr(p, "_locked", True)),
                     ("隐身中", lambda p: setattr(p.isVisible, "return_value", False))):
    p2 = make_pet()
    setup(p2)
    p2._open_level()
    pump()
    check(f"{label}点'时间线'不开窗口", p2._battle_win is None and p2.is_battling() is False)

# ===================================================================== 2 战斗中小花安静(照搬)
pet = make_pet(310, 40)  # 窗口贴在小花脚下: 离屏测试屏幕 800x800 里,小花在 y=40 才放得下 212 + 466 的窗口(不用挪小花)
open_level(pet)
pet._on_idle_chat_tick()
check("关卡中随机闲聊不触发", not pet.dm.trigger_idle_random.called)
pet._trigger_afk_unless_awaiting(5)
check("关卡中 AFK 不触发", not pet.dm.trigger_afk.called)
pet._on_time_of_day_tick()
check("关卡中不说'深夜/早安'", not pet.dm.check_time_of_day_triggers.called)
pet.mousePressEvent(press_event(pet))
check("关卡中点小花身体: 不拖动、不算互动", pet._dragging is False and not pet.dm.record_interaction.called)
pet.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, QPointF(9, 9), QPointF(pet.x() + 90, pet.y() + 90), Qt.MouseButton.NoButton,
                               Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
check("关卡中拖不动小花", not pet.move.called)
pet.contextMenuEvent(None)
pump()
check("关卡中右键: 不开菜单", not pet._show_context_menu.called)
close_win(pet)
pet._on_idle_chat_tick()
pet.mousePressEvent(press_event(pet))
pet.contextMenuEvent(None)
pump()
check("关窗后拦截解除(闲聊/拖动/右键都恢复)", pet.dm.trigger_idle_random.called and pet._dragging is True and pet._show_context_menu.called)

# ===================================================================== 3 锁定 / 隐身 / 退出
for label, act in (("锁定", lambda p: p._apply_click_through(True)), ("隐身", lambda p: p._toggle_visible()), ("退出", lambda p: p._begin_quit(lambda: []))):
    p = make_pet(progress=new_progress())
    w = open_level(p)
    p.dm.speak.reset_mock()
    w.progress.start_run(1)  # 假装打到一半(正常关窗会说 after_quit)
    act(p)
    pump()
    check(f"{label}: 先关掉关卡窗口", w._closing is True and p._battle_win is None)
    check(f"{label}逼着关的: 关窗以后不说 after_*(那几个动作自己有台词)", not any(str(c.args[0]).startswith("level_") for c in p.dm.speak.call_args_list))
pet = make_pet()
pet._begin_quit(lambda: [])
pet._open_level()
pump()
check("退出锁定中再点'时间线'打不开", pet._battle_win is None)

# ===================================================================== 4 置顶 / z 序
pet = make_pet()
pet.is_exiting.return_value = False
pet.is_pinned_on_top.return_value = True
pet.pomodoro_display.is_pinned.return_value = True
keeper = TopmostKeeper.__new__(TopmostKeeper)
keeper._pet = pet
keeper._guard_active = lambda: False
recorded = []
orig_apply = topmost_keeper.apply_topmost
topmost_keeper.apply_topmost = lambda w, on: recorded.append((w, on))
try:
    win = open_level(pet)
    recorded.clear()
    keeper._tick()
    ws = [w for w, _ in recorded]
    check("TopmostKeeper 清单含关卡窗口(置顶)", win in ws and all(on for _, on in recorded))
    check("真小花藏着(窗口开着时 isVisible 为假): 不在置顶清单里,不会被保活拉出来", pet not in ws)
    pet.dialogue_box.isVisible = lambda: True
    recorded.clear()
    keeper._tick()
    ws = [w for w, _ in recorded]
    check("z 序: 小花的对话框也在关卡窗口后面(盖在它上面)", pet.dialogue_box in ws and ws.index(win) < ws.index(pet.dialogue_box))
    del pet.dialogue_box.isVisible
finally:
    topmost_keeper.apply_topmost = orig_apply
check("默认跟随置顶设置", win.is_pinned() is True)
pet.arbiter.begin_feature.return_value = True
pet._toggle_always_on_top(False)
check("取消'置顶'后关卡窗口也取消置顶", win.is_pinned() is False)
pet._toggle_always_on_top(True)
check("重新'置顶'后也置顶", win.is_pinned() is True)
close_win(pet)
pet2 = make_pet()
pet2._always_on_top = False
w2 = open_level(pet2)
check("置顶关着时开的关卡窗口不带置顶标志", not (w2.windowFlags() & Qt.WindowType.WindowStaysOnTopHint) and w2.is_pinned() is False)
close_win(pet2)

# ===================================================================== 5 摆位(贴在小花脚下) / 发射点
import undertale_ui  # noqa: E402

BIG = QRect(0, 0, 1920, 1040)  # 离屏测试屏幕只有 800x800;摆位按真实 1920x1040 的屏幕验
_orig_screen = undertale_ui.screen_available_rect
undertale_ui.screen_available_rect = lambda *a, **k: BIG
MARGIN = 8

pet = make_pet(900, 300, 180, 212)
win = open_level(pet)
PW, PH = 180, 212
ax, ay = win.flowey_anchor_screen()
check("第 8 轮: 窗口摆到'窗口里的小花正好落在桌面真小花的位置'(身体中心 x、脚底 y,误差 <= 1 像素)",
      abs(ax - (900 + PW / 2.0)) <= 1.0 and abs(ay - (300 + PH)) <= 1.0, "%s %s" % (win.flowey_anchor_screen(), rect_of(win)))
check("窗口是预览那套整块黑窗口: 默认大小 640 x (LH + 112) * 2", (win.width(), win.height()) == (640, (lw.LH + lw.PREVIEW_TOP) * 2) and win._oy == lw.PREVIEW_TOP)
check("真小花藏起来了(setVisible(False)),还记着'因为关卡藏的'", pet.isVisible() is False and pet._level_pet_hidden is True)
check("藏起来时他不说话: 对话框收掉、dm 被打断、白气泡收掉", pet.dm.cut_off.called and not pet.dialogue_box.isVisible() and not pet.level_bubble.isVisible())
check("藏起来期间 is_battling() 仍为 True(战斗中拦掉的闲聊 / AFK / 点击 / 拖动 / 右键照旧拦)", pet.is_battling() is True)
check("不挪真小花(只藏),也不再记 _level_saved_pos", not pet.move.called and pet._level_saved_pos is None)
ox, oy = win.speaker_origin
check("发射点 = 窗口里小花图的头(和预览一样,在框外面)", not (D.ARENA_BOX[0] <= ox <= D.ARENA_BOX[0] + D.ARENA_BOX[2] and D.ARENA_BOX[1] <= oy <= D.ARENA_BOX[1] + D.ARENA_BOX[3]), str(win.speaker_origin))
check("白气泡 / 演出走窗口里的(没连桌面气泡、没连 PetFx): said_line / fx 信号没有接收者", win.receivers(win.said_line) == 0 and win.receivers(win.fx) == 0)
check("说话声接 audio.play_level_voice", win._voice_play == pet.audio.play_level_voice)
# 关窗: 真小花出现在窗口里那朵小花此刻所在的屏幕位置
pet.move.reset_mock()
close_win(pet)
check("关窗: 真小花直接显示(没动的话原地不动)、不再是'藏起来'", pet.isVisible() is True and pet._level_pet_hidden is False)
check("关窗: 真小花出现在窗口里那朵小花的位置(窗口没拖过 = 原来的位置 900, 300)", pet.move.call_args is not None and tuple(pet.move.call_args.args) == (900, 300), str(pet.move.call_args))
# 窗口被拖到别处再关: 小花留在新位置
pet = make_pet(900, 300, 180, 212)
win = open_level(pet)
win.move(win.x() + 200, win.y() - 100)
nax, nay = win.flowey_anchor_screen()
pet.move.reset_mock()
close_win(pet)
check("窗口被拖走了: 关窗后真小花出现在新位置(窗口里小花的位置)", tuple(pet.move.call_args.args) == (int(round(nax - 90)), int(round(nay - 212))), "%s %s" % (pet.move.call_args, (nax, nay)))
# 放不下: 小花靠屏幕底边 / 侧边 -> 窗口夹回屏内(小花跟着偏一点可以接受),关窗时小花出现在窗口里小花的位置(同样夹在屏内)
for (x_pet, y_pet, label) in ((900, 900, "底边"), (0, 300, "左边"), (1740, 300, "右边"), (900, 0, "上边")):
    pet = make_pet(x_pet, y_pet, 180, 212)
    win = open_level(pet)
    check("小花靠屏幕%s: 窗口夹回屏幕内" % label, BIG.contains(rect_of(win)), str(rect_of(win)))
    close_win(pet)
    check("小花靠屏幕%s: 关窗后真小花整个在屏内" % label, BIG.contains(QRect(*pet.move.call_args.args, 180, 212)), str(pet.move.call_args))

# 小花要站在框的正中间: 窗口里的小花对准真小花的身体(非透明像素左右边界的中点),不是桌宠窗口矩形的中心
from PyQt6.QtGui import QColor, QPainter, QPixmap  # noqa: E402


def lopsided(cx_lo, cx_hi, w=180, h=212):
    """一张身体偏在一侧的小花图: 窗口 w x h,只有 cx_lo..cx_hi 这几列有颜色(窗口里右边留了放气泡的空位)。"""
    pm = QPixmap(w, h)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.fillRect(cx_lo, 60, cx_hi - cx_lo, h - 60, QColor(255, 200, 0))
    p.end()
    return pm


for lo_, hi_ in ((30, 90), (100, 170)):
    pet = make_pet(900, 300, 180, 212)
    frames = {"neutral": lopsided(lo_, hi_), "evil": lopsided(0, 180)}
    pet.sprites.get_face.side_effect = lambda name, idx=0, f=frames: f.get(name, f["neutral"])
    want_c = (lo_ + hi_) / 2.0
    check("身体中心 = neutral 那一帧非透明像素左右边界的中点(%d)" % want_c, abs(pet._level_body_cx() - want_c) < 1e-6, str(pet._level_body_cx()))
    win = open_level(pet)
    ax, ay = win.flowey_anchor_screen()
    check("窗口里小花的身体中心对准真小花的身体中心(屏幕 x = %d),不是桌宠窗口矩形的中心" % (900 + want_c), abs(ax - (900 + want_c)) <= 1.0, "%s" % (ax,))
    close_win(pet)
    check("关窗: 真小花的身体中心回到窗口里小花的位置", abs(pet.move.call_args.args[0] + want_c - ax) <= 1.0, str(pet.move.call_args))
undertale_ui.screen_available_rect = _orig_screen

a, b, c, d = D.ARENA_BOX
pet = make_pet()
pet.config["level_window_zoom"] = 1.25
win = open_level(pet)
check("第 8 轮: 开窗按 config['level_window_zoom'] 的倍数(放不下就夹到屏幕)", abs(win.zoom - min(1.25, win._max_zoom())) < 0.02, win.zoom)
win.zoom_changed.emit(1.1)
check("拖完大小: 只把大小写进 config['level_window_zoom'] 并存盘,不记位置", pet.config["level_window_zoom"] == 1.1 and pet.save_config.called and not any("pos" in k for k in pet.config))
close_win(pet)
# 窗口自己的发射点换算: 小花刚好在框里 -> 退回 SPEAKER_ORIGIN
win = LevelWindow(progress=new_progress(), attached=True)
win.move(100, 100)
gx = 100 + (110 + 50) * win.width() / 320.0
gy = 100 + (3 + 35) * win.height() / float(lw.LH)
check("小花位置换算后落在弹幕框里: 发射点退回 SPEAKER_ORIGIN(框顶上方)", win.set_speaker_from_screen(gx, gy) == (float(D.SPEAKER_ORIGIN[0]), float(D.SPEAKER_ORIGIN[1])))
far = win.set_speaker_from_screen(100 - 5000, 100 + 150)
check("小花很远: 沿同方向收回到打得到框的范围(框中心 -> 发射点射线)", far[0] < 110 and abs(far[0] - (160 - (50 + 110))) < 1e-6, str(far))
check("默认发射点(160, -17)在框外", D.SPEAKER_ORIGIN == (160, -17) and win.speaker_origin == far)
win.close()
pv = LevelWindow(progress=new_progress())
check("预览窗口(没有真小花)的发射点 = 预览里小花图的头(在弹幕框外、夹到打得到框的范围)", not (a <= pv.speaker_origin[0] <= a + c and b <= pv.speaker_origin[1] <= b + d), str(pv.speaker_origin))
pv.close()

# ===================================================================== 6 说话 / 演出: 第 8 轮起都在窗口里画
# (桌面白气泡 LevelBubble / PetFx 桌面演出代码还在,但 PetWindow 不再为关卡窗口调用它们;下面验"确实没调用")
pet = make_pet()
win = open_level(pet)
pet.dm.speak.reset_mock()
win._start_bubble("你好呀", 3.0, "smile")
check("小花说话在窗口里的白气泡里(窗口自己有 _bubble),桌面白气泡 / 黑框 / dm 都不动", win._bubble is not None and not pet.level_bubble.isVisible() and not pet.dialogue_box.isVisible() and not pet.dm.speak.called)
win.fx.emit("shake", ())
check("演出信号没有接 PetFx(抖闪钻土飘字都是窗口里画)", not pet._fx.play.called)
close_win(pet)

# ===================================================================== 7 存档写盘
pet = make_pet()
win = open_level(pet)
pet.stats.save.reset_mock()
win.progress_changed.emit()
check("progress_changed -> stats.save()(存档立刻写盘)", pet.stats.save.call_count == 1)
win.progress.start_run(1)
win._save()
check("窗口改存档(开挑战)就发 progress_changed -> 写盘", pet.stats.save.call_count == 2 and pet.stats.level_progress.return_value.data["last_exit"] == level_save.EXIT_MIDRUN)
close_win(pet)

# ===================================================================== 8 关窗以后桌面上的小花说话
def spoken(p):
    return [(c.args[0], c.kwargs.get("priority")) for c in p.dm.speak.call_args_list if str(c.args[0]).startswith("level_after") or c.args[0] == "level_unlock_next"]


def scenario(setup, tutorial="done"):
    p = make_pet(progress=new_progress(tutorial))
    w = open_level(p)
    p.dm.speak.reset_mock()
    setup(w)
    w.close()
    pump()
    return p, w


p, w = scenario(lambda w: (setattr(w, "mode", lw.MODE_END), setattr(w, "_rows_kind", "clear"), setattr(w, "_unlocked_new", 2)))
check("刚通关后关窗: after_win,解锁了新关再接 unlock_next(都排队 PRI_CHAT)", spoken(p) == [("level_after_win", PRI_CHAT), ("level_unlock_next", PRI_CHAT)], str(spoken(p)))
p, w = scenario(lambda w: (setattr(w, "mode", lw.MODE_END), setattr(w, "_rows_kind", "clear"), setattr(w, "_unlocked_new", 0)))
check("通关但没有新解锁(重打旧关): 只说 after_win", spoken(p) == [("level_after_win", PRI_CHAT)], str(spoken(p)))
p, w = scenario(lambda w: (setattr(w, "mode", lw.MODE_OVER), setattr(w, "_rows_kind", "over")))
check("在 game over 画面关: after_death", spoken(p) == [("level_after_death", PRI_CHAT)], str(spoken(p)))
p, w = scenario(lambda w: (setattr(w, "mode", lw.MODE_END), setattr(w, "_rows_kind", "bored")))
check("腻了结局之后关: after_bored", spoken(p) == [("level_after_bored", PRI_CHAT)], str(spoken(p)))
p, w = scenario(lambda w: (w.progress.start_run(1), setattr(w, "mode", lw.MODE_MENU)))
check("打到一半关: after_quit", spoken(p) == [("level_after_quit", PRI_CHAT)], str(spoken(p)))
p, w = scenario(lambda w: None)
check("在时间线画面关: 不说", spoken(p) == [] and w.mode == lw.MODE_TIMELINE)
p, w = scenario(lambda w: None, tutorial="new")
check("教学关里关: 不说(教学没做完的下次开会说 tut_quit_return)", spoken(p) == [] and w.close_reason() is None)
p3 = make_pet(progress=new_progress())
w3 = open_level(p3)
p3._pending_quit = True
p3.dm.speak.reset_mock()
w3.progress.start_run(1)
w3.close()
pump()
check("退出锁定中关窗: 不说", spoken(p3) == [])

# 通关真的会记下新解锁的关(窗口自己)
cw = LevelWindow(level=1, progress=new_progress(unlocked=1), lines=level_lines.LevelLines(pools={}))
cw.ls.jump_to(3)
cw._choose_mercy()
check("第三阶段点 MERCY 通关: 记下新解锁的第 2 关", cw.unlocked_new == 2 and cw.progress.unlocked == 2)
cw.close()
cw = LevelWindow(level=1, progress=new_progress(unlocked=3), lines=level_lines.LevelLines(pools={}))
cw.ls.jump_to(3)
cw._choose_mercy()
check("重打旧关通关: 没有新解锁(unlocked_new=0)", cw.unlocked_new == 0)
cw.close()

# 关窗清掉 PetFx
pet = make_pet()
pet._fx = MagicMock()
open_level(pet)
close_win(pet)
check("关窗后 _on_battle_closed 重置 AFK、记一次活动", pet._reschedule_afk_timers.call_count == 2 and pet.stats.record_activity.call_count == 2)

# ===================================================================== 9 右键菜单入口
import pet_menu  # noqa: E402

pet = make_pet()
spec = pet_menu._build_menu_spec(pet)
fight = spec[1]
check("主菜单第二项'战斗'是分类,两项(按顺序): * 关卡模式 / * 无限模式", fight["type"] == "category" and [i["label"] for i in fight["items"]] == ["* 关卡模式", "* 无限模式"])
fight["items"][0]["action"]()
pump()
check("菜单里点'* 关卡模式' -> 开关卡窗口(时间线画面)", isinstance(pet._battle_win, LevelWindow) and pet._battle_win.mode == lw.MODE_TIMELINE)
close_win(pet)
fight["items"][1]["action"]()
pump()
check("菜单里点'* 无限模式' -> 还是开躲颗粒窗口(行为不变)", isinstance(pet._battle_win, BattleWindow))
close_win(pet)
leaf_actions = [i["action"] for i in fight["items"]]
check("'* 关卡模式'那项是点的时候才去找 pet._open_level(菜单建好之后替换也生效)", leaf_actions[0] is not pet._open_level)

# ===================================================================== 10 第 9 轮: 真小花藏着期间的番茄钟 / 到点的话 / 兜底
pet = make_pet()
pet.pomodoro.is_running = True
pet.pomodoro.remaining = 1200
win = open_level(pet)
check("真小花藏起来时番茄钟倒计时弹窗也收起来(hide_display 被叫)", pet.pomodoro_display.hide_display.called)
pet.pomodoro_display.set_time.reset_mock()
pet._on_pomodoro_tick()
check("藏着期间每秒一次的 tick 不再把倒计时弹窗显示出来(set_time 不叫),计时本身没停(pomodoro 对象没被动)", not pet.pomodoro_display.set_time.called and not pet.pomodoro.cancel.called)
pet.dm.speak.reset_mock()
pet.dm._current_priority = 30
pet.dm.busy = True
pet._on_show_requested([{"text": "番茄钟到点啦", "face": "smile"}], "pomodoro_focus_done")
pet.dm.busy = True
pet._on_show_requested([{"text": "该喝水了", "face": "neutral"}], "reminder_water")
check("关卡窗口开着: 番茄钟 / 提醒到点的话不弹黑框、不让藏着的小花说话(对话框没显示)", not pet.dialogue_box.isVisible() and len(pet._level_deferred) == 2)
check("记下来的话保留分类 / 内容,dm.busy 还回 False(不堵后面的话)", pet._level_deferred[0][0] == "pomodoro_focus_done" and pet._level_deferred[1][0] == "reminder_water" and pet.dm.busy is False)
pet.dm.speak.reset_mock()
pet.pomodoro_display.set_time.reset_mock()
win.close()
pump()
spoken_cats = [c.args[0] for c in pet.dm.speak.call_args_list]
check("关窗、after_* 说完以后补说: 先 level_after_*(如果有),再是攒下的两句", spoken_cats[-2:] == ["pomodoro_focus_done", "reminder_water"] and spoken_cats[-2:] == ["pomodoro_focus_done", "reminder_water"], spoken_cats)
check("补说的话用 PRI_CHAT(排在 after_* 后面,不插队)", [c.kwargs.get("priority") for c in pet.dm.speak.call_args_list[-2:]] == [10, 10])
check("关窗后番茄钟还在计时: 倒计时弹窗重新显示(set_time 被叫)", pet.pomodoro_display.set_time.called and pet._level_deferred == [])
pet2 = make_pet()
pet2.pomodoro.is_running = False
w2 = open_level(pet2)
pet2.pomodoro_display.set_time.reset_mock()
w2.close()
pump()
check("关窗时番茄钟没在计时: 不显示倒计时弹窗", not pet2.pomodoro_display.set_time.called)

# 兜底: 关卡窗口没走正常关窗流程就没了
pet = make_pet(900, 300, 180, 212)
win = open_level(pet)
check("藏着时兜底定时器在跑", pet._level_guard.start.called)
pet._on_show_requested([{"text": "提醒", "face": "neutral"}], "reminder_x")
pet.move.reset_mock()
win.hide()  # 窗口不可见了,但 closed 没发
pet._level_hidden_guard()
check("兜底: 窗口不可见 -> 真小花在原位出来(没 move、setVisible(True))、不再是'藏着'", pet.isVisible() is True and pet._level_pet_hidden is False and not pet.move.called and pet._battle_win is None)
check("兜底: 攒下的话补说、定时器停掉", [c.args[0] for c in pet.dm.speak.call_args_list][-1] == "reminder_x" and pet._level_guard.stop.called)
pet = make_pet()
win = open_level(pet)
pet._battle_win = None  # 窗口引用丢了
pet._level_hidden_guard()
check("兜底: 窗口引用没了 -> 也出来", pet._level_pet_hidden is False and pet.isVisible() is True)
pet = make_pet()
win = open_level(pet)
pet._level_hidden_guard()
check("兜底: 窗口还在显示 -> 什么都不做", pet._level_pet_hidden is True and pet.isVisible() is False)
close_win(pet)
pet = make_pet()
pet._level_pet_hidden = False
pet._level_hidden_guard()
check("兜底: 本来就没藏 -> 只是停定时器", pet._level_guard.stop.called)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡接入小花用例全部通过")
sys.exit(0)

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
    "_position_level_window", "_level_body_cx", "_show_level_bubble", "_position_level_bubble", "_on_level_bubble_finished",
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
check("窗口是附着模式、Tool 窗口不是 Popup", win.attached is True and win.windowType() == Qt.WindowType.Tool)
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
    check("z 序: 关卡窗口排在小花本体前面(小花盖在它上面)", ws.index(win) < ws.index(pet))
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
check("窗口上沿贴着小花的脚(窗口 y = 小花 y + 小花高)、水平居中对齐小花", win.y() == 300 + 212 and win.x() + win.width() // 2 == 900 + 90, str(rect_of(win)))
check("窗口不再有上面那块空地: 附着窗口高 = LH(145)x2 = 290、宽 640", (win.width(), win.height()) == (640, lw.LH * 2) and lw.LH * 2 == 290)
check("放得下时不挪小花(move 没被调用)", not pet.move.called and pet._level_saved_pos is None)
ox, oy = win.speaker_origin
check("发射点 = 小花头部的位置换算(在窗口上方、框外面): x 对着小花、y 在框顶上方", abs(ox - 160.0) < 1.0 and oy < D.ARENA_BOX[1] and abs(oy - (300 + 212 * 0.35 - 512) / 2.0) < 1.0, str(win.speaker_origin))
a, b, c, d = D.ARENA_BOX
check("发射点不在弹幕框里面", not (a <= ox <= a + c and b <= oy <= b + d))
bad = rect_of(win).intersects(QRect(pet.x(), pet.y(), pet.width(), pet.height())) and overlap(rect_of(win), QRect(pet.x(), pet.y(), pet.width(), pet.height()))
check("窗口不压小花(只是贴着脚)", not bad)
close_win(pet)
check("关窗后没挪过小花,所以也不用挪回去", not pet.move.called)

# 小花离屏幕底边太近: 先把小花往上挪,关窗后挪回原位
pet = make_pet(900, 800, 180, 212)
win = open_level(pet)
want_y = BIG.bottom() + 1 - MARGIN - lw.LH * 2 - 212
check("小花离底边太近放不下窗口: 先把小花往上挪到放得下的地方(窗口贴着脚、整个在屏内)", pet.move.call_args.args == (900, want_y) and pet._level_saved_pos == (900, 800), str(pet.move.call_args))
check("挪完以后窗口贴着挪过的小花的脚、整个在屏内", win.y() == want_y + 212 and win.y() + win.height() <= BIG.bottom() + 1 - MARGIN, str(rect_of(win)))
pet.move.reset_mock()
close_win(pet)
check("关窗后把小花挪回原位(900, 800)", pet.move.call_args.args == (900, 800) and pet._level_saved_pos is None, str(pet.move.call_args))

# 离侧边太近
for x_pet, label, want_x in ((0, "左边", None), (1740, "右边", None)):
    pet = make_pet(x_pet, 300, 180, 212)
    win = open_level(pet)
    moved = pet.move.call_args.args if pet.move.called else None
    cx_ok = moved is not None and (moved[0] + 90 - 320 >= MARGIN) and (moved[0] + 90 + 320 <= BIG.right() + 1 - MARGIN)
    check("小花离屏幕%s太近放不下窗口: 先把小花往里挪,窗口整个在屏内、还是贴着脚居中" % label, cx_ok and BIG.contains(rect_of(win)) and win.x() + 320 == moved[0] + 90, "%s %s" % (moved, rect_of(win)))
    pet.move.reset_mock()
    close_win(pet)
    check("关窗后挪回原位(%d, 300)" % x_pet, pet.move.call_args.args == (x_pet, 300))

# 换大小: 重新对齐(小花变大变小,窗口跟着贴脚)
pet = make_pet(900, 300, 180, 212)
win = open_level(pet)
pet.width.return_value, pet.height.return_value = 90, 106
pet._position_battle_window()
check("小花换了大小: 窗口重新贴到新的脚下、水平重新居中", win.y() == 300 + 106 and win.x() + win.width() // 2 == 900 + 45, str(rect_of(win)))
close_win(pet)

# 小花要站在框的正中间: 框的水平中心对准小花身体(非透明像素左右边界的中点),不是桌宠窗口矩形的中心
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
    frames = {"neutral": lopsided(lo_, hi_), "evil": lopsided(0, 180)}  # 别的表情的图宽差很多: 框不能跟着晃
    pet.sprites.get_face.side_effect = lambda name, idx=0, f=frames: f.get(name, f["neutral"])
    want_c = (lo_ + hi_) / 2.0
    check("身体中心 = neutral 那一帧非透明像素左右边界的中点(%d)" % want_c, abs(pet._level_body_cx() - want_c) < 1e-6, str(pet._level_body_cx()))
    win = open_level(pet)
    check("框的水平中心对准小花身体中心(窗口中心 = 屏幕上小花身体中心),不是桌宠窗口矩形的中心", abs((win.x() + win.width() / 2.0) - (900 + want_c)) <= 1.0, "%s want %s" % (rect_of(win), 900 + want_c))
    pet.sprites.get_face.side_effect = lambda name, idx=0, f=frames: f["evil"]
    pet._position_battle_window()
    check("换表情(图的宽度差很多)以后框不动: 中心还是进关卡时算的那个", abs((win.x() + win.width() / 2.0) - (900 + want_c)) <= 1.0 and abs(pet._level_body_cx() - want_c) < 1e-6)
    close_win(pet)
pet = make_pet(0, 300, 180, 212)
frames = {"neutral": lopsided(30, 90)}
pet.sprites.get_face.side_effect = lambda name, idx=0, f=frames: f["neutral"]
win = open_level(pet)
moved = pet.move.call_args.args if pet.move.called else None
check("小花放不下要挪开: 挪完也按身体中心对齐(窗口中心 = 新位置 + 身体中心)", moved is not None and abs((win.x() + win.width() / 2.0) - (moved[0] + 60)) <= 1.0, "%s %s" % (moved, rect_of(win)))
close_win(pet)
undertale_ui.screen_available_rect = _orig_screen

# 窗口自己的发射点换算: 小花刚好在框里 -> 退回 SPEAKER_ORIGIN
win = LevelWindow(progress=new_progress(), attached=True)
win.move(100, 100)
gx = 100 + (100 + 60) * win.width() / 320.0
gy = 100 + (3 + 42) * win.height() / float(lw.LH)
check("小花位置换算后落在弹幕框里: 发射点退回 SPEAKER_ORIGIN(框顶上方)", win.set_speaker_from_screen(gx, gy) == (float(D.SPEAKER_ORIGIN[0]), float(D.SPEAKER_ORIGIN[1])))
far = win.set_speaker_from_screen(100 - 5000, 100 + 150)
check("小花很远: 沿同方向收回到打得到框的范围(框中心 -> 发射点射线)", far[0] < 100 and abs(far[0] - (160 - (60 + 110))) < 1e-6, str(far))
check("默认发射点(160, -17)在框外", D.SPEAKER_ORIGIN == (160, -17) and win.speaker_origin == far)
win.close()
pv = LevelWindow(progress=new_progress())
check("预览窗口(没有真小花)的发射点 = 预览里小花图的头(在弹幕框外、夹到打得到框的范围)", not (a <= pv.speaker_origin[0] <= a + c and b <= pv.speaker_origin[1] <= b + d), str(pv.speaker_origin))
pv.close()

# ===================================================================== 6 说话(白色对话气泡) / 说完回调 / hit
pet = make_pet()
win = open_level(pet)
pet.dm.speak.reset_mock()
win.said_line.emit("你好呀", "smile", "open_first_lv1")
bub = pet.level_bubble
check("said_line -> 白色气泡说这一段(不走黑色对话框/dm)", bub.isVisible() and not pet.dm.speak.called and not pet.dialogue_box.isVisible())
check("这一段说完要叫窗口的 say_finished(等着)", pet._level_bubble_waiting is True)
check("气泡带着窗口给的文字和表情: 第一段表情交给小花(on_segment_face 被叫到)", bub._segments == [{"text": "你好呀", "face": "smile"}])
for _ in range(40):
    app.processEvents()
    bub._tick() if bub._typing_timer.isActive() else None
check("气泡里在打字(沿用 DialogueBox 的打字机)", bub._revealed > 0 or bub._full_page_text != "")
win.said_line.emit("别动!", ["grin", "evil"], "turn_narr_p1")
check("表情是列表时原样交出去(老格式),新的一段替换旧的", bub._segments == [{"text": "别动!", "face": ["grin", "evil"]}])
bub.stop_immediately()
pet._level_bubble_waiting = False
pet.dm.busy = True
win.said_line.emit("哎呀被打中了", "evil", "hit")
check("弹幕中途 hit: 小花正忙(dm 忙)就丢", not bub.isVisible())
pet.dm.busy = False
win.said_line.emit("哎呀被打中了", "evil", "hit")
check("不忙时 hit 马上用气泡说,不等说完(waiting=False)", bub.isVisible() and pet._level_bubble_waiting is False)
win.said_line.emit("又被打中", "evil", "hit")
check("气泡正在说话时再来 hit: 丢掉(不打断正在说的)", bub._segments == [{"text": "哎呀被打中了", "face": "evil"}])
bub.stop_immediately()
pet._pending_quit = True
win.said_line.emit("x", "neutral", "open_first_lv1")
check("退出锁定时不说", not bub.isVisible())
pet._pending_quit = False

# 说完回调: 气泡 finished -> 窗口的 say_finished()
win._wait = "say"
win._steps = []
win._then = lambda: None
pet._level_bubble_waiting = True
pet._on_level_bubble_finished()
pump()
check("小花把这一段说完(气泡 finished) -> 窗口的 say_finished() 被叫到(等待结束)", win._wait is None)
check("说完之后 waiting 复位", pet._level_bubble_waiting is False)
win._wait = "say"
pet._level_bubble_waiting = False
pet._on_level_bubble_finished()
pump()
check("hit(waiting=False)说完不会去叫 say_finished", win._wait == "say")
pet2 = make_pet()
pet2._level_bubble_waiting = True
pet2._on_level_bubble_finished()
pump()
check("没有关卡窗口时气泡说完不报错", pet2._battle_win is None)
check("(黑框)DialogueBox 的 finished 不再管关卡台词(level_say 类别没了)", "level_say" not in (ROOT / "src" / "pet_window.py").read_text(encoding="utf-8"))
close_win(pet)

# 外观 / 摆位
pet = make_pet(900, 300, 180, 212)
undertale_ui.screen_available_rect = lambda *a, **k: BIG
win = open_level(pet)
win.said_line.emit("你好呀", "smile", "open_first_lv1")
bub = pet.level_bubble
rect_b = rect_of(bub)
pet_rect = QRect(pet.x(), pet.y(), pet.width(), pet.height())
check("气泡摆在小花旁边: 不挡小花、不挡关卡窗口、在屏内", not overlap(rect_b, pet_rect) and not overlap(rect_b, rect_of(win)) and BIG.contains(rect_b), "%s %s %s" % (rect_b, pet_rect, rect_of(win)))
side = bub.tail_side
check("尖角朝着小花(气泡在右边 -> 尖角在左;在左边 -> 尖角在右)", (side == "left" and rect_b.x() > pet_rect.x()) or (side == "right" and rect_b.x() < pet_rect.x()), side)
img = bub.grab().toImage()
body = bub.body_rect()
cx, cy = int(body.x() + body.width() / 2), int(body.y() + body.height() - 8)
c = img.pixelColor(cx, cy)
check("白底(气泡主体里没字的地方是白色)", (c.red(), c.green(), c.blue()) == (255, 255, 255), str((c.red(), c.green(), c.blue())))
c2 = img.pixelColor(int(body.x() + 1), int(body.y() + body.height() / 2))
check("黑边(主体最外一圈是黑色)", (c2.red(), c2.green(), c2.blue()) == (0, 0, 0), str((c2.red(), c2.green(), c2.blue())))
tail_x = 2 if side == "left" else bub.width() - 3
ct = img.pixelColor(tail_x, int(body.y() + body.height() / 2))
check("尖角伸到主体外面(尖角那一侧的窗口边缘正中有颜色)", ct.alpha() > 0)
ct2 = img.pixelColor(tail_x, 3)
check("尖角只在正中一小块(同一侧的最上角是透明的)", ct2.alpha() == 0)
check("气泡窗口是 Tool、无边框、不拿焦点、置顶跟随", bub.windowType() == Qt.WindowType.Tool and bool(bub.windowFlags() & Qt.WindowType.FramelessWindowHint)
      and bool(bub.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus) and bub.is_pinned() is True)
pet.arbiter.begin_feature.return_value = True
close_win(pet)
close_win(pet)
undertale_ui.screen_available_rect = _orig_screen

# 兜底:窗口的兜底时间 = say_seconds(text) + 3
win = LevelWindow(progress=new_progress(), attached=True, lines=level_lines.LevelLines(pools={"open_first_lv1": [{"text": "你好呀", "face": "smile"}]}))
win._speak("你好呀", "smile", "open_first_lv1")
check("attached 兜底: 说完信号一直不来,按 say_seconds(text)+3 继续", abs(win._say_failsafe - (lw.say_seconds("你好呀") + 3.0)) < 1e-9)
win.close()

# ===================================================================== 7 演出信号 / 存档写盘
pet = make_pet()
win = open_level(pet)
win.fx.emit("shake", ())
win.fx.emit("damage", (12,))
check("fx 信号接到 PetFx.play", pet._fx.play.call_args_list[-2].args == ("shake", ()) and pet._fx.play.call_args_list[-1].args == ("damage", (12,)), str(pet._fx.play.call_args_list))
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

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡接入小花用例全部通过")
sys.exit(0)

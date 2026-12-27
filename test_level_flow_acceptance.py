# -*- coding: utf-8 -*-
"""Acceptance tests for the rest of the 关卡模式 flow in src/level_window.py:
ACT 子菜单(查看/威胁/调情)、ITEM(派)、MERCY(第一阶段拒绝 / 第二阶段碎裂 + broken / 第三阶段通关)、
死亡流程(心裂 -> 处决台词 -> 心碎 -> game over -> 再来一次/退出)、第 8 刀腻了结局、通关画面和下一关、
用 god 机器人从开场一路打到饶恕的完整一遍。offscreen,不弹真实窗口。

Run:  QT_QPA_PLATFORM=offscreen python test_level_flow_acceptance.py
"""
import os
import random
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelflow_"))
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


def seg(text, face="neutral"):
    return [{"text": text, "face": face}]


POOLS = {name: seg("（占位：%s）" % name) for name in D.POOLS}
for n in D.NARRATION_POOLS:
    POOLS[n] = seg("* （占位：%s）" % n)
POOLS.update({
    "turn_narr_p1": seg("* 轮到你了"), "turn_narr_p2": seg("* 第二阶段"), "turn_narr_p3": seg("* 第三阶段"),
    "check_reply": seg("嘿嘿别查我"), "check_p1": seg("* 查看第一阶段"),
    "threat_p1": seg("你吓不到我"), "flirt_p1": seg("哎呀"), "flirt_counter": seg("我才不吃这套"),
    "item_pie_first": seg("你还带着派?"), "item_pie": seg("又吃?"), "item_empty": seg("* 没有派了"),
    "mercy_reject": seg("你想放过我?太早了"), "mercy_shatter_first": seg("* MERCY 碎了"), "mercy_broken_press": seg("* 按钮是坏的"),
    "execute_p1": seg("再见啦,小朋友"), "execute_p2": seg("嘻嘻"), "execute_p3": seg("真可惜"),
    "gameover_narr": seg("* 你被打倒了"), "open_retry": seg("* 再试一次吧"), "open_retry_many": seg("* 你还不放弃?"),
    "spare_first_try": seg("饶了我吧"), "spare_lv1": seg("好吧好吧"), "after_win": seg("* 你赢了"), "unlock_next": seg("* 下一关解锁了"),
    "after_bored": seg("* 你砍腻了,走开了"), "ending_bored": seg("够了!"),
    "phase2_enter_lv1": seg("不装了"), "phase3_enter_lv1": seg("我……我怕了"), "fight_miss_self": seg("打偏啦"),
    "fight_take": seg("啊!"), "phase_back_to_2": seg("你竟然砍我"),
})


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


def mouse(win, kind, lx, ly):
    pos = QPointF(lx * win.width() / 320.0, (ly + win._view_oy()) * win.height() / float(win._canvas_h()))
    if kind == "move":
        win.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    else:
        b = Qt.MouseButton.LeftButton
        win.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, b, b, Qt.KeyboardModifier.NoModifier))


def adv(win, seconds):
    for _ in range(int(round(seconds / DT))):
        win.advance(DT)


def flip(win):
    """第 10 轮: game over 下面小花的话要先翻完(打完 -> 按确认翻页),最后一页打完选项才出来。"""
    for _ in range(12):
        adv(win, 2.0)
        if win._go_options_visible():
            return
        key(win, Qt.Key.Key_Z)


def run_until(win, cond, max_s=40.0):
    t = 0.0
    while not cond():
        if t > max_s:
            raise AssertionError("超时 mode=%s wait=%r bubble=%r narr=%r" % (win.mode, win._wait, win._bubble, win._narr_pages))
        if win.mode == lw.MODE_SCRIPT and win._wait == "ok":
            key(win, Qt.Key.Key_Z)
            key(win, Qt.Key.Key_Z)
        win.advance(DT)
        t += DT
    return t


def to_menu(win):
    win.start()
    run_until(win, lambda: win.mode == lw.MODE_MENU)


def press_button(win, i):
    win._sel = i
    key(win, Qt.Key.Key_Z)


def phys(img, x, y):
    """(x, y) 是视图坐标(物理像素,不含预览窗口上方那条小花区域):预览窗口的画面比视图高出 img.height() - LH*2。"""
    c = img.pixelColor(int(x), int(y) + img.height() - lw.LH * 2)
    return (c.red(), c.green(), c.blue())


def bubble_is(win, text):
    return win._bubble is not None and win._bubble[0] == text


def narr_is(win, text):
    return win._narr_pages and win._narr_pages[0] == text


def at_phase(phase, level=1, **kw):
    st = lr.LevelState(level)
    st.phase = phase
    if phase == 3:
        st.mercy_look = "normal"
    return make(state=st, **kw)


# ===================================================================== 1 ACT
ui = []
win = make(ui_move=lambda: ui.append("move"), ui_select=lambda: ui.append("select"))
to_menu(win)
press_button(win, 1)
check("点 ACT: 进子菜单,三行 查看/威胁/调情", win.mode == lw.MODE_ACT and [r[0] for r in win._rows()] == ["* 查看", "* 威胁", "* 调情"] and win._row_sel == 0)
img = win.render_frame()
r0 = win._row_rects()[0]
check("子菜单画在文本框里、选中的行前面是红心", any(phys(img, (r0.x() - 14) * 2 + dx, (r0.y() + 1) * 2 + dy) == (255, 0, 0) for dx in range(16) for dy in range(16)))
key(win, Qt.Key.Key_Down)
key(win, Qt.Key.Key_S)
check("↓/S 选下一行(调情)", win._row_sel == 2)
key(win, Qt.Key.Key_Down)
check("选择循环(调情 -> 查看)", win._row_sel == 0)
key(win, Qt.Key.Key_Up)
check("↑ 往回(查看 -> 调情)", win._row_sel == 2)
check("移动有'移动'界面音", ui.count("move") >= 4)
key(win, Qt.Key.Key_X)
check("X 取消: 回到玩家回合(叙述框恢复)", win.mode == lw.MODE_MENU and narr_is(win, "* 轮到你了") and win._rows_kind is None)
press_button(win, 1)
key(win, Qt.Key.Key_Backspace)
check("Backspace 也能取消", win.mode == lw.MODE_MENU)
press_button(win, 1)
mouse(win, "move", r0.x() + 20, win._row_rects()[1].y() + 5)
check("鼠标移到行上: 选中该行", win._row_sel == 1)
mouse(win, "press", r0.x() + 20, win._row_rects()[0].y() + 5)
check("点一行 = 选中并确认(查看): 先播固定旁白", win.mode == lw.MODE_SCRIPT and narr_is(win, "* FLOWEY - ATK 1 DEF ??"), str(win._narr_pages))
win.close()

win = make()
to_menu(win)
press_button(win, 1)
key(win, Qt.Key.Key_Z)
check("查看: 固定旁白 `* FLOWEY - ATK 1 DEF ??`", narr_is(win, "* FLOWEY - ATK 1 DEF ??"))
key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
check("查看: 第二行是当前阶段 check_p1", narr_is(win, "* 查看第一阶段"))
key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
check("查看: 小花回 check_reply", bubble_is(win, "嘿嘿别查我"))
run_until(win, lambda: win.mode in (lw.MODE_MORPH, lw.MODE_WAVE))
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("查看之后放了一波弹幕", win._battle is not None and win._plan.kinds == ["rain"])
win.close()

win = make()
to_menu(win)
press_button(win, 1)
key(win, Qt.Key.Key_Down)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: bubble_is(win, "你吓不到我"))
check("威胁: threat_p1,第一阶段没效果(动摇/额外 aimed 都没有)", win.ls.sway == 0 and win.ls.threat_extra == 0)
win.close()

win = make()
to_menu(win)
press_button(win, 1)
key(win, Qt.Key.Key_Up)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: bubble_is(win, "哎呀"))
check("调情: flirt_p1,慌乱 +1", win.ls.panic == 1)
run_until(win, lambda: bubble_is(win, "我才不吃这套"))
check("第一阶段调情后出手前说 flirt_counter", bubble_is(win, "我才不吃这套"))
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("慌乱 1: 这一波 k=0.85(数量 x0.85 x0.7)", abs(win._plan.k - 0.85) < 1e-6 and abs(win._plan.count - 0.85 * 0.7) < 1e-3, str(win._plan.k))
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("放完一波慌乱 -1", win.ls.panic == 0)
win.close()

# ===================================================================== 2 ITEM
win = make()
to_menu(win)
win.ls.hp = 4
press_button(win, 2)
check("点 ITEM: 子菜单一行 派", win.mode == lw.MODE_ITEM and [r[0] for r in win._rows()] == ["* 派"])
key(win, Qt.Key.Key_Z)
check("吃派: 回满血", win.ls.hp == 20 and win.ls.pie == 0)
run_until(win, lambda: bubble_is(win, "你还带着派?"))
check("本窗口第一次吃派说 item_pie_first", bubble_is(win, "你还带着派?"))
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("ITEM 用掉回合: 他照样出手(这一波开始时血是满的)", win._battle.hp == 20)
run_until(win, lambda: win.mode == lw.MODE_MENU)
press_button(win, 2)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: narr_is(win, "* （占位：item_empty）") or narr_is(win, "* 没有派了"))
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("派没了再点: item_empty,不消耗回合(回到玩家回合,没放弹幕)", win.mode == lw.MODE_MENU and win._battle is None)
win.close()
win = make()
to_menu(win)
press_button(win, 2)
key(win, Qt.Key.Key_X)
check("ITEM 子菜单 X 取消", win.mode == lw.MODE_MENU)
win.close()

# ===================================================================== 3 MERCY
sfx = []
win = make(sfx_play=sfx.append)
to_menu(win)
press_button(win, 3)
run_until(win, lambda: bubble_is(win, "你想放过我?太早了"))
check("第一阶段 MERCY: 拒绝 mercy_reject,不碎", win.ls.mercy_look == "normal" and not win._shatter)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("第一阶段 MERCY: 下一波 k=1.1", abs(win._plan.k - 1.1) < 1e-6, str(win._plan.k))
win.close()

win = at_phase(2, sfx_play=sfx.append)
to_menu(win)
press_button(win, 3)
check("第二阶段第一次点 MERCY: 碎裂动画开始", win.ls.mercy_look == "broken")
run_until(win, lambda: win._shatter is not None)
check("碎裂动画期间: 11 个碎片飞开(按钮不是完好的也不是 broken 图)", win._shatter is not None and win._mercy_hold_normal)
normal = win._assets.buttons["mercy"]["normal"]
adv(win, 0.3)
img_a = win.render_frame().copy()
adv(win, 0.3)
img_b = win.render_frame().copy()
_o1 = img_a.height() - lw.LH * 2
rect_diff = sum(1 for yy in range(lw.BTN_PHYS_Y + _o1, lw.BTN_PHYS_Y + _o1 + 42, 2) for xx in range(lw.BTN_PHYS_X[3], lw.BTN_PHYS_X[3] + 110, 2) if img_a.pixel(xx, yy) != img_b.pixel(xx, yy))
check("碎片在动(两帧不一样)", rect_diff > 20)
check("碎裂时放 heart_shatter 音效", "heart_shatter" in sfx)
run_until(win, lambda: win._shatter is None)
check("碎裂动画演完: 之后 MERCY 画成 broken 图", win._button_state("mercy") is True and not win._mercy_hold_normal)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("碎裂用掉回合: 照常进他的回合", win._battle is not None)
run_until(win, lambda: win.mode == lw.MODE_MENU)
rounds = win.ls.round_total
press_button(win, 3)
run_until(win, lambda: win.mode == lw.MODE_MENU or win.mode == lw.MODE_WAVE)
check("broken 的 MERCY 再点: 只出叙述 mercy_broken_press,不消耗回合(回到玩家回合,没放弹幕)", win.mode == lw.MODE_MENU and win.ls.round_total == rounds and win._battle is None)
check("broken 的 MERCY 再点没有第二次碎裂", win._shatter is None)
win.close()

# 画面:broken 外观
win = at_phase(2)
to_menu(win)
win.ls.mercy_look = "broken"
win._sel = 0
win.advance(DT)
a_ = win.render_frame().copy()
win.ls.mercy_look = "normal"
b_ = win.render_frame().copy()
_o2 = a_.height() - lw.LH * 2
check("第二阶段 mercy_look=broken 时按钮外观换了", sum(1 for xx in range(lw.BTN_PHYS_X[3], lw.BTN_PHYS_X[3] + 110) if a_.pixel(xx, lw.BTN_PHYS_Y + 20 + _o2) != b_.pixel(xx, lw.BTN_PHYS_Y + 20 + _o2)) > 5)
win.close()

# 第三阶段 MERCY = 通关
events = []
win = at_phase(3)
win.run_event.connect(lambda k, d: events.append((k, d)))
seen_narr = []
_orig_set_narr = win._set_narr
win._set_narr = lambda text: (seen_narr.append(text), _orig_set_narr(text))[1]
to_menu(win)
press_button(win, 3)
run_until(win, lambda: bubble_is(win, "饶了我吧"))
check("第三阶段 MERCY: 饶恕台词 spare_first_try(0 次死)", bubble_is(win, "饶了我吧"))
run_until(win, lambda: win.mode == lw.MODE_END)
check("通关: 选项 下一关 / 回时间线 / 退出", win._rows() == [("下一关", True), ("回时间线", True), ("退出", True)])
check("通关画面不放 after_win / unlock_next(那是关窗以后桌面小花说的话)", "* 你赢了" not in seen_narr and "* 下一关解锁了" not in seen_narr, str(seen_narr))
check("通关: 发 clear 事件、通关次数 +1", events[-1][0] == "clear" and events[-1][1]["level"] == 1 and win.ls.counters.clears[1] == 1)
img = win.render_frame()
rc = win._row_rects()
check("通关画面: 选中'下一关'前面有红心、没选中的'回时间线'没有", any(phys(img, (rc[0].x() - 14) * 2 + dx, (rc[0].y() + 1) * 2 + dy) == (255, 0, 0) for dx in range(16) for dy in range(16))
      and not any(phys(img, (rc[1].x() - 14) * 2 + dx, (rc[1].y() + 1) * 2 + dy) == (255, 0, 0) for dx in range(16) for dy in range(16)))
key(win, Qt.Key.Key_Down)
check("↓ 到'回时间线'(现在可选)", win._row_sel == 1)
key(win, Qt.Key.Key_Up)
check("↑ 回到'下一关'", win._row_sel == 0)
mouse(win, "move", rc[1].x() + 10, rc[1].y() + 5)
check("鼠标移到'回时间线'上: 选中它", win._row_sel == 1)
mouse(win, "move", rc[0].x() + 10, rc[0].y() + 5)
key(win, Qt.Key.Key_Z)
check("下一关: 同一个窗口开第 2 关(HP 30、新 LevelState、计数保留、发 next 事件)", win.ls.level == 2 and win.ls.max_hp == 30 and win.ls.counters.clears[1] == 1 and "next" in [e[0] for e in events], str([e[0] for e in events]))
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("下一关: 从开场台词走到玩家回合(第 1 阶段)", win.ls.phase == 1 and win.ls.hp == 30)
win.close()
win = at_phase(3, level=3)
to_menu(win)
press_button(win, 3)
run_until(win, lambda: win.mode == lw.MODE_END)
check("最后一关通关: 没有'下一关',只有 回时间线 + 退出", win._rows() == [("回时间线", True), ("退出", True)])
flip(win)
closed = []
win.closed.connect(lambda: closed.append(1))
key(win, Qt.Key.Key_Down)
key(win, Qt.Key.Key_Z)
check("通关后选'退出': 关窗口", win._closing and closed == [1])

# ===================================================================== 4 死亡
def kill(win):
    b = win._battle
    b.hp = 3
    b.add(b.soul.x, b.soul.y, 0, 0)
    win.advance(DT)


sfx = []
events = []
stops = []
win = make(god=False, sfx_play=sfx.append, sfx_stop=lambda: stops.append(1))
win.run_event.connect(lambda k, d: events.append((k, d)))
to_menu(win)
press_button(win, 0)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
kill(win)
check("致命一击: heart_crack 音效、画面定住(Battle 不再前进)", "heart_crack" in sfx and win._dying is not None and win.mode == lw.MODE_SCRIPT)
el0 = win._battle.el
adv(win, 0.3)
check("心裂时弹幕不走", win._battle.el == el0)
img = win.render_frame()
x, y = win._dying["pos"]
check("心裂时画碎心图(20x16)", any(phys(img, x * 2 + dx, y * 2 + dy) == (255, 0, 0) for dx in range(-16, 17) for dy in range(-14, 15)))
check("死亡计数: 总死亡 1、本关这次挑战 1,发 death 事件", win.ls.counters.deaths_total == 1 and win.ls.deaths_run == 1 and events[-1][0] == "death" and events[-1][1]["phase"] == 1)
check("致命一击之后先停 0.8 秒碎心图,才说处决台词", not bubble_is(win, "再见啦,小朋友"))
run_until(win, lambda: bubble_is(win, "再见啦,小朋友"))
check("处决台词 execute_p1(死在第一阶段)", bubble_is(win, "再见啦,小朋友"))
run_until(win, lambda: win.mode == lw.MODE_DYING)
check("处决台词说完: 心碎(heart_shatter 音效)、碎片 4 块", "heart_shatter" in sfx and len(win._dying["shards"]) == 4)
y0 = [s["y"] for s in win._dying["shards"]]
adv(win, 0.3)
check("碎片飞散(受重力往下)", [s["y"] for s in win._dying["shards"]] != y0)
img = win.render_frame()
check("碎片画出来了", any(phys(img, s["x"] * 2 + dx, s["y"] * 2 + dy)[0] > 200 for s in win._dying["shards"] for dx in range(-8, 9, 2) for dy in range(-8, 9, 2)))
run_until(win, lambda: win.mode == lw.MODE_OVER)
check("game over: gameover.wav、小花的话 gameover_say_1(第 1 次死)、选项 再来一次/退出", "gameover" in sfx and win._go_pages is not None and win._go_pages[0] == "* （占位：gameover_say_1）" and win._rows() == [("再来一次", True), ("退出", True)])
check("game over 之后发 over 事件", events[-1][0] == "over")
adv(win, 2.0)
check("game over: 框回到文本框(16,3,288,70)", [round(v) for v in win.arena_rect] == [16, 3, 288, 70])
check("game over 画面不画颗粒/红心(战斗已清掉)", win._battle is None and win._dying is None)
flip(win)
key(win, Qt.Key.Key_Z)
check("再来一次: 停掉 game over 音乐、发 retry 事件", stops == [1] and events[-1][0] == "retry" and events[-1][1]["deaths_run"] == 1)
check("再来一次: 先说固定旁白 `* 你充满了决心。`", narr_is(win, "* 你充满了决心。"))
check("再来一次: 本关从头(血满、刀数 0、第一阶段、派补回),死亡次数保留", win.ls.hp == 20 and win.ls.knives == 0 and win.ls.phase == 1 and win.ls.pie == 1 and win.ls.deaths_run == 1 and win.ls.round_total == 0)
key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
check("再来一次: 接着是开场台词 open_retry(死 1 次)", narr_is(win, "* 再试一次吧"))
run_until(win, lambda: win.mode == lw.MODE_MENU)
check("再来一次: 回到玩家回合,按钮全是正常外观", win.mode == lw.MODE_MENU and win._button_state("mercy") is False and win._pfx["hp"] == 100.0)
# 死第 2 次: k -0.05
press_button(win, 0)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
kill(win)
run_until(win, lambda: win.mode == lw.MODE_OVER)
flip(win)
key(win, Qt.Key.Key_Z)
check("死第 2 次后 deaths_run=2,k 减 0.05", win.ls.deaths_run == 2 and abs(win.ls.difficulty_k() - 0.95) < 1e-6)
win.close()

win = make(god=False)
to_menu(win)
win.ls.deaths_run = 2
press_button(win, 0)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
kill(win)
run_until(win, lambda: win.mode == lw.MODE_OVER)
flip(win)
key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
key(win, Qt.Key.Key_Z)
check("死 3 次后再来: 开场台词 open_retry_many", narr_is(win, "* 你还不放弃?"), str(win._narr_pages))
win.close()

win = make(god=False)
to_menu(win)
press_button(win, 0)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
kill(win)
run_until(win, lambda: win.mode == lw.MODE_OVER)
flip(win)
closed = []
win.closed.connect(lambda: closed.append(1))
key(win, Qt.Key.Key_Down)
key(win, Qt.Key.Key_Z)
check("game over 选'退出': 关窗口", win._closing and closed == [1])

for ph, pool_text in ((2, "嘻嘻"), (3, "真可惜")):
    win = at_phase(ph, god=False)
    to_menu(win)
    press_button(win, 0)
    run_until(win, lambda: win.mode == lw.MODE_BAR)
    run_until(win, lambda: win.mode == lw.MODE_WAVE)
    kill(win)
    run_until(win, lambda: bubble_is(win, pool_text))
    check("死在第 %d 阶段: 处决台词 execute_p%d" % (ph, ph), win.ls.deaths_run == 1)
    win.close()

# 死亡中输入被忽略
win = make(god=False)
to_menu(win)
press_button(win, 0)
run_until(win, lambda: win.mode == lw.MODE_WAVE)
kill(win)
key(win, Qt.Key.Key_Right)
check("死亡动画里按方向键不会动", not win._battle.inp.right)
win.close()

# ===================================================================== 5 腻了结局
events = []
win = make()
win.run_event.connect(lambda k, d: events.append(k))
to_menu(win)
for i in range(7):
    press_button(win, 0)
    run_until(win, lambda: win._bar is not None and win._bar["stop"] is not None)
    run_until(win, lambda: win.mode == lw.MODE_MENU, 60)
press_button(win, 0)
run_until(win, lambda: win.mode == lw.MODE_END)
check("腻了: 结束画面只有'退出'", win._rows() == [("退出", True)] and events == ["bored"])
check("腻了: 结束画面不放 after_bored(关窗以后才说)", narr_is(win, ""), str(win._narr_pages))
check("腻了: 不算赢、不算死亡、不解锁", win.ls.counters.clears == {1: 0, 2: 0, 3: 0} and win.ls.counters.deaths_total == 0)
img = win.render_frame()
rr = win._row_rects()[0]
check("腻了画面: 选中'退出'前面有红心", any(phys(img, (rr.x() - 14) * 2 + dx, (rr.y() + 1) * 2 + dy) == (255, 0, 0) for dx in range(16) for dy in range(16)))
key(win, Qt.Key.Key_Z)
check("腻了: 选'退出'关窗口", win._closing)

# 第三阶段砍中 -> 退回第二阶段 + MERCY 重碎
win = at_phase(3)
to_menu(win)
win.ls.sway = 7
press_button(win, 0)
run_until(win, lambda: win._bar is not None)
adv(win, 0.6)
key(win, Qt.Key.Key_Z)
run_until(win, lambda: win._shatter is not None or win.mode == lw.MODE_WAVE, 20)
check("第三阶段砍中: 站着挨刀,退回第二阶段、动摇减半(7->3)", win.ls.phase == 2 and win.ls.sway == 3)
check("第三阶段砍中: MERCY 重播碎裂动画", win._shatter is not None)
run_until(win, lambda: bubble_is(win, "你竟然砍我"))
run_until(win, lambda: win.mode == lw.MODE_WAVE)
check("退回第二阶段: 出手前说 phase_back_to_2,然后放弹幕", win.ls.phase == 2 and win._shatter is None and win._button_state("mercy") is True)
win.close()

# ===================================================================== 6 完整一遍(god 机器人)
events = []
said = []
win = make(god=True, seed=7)
win.run_event.connect(lambda k, d: events.append(k))
to_menu(win)
phases_seen = [win.ls.phase]
for _ in range(60):
    if win.mode == lw.MODE_END:
        break
    run_until(win, lambda: win.mode in (lw.MODE_MENU, lw.MODE_END), 120)
    if win.mode == lw.MODE_END:
        break
    phase = win.ls.phase
    if phase == 3:
        press_button(win, 3)  # 第三阶段点 MERCY
    else:
        press_button(win, 1)  # 其它阶段:ACT 查看
        key(win, Qt.Key.Key_Z)
    run_until(win, lambda: win.ls.phase != phase or win.mode in (lw.MODE_MENU, lw.MODE_END), 120)
    if win.ls.phase != phases_seen[-1]:
        phases_seen.append(win.ls.phase)
check("从开场打到饶恕: 经过 第一 -> 第二 -> 第三 阶段后通关", phases_seen[:3] == [1, 2, 3] and win.mode == lw.MODE_END and events[-1] == "clear", str((phases_seen, win.mode, events)))
check("god 机器人全程没被打中(都是完美回合)", win.ls.hp == 20 and win.ls.deaths_run == 0 and win.ls.counters.deaths_total == 0)
check("第 1 关一共打了 2 + 4 回合(第一阶段 2 回合 + 第二阶段最少 4 回合,动摇靠完美回合涨满)", win.ls.round_total in (6, 7, 8), str(win.ls.round_total))
check("通关: clears[1] == 1", win.ls.counters.clears[1] == 1)
win.close()


# ===================================================================== 7 {n} = 总死亡次数(教学关不算)
import level_save  # noqa: E402

_pr = level_save.LevelProgress()
_pr.data["tutorial"] = "done"
_pr.data["unlocked"] = 1
_pr.data["deaths_total"] = 6
_w = lw.LevelWindow(level=1, progress=_pr, god=False, seed=3, lines=LevelLines(), assets=ASSETS, battle_assets=BASSETS)
_w.start()
_w._enter_over()
check("game over 画面开着时,台词上下文里 n = 总死亡次数(进度里的 deaths_total)", _w._lines.context.get("n") == 6, str(_w._lines.context))
_w.close()


# ===================================================================== 8 子菜单里 X / Esc = 返回四个按钮那一层
for label, btn, kind in (("ACT", 1, "act"), ("ITEM", 2, "item")):
    for k_name, k in (("X", Qt.Key.Key_X), ("Esc", Qt.Key.Key_Escape), ("Backspace", Qt.Key.Key_Backspace)):
        sw = make()
        closed_ = []
        sw.closed.connect(lambda: closed_.append(1))
        to_menu(sw)
        narr_before = list(sw._narr_pages)
        round_before = sw.ls.round_total
        press_button(sw, btn)
        check("%s 子菜单打开(%s)" % (label, k_name), sw.mode in (lw.MODE_ACT, lw.MODE_ITEM) and sw._rows_kind == kind)
        key(sw, k)
        check("%s 子菜单里按 %s: 回到四个按钮那一层、窗口没关" % (label, k_name), sw.mode == lw.MODE_MENU and sw._rows_kind is None and not sw._closing and closed_ == [])
        check("返回后红心还在刚才点的那个按钮上、叙述框还是刚才那句(不重新抽、不重新打字)", sw._sel == btn and sw._narr_pages == narr_before and sw._narr_complete())
        check("返回不用掉回合、没有小花的话、没进弹幕", sw.ls.round_total == round_before and sw._battle is None and sw._wait is None and sw.mode == lw.MODE_MENU)
        check("返回后框里没有任何提示文字(叙述框就是原来那句)", sw._narr_pages == narr_before)
        key(sw, Qt.Key.Key_Z)
        check("返回后还能再点进去", sw.mode in (lw.MODE_ACT, lw.MODE_ITEM))
        sw.close()
sw = make()
closed_ = []
sw.closed.connect(lambda: closed_.append(1))
to_menu(sw)
key(sw, Qt.Key.Key_Escape)
check("四个按钮那一层(没进子菜单): Esc 照旧关窗口", sw._closing and closed_ == [1])
sw = make()
to_menu(sw)
press_button(sw, 1)
sw.pause()
key(sw, Qt.Key.Key_Escape)
check("暂停时 Esc 是继续(不是返回、不是关窗)", not sw.paused and sw.mode == lw.MODE_ACT and not sw._closing)
key(sw, Qt.Key.Key_P)
check("子菜单里 P 仍然是暂停", sw.paused and sw.mode == lw.MODE_ACT)
sw.close()
sw = make()
to_menu(sw)
press_button(sw, 0)
check("FIGHT 攻击条里按 Esc 照旧关窗口(不属于子菜单)", sw.mode == lw.MODE_BAR)
key(sw, Qt.Key.Key_Escape)
check("攻击条里 Esc: 关窗口", sw._closing)

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡流程用例全部通过")
sys.exit(0)

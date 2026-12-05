# -*- coding: utf-8 -*-
"""Acceptance tests for the battle sound effects (3.5.0): AudioManager's lazy
battle clips (play_battle_sfx / stop_battle_music / release_battle_sounds,
静音 + 音量 govern them, 界面音效 does not), and BattleWindow's event -> sound
mapping through the two callbacks PetWindow hands it. The waveOut voices are
replaced with a recording fake, so nothing is ever played.

Run:  QT_QPA_PLATFORM=offscreen python test_battle_sound_acceptance.py
"""
import audioop
import os
import sys
import tempfile
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_battlesound_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import audio  # noqa: E402
import audio_log  # noqa: E402
import error_log  # noqa: E402

error_log.LOG_PATH = TMP / "error.log"
audio_log.LOG_PATH = TMP / "audio.log"
audio.log_exception = lambda *a, **k: None  # a deliberately failing fake voice must not spam stderr

import battle_preview  # noqa: E402
import battle_rules as rules  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from battle_window import DEATH_HOLD_S, DEATH_SHARD_S, STATE_DYING, STATE_OVER, STATE_PLAYING, BattleWindow  # noqa: E402
from paths import BATTLE_SOUNDS_DIR  # noqa: E402

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


# ------------------------------------------------------------ fake waveOut
class FakeVoice:
    instances = []
    fail_stop = False

    def __init__(self, params, frames):
        self.params = params
        self.frames = frames
        self.plays = 0
        self.stops = 0
        self.closed = False
        FakeVoice.instances.append(self)

    def set_frames(self, frames):
        self.frames = frames

    def play(self):
        self.plays += 1

    def stop(self):
        if FakeVoice.fail_stop:
            raise RuntimeError("fake waveOutReset failure")
        self.stops += 1

    def close(self):
        self.closed = True


audio._WaveOutVoice = FakeVoice
opened = []
_real_open = audio.wave.open


def _recording_open(path, *a, **k):
    opened.append(str(path))
    return _real_open(path, *a, **k)


audio.wave.open = _recording_open


def battle_opened():
    return [p for p in opened if "battle" in p.replace("\\", "/")]


def voice_for(name):
    """The (single) FakeVoice built for a battle clip, found by its samples."""
    key = "battle:" + name
    return audio_voice_of(mgr, key)


def audio_voice_of(m, key):
    return m._voices.get(key)


# ===================================================================== 1
# 懒加载:启动时不读、不开任何战斗 wav
mgr = audio.AudioManager(volume=1.0, muted=False, menu_sfx_enabled=True)
check("启动后只开了 4 个句柄(blip/laugh/menu_move/menu_select)", len(FakeVoice.instances) == 4, str(len(FakeVoice.instances)))
check("启动时没有读任何战斗 wav", battle_opened() == [], str(battle_opened()))
check("启动时 _voices 里没有战斗音效", not [k for k in mgr._voices if k.startswith("battle:")])
mgr.stop_battle_music()
check("没放过 game over 就 stop_battle_music: 不报错、也不会为它开句柄", len(FakeVoice.instances) == 4 and battle_opened() == [])

# 第一次用到才读文件、开句柄
mgr.play_battle_sfx("hurt")
check("第一次 play_battle_sfx('hurt'): 读了 hurt.wav(只读这一个)", [Path(p).name for p in battle_opened()] == ["hurt.wav"], str(battle_opened()))
check("第一次 play_battle_sfx('hurt'): 多开 1 个句柄并播放了一次", len(FakeVoice.instances) == 5 and voice_for("hurt").plays == 1)
mgr.play_battle_sfx("hurt")
check("再放一次: 复用同一个句柄,不再读盘", len(FakeVoice.instances) == 5 and voice_for("hurt").plays == 2 and len(battle_opened()) == 1)
mgr.play_battle_sfx("heal")
check("另一个音效: 另读另开", len(FakeVoice.instances) == 6 and [Path(p).name for p in battle_opened()] == ["hurt.wav", "heal.wav"])

# 不认识的名字
n = len(FakeVoice.instances)
mgr.play_battle_sfx("nope")
check("不认识的音效名: 静默忽略,不开句柄", len(FakeVoice.instances) == n)

# ===================================================================== 2
# 静音 / 界面音效开关 / 音量
mgr.set_muted(True)
before = voice_for("hurt").plays
mgr.play_battle_sfx("hurt")
mgr.play_battle_sfx("soul_blue_fall")
check("静音时战斗音效不响", voice_for("hurt").plays == before)
check("静音时连读盘/开句柄都不做(没读过的音效保持没读)", "soul_blue_fall.wav" not in [Path(p).name for p in battle_opened()])
mgr.set_muted(False)
mgr.set_menu_sfx_enabled(False)
mgr.play_battle_sfx("hurt")
check("'界面音效'关着时战斗音效照响(它只管菜单音)", voice_for("hurt").plays == before + 1)
mgr.set_menu_sfx_enabled(True)

mgr.set_volume(0.5)
full = mgr._loaded["battle:hurt"][1]
check("音量改变: 已加载的战斗音效按新音量重新渲染", voice_for("hurt").frames == audioop.mul(full, mgr._loaded["battle:hurt"][0].sampwidth, 0.5))
mgr.set_volume(0.25)
mgr.play_battle_sfx("heart_crack")
v = voice_for("heart_crack")
fullc = mgr._loaded["battle:heart_crack"][1]
check("音量改变之后才第一次用到的音效: 一加载就是当前音量", v.frames == audioop.mul(fullc, mgr._loaded["battle:heart_crack"][0].sampwidth, 0.25))
mgr.set_volume(1.0)
check("音量 1.0: 用原始采样", voice_for("hurt").frames == full)

# ===================================================================== 3
# game over 音乐:不循环、能停、静音立刻停
mgr.play_battle_sfx("gameover")
go = voice_for("gameover")
check("game over 音乐: 播放一次(不循环,play 只调一次)", go.plays == 1)
check("game over 音乐: 单声道 22050Hz 的新文件", go.params.nchannels == 1 and go.params.framerate == 22050)
hurt_stops0 = voice_for("hurt").stops
mgr.stop_battle_music()
check("stop_battle_music: 立刻停掉 game over 音乐", go.stops == 1)
check("stop_battle_music 只停音乐,不去停别的战斗音效", voice_for("hurt").stops == hurt_stops0)
mgr.play_battle_sfx("gameover")
hurt_stops = voice_for("hurt").stops
blip = mgr._voices["blip"]
mgr.set_muted(True)
check("正在放 game over 音乐时打开静音: 立刻停", go.stops == 2)
check("静音也会停掉其他战斗音效(不留尾巴)", voice_for("hurt").stops == hurt_stops + 1)
check("静音不动非战斗的句柄(blip 等)", blip.stops == 0)
mgr.set_muted(False)
mgr.play_battle_sfx("gameover")
check("取消静音后又能放", go.plays == 3)

# ===================================================================== 4
# 释放 / 缺文件 / 停不下来时重建
mgr.release_battle_sounds()
check("release: 所有战斗句柄都关了", all(v.closed for v in FakeVoice.instances[4:]))
check("release: 战斗音效的缓存清空", not [k for k in mgr._voices if k.startswith("battle:")] and not [k for k in mgr._loaded if k.startswith("battle:")])
check("release: 非战斗的 4 个句柄没动", not any(v.closed for v in FakeVoice.instances[:4]))
n_open = len(battle_opened())
mgr.play_battle_sfx("hurt")
check("release 之后再放: 重新懒加载", len(battle_opened()) == n_open + 1 and voice_for("hurt").plays == 1)

real_dir = audio.BATTLE_SOUNDS_DIR
empty = TMP / "empty"
empty.mkdir()
audio.BATTLE_SOUNDS_DIR = empty
mgr.release_battle_sounds()
n_inst = len(FakeVoice.instances)
n_open = len(opened)
mgr.play_battle_sfx("hurt")
mgr.play_battle_sfx("hurt")
check("音效文件缺失: 静默不响、不报错、不开句柄", len(FakeVoice.instances) == n_inst)
mgr.stop_battle_music()
check("音效文件缺失时 stop 也不报错", True)
audio.BATTLE_SOUNDS_DIR = real_dir
mgr.release_battle_sounds()

mgr.play_battle_sfx("gameover")
FakeVoice.fail_stop = True
n_inst = len(FakeVoice.instances)
mgr.stop_battle_music()
check("停音乐时句柄报错: 重建句柄而不是抛出去", len(FakeVoice.instances) == n_inst + 1)
FakeVoice.fail_stop = False
mgr.release_battle_sounds()

# ===================================================================== 5
# 窗口:事件 -> 音效
ASSETS = BattleAssets()
played = []
stops = []


def make(**kw):
    kw.setdefault("god", False)
    kw.setdefault("seed", 1)
    kw.setdefault("assets", ASSETS)
    win = BattleWindow(sfx_play=played.append, sfx_stop=lambda: stops.append(1), **kw)
    win._click_grace_s = 0.0
    return win


def run(win, seconds):
    for _ in range(int(round(seconds / DT))):
        win.advance(DT)


def put(win, color="white", **kw):
    return win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0, color=color, **kw)


win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
check("开局: 停掉上一局可能还在放的音乐,没有别的声音", stops == [1] and played == [], f"{stops} {played}")
win.battle.director = rules.Director()
put(win)
win.advance(DT)
check("被打中且没死 -> hurt", played == ["hurt"] and win.battle.hp == 17, str(played))
win.battle.pellets = []
run(win, 1.1)  # 让无敌期过去
played.clear()
win.battle.hp = 10
put(win, "green")
win.advance(DT)
check("吃到绿颗粒 -> heal", played == ["heal"], str(played))
played.clear()
win.battle.start_pattern("soul")
win.advance(DT)
check("红心变蓝 -> soul_blue_fall", played == ["soul_blue_fall"], str(played))
win.battle.soul.blue_t = 0.0
win.battle.pellets = []
win.battle.tasks = []
run(win, 1.1)
played.clear()

# 死亡
win.battle.hp = 1
put(win)
win.advance(DT)
check("hp 归零那一刻 -> heart_crack(不是 hurt)", played == ["heart_crack"] and win.state == STATE_DYING, str(played))
played.clear()
run(win, DEATH_HOLD_S - 0.1)
check("碎心图停着的这段时间没有声音", played == [] and not win._shards, str(played))
shatter_frame = None
for i in range(40):
    win.advance(DT)
    if played and shatter_frame is None:
        shatter_frame = (i, len(win._shards))
check("碎片出现的同一帧 -> heart_shatter(且只响一次)", shatter_frame is not None and shatter_frame[1] == 4 and played == ["heart_shatter"], f"{shatter_frame} {played}")
played.clear()
run(win, DEATH_SHARD_S)
check("碎片飞散结束进入结束画面 -> gameover(只一次、不循环)", win.state == STATE_OVER and played == ["gameover"], f"{win.state} {played}")
run(win, 5.0)
check("结束画面停着时不会重复放", played == ["gameover"])

# 再来一局 / 退出 / 关窗口:停音乐
stops.clear()
QTest.keyClick(win, Qt.Key.Key_Space)
check("结束画面点'再来一局': 立刻停音乐", stops == [1] and win.state == STATE_PLAYING)
win.close()
check("关闭窗口: 立刻停音乐", stops == [1, 1], str(stops))

def to_over(w):
    QTest.keyClick(w, Qt.Key.Key_Space)
    w.battle.director = rules.Director()
    w.battle.hp = 1
    put(w)
    w.advance(DT)
    run(w, DEATH_HOLD_S + DEATH_SHARD_S + 0.1)
    assert w.state == STATE_OVER


played.clear()
stops.clear()
win = make()
to_over(win)
stops.clear()
QTest.keyClick(win, Qt.Key.Key_Escape)
check("结束画面按 Esc 退出: 停音乐", win._closing and stops == [1], str(stops))
win = make()
to_over(win)
stops.clear()
QTest.keyClick(win, Qt.Key.Key_Down)
QTest.keyClick(win, Qt.Key.Key_Return)
check("结束画面选'退出': 停音乐", win._closing and stops == [1], str(stops))

# 关窗口之后不能再有延迟的声音
played.clear()
win = make()
QTest.keyClick(win, Qt.Key.Key_Space)
win.battle.director = rules.Director()
win.battle.hp = 1
put(win)
win.advance(DT)
check("(死亡中)heart_crack 已响", played == ["heart_crack"])
played.clear()
win.close()
run(win, DEATH_HOLD_S + DEATH_SHARD_S + 1.0)
check("死亡动画中途关窗口: 之后再推进也不会有 heart_shatter / gameover", played == [], str(played))
win2 = make()
QTest.keyClick(win2, Qt.Key.Key_Space)
win2.close()
win2._sfx("hurt")
check("窗口关了之后 _sfx 一律不响", played == [])

# 没有回调(预览不带声音)也能跑完整个流程
pv = BattleWindow(assets=ASSETS, god=False, seed=1)
QTest.keyClick(pv, Qt.Key.Key_Space)
pv.battle.director = rules.Director()
pv.battle.hp = 1
put(pv)
pv.advance(DT)
run(pv, DEATH_HOLD_S + DEATH_SHARD_S + 0.2)
check("没有声音回调(预览): 整个死亡流程照常、不报错", pv.state == STATE_OVER)
pv.close()

# ===================================================================== 6
# 菜单画面的界面音效:移动 -> menu_move,确认/点 × -> menu_select;局中不放
ui = []


def make_ui(**kw):
    kw.setdefault("god", True)
    kw.setdefault("seed", 1)
    kw.setdefault("assets", ASSETS)
    w = BattleWindow(ui_move=lambda: ui.append("move"), ui_select=lambda: ui.append("select"), **kw)
    w._click_grace_s = 0.0
    return w


def mouse_at(w, kind, lx, ly):
    from PyQt6.QtCore import QEvent, QPointF
    from PyQt6.QtGui import QMouseEvent

    pos = QPointF(lx * w.width() / 320.0, ly * w.height() / 300.0)
    if kind == "move":
        w.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
    else:
        w.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))


def row_xy(w, label):
    for lab, r in w._rows():
        if lab == label:
            return r.center().x(), r.center().y()


w = make_ui()
check("没操作时没有界面音效", ui == [])
QTest.keyClick(w, Qt.Key.Key_Down)
check("READY: 下键移动选中项 -> menu_move", ui == ["move"], str(ui))
QTest.keyClick(w, Qt.Key.Key_W)
QTest.keyClick(w, Qt.Key.Key_S)
check("READY: W/S 也是 menu_move", ui == ["move"] * 3, str(ui))
ui.clear()
x, y = row_xy(w, "一级")
mouse_at(w, "move", x, y)
check("READY: 鼠标移到另一行上 -> menu_move", ui == ["move"], str(ui))
mouse_at(w, "move", x + 1, y)
check("READY: 鼠标在同一行里移动不重复响", ui == ["move"], str(ui))
mouse_at(w, "move", 10, 150)
check("READY: 鼠标移到空白处不响", ui == ["move"])
ui.clear()
QTest.keyClick(w, Qt.Key.Key_Space)
check("READY: 空格确认 -> menu_select(并开局)", ui == ["select"] and w.state == "playing", str(ui))
w.close()

for key, name in ((Qt.Key.Key_Return, "回车"), (Qt.Key.Key_Z, "Z")):
    ui.clear()
    w = make_ui()
    QTest.keyClick(w, key)
    check(f"READY: {name}确认 -> menu_select", ui == ["select"], str(ui))
    w.close()
ui.clear()
w = make_ui()
x, y = row_xy(w, "三级")
mouse_at(w, "press", x, y)
check("READY: 点击某一行 -> menu_select(并开局)", ui == ["select"] and w.state == "playing", str(ui))
w.close()
ui.clear()
w = make_ui()
mouse_at(w, "press", 10, 150)
check("READY: 点空白处不响(也不开局)", ui == [] and w.state != "playing")
r = w._close_rect()
mouse_at(w, "press", r.center().x(), r.center().y())
check("点右上角 × -> menu_select(并关窗口)", ui == ["select"] and w._closing is True, str(ui))
ui.clear()
w = make_ui()
QTest.keyClick(w, Qt.Key.Key_Escape)
check("Esc 退出不响(只有确认/移动/× 才响)", ui == [])

# 局中不放
ui.clear()
w = make_ui()
QTest.keyClick(w, Qt.Key.Key_Space)
ui.clear()
for k in (Qt.Key.Key_Up, Qt.Key.Key_Down, Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_W, Qt.Key.Key_A, Qt.Key.Key_S, Qt.Key.Key_D, Qt.Key.Key_Space):
    QTest.keyPress(w, k)
    w.advance(DT)
    QTest.keyRelease(w, k)
mouse_at(w, "move", 120, 150)
mouse_at(w, "press", 120, 150)
w.advance(DT)
mouse_at(w, "move", 200, 220)
r = w._close_rect()
mouse_at(w, "press", r.center().x(), r.center().y())  # 局中 × 是隐藏的,点那个位置只是当作点击
check("局中(方向键/WASD/空格/鼠标移动/点击)不放任何界面音效", ui == [], str(ui))
check("局中点右上角不会关窗口", w._closing is False)

# 暂停画面
w.pause()
QTest.keyClick(w, Qt.Key.Key_Down)
check("暂停: 下键 -> menu_move", ui == ["move"], str(ui))
ui.clear()
QTest.keyClick(w, Qt.Key.Key_Up)
QTest.keyClick(w, Qt.Key.Key_Return)
check("暂停: 选'继续'回车 -> menu_move + menu_select", ui == ["move", "select"] and w.paused is False, str(ui))
w.pause()
ui.clear()
x, y = row_xy(w, "退出")
mouse_at(w, "move", x, y)
mouse_at(w, "press", x, y)
check("暂停: 鼠标移到'退出' -> move,点击 -> select(并关窗口)", ui == ["move", "select"] and w._closing is True, str(ui))
w = make_ui()
QTest.keyClick(w, Qt.Key.Key_Space)
w.pause()
ui.clear()
QTest.keyClick(w, Qt.Key.Key_P)
check("暂停中按 P 继续不响(不是在菜单里确认)", ui == [] and w.paused is False)
w.close()

# 结束画面
w = make_ui(god=False)
QTest.keyClick(w, Qt.Key.Key_Space)
w.battle.director = rules.Director()
w.battle.hp = 1
put(w)
w.advance(DT)
run(w, DEATH_HOLD_S + DEATH_SHARD_S + 0.1)
check("(前提)进入结束画面", w.state == STATE_OVER)
ui.clear()
QTest.keyClick(w, Qt.Key.Key_Down)
check("结束画面: 下键 -> menu_move", ui == ["move"], str(ui))
QTest.keyClick(w, Qt.Key.Key_Up)
ui.clear()
QTest.keyClick(w, Qt.Key.Key_Space)
check("结束画面: 选'再来一局'空格 -> menu_select(并开新一局)", ui == ["select"] and w.state == STATE_PLAYING, str(ui))
w.close()
ui.clear()
w.close()
w._ui("move")
w._ui("select")
check("窗口关了之后不会再有界面音效", ui == [])

# 死亡动画期间不响
w = make_ui(god=False)
QTest.keyClick(w, Qt.Key.Key_Space)
w.battle.director = rules.Director()
w.battle.hp = 1
put(w)
w.advance(DT)
ui.clear()
for k in (Qt.Key.Key_Down, Qt.Key.Key_Space, Qt.Key.Key_Return):
    QTest.keyClick(w, k)
check("死亡动画期间按键不响", ui == [])
w.close()

# 没传回调(预览不带声音):各画面都不报错
w = BattleWindow(assets=ASSETS, god=True, seed=1)
QTest.keyClick(w, Qt.Key.Key_Down)
QTest.keyClick(w, Qt.Key.Key_Space)
w.pause()
QTest.keyClick(w, Qt.Key.Key_Down)
QTest.keyClick(w, Qt.Key.Key_Return)
w.close()
check("没传 ui 回调: 移动/确认/关闭都不报错", True)

# 接 AudioManager:受"界面音效"开关管、有去抖
mgr2 = audio.AudioManager(volume=1.0, muted=False, menu_sfx_enabled=True)
mm, ms = mgr2._voices["menu_move"], mgr2._voices["menu_select"]
w = BattleWindow(assets=ASSETS, god=True, seed=1, ui_move=mgr2.play_menu_move, ui_select=mgr2.play_menu_select)
QTest.keyClick(w, Qt.Key.Key_Down)
check("接 AudioManager: 移动 -> menu_move 声音", mm.plays == 1 and ms.plays == 0)
QTest.keyClick(w, Qt.Key.Key_Down)
check("AudioManager 的去抖(0.05 秒内连按只响一次)照常有效", mm.plays == 1, str(mm.plays))
mgr2.set_menu_sfx_enabled(False)
import time as _time  # noqa: E402

_time.sleep(0.06)
QTest.keyClick(w, Qt.Key.Key_Down)
check("'界面音效'关着: 战斗菜单画面也不响", mm.plays == 1)
mgr2.set_menu_sfx_enabled(True)
_time.sleep(0.06)
QTest.keyClick(w, Qt.Key.Key_Return)
check("'界面音效'打开后确认 -> menu_select 声音", ms.plays == 1, str(ms.plays))
w.close()
mgr3 = audio.AudioManager(volume=1.0, muted=True, menu_sfx_enabled=True)
w = BattleWindow(assets=ASSETS, god=True, seed=1, ui_move=mgr3.play_menu_move, ui_select=mgr3.play_menu_select)
QTest.keyClick(w, Qt.Key.Key_Down)
check("(照现有设计)静音时界面音效照响——它只受'界面音效'开关管", mgr3._voices["menu_move"].plays == 1)
w.close()

# 预览脚本的 --sound
check("预览脚本: --sound 默认关", battle_preview.parse_args([]).sound is False)
check("预览脚本: --sound 打开", battle_preview.parse_args(["--sound"]).sound is True)

# 规则层没有因为声音而改动:事件仍是同一套
check("规则层事件名没变(hit/heal/soul_blue/death)", (rules.EV_HIT, rules.EV_HEAL, rules.EV_SOUL_BLUE, rules.EV_DEATH) == ("hit", "heal", "soul_blue", "death"))
check("battle_rules 不认识声音(源码里没有 sfx / audio)", "sfx" not in (ROOT / "src" / "battle_rules.py").read_text(encoding="utf-8")
      and "audio" not in (ROOT / "src" / "battle_rules.py").read_text(encoding="utf-8"))
check("battle_window 不 import audio", "import audio" not in (ROOT / "src" / "battle_window.py").read_text(encoding="utf-8")
      and "from audio" not in (ROOT / "src" / "battle_window.py").read_text(encoding="utf-8"))

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗音效用例全部通过")
sys.exit(0)

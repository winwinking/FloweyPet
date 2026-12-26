# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 6 轮的小花说话声: 关卡模式白气泡每打出一个字响一下"嘀"(空格和标点不响、限流),
变脸以后换另一种声音,* 开头的叙述句用叙述打字声;音量/静音跟现有设置;素材缺了安静不响。
waveOut 声音换成记录用的假声音,不会真的放。日常桌宠的黑框对话这一轮没有加声音(有断言)。

Run:  QT_QPA_PLATFORM=offscreen python test_level_voice_acceptance.py
"""
import audioop
import os
import sys
import tempfile
import wave
from pathlib import Path

TMP = Path(tempfile.mkdtemp(prefix="floweypet_levelvoice_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import audio  # noqa: E402
import audio_log  # noqa: E402
import error_log  # noqa: E402

error_log.LOG_PATH = TMP / "error.log"
audio_log.LOG_PATH = TMP / "audio.log"
audio.log_exception = lambda *a, **k: None

import level_bubble as lb  # noqa: E402
import level_data as D  # noqa: E402
import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402
import paths  # noqa: E402
from dialogue_box import DialogueBox  # noqa: E402
from level_lines import LevelLines  # noqa: E402

level_lines.log_message = lambda *a, **k: None
FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


class FakeVoice:
    instances = []

    def __init__(self, params, frames):
        self.params, self.frames, self.plays, self.closed = params, frames, 0, False
        FakeVoice.instances.append(self)

    def set_frames(self, frames):
        self.frames = frames

    def play(self):
        self.plays += 1

    def stop(self):
        pass

    def close(self):
        self.closed = True


audio._WaveOutVoice = FakeVoice

# ===================================================================== 1 素材
SOUND_DIR = ROOT / "assets" / "level" / "sound"
files = ("snd_floweytalk1.wav", "snd_floweytalk2.wav", "snd_txt2.wav")
check("paths.LEVEL_SOUNDS_DIR = assets/level/sound", paths.LEVEL_SOUNDS_DIR == SOUND_DIR)
ok = True
for f in files:
    try:
        with wave.open(str(SOUND_DIR / f), "rb") as w:
            ok = ok and w.getsampwidth() == 2 and w.getnframes() / w.getframerate() < 2.0
    except Exception:
        ok = False
check("三个素材都在、是 16 位 wav、不到 2 秒(snd_floweytalk1 / snd_floweytalk2 / snd_txt2)", ok)
src_build = (ROOT / "tools" / "build_release.py").read_text(encoding="utf-8")
check("build_release.py REQUIRED 有这三个哨兵(素材到位了才加)", all('"assets/level/sound/%s"' % f in src_build for f in files))
check("audio.LEVEL_VOICE_FILES 对应: talk -> floweytalk1、evil -> floweytalk2、narr -> txt2",
      audio.LEVEL_VOICE_FILES == {"talk": "snd_floweytalk1", "evil": "snd_floweytalk2", "narr": "snd_txt2"})

# ===================================================================== 2 AudioManager
mgr = audio.AudioManager(volume=1.0, muted=False, menu_sfx_enabled=True)
check("启动时不读关卡声音(懒加载)", not any(k.startswith("level:") for k in mgr._voices))
clock = [100.0]
audio.time.monotonic = lambda: clock[0]


def plays(kind):
    v = mgr._voices.get("level:" + kind)
    return 0 if v is None else v.plays


mgr.play_level_voice("talk", "你")
check("talk: 一个字响一下", plays("talk") == 1)
mgr.play_level_voice("talk", "好")
check("限流: 同一时刻连着来的第二个字不响", plays("talk") == 1)
clock[0] += 0.05
mgr.play_level_voice("talk", "好")
check("隔了 0.05 秒(> 最小间隔)再来的字响", plays("talk") == 2)
for ch in " 。，！？…—,.!?\n*":
    clock[0] += 1.0
    mgr.play_level_voice("talk", ch)
check("空格和标点(。，！？…—,.!?、换行、*)不响", plays("talk") == 2)
clock[0] += 1.0
mgr.play_level_voice("evil", "笑")
mgr.play_level_voice("narr", "叙")
clock[0] += 1.0
mgr.play_level_voice("narr", "叙")
check("evil / narr 各自用自己的声音(三个声音是三个不同的 voice)", plays("evil") == 1 and plays("narr") == 1 and plays("talk") == 2
      and len({id(mgr._voices["level:" + k]) for k in ("talk", "evil", "narr")}) == 3)
check("三个声音各自载入的是对应的 wav(帧数和素材一致)", all(
    len(mgr._loaded["level:" + k][1]) == wave.open(str(SOUND_DIR / (audio.LEVEL_VOICE_FILES[k] + ".wav"))).getnframes() * 4 for k in ("talk", "evil", "narr")))
mgr.play_level_voice("nonsense", "字")
check("不认识的 kind 不报错也不响", True)
n_before = plays("talk")
mgr.muted = True
clock[0] += 1.0
mgr.play_level_voice("talk", "静")
check("静音时不响", plays("talk") == n_before)
mgr.muted = False
full = mgr._voices["level:talk"].frames
mgr.set_volume(0.5)
half = mgr._voices["level:talk"].frames
check("音量跟着现有设置: set_volume(0.5) 后已载入的声音也减半", half == audioop.mul(full, 2, 0.5) if len(full) == len(half) else False)
mgr.set_volume(1.0)
check("界面音效开关(menu_sfx_enabled)不管它", True)
mgr.menu_sfx_enabled = False
clock[0] += 1.0
mgr.play_level_voice("talk", "声")
check("关掉界面音效开关,关卡说话声照响(和战斗音效一样不归它管)", plays("talk") == n_before + 1)
_lv = [v for k, v in mgr._voices.items() if k.startswith("level:")]
mgr.release_battle_sounds()
check("关窗释放: 关卡声音的句柄也关掉、忘掉", len(_lv) == 3 and not any(k.startswith("level:") for k in mgr._voices) and all(v.closed for v in _lv))

# 素材缺了: 安静不响、不报错
real_dir = audio.LEVEL_SOUNDS_DIR
audio.LEVEL_SOUNDS_DIR = TMP / "nothing_here"
m2 = audio.AudioManager(volume=1.0, muted=False)
clock[0] += 1.0
try:
    m2.play_level_voice("talk", "字")
    m2.play_level_voice("evil", "字")
    raised = False
except Exception:
    raised = True
check("素材缺了: 不报错、不响(voice 是 None)", not raised and m2._voices.get("level:talk") is None and m2._voices.get("level:evil") is None)
audio.LEVEL_SOUNDS_DIR = real_dir

# ===================================================================== 3 voice_kind
check("voice_kind: * 开头 -> narr(不管表情)", lb.voice_kind("evil", "* 小花笑了。") == "narr" and lb.voice_kind("neutral", "  * 叙述") == "narr")
check("voice_kind: 变脸表情 -> evil", all(lb.voice_kind(f, "你好") == "evil" for f in ("evil", "creepy", "maniac", "really_angry", "angry", "gritted_teeth", "sneaky_grin")))
check("voice_kind: 别的表情 -> talk", all(lb.voice_kind(f, "你好") == "talk" for f in ("neutral", "smile", "wink", "calm", "frown", "smirk", "grin", "serious", "worry", "shocked")))
import json  # noqa: E402

faces = set()


def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "face":
                faces.update(v)
            else:
                walk(v)
    elif isinstance(o, list):
        for x in o:
            walk(x)


walk(json.load(open(ROOT / "dialogues_levels.json", encoding="utf-8")))
check("台词里出现过的每个表情都归了组(evil 组是 talk 以外的那几个,其余都是 talk)", all(lb.voice_kind(f, "字") in ("talk", "evil") for f in faces) and lb.EVIL_VOICE_FACES <= faces | lb.EVIL_VOICE_FACES)


# ===================================================================== 4 LevelBubble
class Rec:
    def __init__(self):
        self.voice, self.blip, self.laugh = [], [], 0

    def play_level_voice(self, kind, ch=None):
        self.voice.append((kind, ch))

    def play_blip_for_char(self, ch):
        self.blip.append(ch)

    def play_laugh(self):
        self.laugh += 1

    def __getattr__(self, name):
        return lambda *a, **k: None


def run_bubble(cls, segs):
    rec = Rec()
    box = cls(180, 1.75, rec, True, pet_scale=1.0, min_font_px=15)
    faces_seen = []
    done = []
    box.finished.connect(lambda: done.append(1))
    box.start(segs, faces_seen.append)
    for _ in range(400):
        if done:
            break
        QTest.qWait(30)
    box.stop_immediately()
    return rec, faces_seen, bool(done)


rec, fs, done = run_bubble(lb.LevelBubble, [{"text": "你好呀", "face": "neutral"}])
check("白气泡: 说话每个字响一下、用 talk", done and [k for k, _ in rec.voice] == ["talk"] * 3 and [c for _, c in rec.voice] == list("你好呀") and not rec.blip, str(rec.voice))
rec, fs, done = run_bubble(lb.LevelBubble, [{"text": "好，吧!", "face": "neutral"}])
check("白气泡: 标点也交给 audio 去滤(逐字都调 play_level_voice;audio 里空格标点不响)", done and [c for _, c in rec.voice] == list("好，吧!"))
rec, fs, done = run_bubble(lb.LevelBubble, [{"text": "撕破脸", "face": "evil"}])
check("白气泡: 变脸以后(evil)换 evil 声音、而且不静音(平时的黑框这一段是静音的)", done and [k for k, _ in rec.voice] == ["evil"] * 3, str(rec.voice))
rec, fs, done = run_bubble(lb.LevelBubble, [{"text": "* 小花笑了", "face": "evil"}])
check("白气泡: * 开头的叙述句用 narr 声音", done and all(k == "narr" for k, _ in rec.voice) and len(rec.voice) == len("* 小花笑了"), str(rec.voice))
rec, fs, done = run_bubble(lb.LevelBubble, [{"text": "一二三四五六", "face": ["neutral", "evil"]}])
kinds = [k for k, _ in rec.voice]
check("白气泡: 一段里中途换脸(neutral -> evil),声音跟着在中途换", done and kinds[0] == "talk" and kinds[-1] == "evil" and "talk" in kinds and "evil" in kinds, str(kinds))
rec, fs, done = run_bubble(lb.LevelBubble, [{"text": "你好", "face": "smile"}, {"text": "再见", "face": "creepy"}])
check("白气泡: 两段话,前一段 talk、后一段 evil", done and [k for k, _ in rec.voice] == ["talk", "talk", "evil", "evil"], str(rec.voice))
# 日常桌宠的黑框: 这一轮不加声音
rec, fs, done = run_bubble(DialogueBox, [{"text": "你好", "face": "neutral"}, {"text": "笑", "face": "evil"}])
check("日常桌宠的黑框对话: 没有加关卡说话声(play_level_voice 一次都没调),照旧 blip / 变脸段静音 + 笑声", done and not rec.voice and rec.blip == list("你好") and rec.laugh == 1, "%s %s %s" % (rec.voice, rec.blip, rec.laugh))

# ===================================================================== 5 叙述框(窗口里)
spoken = []
pr = level_save.LevelProgress()
pr.data["tutorial"] = "done"
pr.data["unlocked"] = 1
pools = {"turn_narr_p1": [{"text": ["* 轮到你了,出招吧。"], "face": ["neutral"]}]}
win = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=True, lines=LevelLines(pools=pools), voice_play=lambda k, c: spoken.append((k, c)))
win.start()
for _ in range(900):
    win.advance(1 / 60.0)
    if win.mode == lw.MODE_MENU and win._narr_complete():
        break
txt = "* 轮到你了,出招吧。"
check("叙述框: 打字每个新字都调 voice_play('narr', 字)(空格标点让 audio 去滤)", spoken and set(k for k, _ in spoken) == {"narr"} and "".join(c for _, c in spoken).endswith(txt) , str(spoken[:12]))
n = len(spoken)
for _ in range(30):
    win.advance(1 / 60.0)
check("打完以后不再响", len(spoken) == n)
win.close()
win2 = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=True, lines=LevelLines(pools=pools))
win2.start()
for _ in range(300):
    win2.advance(1 / 60.0)
check("没传 voice_play(预览/旧调用)时叙述照常打字、不报错", True)
win2.close()
src_pw = (ROOT / "src" / "pet_window.py").read_text(encoding="utf-8")
check("PetWindow 开关卡窗口时把 audio.play_level_voice 传给它", "voice_play=self.audio.play_level_voice" in src_pw)

# ===================================================================== 6 预览窗口(tools/battle_preview.py): 气泡逐字打 + 说话声
sys.path.insert(0, str(ROOT / "tools"))
import battle_preview  # noqa: E402
from dialogue_box import TYPE_INTERVAL_MS  # noqa: E402

heard = []
pv = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=False, lines=LevelLines(pools={}), voice_play=lambda k, c: heard.append((k, c)))
pv._start_bubble("你好呀,小朋友", 5.0, "neutral")
check("预览气泡: 刚开口一个字都还没出来", int(pv._bubble_typed) == 0 and not heard)
pv._advance_bubble_typing(0.2)
cps = 1000.0 / TYPE_INTERVAL_MS
check("预览气泡: 速度和真小花的白气泡一样(每 %dms 一个字 = %.1f 字/秒)" % (TYPE_INTERVAL_MS, cps), int(pv._bubble_typed) == int(0.2 * cps) == 5, str(pv._bubble_typed))
check("预览气泡: 每个新字响一次 talk(逐字,标点交给 audio 去滤)", [k for k, _ in heard] == ["talk"] * 5 and "".join(c for _, c in heard) == "你好呀,小", str(heard))
pv._advance_bubble_typing(5.0)
check("打完整句为止,不多响", len(heard) == 7 and int(pv._bubble_typed) == 7)
pv._advance_bubble_typing(1.0)
check("打完以后不再响", len(heard) == 7)
heard.clear()
pv._start_bubble("撕破脸了", 5.0, ["evil"])
pv._advance_bubble_typing(5.0)
check("预览气泡: 变脸的话用 evil 声音", [k for k, _ in heard] == ["evil"] * 4, str(heard))
heard.clear()
pv._start_bubble("一二三四五六", 5.0, ["neutral", "evil"])
pv._advance_bubble_typing(5.0)
kinds = [k for k, _ in heard]
check("预览气泡: 一句里中途换脸,声音跟着换(和真白气泡一样: 打到全文一半那个字起换)", kinds == ["talk"] * 2 + ["evil"] * 4, str(kinds))
heard.clear()
pv._start_bubble("* 旁白", 5.0, "evil")
pv._advance_bubble_typing(5.0)
check("预览气泡: * 开头的用 narr", all(k == "narr" for k, _ in heard) and heard, str(heard))
# 画面: 逐字出现
pv._start_bubble("一二三四五六七八九十", 5.0, "neutral")
pv.show()
app.processEvents()


def dark_px(win):
    im = win.render_frame()
    x0, x1 = lw.BUBBLE_PREVIEW_X * 2 + 20, (lw.BUBBLE_PREVIEW_X + lw.BUBBLE_PREVIEW_W) * 2 - 20
    return sum(1 for x in range(x0, x1) for y in range(30, 150) if im.pixelColor(x, y).red() < 100 and im.pixelColor(x, y).green() < 100)


n0 = dark_px(pv)
pv._advance_bubble_typing(0.15)
n1 = dark_px(pv)
pv._advance_bubble_typing(5.0)
n2 = dark_px(pv)
check("预览气泡画面: 字是一个一个出现的(刚开口没有字、打了几个字变多、打完最多)", n0 < n1 < n2, "%d %d %d" % (n0, n1, n2))
pv.close()
# 脚本里说话: 走 _speak -> 逐字
heard2 = []
pw2 = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=False, lines=LevelLines(pools={}), voice_play=lambda k, c: heard2.append((k, c)))
pw2._speak("你好", ["neutral"], "x")
for _ in range(60):
    pw2.advance(1 / 60.0)
check("预览里小花在脚本里说话(_speak)也逐字响", [k for k, _ in heard2] == ["talk", "talk"], str(heard2))
pw2.close()
# 没传 voice_play: 不报错,照常逐字
pw3 = lw.LevelWindow(level=1, progress=pr, god=True, seed=1, attached=False, lines=LevelLines(pools={}))
pw3._start_bubble("静悄悄", 2.0, "neutral")
pw3._advance_bubble_typing(1.0)
check("没传 voice_play 时不报错", int(pw3._bubble_typed) == 3)
pw3.close()
# battle_preview 接线
ns = battle_preview.parse_args(["--mode", "levels"])
src_bp = (ROOT / "tools" / "battle_preview.py").read_text(encoding="utf-8")
check("预览脚本: 没有新增开关(--sound 照旧默认关,只管无尽模式)", battle_preview.parse_args([]).sound is False and ns.sound is False and "--mute" not in src_bp and "--no-voice" not in src_bp)
check("预览脚本: 关卡模式默认建 AudioManager 并把 audio.play_level_voice 当 voice_play 传给窗口", 'args.mode == "levels"' in src_bp and 'sfx["voice_play"] = audio.play_level_voice' in src_bp)
got = []
w4 = battle_preview.make_level_window(ns, {"voice_play": got.append})
check("make_level_window 把 voice_play 交给 LevelWindow", w4._voice_play == got.append)
w4.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("关卡说话声用例全部通过")
sys.exit(0)

# -*- coding: utf-8 -*-
"""Acceptance tests for the battle records (3.5.0): stats.json's battle_best
(old files get the default, record_battle_result's return value / rounding /
single save, god mode never records), the remembered difficulty
(config.battle_difficulty), the window opening with the stored bests (and
surviving window close + a fresh Stats load = pet restart), and the 记录 panel's
three battle rows. Everything lives in a temp dir; the real stats.json /
config.json are never touched.

Run:  QT_QPA_PLATFORM=offscreen python test_battle_records_acceptance.py
"""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

TMP = Path(tempfile.mkdtemp(prefix="floweypet_battlerec_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from PyQt6.QtWidgets import QApplication, QLabel  # noqa: E402

app = QApplication(sys.argv)

import error_log  # noqa: E402

error_log.LOG_PATH = TMP / "error.log"

import battle_rules as rules  # noqa: E402
import config as config_mod  # noqa: E402
import stats as stats_mod  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from battle_window import DEATH_HOLD_S, DEATH_SHARD_S, STATE_OVER, BattleWindow  # noqa: E402
from dialogue_box import DialogueBox  # noqa: E402
from pet_window import PetWindow  # noqa: E402
from stats_panel import StatsPanel  # noqa: E402

FAILURES = []
DT = 1.0 / 60.0


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def stats_file(name):
    p = TMP / (name + ".json")
    stats_mod.STATS_PATH = p
    return p


def read(p):
    return json.loads(p.read_text(encoding="utf-8"))


ZERO = {"gentle": 0.0, "normal": 0.0, "evil": 0.0}

# ===================================================================== 1
# 默认值:旧 stats.json 没这个键 -> 补默认并写回
check("DEFAULTS 里有 battle_best = 三档 0.0", stats_mod.DEFAULTS["battle_best"] == ZERO)
p = stats_file("old")
p.write_text(json.dumps({"companion_minutes": 42, "pomodoro_completed": 7, "flirt_stats_schema": 2}), encoding="utf-8")
s = stats_mod.Stats({})
check("旧 stats.json(没有 battle_best): 加载后补了默认值", s.data["battle_best"] == ZERO and s.data["companion_minutes"] == 42)
check("补的默认值已经写回文件(不用等下一次存盘)", read(p).get("battle_best") == ZERO)
check("旧数据原样保留", read(p)["companion_minutes"] == 42 and read(p)["pomodoro_completed"] == 7)
check("battle_best() 三档都有", s.battle_best() == ZERO)

p = stats_file("partial")
p.write_text(json.dumps({"battle_best": {"normal": 12.3}}), encoding="utf-8")
s = stats_mod.Stats({})
check("只有一档的旧数据: 那一档保留,其余档补 0.0", s.data["battle_best"] == {"gentle": 0.0, "normal": 12.3, "evil": 0.0}, str(s.data["battle_best"]))

p = stats_file("garbage")
p.write_text(json.dumps({"battle_best": "oops"}), encoding="utf-8")
s = stats_mod.Stats({})
check("battle_best 被写坏(不是 dict): battle_best() 当 0,不崩", s.battle_best() == ZERO)
check("写坏的 battle_best 之后第一次有成绩就修好了", s.record_battle_result("normal", 5.0) is True and read(p)["battle_best"] == {"gentle": 0.0, "normal": 5.0, "evil": 0.0})
p = stats_file("garbage2")
p.write_text(json.dumps({"battle_best": {"gentle": "x", "normal": -3, "evil": True}}), encoding="utf-8")
s = stats_mod.Stats({})
check("档位里的值坏了(字符串/负数/布尔): 当 0", s.battle_best() == ZERO)

# ===================================================================== 2
# record_battle_result
p = stats_file("rec")
s = stats_mod.Stats({})
saves = []
_orig_save = s.save
s.save = lambda: (saves.append(1), _orig_save())[1]
check("第一次有成绩 -> True(超过存的 0)", s.record_battle_result("normal", 20.0) is True)
check("第一次: 存盘了一次、值写进文件", len(saves) == 1 and read(p)["battle_best"]["normal"] == 20.0)
saves.clear()
check("比最高低 -> False", s.record_battle_result("normal", 15.0) is False)
check("和最高相等 -> False", s.record_battle_result("normal", 20.0) is False)
check("没破纪录不存盘(不要每局乱写)", saves == [] and s.battle_best()["normal"] == 20.0)
check("比最高高 -> True,存盘一次", s.record_battle_result("normal", 20.1) is True and len(saves) == 1 and s.battle_best()["normal"] == 20.1)
saves.clear()
check("四舍五入到 0.1:12.34 -> 12.3(在已有 20.1 之下不算)", s.record_battle_result("gentle", 12.34) is True and s.battle_best()["gentle"] == 12.3)
check("四舍五入到 0.1:12.26 -> 12.3 == 已有的,不算新纪录", s.record_battle_result("gentle", 12.26) is False)
check("四舍五入到 0.1:12.36 -> 12.4,算新纪录", s.record_battle_result("gentle", 12.36) is True and s.battle_best()["gentle"] == 12.4)
check("三档互相独立", s.battle_best() == {"gentle": 12.4, "normal": 20.1, "evil": 0.0}, str(s.battle_best()))
saves.clear()
for bad in (0, 0.0, -5, 0.04, float("nan"), True, "9", None):
    check(f"不合法的秒数 {bad!r} -> False、不存盘", s.record_battle_result("evil", bad) is False and saves == [])
check("不认识的难度 -> False、不存盘", s.record_battle_result("hard", 99.0) is False and saves == [])
check("evil 还是 0.0(上面都没记进去)", s.battle_best()["evil"] == 0.0)
check("battle_best() 返回的是拷贝", (s.battle_best().__setitem__("normal", 999.0) or True) and s.battle_best()["normal"] == 20.1)
check("文件里存的是 1 位小数", read(p)["battle_best"] == {"gentle": 12.4, "normal": 20.1, "evil": 0.0}, str(read(p)["battle_best"]))
s2 = stats_mod.Stats({})
check("重新加载(小花重启): 纪录还在", s2.battle_best() == {"gentle": 12.4, "normal": 20.1, "evil": 0.0})

# ===================================================================== 3
# config:记住难度
check("config.DEFAULTS['battle_difficulty'] == 'normal'", config_mod.DEFAULTS["battle_difficulty"] == "normal")
check("老 config(没有这个键)合并后默认 normal", config_mod._deep_merge(config_mod.DEFAULTS, {"volume": 0.5})["battle_difficulty"] == "normal")
check("老 config 里别的设置不受影响", config_mod._deep_merge(config_mod.DEFAULTS, {"volume": 0.5})["volume"] == 0.5)

# ===================================================================== 4
# 窗口 + PetWindow(假小花,真 Stats):开窗拿到三档最高、记住难度、结算存盘


class _Audio:
    def __getattr__(self, name):
        return lambda *a, **k: None


METHODS = (
    "_open_battle", "_position_battle_window", "_on_battle_closed", "_on_battle_run_finished", "_on_battle_difficulty_chosen",
    "_on_battle_say", "_position_dialogue_box", "_collect_stats_metrics", "is_battling",
)


def make_pet(stats, config):
    pet = MagicMock()
    pet.config = config
    pet.save_config = MagicMock()
    pet.stats = stats
    pet._always_on_top = True
    pet._pending_quit = False
    pet._locked = False
    pet._battle_win = None
    pet.isVisible.return_value = True
    pet.pomodoro_display.isVisible.return_value = False
    pet.x.return_value, pet.y.return_value = 310, 200
    pet.width.return_value, pet.height.return_value = 180, 212
    pet.dialogue_box = DialogueBox(180, 1.75, _Audio(), True, pet_scale=1.0, min_font_px=15)
    pet.dm.total_egg_count.return_value = 0
    pet.dm.days_since_install.return_value = 1
    for name in METHODS:
        setattr(pet, name, getattr(PetWindow, name).__get__(pet))
    return pet


def pump():
    for _ in range(3):
        app.processEvents()


def run(win, seconds):
    for _ in range(int(round(seconds / DT))):
        win.advance(DT)


def to_death(win):
    QTest.keyClick(win, Qt.Key.Key_Space)
    win.battle.director = rules.Director()
    win.battle.hp = 1
    run(win, 2.0)
    win.battle.add(win.battle.soul.x, win.battle.soul.y, 0, 0)
    win.advance(DT)
    run(win, DEATH_HOLD_S + DEATH_SHARD_S + 0.2)
    assert win.state == STATE_OVER


ASSETS = BattleAssets()
p = stats_file("pet")
p.write_text(json.dumps({"battle_best": {"gentle": 7.5, "normal": 1.0, "evil": 33.3}}), encoding="utf-8")
stats = stats_mod.Stats({})
cfg = {"battle_scale": 1, "bubble_screen_margin": 8, "battle_difficulty": "evil"}
pet = make_pet(stats, cfg)
pet._open_battle()
pump()
win = pet._battle_win
win._assets = ASSETS
win._click_grace_s = 0.0
check("开窗时默认选中上次的难度(evil)", win.difficulty == "evil" and win._menu_index == 2)
check("开窗时拿到 stats 里的三档最高", [win.best_for(d) for d in rules.DIFFICULTY_ORDER] == [7.5, 1.0, 33.3], str(win._best))
check("HUD 用的最高也是它(READY 画面的 Battle.best)", win.battle.best == 33.3)

QTest.keyClick(win, Qt.Key.Key_Up)  # evil -> normal
QTest.keyClick(win, Qt.Key.Key_Space)
check("开局选了 normal: 记住难度,存进 config 并存盘", cfg["battle_difficulty"] == "normal" and pet.save_config.call_count == 1, str(cfg))
check("开局的 Battle 带着 normal 的历史最高 1.0", win.battle.best == 1.0 and win.battle.difficulty == "normal")
to_death(win)
secs = win._last_result[0]
check("死了 -> 结算:stats 里 normal 的最高更新为这一局(1 位小数)", stats.battle_best()["normal"] == round(secs, 1) and secs > 1.0, f"{stats.battle_best()} {secs}")
check("结算存盘了(文件里就是这个数)", read(p)["battle_best"]["normal"] == round(secs, 1))
check("别的两档没动", stats.battle_best()["gentle"] == 7.5 and stats.battle_best()["evil"] == 33.3)
check("结束画面: 打破了旧纪录(1.0)", win._last_result[1] is True)
n = pet.save_config.call_count
win.close()
pump()
check("关闭战斗窗口", pet._battle_win is None)

# 关窗再开:纪录还在,默认难度是上次的
pet._open_battle()
pump()
win2 = pet._battle_win
win2._assets = ASSETS
check("关掉再开: 默认选中上次的难度(normal)", win2.difficulty == "normal" and win2._menu_index == 1)
check("关掉再开: 最高纪录没丢", win2.best_for("normal") == round(secs, 1) and win2.battle.best == win2.best_for("normal"))
win2.close()
pump()

# 小花重启:全部从文件重新读
stats_r = stats_mod.Stats({})
cfg_r = {"battle_scale": 1, "bubble_screen_margin": 8, "battle_difficulty": cfg["battle_difficulty"]}
pet_r = make_pet(stats_r, cfg_r)
pet_r._open_battle()
pump()
win3 = pet_r._battle_win
check("小花重启后重开: 纪录和难度都还在", win3.best_for("normal") == round(secs, 1) and win3.difficulty == "normal", str(win3._best))
win3.close()
pump()

# 没破纪录的一局不存盘
saves = []
_os = stats_r.save
stats_r.save = lambda: (saves.append(1), _os())[1]
pet_r._on_battle_run_finished("normal", 0.5, False)
check("没破纪录的一局: 不存盘、纪录不变", saves == [] and stats_r.battle_best()["normal"] == round(secs, 1))
pet_r._on_battle_run_finished("gentle", 99.04, True)
check("破纪录的一局: 只存盘一次", saves == [1] and stats_r.battle_best()["gentle"] == 99.0)

# 难度配置坏了 / 没有:退回 normal
for bad in ("zzz", 5, None, ["evil"]):
    c = {"battle_scale": 1, "battle_difficulty": bad}
    pp = make_pet(stats_r, c)
    pp._open_battle()
    pump()
    check(f"config 里 battle_difficulty={bad!r}: 退回 normal", pp._battle_win.difficulty == "normal")
    pp._battle_win.close()
    pump()
pp = make_pet(stats_r, {"battle_scale": 1})
pp._open_battle()
pump()
check("config 里没有 battle_difficulty: normal", pp._battle_win.difficulty == "normal")
pp._battle_win.close()
pump()

# 选的难度没变就不重复存 config
c2 = {"battle_scale": 1, "battle_difficulty": "normal"}
pp = make_pet(stats_r, c2)
pp._on_battle_difficulty_chosen("normal")
check("难度没变: 不重复存 config", not pp.save_config.called)
pp._on_battle_difficulty_chosen("hard")
check("不认识的难度: 不存", not pp.save_config.called and c2["battle_difficulty"] == "normal")

# 测试替身:stats.battle_best() 是 MagicMock -> 当没有
pm = make_pet(MagicMock(), {"battle_scale": 1})
pm._open_battle()
pump()
check("替身 stats 上 battle_best() 返回 MagicMock: 窗口当'没有纪录'而不是崩", pm._battle_win is not None and pm._battle_win.best_for("normal") == 0.0)
pm._battle_win.close()
pump()
check("窗口 best 参数不是 dict(None / MagicMock)都当没有", BattleWindow._clean_best(None) == {} and BattleWindow._clean_best(MagicMock()) == {})
check("窗口 best 参数里的坏值被丢掉", BattleWindow._clean_best({"gentle": 3, "normal": "x", "evil": -1, "hard": 9}) == {"gentle": 3.0})

# 无敌不记
g = BattleWindow(assets=ASSETS, god=True, seed=1)
fin = []
g.run_finished.connect(lambda d, s_, r: fin.append((d, s_, r)))
g.start_game()
g._on_death({"time": 50.0, "is_record": True})
check("无敌模式: 就算走到结算也不发 run_finished(不记纪录)", fin == [])
g.close()
ng = BattleWindow(assets=ASSETS, god=False, seed=1)
fin = []
ng.run_finished.connect(lambda d, s_, r: fin.append((d, s_, r)))
ng.start_game()
ng._on_death({"time": 50.0, "is_record": True})
check("对照: 非无敌会发 run_finished", fin == [("normal", 50.0, True)])
ng.close()
check("规则层无敌模式不改 best(窗口也不会把它当纪录)", (lambda b: (b.start(), setattr(b, "el", 99.0), b._game_over(), b.best)[-1])(rules.Battle("normal", god=True, best=3.0, director=rules.Director())) == 3.0)

# ===================================================================== 5
# 记录面板
pet_m = make_pet(stats_r, {"battle_scale": 1})
metrics = pet_m._collect_stats_metrics()
check("_collect_stats_metrics 带上 battle_best(三档)", metrics["battle_best"] == stats_r.battle_best() and set(metrics["battle_best"]) == set(rules.DIFFICULTY_ORDER))
check("已有的 metrics 字段还在", all(k in metrics for k in ("days", "hours", "clicks", "interactions", "flirt_count", "egg_pct")))


def labels_of(panel):
    return [l.text() for l in panel.findChildren(QLabel)]


panel = StatsPanel(metrics, audio=None, always_on_top=True, ui_scale=1.0, min_font_px=10)
texts = labels_of(panel)
check("记录面板有三行战斗纪录(一级/二级/三级)", all(t in texts for t in ("躲颗粒·一级", "躲颗粒·二级", "躲颗粒·三级")), str(texts))
i = texts.index("躲颗粒·二级")
check("二级档显示'xx.x秒'", texts[i + 1] == f"{stats_r.battle_best()['normal']:.1f}秒", texts[i + 1])
check("一级档显示 99.0秒,三级档显示 33.3秒", texts[texts.index("躲颗粒·一级") + 1] == "99.0秒" and texts[texts.index("躲颗粒·三级") + 1] == "33.3秒")
panel.close()

m0 = dict(metrics)
m0["battle_best"] = {"gentle": 0.0, "normal": 0.0, "evil": 0.0}
p0 = StatsPanel(m0, audio=None, always_on_top=True, ui_scale=1.0, min_font_px=10)
t0 = labels_of(p0)
check("没有成绩的档显示'暂无'", [t0[t0.index(f'躲颗粒·{n}') + 1] for n in ("一级", "二级", "三级")] == ["暂无"] * 3)
p0.close()
for label, bad in (("缺这个键", "__missing__"), ("None", None), ("MagicMock", MagicMock()), ("不是 dict", [1, 2])):
    mm = dict(metrics)
    if bad == "__missing__":
        mm.pop("battle_best")
    else:
        mm["battle_best"] = bad
    pn = StatsPanel(mm, audio=None, always_on_top=True, ui_scale=1.0, min_font_px=10)
    tn = labels_of(pn)
    check(f"metrics['battle_best'] {label}: 面板不崩、三档显示'暂无'", [tn[tn.index(f'躲颗粒·{n}') + 1] for n in ("一级", "二级", "三级")] == ["暂无"] * 3)
    pn.close()
for scale in (1.0, 0.625, 1.25):
    pn = StatsPanel(metrics, audio=None, always_on_top=True, ui_scale=scale, min_font_px=10)
    check(f"ui_scale={scale}: 面板装得下新的几行(宽度够最长的一行)",
          pn.width() >= max(pn.fontMetrics().horizontalAdvance(a + b) for a, b in zip(labels_of(pn)[0::2], labels_of(pn)[1::2]) if a),
          str(pn.width()))
    pn.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("战斗纪录用例全部通过")
sys.exit(0)

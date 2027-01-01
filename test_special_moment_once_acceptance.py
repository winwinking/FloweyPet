"""特殊时刻点击台词(元旦/圣诞/0:00/3:33)每天只说一次。
a 当天第一次 -> 特殊台词; b 同一天第二次 -> 不是; c 重启(config 落盘再读)后同一天 -> 不是;
d 第二年同一天 -> 又说; e config 缺键不报错; 另: 对话框忙(_submit 丢台词)时不写标记。"""
import json
import os
import sys
from datetime import datetime

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import dialogue_manager as dmod
from dialogue_manager import DialogueManager

passed = failed = 0


def check(name, cond, extra=""):
    global passed, failed
    if cond:
        passed += 1
        print("[PASS]", name)
    else:
        failed += 1
        print("[FAIL]", name, extra)


class FakeDT(datetime):
    now_value = datetime(2027, 1, 1, 12, 0)

    @classmethod
    def now(cls, tz=None):
        return cls.now_value


dmod.datetime = FakeDT
disk = {}


def save(cfg):
    disk["cfg"] = json.dumps(cfg)  # 落盘


def make(cfg):
    dm = DialogueManager(cfg, save, stats=None)
    shown = []
    dm.show_requested.connect(lambda segs, cat: shown.append(cat))
    return dm, shown


def click(dm, shown, when):
    FakeDT.now_value = when
    dm.busy = False
    dm._queue.clear()
    dm.combo_count = 0
    dm._last_interaction_prev = None
    del shown[:]
    dm.trigger_click()
    return shown[-1] if shown else None


CASES = [
    ("元旦", "click_new_year", "greeted_newyear_date", datetime(2027, 1, 1, 12, 0), datetime(2028, 1, 1, 12, 0)),
    ("圣诞", "click_holiday", "greeted_christmas_date", datetime(2027, 12, 25, 12, 0), datetime(2028, 12, 25, 12, 0)),
    ("0:00", "click_midnight", "greeted_midnight_date", datetime(2027, 6, 5, 0, 0), datetime(2028, 6, 5, 0, 0)),
    ("3:33", "click_3_33am", "greeted_333_date", datetime(2027, 6, 5, 3, 33), datetime(2028, 6, 5, 3, 33)),
]
for label, cat, key, day, nextyear in CASES:
    cfg = {"total_clicks": 0}  # e: 旧 config 没有这些键
    dm, shown = make(cfg)
    try:
        r1 = click(dm, shown, day)
        check(f"{label} e 缺键不报错", True)
    except Exception as e:  # noqa: BLE001
        check(f"{label} e 缺键不报错", False, repr(e))
        continue
    check(f"{label} a 当天第一次 -> {cat}", r1 == cat, r1)
    check(f"{label} 标记写入 {key}", cfg.get(key) == day.strftime("%Y-%m-%d"), cfg.get(key))
    r2 = click(dm, shown, day)
    check(f"{label} b 同一天第二次不是特殊台词", r2 != cat, r2)
    cfg2 = json.loads(disk["cfg"])  # c: 重启 = 重新读落盘的 config
    dm2, shown2 = make(cfg2)
    r3 = click(dm2, shown2, day)
    check(f"{label} c 重启后同一天不是特殊台词", r3 != cat, r3)
    r4 = click(dm2, shown2, nextyear)
    check(f"{label} d 第二年同一天又说一次", r4 == cat, r4)
    # 忙: 台词被 _submit 丢掉 -> 不写标记, 之后还能说
    cfg3 = {"total_clicks": 0}
    dm3, shown3 = make(cfg3)
    FakeDT.now_value = day
    dm3.busy = True
    dm3.combo_count = 0
    dm3.trigger_click()
    check(f"{label} 忙时台词被丢,不写标记", cfg3.get(key) is None, cfg3.get(key))
    r5 = click(dm3, shown3, day)
    check(f"{label} 忙过之后仍能说出特殊台词", r5 == cat, r5)

print(f"PASS={passed} FAIL={failed}")
sys.exit(1 if failed else 0)

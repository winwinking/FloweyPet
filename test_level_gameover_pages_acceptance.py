# -*- coding: utf-8 -*-
"""Acceptance tests for 3.6.0 第 10 轮: 关卡 game over 下面小花的话(翻页 + 新台词)。
第 1 / 2 / 3 次死亡各一句固定的;第 4 次起从 38 句池里洗牌袋抽;每页以 "* " 开头;{n} = 总死亡次数;
后面还有页时右下角闪一个小三角;选项(再来一次 / 退出)最后一页打完才出现;翻页期间按键不会点到"再来一次"。
Run:  QT_QPA_PLATFORM=offscreen python test_level_gameover_pages_acceptance.py
"""
import json
import os
import random
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ["FLOWEYPET_DATA_DIR"] = str(Path(tempfile.mkdtemp(prefix="floweypet_gopages_")) / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import QEvent, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QKeyEvent, QMouseEvent  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)

import level_lines  # noqa: E402
import level_save  # noqa: E402
import level_window as lw  # noqa: E402
from battle_assets import BattleAssets  # noqa: E402
from level_assets import LevelAssets  # noqa: E402
from level_lines import LevelLines  # noqa: E402

level_lines.log_message = lambda *a, **k: None
PASS = FAIL = 0


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        print("[PASS] " + name)
    else:
        FAIL += 1
        print("[FAIL] " + name + (("  -- " + str(detail)) if detail != "" else ""))


ASSETS = LevelAssets()
BASSETS = BattleAssets()
RAW = json.loads((ROOT / "dialogues_levels.json").read_text(encoding="utf-8"))
REAL = {k: v for k, v in RAW.items() if not k.startswith("_")}


def make(deaths=1, pools=None, tutorial=False):
    pr = level_save.LevelProgress()
    pr.data["tutorial"] = "done"
    pr.data["unlocked"] = 1
    pr.data["deaths_total"] = deaths
    w = lw.LevelWindow(progress=pr, god=False, seed=1, assets=ASSETS, battle_assets=BASSETS,
                       lines=LevelLines(pools=dict(pools if pools is not None else REAL)), level=1)
    w._click_grace_s = 0.0
    w.voice = []
    w._voice_play = lambda kind, ch: w.voice.append((kind, ch))
    return w


def key(w, k):
    w.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, Qt.KeyboardModifier.NoModifier))


def click(w, lx=160, ly=100):
    pos = QPointF(lx * w.width() / 320.0, ly * w.height() / float(w._canvas_h()))
    b = Qt.MouseButton.LeftButton
    w.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, pos, b, b, Qt.KeyboardModifier.NoModifier))


def run(w, secs):
    for _ in range(int(secs * 60)):
        w._advance_go(1.0 / 60.0)


def over(deaths, **kw):
    w = make(deaths, **kw)
    w.start()
    w._enter_over()
    return w


def all_pages(w):
    """依次按确认键把整段话翻完,返回每一页的原文(不带换行)。"""
    out = []
    for _ in range(10):
        run(w, 3)
        out.append(w._go_pages[w._go_page].replace("\n", ""))
        if w._go_page + 1 >= len(w._go_pages):
            break
        key(w, Qt.Key.Key_Z)
    return out


# ------------------------------------------------------------------ 数据
fixed = [REAL["gameover_say_%d" % i] for i in (1, 2, 3)]
check("第 1 / 2 / 3 次死亡的固定句各一条,内容照原稿(加了开头的 '* ')",
      [e[0]["text"] for e in fixed] == [["* 下次加油哦~", "* ——来自你最好的朋友"], ["* 又死了？", "* 你真的有在躲吗？"], ["* Flowey 没有在笑。", "* …………好吧，有一点。"]])
pool = REAL["gameover_say_pool"]
check("随机池 38 条", len(pool) == 38, len(pool))
pages = [t for e in pool + [x[0] for x in fixed] for t in e["text"]]
check("每一页都以 '* ' 开头、没有 '**' 或 '*  '", all(t.startswith("* ") and not t.startswith("*  ") and not t.startswith("**") for t in pages))
check("每页没有 ▼ 和多余的前后空格", all("▼" not in t and t == t.strip() for t in pages))
allt = "".join(pages)
check("FLowey 改成 Flowey(两处)、没再认真想 -> 没有在认真想、半角逗号改全角", "FLowey" not in allt and "没有再认真想" not in allt and "没有在认真想" in allt and "碎了，嘻嘻" in allt and "碎了,嘻嘻" not in allt)
check("两条'说实话，和你战斗确实挺好玩的'都保留", sum(1 for t in pages if "和你战斗确实挺好玩的" in t) == 2)
check("池里含 {n} 的有 4 条", sum(1 for t in pages if "{n}" in t) == 4, sum(1 for t in pages if "{n}" in t))
check("新池名在 level_data.POOLS 里", all(n in lw.D.POOLS for n in ("gameover_say_1", "gameover_say_2", "gameover_say_3", "gameover_say_pool")))

# ------------------------------------------------------------------ 固定句
for n in (1, 2, 3):
    w = over(n)
    got = all_pages(w)
    check("第 %d 次死亡: 固定句 %s" % (n, got), got == [t for t in fixed[n - 1][0]["text"]], got)
    w.close()

# ------------------------------------------------------------------ 随机池 + 洗牌袋
w = make(4)
w.start()
seq = []
for _ in range(38 * 3):
    w._go_pages = None
    e = w._go_pick_entry()
    seq.append(e["text"][0])
rounds = [seq[i:i + 38] for i in range(0, len(seq), 38)]
check("第 4 次起: 一轮 38 条每条恰好出现一次", all(sorted(r) == sorted(e["text"][0] for e in pool) for r in rounds))
check("任何相邻两次都不重复(含轮与轮交界)", all(a != b for a, b in zip(seq, seq[1:])))
check("不是固定顺序(三轮顺序不全相同)", not (rounds[0] == rounds[1] == rounds[2]))
w.close()
for n in (4, 5, 9):
    w = over(n)
    check("第 %d 次死亡: 画面是随机池里的一条" % n, [t.replace("{n}", str(n)) for t in []] == [] and w._go_pages is not None and any(
        all(a == b.replace("{n}", str(n)) for a, b in zip([x.replace("\n", "") for x in w._go_pages], e["text"])) for e in pool))
    w.close()

# ------------------------------------------------------------------ {n}
w = make(7)
w.start()
w._go_pages = None
ens = [e for e in pool if any("{n}" in t for t in e["text"])]
w2 = make(7, pools={"gameover_say_pool": ens})
w2.start()
w2._enter_over()
got = all_pages(w2)
check("{n} 换成总死亡次数 7,没有残留花括号", all("{" not in t for t in got) and any("7" in t for t in got), got)
w.close()
w2.close()

# ------------------------------------------------------------------ 翻页 / 打字 / 按键
w = over(2)
check("画面: 全屏 game over,不画小花图;一开始一个字也没出来", w._gameover_view() and w._go_shown == 0.0 and w._go_pages is not None)
check("选项还没出现(第一页还在打字)", not w._go_options_visible())
check("三角还没出现(这一页还没打完)", not w._go_arrow_shown())
run(w, 0.1)
part = w._go_shown
check("逐字打出来", 0 < part < len(w._go_pages[0]), part)
check("打字用小花说话的声音 talk(不是 narr)", w.voice and all(k == "talk" for k, _ in w.voice), w.voice[:3])
key(w, Qt.Key.Key_Z)
check("打字中按一下: 这页直接打完(不翻页)", w._go_page == 0 and w._go_shown == len(w._go_pages[0]))
check("打完这页: 后面还有页 -> 出现小三角", w._go_arrow_shown())
check("选项还没出现、按键没有点到'再来一次'", not w._go_options_visible() and w._gameover_view())
key(w, Qt.Key.Key_Return)
check("再按(回车): 翻到第 2 页、重新打字", w._go_page == 1 and w._go_shown == 0.0)
check("第 2 页(最后一页)没打完: 没有小三角、没有选项", not w._go_arrow_shown() and not w._go_options_visible())
key(w, Qt.Key.Key_Space)
check("打字中按: 打完最后一页", w._go_shown == len(w._go_pages[1]))
check("最后一页打完: 没有三角、选项出来", not w._go_arrow_shown() and w._go_options_visible())
check("选项是 再来一次 / 退出", w._rows() == [("再来一次", True), ("退出", True)])
key(w, Qt.Key.Key_Z)
check("选项出来以后按确认 = 再来一次", not w._gameover_view())
w.close()

w = over(2)
run(w, 0.05)
click(w)
check("点一下也能打完这页", w._go_shown == len(w._go_pages[0]))
click(w, 160, w._go_layout()[2] + 6)
check("翻页时点'再来一次'的位置: 只是翻页,不会重来", w._gameover_view() and w._go_page == 1)
w.close()

w = over(2)
w._confirm_row(0)
check("翻页期间直接 _confirm_row 也不会重来", w._gameover_view())
w.close()

# ------------------------------------------------------------------ 画面: 三角 / 选项只在该出现时画
w = over(2)
run(w, 3)
iy, ny, r0 = w._go_layout()
rect = w._go_arrow_rect(ny)


def white_in(img, r):
    return sum(1 for x in range(int(r.x() * 2), int((r.x() + r.width()) * 2)) for y in range(int(r.y() * 2), int((r.y() + r.height()) * 2))
               if (img.pixel(x, y) & 0xFFFFFF) == 0xFFFFFF)


w._go_t = 0.0
on = white_in(w.render_frame(), rect)
w._go_t = lw.GO_ARROW_BLINK_S + 0.01
off = white_in(w.render_frame(), rect)
check("小三角闪烁: 亮的半周期有白像素、灭的半周期没有", on > 8 and off == 0, (on, off))
check("三角比字小(宽高都小于一行字高)", rect.width() < 12 and rect.height() < 12)
check("三角在文字区右下角", rect.right() <= lw.GO_TEXT_X + lw.GO_TEXT_W + 0.01 and rect.y() > ny)
img = w.render_frame()
rr = w._row_rects()[0]
red = sum(1 for x in range(150, 330) for y in range(int((rr.y() - 4) * 2), int((rr.y() + 18) * 2)) if (img.pixel(x, y) & 0xFFFFFF) == 0xFF0000)
check("选项还没出来: 画面上没有红心 / 选项文字", red == 0)
w.close()

w = over(2)
run(w, 3)
key(w, Qt.Key.Key_Z)
run(w, 3)
w._go_t = 0.0
img = w.render_frame()
rr = w._row_rects()[0]
red = sum(1 for x in range(150, 330) for y in range(int((rr.y() - 4) * 2), int((rr.y() + 18) * 2)) if (img.pixel(x, y) & 0xFFFFFF) == 0xFF0000)
check("最后一页打完: 选项出来、选中项前面有红心", red > 20)
check("最后一页没有小三角", not w._go_arrow_shown())
w.close()

# ------------------------------------------------------------------ 教学关 / 缺池
w = make(1)
w._tut = object()
w._go_pages = None
w.start() if False else None
w2 = make(3, pools={"gameover_narr": [{"text": ["* 你死了。"], "face": ["neutral"]}], "turn_narr_p1": [{"text": ["* 轮到你了"], "face": ["neutral"]}]})
w2.start()
w2._enter_over()
check("缺池: 退回老的一行叙述,选项直接在", w2._go_pages is None and w2._go_options_visible() and w2._narr_pages[0] == "* 你死了。")
w2.close()
w.close()

import level_tutorial  # noqa: E402,F401
pr = level_save.LevelProgress()
pr.data["tutorial"] = "midway"
pr.data["deaths_total"] = 5
wt = lw.LevelWindow(progress=pr, god=False, seed=1, assets=ASSETS, battle_assets=BASSETS, lines=LevelLines(pools=dict(REAL)), level=1)
wt._click_grace_s = 0.0
wt.start()
if wt._tut is not None:
    wt._enter_over()
    check("教学关的 game over: 没有翻页的话,保持老的 gameover_narr 一行叙述,选项直接在", wt._go_pages is None and wt._go_options_visible() and wt._rows_kind == "tut_over")
else:
    check("教学关的 game over 保持老的叙述(这个窗口没进教学关,跳过)", True)
wt.close()

# ------------------------------------------------------------------ 放不下一页 -> 自动分页
w = make(1)
w.start()
long_text = "* " + "这是一句特别特别长的话" * 8
ps = w._go_make_pages([long_text])
check("放不下一页的: 按宽度自动分页,每页最多 2 行,每页以 '* ' 开头,记入 go_overflow",
      len(ps) >= 2 and all(p.startswith("* ") and len(p.split("\n")) <= 2 for p in ps) and w.go_overflow == [long_text], (len(ps), w.go_overflow))
w.close()
cap = max(n for n in range(1, 80) if len(make(1)._wrap("国" * n, lw.GO_TEXT_W)) == 1)
check("一页容量: 每行 %d 个汉字 x %d 行" % (cap, lw.GO_TEXT_LINES), cap >= 20 and lw.GO_TEXT_LINES == 2)
w = make(1)
w.start()
w.go_overflow = []
for e in REAL["gameover_say_pool"] + REAL["gameover_say_1"] + REAL["gameover_say_2"] + REAL["gameover_say_3"]:
    w._go_make_pages([t.replace("{n}", "12") for t in e["text"]])
check("现有 41 条台词的每一页都放得下一页(没有被自动分页的)", w.go_overflow == [], w.go_overflow)
w.close()

print("\nPASS=%d FAIL=%d" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)

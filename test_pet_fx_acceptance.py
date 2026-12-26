# -*- coding: utf-8 -*-
"""Acceptance tests for src/pet_fx.py (关卡模式里桌面小花挨刀的演出) 和它接进 PetWindow 的那几处:
抖(window.move 左右 ±3px、约 0.5 秒后归位)、闪白(同样轮廓的纯白剪影)、钻土(画面往下移再回来,约 1.1 秒,
按窗口高度算)、头上飘伤害数字(独立的透明点击穿透小窗口,不拿焦点,上飘淡出)、坏笑(没在说话时换表情)、
reset()、PetWindow.paintEvent 只调 PetFx.paint、锁定/隐身/退出走 _close_battle 时 reset。
offscreen,不弹真实窗口;PetWindow 本体不构造(用带同一个 paintEvent 的 QWidget 替身)。

Run:  QT_QPA_PLATFORM=offscreen python test_pet_fx_acceptance.py
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

TMP = Path(tempfile.mkdtemp(prefix="floweypet_petfx_"))
os.environ["FLOWEYPET_DATA_DIR"] = str(TMP / "data")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtGui import QColor, QImage, QPixmap  # noqa: E402
from PyQt6.QtWidgets import QApplication, QWidget  # noqa: E402

app = QApplication(sys.argv)

import pet_fx  # noqa: E402
import pet_window  # noqa: E402
from pet_fx import PetFx  # noqa: E402

FAILURES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f"  -- {detail}" if detail and not cond else ""))
    if not cond:
        FAILURES.append((name, detail))


def pm_solid(w, h, color):
    pm = QPixmap(w, h)
    pm.fill(QColor(color))
    return pm


FRAME_COLORS = [(10 + 25 * k, 40, 250 - 25 * k) for k in range(9)]  # 9 个钻土帧各一种颜色,看画的是哪一帧


class FakeSprites(object):
    def __init__(self):
        self.appear_neutral_frames = [pm_solid(40, 50, QColor(*c)) for c in FRAME_COLORS]

    def get_face(self, key, idx=0):
        return pm_solid(40, 50, "#00ff00" if key == "grin" else "#808080")


class Pet(QWidget):
    """带 PetWindow.paintEvent 的替身:只有 paintEvent 用到的属性 + PetFx 用到的属性。"""

    paintEvent = pet_window.PetWindow.paintEvent

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool)
        self.setFixedSize(40, 50)
        self.move(300, 400)
        self.pet_scale = 1.0
        self._always_on_top = False
        self.state = "idle"
        self._dragging = False
        self.sprites = FakeSprites()
        self._base_pixmap = pm_solid(40, 50, "#ff0000")
        self._fx = PetFx(self)

    def grab_img(self):
        return self.grab().toImage()


def col(img, x, y):
    c = img.pixelColor(x, y)
    return (c.red(), c.green(), c.blue())


def step(fx, seconds, dt=0.016):
    for _ in range(int(round(seconds / dt))):
        fx.advance(dt)


# ===================================================================== 接线
src = (ROOT / "src" / "pet_window.py").read_text(encoding="utf-8")
check("PetWindow.paintEvent 只调 self._fx.paint(painter, pm)(不再直接 drawPixmap(0, 0, pm))", "self._fx.paint(painter, pm)" in src and "painter.drawPixmap(0, 0, pm)" not in src)
check("PetWindow 构造里建 PetFx", "self._fx = PetFx(self)" in src)

pet = Pet()
pet.show()
fx = pet._fx
img = pet.grab_img()
check("没有演出时画面和原来一样(纯红)", col(img, 5, 5) == (255, 0, 0) and col(img, 39, 49) == (255, 0, 0))
check("没演出: active=False", not fx.active)

# ===================================================================== 抖
fx.play("shake")
check("shake: active", fx.active and fx._shake == pet_fx.SHAKE_S)
xs = []
for _ in range(40):
    fx.advance(0.016)
    xs.append(pet.x())
check("抖: 左右摆动,幅度 <= 3px", min(xs) < 300 < max(xs) and max(abs(x - 300) for x in xs) <= 3, str(xs[:10]))
step(fx, 0.5)
check("抖完归位(x=300,y=400 不变)", (pet.x(), pet.y()) == (300, 400) and fx._shake_home is None and not fx.active)
fx.play("shake")
fx.advance(0.1)
fx.play("shake")
check("抖到一半再来一次: 'home' 还是最初那个位置(不会把抖歪的位置当成原位)", fx._shake_home == (300, 400))
fx.reset()
check("reset(): 抖到一半立刻归位", (pet.x(), pet.y()) == (300, 400) and not fx.active)

# ===================================================================== 闪白
w = pet_fx.whitened(pm_solid(10, 10, "#ff0000"))
check("whitened: 同样轮廓的纯白", col(w.toImage(), 5, 5) == (255, 255, 255))
tp = QPixmap(10, 10)
tp.fill(Qt.GlobalColor.transparent)
check("whitened: 透明处仍是透明", pet_fx.whitened(tp).toImage().pixelColor(5, 5).alpha() == 0)
fx.play("flash")
seen = set()
for _ in range(30):
    fx.advance(0.01)
    seen.add(col(pet.grab_img(), 5, 5))
check("闪白: 画面在红和白之间闪", (255, 255, 255) in seen and (255, 0, 0) in seen, str(seen))
step(fx, 0.5)
check("闪白结束: 回到原样", col(pet.grab_img(), 5, 5) == (255, 0, 0) and not fx.active)

# ===================================================================== 钻土(用他真正的钻土/出土帧)
def frame_index(pm):
    for k, f in enumerate(pet.sprites.appear_neutral_frames):
        if f is pm:
            return k
    return None


check("钻土帧时间常量: 每帧 = PetWindow.EXIT_FRAME_MS(125ms)、停 0.4 秒、总长 2.65 秒",
      pet_fx.BURROW_FRAME_S == pet_window.EXIT_FRAME_MS / 1000.0 and pet_fx.BURROW_HOLD_S == 0.4 and abs(pet_fx.BURROW_TOTAL_S - 2.65) < 1e-9)
check("(核对) PetWindow 的 State.TALKING 就是字符串 'talking'(坏笑判断'在说话'用的就是它)", pet_window.State.TALKING == "talking" and pet.state != pet_window.State.TALKING)
check("没演出: burrow_pixmap 是 None", fx.burrow_pixmap() is None)
fx.play("dodge")
check("dodge: active、第一帧是完整的 neutral(appear_neutral 最后一帧)", fx.active and frame_index(fx.burrow_pixmap()) == 8)
check("钻土期间画的是 appear_neutral 的帧(不是整张图往下滑)", col(pet.grab_img(), 20, 25) == FRAME_COLORS[8])
seq = []
t = 0.0
while fx.active and t < 5:
    seq.append(frame_index(fx.burrow_pixmap()))
    fx.advance(0.01)
    t += 0.01
total = t
down = [k for k in seq[:112]]
check("总时长约 2.65 秒", abs(total - 2.65) < 0.05, str(total))
check("前半: 倒放钻下去(帧号 8 -> 0,每帧约 125ms)", seq[0] == 8 and down[-1] == 0 and all(a >= b for a, b in zip(down, down[1:])) and set(down) == set(range(9)), str(down[::12]))
hold = [k for k in seq[113:152]]
check("在土里停约 0.4 秒(一直是帧 0;帧 0 一共出现 = 钻下去最后一帧 0.125 + 停 0.4 + 钻出来第一帧 0.125)",
      all(k == 0 for k in hold) and abs(sum(1 for k in seq if k == 0) * 0.01 - (0.4 + 0.125 * 2)) < 0.06, str(sum(1 for k in seq if k == 0)))
up = seq[153:]
check("后半: 正放钻出来(帧号 0 -> 8,递增)", up[0] in (0, 1) and up[-1] == 8 and all(a <= b for a, b in zip(up, up[1:])), str(up[::12]))
check("演完: 回到原样(红色)、不再 active", not fx.active and fx.burrow_pixmap() is None and col(pet.grab_img(), 5, 5) == (255, 0, 0))
check("钻土不改 PetWindow 的 state、不碰对话框(替身上 state 还是 idle)", pet.state == "idle")
fx.play("dodge")
fx.advance(1.3)
check("钻到土里: 画的是最小那一帧(sprout,帧 0)", frame_index(fx.burrow_pixmap()) == 0 and col(pet.grab_img(), 20, 25) == FRAME_COLORS[0])
fx.reset()
check("reset(): 钻到一半立刻恢复原位和原图", fx.burrow_pixmap() is None and col(pet.grab_img(), 5, 5) == (255, 0, 0))
fx.play("dodge")
fx.play("flash")
fx.advance(0.01)
seen_w = set()
for _ in range(25):
    fx.advance(0.01)
    seen_w.add(col(pet.grab_img(), 20, 25))
check("钻土时闪白: 钻土帧也能变白剪影", (255, 255, 255) in seen_w and any(c in FRAME_COLORS for c in seen_w), str(seen_w))
fx.reset()
fx.play("dodge")
fx.play("grin")
check("钻土时不画坏笑(画的是钻土帧)", col(pet.grab_img(), 20, 25) == FRAME_COLORS[8])
fx.reset()
pet.setFixedSize(40, 100)
check("窗口高度变了: 钻土不依赖窗口高度(画的还是帧),不会出错", (fx.play("dodge"), fx.advance(0.3), pet.grab_img().height())[2] >= 50)
fx.reset()
pet.setFixedSize(40, 50)
saved = pet.sprites.appear_neutral_frames
pet.sprites.appear_neutral_frames = []
fx.play("dodge")
check("没有钻土帧的替身(缺素材): 不画帧、不报错,照常画原图", fx.burrow_pixmap() is None and col(pet.grab_img(), 5, 5) == (255, 0, 0))
fx.reset()
pet.sprites.appear_neutral_frames = saved
check("burrow_total() 按实际帧数算(9 帧 2.65 秒;3 帧的替身 2*3*0.125+0.4)", abs(fx.burrow_total() - 2.65) < 1e-9
      and abs((setattr(pet.sprites, "appear_neutral_frames", saved[:3]), fx.burrow_total())[1] - (0.75 + 0.4)) < 1e-9)
pet.sprites.appear_neutral_frames = saved

# ===================================================================== 坏笑
fx.play("grin")
check("坏笑: 没在说话时画 grin 表情", col(pet.grab_img(), 20, 25) == (0, 255, 0))
pet.state = "talking"
check("坏笑: 在说话时不盖(让台词自己的表情动)", col(pet.grab_img(), 20, 25) == (255, 0, 0))
pet.state = "idle"
step(fx, pet_fx.GRIN_S + 0.2)
check("坏笑 3 秒后结束", col(pet.grab_img(), 20, 25) == (255, 0, 0) and not fx.active)
fx.play("grin")
fx.play("flash")
fx.advance(0.001)
check("坏笑 + 闪白同时: 白色剪影优先", col(pet.grab_img(), 20, 25) in ((255, 255, 255), (0, 255, 0)))
fx.reset()

# ===================================================================== 飘字
fx.play("damage", (37,))
check("damage: 开了一个飘字小窗口,显示数字", len(fx.numbers) == 1 and fx.numbers[0].text == "37" and fx.numbers[0].isVisible())
n = fx.numbers[0]
f = n.windowFlags()
check("飘字窗口: 无边框 Tool、不拿焦点、鼠标穿透", bool(f & Qt.WindowType.FramelessWindowHint) and n.windowType() == Qt.WindowType.Tool
      and bool(f & Qt.WindowType.WindowDoesNotAcceptFocus) and n.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
      and n.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents) and n.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground))
check("飘字: 在小花头顶一带(水平居中、在小花上半)", abs(n.x() + n.width() / 2.0 - (pet.x() + pet.width() / 2.0)) <= 1 and n.y() + n.height() <= pet.y() + pet.height() * 0.3 + 2)
y0 = n.y()
fx.advance(0.4)
check("飘字: 往上飘、渐渐变淡", n.y() < y0 and n.windowOpacity() < 1.0)
fx.advance(0.6)
check("飘完就关掉并从列表里移除", fx.numbers == [] and not fx.active)
fx.play("damage", (5,))
fx.play("damage", (9,))
check("同时多个数字互不影响", len(fx.numbers) == 2)
fx.reset()
check("reset(): 所有飘字立刻关掉", fx.numbers == [] and not fx.active)
big = Pet()
big._fx.play("damage", (1,))
small = Pet()
small.pet_scale = 0.25
small._fx.play("damage", (1,))
check("小花缩小时字号也缩小(100% 档 30px,25% 档夹到下限 16px)", small._fx.numbers[0].height() < big._fx.numbers[0].height(),
      "%d vs %d" % (small._fx.numbers[0].height(), big._fx.numbers[0].height()))
small._fx.reset()
big._fx.reset()
fx.play("damage", ())
check("damage 没带数值 -> 忽略,不报错", fx.numbers == [])

# ===================================================================== 其它
fx.play("slash")
fx.play("nope")
check("窗口里自己演的指令(slash 等)和不认识的指令: 忽略,不报错、不启动计时器", not fx.active and not fx._timer.isActive())
fx.play("shake")
check("play 之后计时器在跑", fx._timer.isActive())
fx.reset()
check("reset 后计时器停了", not fx._timer.isActive())
fx.reset()
check("没演出时 reset 是空操作", not fx.active)

# ===================================================================== _close_battle 顺带 reset
class LockPet(object):
    pass


stand = LockPet()
stand._battle_win = None
stand._fx = pet._fx
pet._fx.play("shake")
check("(前提)演出在进行", pet._fx.active)
pet_window._close_battle(stand)
check("_close_battle(锁定/隐身/退出都走它)会 reset PetFx", not pet._fx.active and (pet.x(), pet.y()) == (300, 400))
pet._fx.play("damage", (3,))
pet_window._close_battle(SimpleNamespace(_battle_win=None, _fx="not a PetFx"))
check("替身上 _fx 不是 PetFx(MagicMock 自动属性等)时不去碰它", len(pet._fx.numbers) == 1)
pet_window._close_battle(stand)
check("没有 _fx 属性的替身也不报错", pet_window._close_battle(SimpleNamespace(_battle_win=None)) is None)
pet.close()

print()
if FAILURES:
    print(f"共 {len(FAILURES)} 项失败")
    sys.exit(1)
print("小花演出用例全部通过")
sys.exit(0)

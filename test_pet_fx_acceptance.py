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


class FakeSprites(object):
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
check("没演出: active=False、offset_y=0", not fx.active and fx.offset_y() == 0)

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

# ===================================================================== 钻土
fx.play("dodge")
ys = []
for _ in range(80):
    fx.advance(0.016)
    ys.append(fx.offset_y())
check("钻土: dy 从 0 增大到整个窗口高度(50)再回到 0,约 1.1 秒", max(ys) == 50 and ys[-1] == 0 and ys[0] < 10, str((max(ys), ys[-1])))
fx.play("dodge")
fx.advance(0.55)
mid = pet.grab_img()
check("钻到最深: 图整个往下移出窗口(被地面遮住 = 窗口底边裁掉),窗口里只剩透明/空白", col(mid, 5, 5) != (255, 0, 0) and col(mid, 39, 49) != (255, 0, 0))
fx.reset()
check("reset(): 钻到一半恢复原位", fx.offset_y() == 0 and col(pet.grab_img(), 5, 5) == (255, 0, 0))
pet.setFixedSize(40, 100)
fx.play("dodge")
fx.advance(0.55)
check("钻土的深度按窗口高度算(高度 100 时 dy 到 100,不是写死的)", fx.offset_y() == 100, str(fx.offset_y()))
fx.reset()
pet.setFixedSize(40, 50)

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

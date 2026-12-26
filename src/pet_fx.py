# -*- coding: utf-8 -*-
"""关卡模式里桌面小花的演出:抖、闪白、钻土、头上飘伤害数字、坏笑。

抖 = 整个小花窗口左右 ±3px 约半秒后归位;闪白 / 钻土 / 坏笑只改怎么画(PetWindow.paintEvent
调 paint()),不动小花自己的表情和动画状态;伤害数字是一个独立的透明、点击穿透、不拿焦点的小窗口。
reset() 把一切恢复原样(关窗、锁定、隐身、退出时调)。
"""
import math

from PyQt6.QtCore import QElapsedTimer, QObject, Qt, QTimer
from PyQt6.QtGui import QColor, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QWidget

from error_log import log_exception
from fonts import pixel_font
from win_zorder import set_click_through

TICK_MS = 16
SHAKE_S = 0.5
SHAKE_PX = 3
FLASH_S = 0.3
FLASH_BLINK_S = 0.05
# 钻土: 用小花真正的钻土/出土帧(appear_neutral 那组,PetWindow._start_burrow_animation 倒放、_start_emerge 正放,
# 每帧 EXIT_FRAME_MS = 125ms):倒放钻下去 -> 在土里停 BURROW_HOLD_S -> 正放钻出来。帧数 9(不是写死的:按
# sprites.appear_neutral_frames 实际有几帧算,BURROW_FRAMES 只用来给没有 sprites 的调用方估总时长)。
BURROW_FRAME_S = 0.125  # = pet_window.EXIT_FRAME_MS / 1000(有测试核对)
BURROW_FRAMES = 9
BURROW_HOLD_S = 0.4
BURROW_TOTAL_S = 2 * BURROW_FRAMES * BURROW_FRAME_S + BURROW_HOLD_S  # 2.65 秒
GRIN_S = 3.0
GRIN_FACE = "grin"
NUMBER_S = 0.9
NUMBER_RISE_PX = 40
NUMBER_FONT_PX = 30  # 100% 大小时的字号,按小花大小缩放
NUMBER_MIN_FONT_PX = 16


def burrow_frame_index(t, n):
    """钻土进行到第 t 秒(n 个帧)时该画 appear_neutral 的哪一帧:倒放钻下去 -> 停在土里(帧 0)-> 正放钻出来;
    t 超过总长返回 None。PetFx 和关卡预览窗口共用。"""
    down = n * BURROW_FRAME_S
    if t < 0 or t >= 2 * down + BURROW_HOLD_S:
        return None
    if t < down:
        return n - 1 - min(n - 1, int(t / BURROW_FRAME_S))
    if t < down + BURROW_HOLD_S:
        return 0
    return min(n - 1, int((t - down - BURROW_HOLD_S) / BURROW_FRAME_S))


def whitened(pm):
    """同样轮廓的纯白剪影。"""
    out = QPixmap(pm.size())
    out.setDevicePixelRatio(pm.devicePixelRatio())
    out.fill(Qt.GlobalColor.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, pm)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(out.rect(), QColor("#ffffff"))
    p.end()
    return out


ALPHA_MIN = 16  # 算"真正有颜色的像素"用的 alpha 下限(抗锯齿的一圈淡边不算)


def body_center_x(pm):
    """小花身体的水平中心: 这一帧图里非透明像素(alpha >= ALPHA_MIN)的最左和最右列的中点,单位 = 图的像素(浮点)。
    不用窗口矩形的中心(窗口里留了放气泡 / 表情的空位,会偏)。整张图全透明时退回图宽的一半。"""
    from PyQt6.QtGui import QImage

    img = pm.toImage().convertToFormat(QImage.Format.Format_Alpha8)
    w, h = img.width(), img.height()
    if w <= 0 or h <= 0:
        return 0.0
    ptr = img.constBits()
    ptr.setsize(img.sizeInBytes())
    data = bytes(ptr)
    bpl = img.bytesPerLine()
    lo, hi = w, -1
    for y in range(h):
        row = data[y * bpl:y * bpl + w]
        a = next((i for i, v in enumerate(row) if v >= ALPHA_MIN), None)
        if a is None:
            continue
        b = w - 1 - next(i for i, v in enumerate(reversed(row)) if v >= ALPHA_MIN)
        lo, hi = min(lo, a), max(hi, b)
    if hi < 0:
        return w / 2.0
    return (lo + hi + 1) / 2.0  # 像素 lo..hi 都有颜色: 中点在 lo 的左边缘和 hi 的右边缘之间


class DamageNumber(QWidget):
    """往上飘、淡出的红色数字。点击穿透、不抢焦点。"""

    def __init__(self, text, font_px, pinned=True):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
        if pinned:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.text = str(text)
        self.elapsed = 0.0
        self._font = pixel_font(font_px)
        fm = QFontMetrics(self._font)
        self.setFixedSize(fm.horizontalAdvance(self.text) + 8, fm.height() + 8)
        self._origin = (0, 0)

    def place(self, center_x, bottom_y):
        self._origin = (int(center_x - self.width() / 2), int(bottom_y - self.height()))
        self.move(*self._origin)

    def advance(self, dt):
        """返回 False = 飘完了。"""
        self.elapsed += dt
        k = min(1.0, self.elapsed / NUMBER_S)
        self.move(self._origin[0], int(self._origin[1] - NUMBER_RISE_PX * k))
        self.setWindowOpacity(1.0 - k * k)
        return self.elapsed < NUMBER_S

    def showEvent(self, event):
        super().showEvent(event)
        set_click_through(self, True)

    def paintEvent(self, event):
        p = QPainter(self)
        path = QPainterPath()
        fm = QFontMetrics(self._font)
        path.addText(4, 4 + fm.ascent(), self._font, self.text)
        p.strokePath(path, QPen(QColor("#000000"), 4))
        p.fillPath(path, QColor("#ff3030"))
        p.end()


class PetFx(QObject):
    def __init__(self, pet):
        super().__init__()
        self._pet = pet
        self._timer = QTimer(self)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._on_tick)
        self._clock = QElapsedTimer()
        self._shake = 0.0
        self._shake_home = None  # 抖之前小花在哪
        self._flash = 0.0
        self._burrow = None  # 已经过了几秒;None = 没在钻
        self._grin = 0.0
        self.numbers = []

    # --- 状态(测试/画面用) ---
    @property
    def active(self):
        return bool(self._shake > 0 or self._flash > 0 or self._burrow is not None or self._grin > 0 or self.numbers)

    def _burrow_frames(self):
        sprites = getattr(self._pet, "sprites", None)
        frames = getattr(sprites, "appear_neutral_frames", None)
        return frames if frames else None

    def burrow_total(self):
        """这次钻土要演多久(秒):按帧数算。"""
        frames = self._burrow_frames()
        n = len(frames) if frames else BURROW_FRAMES
        return 2 * n * BURROW_FRAME_S + BURROW_HOLD_S

    def burrow_pixmap(self):
        """钻土期间此刻该画的那一帧(appear_neutral 的帧):倒放钻下去 -> 停在土里 -> 正放钻出来。没在钻 / 没有帧 -> None。"""
        if self._burrow is None:
            return None
        frames = self._burrow_frames()
        if not frames:
            return None
        idx = burrow_frame_index(self._burrow, len(frames))
        return frames[idx] if idx is not None else None

    @property
    def flashing(self):
        return self._flash > 0 and int(self._flash / FLASH_BLINK_S) % 2 == 0

    @property
    def grinning(self):
        return self._grin > 0

    # --- 指令 ---
    def play(self, name, args=()):
        """LevelWindow 的 fx 信号。认不得的指令(窗口里自己演的那些)忽略。"""
        try:
            if name == "shake":
                if self._shake_home is None:
                    self._shake_home = (self._pet.x(), self._pet.y())
                self._shake = SHAKE_S
            elif name == "flash":
                self._flash = FLASH_S
            elif name == "dodge":
                self._burrow = 0.0
            elif name == "grin":
                self._grin = GRIN_S
            elif name == "damage" and args:
                self._spawn_number(args[0])
            else:
                return
        except Exception:  # noqa: BLE001 - 演出出错不能把小花带崩
            log_exception("pet_fx: " + str(name))
            return
        if not self._timer.isActive():
            self._clock.start()
            self._timer.start()
        self._pet.update()

    def _spawn_number(self, value):
        pet = self._pet
        px = max(NUMBER_MIN_FONT_PX, int(round(NUMBER_FONT_PX * pet.pet_scale)))
        number = DamageNumber(value, px, bool(getattr(pet, "_always_on_top", True)))
        number.place(pet.x() + pet.width() / 2.0, pet.y() + pet.height() * 0.2)
        number.show()
        self.numbers.append(number)

    # --- 推进 ---
    def _on_tick(self):
        dt = self._clock.restart() / 1000.0
        self.advance(dt)

    def advance(self, dt):
        if self._shake > 0:
            self._shake = max(0.0, self._shake - dt)
            x, y = self._shake_home
            if self._shake > 0:
                x += int(round(SHAKE_PX * math.sin(self._shake * 70)))
            self._pet.move(x, y)
            if self._shake <= 0:
                self._shake_home = None
        self._flash = max(0.0, self._flash - dt)
        self._grin = max(0.0, self._grin - dt)
        if self._burrow is not None:
            self._burrow += dt
            if self._burrow >= self.burrow_total():
                self._burrow = None
        alive = []
        for n in self.numbers:
            if n.advance(dt):
                alive.append(n)
            else:
                self._drop(n)
        self.numbers = alive
        if not self.active:
            self._timer.stop()
        self._pet.update()

    @staticmethod
    def _drop(number):
        number.close()
        number.deleteLater()

    def reset(self):
        """全部停掉、归位。"""
        if not self.active and self._shake_home is None:
            return
        self._timer.stop()
        if self._shake_home is not None:
            self._pet.move(*self._shake_home)
            self._shake_home = None
        self._shake = self._flash = self._grin = 0.0
        self._burrow = None
        for n in self.numbers:
            self._drop(n)
        self.numbers = []
        self._pet.update()

    # --- 画 ---
    def paint(self, painter, pm):
        """代替 painter.drawPixmap(0, 0, pm)。"""
        # 坏笑只在他没在说话时盖上去(说话时让台词自己的表情动)
        if self.grinning and getattr(self._pet, "state", None) != "talking":
            try:
                pm = self._pet.sprites.get_face(GRIN_FACE, 0)
            except Exception:  # noqa: BLE001
                log_exception("pet_fx: grin face")
        if self.flashing:
            pm = whitened(pm)
        burrow = self.burrow_pixmap()
        if burrow is not None:  # 钻土: 直接画他真正的钻土/出土帧(不改 PetWindow 的 state、不停对话框)
            pm = whitened(burrow) if self.flashing else burrow
        painter.drawPixmap(0, 0, pm)

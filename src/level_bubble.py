# -*- coding: utf-8 -*-
"""关卡模式战斗中小花说话用的白色对话气泡(原版战斗那种):白底、黑边、黑字、带一个指向小花的小尖角。

形状: 圆角矩形 + 在朝着小花那一侧的竖直正中伸出一个小尖角,和 assets/level/bubble/ 里的原版素材
(spr_blconsm / spr_blconwd ... 一个圆角白框 + 侧面正中一个尖角)是同一个样子:圆角半径约 14 个素材像素、
尖角长约 12、根部约 11 高。素材是固定大小的位图(105x108、210x216 ...),装不下长短不一的句子,所以这里照它们的样子
用代码画(QPainterPath),大小跟着文字走;按小花的大小档(pet_scale)缩放,和黑色对话框一样。

LevelBubble 是 DialogueBox 的子类:打字速度、分页、一段说完停多久、段落之间换表情、"说完了"(finished 信号)、
所有延时(都走 _later,start/stop_immediately 之后过期的回调不会触发)全部沿用,只换外观和摆法。
只有关卡模式战斗中的台词用它;关窗以后的 after_* 和平时的话还是黑框 DialogueBox。
paint_bubble() 也给预览窗口(没有真小花)里画气泡用。
"""
from PyQt6.QtCore import QPointF, QRect, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

from dialogue_box import MAX_LINES_PER_PAGE, DialogueBox
from undertale_ui import clamp_rect_to_screen, screen_available_rect

BUBBLE_WIDTH_MULTIPLIER = 1.8  # 气泡正文宽 = 小花宽 x 它(黑框是 2.75 倍,侧边放要窄一点)
GAP_BESIDE_PET = 6
RADIUS_UNITS = 14.0  # 圆角半径(素材像素)
TAIL_LEN_UNITS = 12.0
TAIL_BASE_UNITS = 11.0
PAD_UNITS = 11.0
BORDER_UNITS = 1.5
HEAD_FRACTION = 0.3  # 尖角对着小花头部(从头顶往下这么多)


def bubble_path(body, tail_side, unit):
    """圆角矩形 body(QRectF)+ 朝 tail_side("left"/"right")伸出的尖角,合成一条路径。"""
    r = min(RADIUS_UNITS * unit, body.height() / 2.0, body.width() / 2.0)
    path = QPainterPath()
    path.addRoundedRect(body, r, r)
    cy = body.center().y()
    half = TAIL_BASE_UNITS * unit / 2.0
    ln = TAIL_LEN_UNITS * unit
    if tail_side == "left":
        pts = [QPointF(body.left() + 1, cy - half), QPointF(body.left() - ln, cy), QPointF(body.left() + 1, cy + half)]
    else:
        pts = [QPointF(body.right() - 1, cy - half), QPointF(body.right() + ln, cy), QPointF(body.right() - 1, cy + half)]
    tail = QPainterPath()
    tail.addPolygon(QPolygonF(pts + [pts[0]]))
    return path.united(tail)


def paint_bubble(painter, body, tail_side, unit):
    """画白底黑边的气泡(物理像素坐标)。body 是圆角矩形主体(不含尖角)。"""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    path = bubble_path(body, tail_side, unit)
    painter.setPen(QPen(QColor("#000000"), max(2.0, BORDER_UNITS * unit)))
    painter.setBrush(QColor("#ffffff"))
    painter.drawPath(path)
    painter.restore()


# 变脸以后的表情(撕破脸之后的那一组): 说话换另一种声音(snd_floweytalk2)。别的表情(neutral / smile / wink / calm / frown / smirk /
# grin / serious / worry ...)用平时的声音(snd_floweytalk1)。按 dialogues_levels.json 里实际出现的表情分的组。
EVIL_VOICE_FACES = frozenset({"evil", "creepy", "maniac", "really_angry", "angry", "gritted_teeth", "sneaky_grin"})


def voice_kind(face, text):
    """这一句话打字时用哪种声音: * 开头的叙述句 -> "narr";变脸以后的表情 -> "evil";其它 -> "talk"。"""
    if (text or "").lstrip().startswith("*"):
        return "narr"
    return "evil" if face in EVIL_VOICE_FACES else "talk"


class LevelBubble(DialogueBox):
    def __init__(self, *args, **kwargs):
        self._tail_side = "left"  # 尖角在气泡的哪一侧(朝着小花):气泡在小花右边 -> "left"
        self._cur_face = "neutral"  # 此刻说话用的表情(段开头 / 段里换表情时更新),决定打字声
        super().__init__(*args, **kwargs)

    def start(self, segments, on_segment_face, *args, **kwargs):
        def track(face):
            self._cur_face = face
            if on_segment_face:
                on_segment_face(face)

        super().start(segments, track, *args, **kwargs)

    def _type_sound(self, ch):
        """小花说话: 每打出一个字响一下(空格和标点不响、太快限流都在 audio 里);变脸的段也照样出声(不像平时的黑框那样静音)。"""
        try:
            text = self._segments[self._seg_idx].get("text", "")
        except (AttributeError, IndexError, TypeError):
            text = ""
        play = getattr(self.audio, "play_level_voice", None)
        if play is not None:
            play(voice_kind(self._cur_face, text), ch)

    # --------------------------------------------------------------- sizing
    def reconfigure(self, pet_width_px, font_scale, pet_scale=1.0, min_font_px=None):
        super().reconfigure(pet_width_px, font_scale, pet_scale, min_font_px)
        self._unit = max(1.0, 2.0 * pet_scale)
        self._tail_len = int(round(TAIL_LEN_UNITS * self._unit))
        self._padding = max(8, int(round(PAD_UNITS * self._unit)))
        self._border_width = max(2, int(round(BORDER_UNITS * self._unit)))
        self.box_width = int(round(pet_width_px * BUBBLE_WIDTH_MULTIPLIER))  # 正文宽;_wrap 按它排版
        self.box_height = self._padding * 2 + self._line_h * MAX_LINES_PER_PAGE
        self.setFixedSize(self.box_width + self._tail_len, self.box_height)

    @property
    def tail_side(self):
        return self._tail_side

    def set_tail_side(self, side):
        if side in ("left", "right") and side != self._tail_side:
            self._tail_side = side
            self.update()

    def body_rect(self):
        """气泡主体(不含尖角)在窗口里的矩形。"""
        x0 = self._tail_len if self._tail_side == "left" else 0
        return QRectF(x0, 0, self.box_width, self.box_height)

    # ---------------------------------------------------------------- paint
    def paintEvent(self, event):
        painter = QPainter(self)
        body = self.body_rect()
        bw = max(2.0, float(self._border_width))
        paint_bubble(painter, body.adjusted(bw / 2.0, bw / 2.0, -bw / 2.0, -bw / 2.0), self._tail_side, self._unit)
        painter.setFont(self.font)
        painter.setPen(QColor("#000000"))
        shown = self._full_page_text[: self._revealed]
        y = self._padding
        for line in shown.split("\n"):
            painter.drawText(int(body.x()) + self._padding, y + self._metrics.ascent(), line)
            y += self._line_h
        painter.end()

    # ------------------------------------------------------------ placement
    def place_beside(self, pet_rect, avoid=(), margin=None):
        """摆在小花旁边(左边或右边,哪边有地方放哪边),尖角对着小花的头;不挡小花、也不挡 avoid 里的矩形(关卡窗口)。
        返回选中的那一侧("left" = 气泡在小花右边、尖角朝左)。"""
        margin = self._screen_margin if margin is None else margin
        bw, bh = self.width(), self.height()
        screen = screen_available_rect(pet_rect.x(), pet_rect.y(), pet_rect.width(), pet_rect.height())
        head_y = pet_rect.y() + pet_rect.height() * HEAD_FRACTION
        y = int(round(head_y - bh / 2.0))
        right = QRect(pet_rect.right() + 1 + GAP_BESIDE_PET, y, bw, bh)
        left = QRect(pet_rect.left() - GAP_BESIDE_PET - bw, y, bw, bh)
        pet_on_right = pet_rect.center().x() > screen.center().x()
        order = [("right", left), ("left", right)] if pet_on_right else [("left", right), ("right", left)]
        inner = screen.adjusted(margin, margin, -margin, -margin)
        chosen = None
        for tail, rect in order:
            clamped = clamp_rect_to_screen(rect, screen, margin)
            if clamped.x() == rect.x() and not any(clamped.intersects(a) for a in avoid) and not clamped.intersects(pet_rect):
                chosen = (tail, clamped)
                break
        if chosen is None:  # 两边都放不下(屏幕太窄):退而求其次,选不挡小花、不挡 avoid 的,最后才只求在屏内
            for tail, rect in order:
                clamped = clamp_rect_to_screen(rect, screen, margin)
                if not clamped.intersects(pet_rect) and not any(clamped.intersects(a) for a in avoid):
                    chosen = (tail, clamped)
                    break
        if chosen is None:
            tail, rect = order[0]
            chosen = (tail, clamp_rect_to_screen(rect, screen, margin))
        self.set_tail_side(chosen[0])
        self.move(chosen[1].x(), chosen[1].y())
        return chosen[0]

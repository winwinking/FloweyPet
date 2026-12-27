# -*- coding: utf-8 -*-
"""关卡模式战斗中小花说话用的白色对话气泡(原版战斗那种):白底、黑边、黑字、带一个指向小花的小尖角。

形状: 圆角矩形 + 在朝着小花那一侧的竖直正中伸出一个小尖角,和 assets/level/bubble/ 里的原版素材
(spr_blconsm / spr_blconwd ... 一个圆角白框 + 侧面正中一个尖角)是同一个样子:圆角半径约 14 个素材像素、
尖角长约 12、根部约 11 高。素材是固定大小的位图(105x108、210x216 ...),装不下长短不一的句子,所以这里照它们的样子
用代码画(QPainterPath),大小跟着文字走;按小花的大小档(pet_scale)缩放,和黑色对话框一样。

这里只剩画气泡的 paint_bubble()(预览窗口里小花说话画白气泡用)和 voice_kind()(这一句用哪种说话声)。
(3.6.0 发布前清理: 桌面上的 LevelBubble 气泡窗口和 PetWindow 里创建它的地方已删。)
"""
from PyQt6.QtCore import QPointF
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF


RADIUS_UNITS = 14.0  # 圆角半径(素材像素)
TAIL_LEN_UNITS = 12.0
TAIL_BASE_UNITS = 11.0
BORDER_UNITS = 1.5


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

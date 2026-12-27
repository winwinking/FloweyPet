# -*- coding: utf-8 -*-
"""桌面小花 / 关卡预览窗口共用的几个小工具: 钻土帧的节奏(burrow_frame_index)、白色剪影(whitened)、身体水平中心(body_center_x)。
(3.6.0 发布前清理: 原来在这里的 PetFx(桌面小花挨刀的抖 / 闪白 / 钻土 / 飘字 / 坏笑演出,吃 LevelWindow 的 fx 信号)和 DamageNumber
没有任何地方再调用它,已删;关卡窗口自己在预览里演这些。)
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPainter, QPixmap

# 钻土: 用小花真正的钻土/出土帧(appear_neutral 那组,PetWindow._start_burrow_animation 倒放、_start_emerge 正放,
# 每帧 EXIT_FRAME_MS = 125ms):倒放钻下去 -> 在土里停 BURROW_HOLD_S -> 正放钻出来。帧数 9。
BURROW_FRAME_S = 0.125  # = pet_window.EXIT_FRAME_MS / 1000(有测试核对)
BURROW_FRAMES = 9
BURROW_HOLD_S = 0.4
BURROW_TOTAL_S = 2 * BURROW_FRAMES * BURROW_FRAME_S + BURROW_HOLD_S  # 2.65 秒


def burrow_frame_index(t, n):
    """钻土进行到第 t 秒(n 个帧)时该画 appear_neutral 的哪一帧:倒放钻下去 -> 停在土里(帧 0)-> 正放钻出来;
    t 超过总长返回 None。关卡预览窗口用。"""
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

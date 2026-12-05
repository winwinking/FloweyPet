# -*- coding: utf-8 -*-
"""战斗素材加载:红心、蓝心、碎心、碎片、颗粒(白色原图 + 蓝/橙/绿染色版)。

所有图都以 1x 原图保存(ARGB32_Premultiplied),放大交给 BattleWindow 里
QPainter 的整数倍 scale(最近邻)——这样颗粒旋转时也只采样一次,不会糊边。
不依赖 PetWindow / SpriteBank。
"""
from PyQt6.QtGui import QColor, QImage, QPainter

import battle_rules
from paths import BATTLE_ASSETS_DIR

FORMAT = QImage.Format.Format_ARGB32_Premultiplied


def load_image(path):
    img = QImage(str(path))
    if img.isNull():
        raise FileNotFoundError("战斗素材缺失或损坏: %s" % (path,))
    return img.convertToFormat(FORMAT)


def tint(image, color):
    """把图里所有不透明像素染成 color,保留原来的透明度(SourceIn)。"""
    out = QImage(image.size(), FORMAT)
    out.fill(0)
    p = QPainter(out)
    p.drawImage(0, 0, image)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
    p.fillRect(out.rect(), QColor(color))
    p.end()
    return out


class BattleAssets(object):
    SHARD_COUNT = 4

    def __init__(self, base_dir=None):
        d = base_dir if base_dir is not None else BATTLE_ASSETS_DIR
        self.heart = load_image(d / "soul" / "heart.png")  # 红心 16x16
        self.heart_blue = load_image(d / "soul" / "normal_soul" / "heart_blue.png")  # 蓝心 16x16
        self.heart_broken = load_image(d / "soul" / "heart_broken.png")  # 20x16
        self.shards = [load_image(d / "soul" / ("shard_%d.png" % i)) for i in range(self.SHARD_COUNT)]  # 10x10
        pellet = load_image(d / "pellet.png")  # 12x12 白色
        self.pellets = {}
        for name, hex_color in battle_rules.COLORS.items():
            self.pellets[name] = pellet if name == "white" else tint(pellet, hex_color)

    def pellet(self, color):
        return self.pellets.get(color) or self.pellets["white"]

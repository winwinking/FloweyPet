# -*- coding: utf-8 -*-
"""关卡模式(回合制)的界面素材:四个按钮(普通/选中/broken/broken_selected)、攻击条 + 光标、
刀光、MISS、MERCY 碎裂的 11 个碎片。全部以 1x 原图(ARGB32_Premultiplied)保存,
LevelWindow 在 resetTransform 之后按"物理像素 1x"画(这些素材是按 640 物理像素宽的原版画面做的,
scale=2 时画布正好 640 宽)。红心/颗粒复用 battle_assets.BattleAssets。

MERCY 没有 broken 文件。btn_mercy_shatter_0~10 不是"一帧一帧的碎裂动画",而是 11 个碎片
(X、M、E、R、C、Y 和边框的几段,每片都已经摆在按钮原来的位置上)。把 11 片按原位叠在一起,
就是一个"裂了但还在原位、读得出 ME:RCY"的按钮——这就是 broken 图(运行时合成,不新增图片文件);
broken_selected 是同一张图把橙色(btn_mercy 的颜色)换成 btn_mercy_selected 的选中色(黄色)。
不依赖 PetWindow / SpriteBank。
"""
from PyQt6.QtGui import QColor, QImage, QPainter

from battle_assets import FORMAT, load_image
from paths import BATTLE_ASSETS_DIR, LEVEL_ASSETS_DIR

BTN_W = 110
BTN_H = 42
BUTTON_NAMES = ("fight", "act", "item", "mercy")
SHATTER_COUNT = 11
SLASH_COUNT = 6
SHATTER_COLOR = (255, 127, 39)  # 碎片/btn_mercy 的橙色


def recolor(image, src_rgb, dst_rgb):
    """把 image 里 RGB 恰好等于 src_rgb 的不透明像素换成 dst_rgb(保留透明度)。"""
    out = image.convertToFormat(QImage.Format.Format_ARGB32)
    s = QColor(*src_rgb).rgb() & 0xFFFFFF
    d = QColor(*dst_rgb).rgb() & 0xFFFFFF
    for y in range(out.height()):
        for x in range(out.width()):
            px = out.pixel(x, y)
            if (px >> 24) & 0xFF and (px & 0xFFFFFF) == s:
                out.setPixel(x, y, (px & 0xFF000000) | d)
    return out.convertToFormat(FORMAT)


def compose_shards(shards):
    """把碎片按原位叠成一张 110x42 的图。"""
    out = QImage(BTN_W, BTN_H, FORMAT)
    out.fill(0)
    p = QPainter(out)
    for s in shards:
        p.drawImage(0, 0, s)
    p.end()
    return out


class LevelAssets(object):
    def __init__(self, base_dir=None):
        d = base_dir if base_dir is not None else BATTLE_ASSETS_DIR
        b = d / "buttons"
        self.buttons = {}  # 名字 -> {"normal","selected","broken","broken_selected"}(图是 QImage;mercy 的 broken 是合成的)
        for n in ("fight", "act", "item"):
            self.buttons[n] = {
                "normal": load_image(b / ("btn_%s.png" % n)),
                "selected": load_image(b / ("btn_%s_selected.png" % n)),
                "broken": load_image(b / ("btn_%s_broken.png" % n)),
                "broken_selected": load_image(b / ("btn_%s_broken_selected.png" % n)),
            }
        self.mercy_shards = [load_image(b / ("btn_mercy_shatter_%d.png" % i)) for i in range(SHATTER_COUNT)]
        mercy_selected = load_image(b / "btn_mercy_selected.png")
        broken = compose_shards(self.mercy_shards)
        sel_rgb = self._border_rgb(mercy_selected)
        self.buttons["mercy"] = {
            "normal": load_image(b / "btn_mercy.png"),
            "selected": mercy_selected,
            "broken": broken,
            "broken_selected": recolor(broken, SHATTER_COLOR, sel_rgb),
        }
        t = d / "target"
        self.target = load_image(t / "target.png")  # 562x128
        self.cursors = [load_image(t / "cursor_0.png"), load_image(t / "cursor_1.png")]  # 14x128:0 普通、1 闪烁(暴击区)
        self.slashes = [load_image(d / "slash" / ("slash_%d.png" % i)) for i in range(SLASH_COUNT)]  # 26x110
        self.miss = load_image(d / "miss.png")  # 124x38
        self.gameover = load_image(LEVEL_ASSETS_DIR / "gameover.png")  # 原版 GAME OVER 大字 640x240(窗口正好 640 物理像素宽,1x 画)

    @staticmethod
    def _border_rgb(image):
        """选中色:取选中图左上角边框那个像素的 RGB。"""
        px = image.pixel(0, 0)
        return ((px >> 16) & 0xFF, (px >> 8) & 0xFF, px & 0xFF)

    def button(self, name, selected=False, broken=False):
        key = ("broken_" if broken else "") + ("selected" if selected else "normal")
        if broken and not selected:
            key = "broken"
        return self.buttons[name][key]

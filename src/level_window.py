# -*- coding: utf-8 -*-
"""关卡模式(回合制"时间线")窗口:绘制 + 输入 + 流程。规则全在 level_rules.py(LevelState),
弹幕全在 battle_rules.py(每一波一个新的 Battle + ScriptedDirector),这里不复制任何规则,
只把键鼠翻译成对 LevelState 的调用、把 Outcome / WavePlan 播出来。

窗口类型、焦点、缩放照 BattleWindow(Frameless|Tool、StrongFocus、关输入法、逻辑画布 320x300);
区别:关卡模式固定 scale=2(UI 素材是按 640 物理像素宽的原版画面做的,scale=2 时画布正好 640 宽),
按钮/攻击条/刀光这些位图在 resetTransform 之后按"物理像素 1x"画;战斗框(弹幕框)基准位置上移到
D.ARENA_BOX = (62,24,196,172),下面留给 HP 行和按钮。叙述阶段框变形成宽扁的文本框(TEXT_BOX),
一波弹幕开始前再变回弹幕框。

本轮只有预览模式(attached=False):桌面小花的演出(抖、闪白、钻土)用窗口下方的"小花占位框 + 气泡"
代替,小花说话画在窗口内的气泡里,按"字数 x 38ms + 1100ms"自己计时。attached=True 时小花的台词只通过
said_line 信号一段一段交出去(带具体文字和表情),由调用方说完之后调 say_finished()。
after_win / after_death / after_bored / after_quit / unlock_next 是关窗以后桌面小花说的话,这里一律不播。
存档:拿一个 level_save.LevelProgress,关键时刻改它并发 progress_changed(写盘是调用方的事;预览里是内存存档)。
entry="level" 直接打构造时给的那一关;entry="auto" 按存档决定:教学关 / 直接回到打到一半的那一关 / 时间线画面。
本模块不知道 PetWindow、AudioManager、stats、config。
"""
import math
import random
import re
import time

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetrics, QGuiApplication, QImage, QPainter
from PyQt6.QtWidgets import QWidget

import battle_rules as rules
import level_data as D
import level_rules as lr
import level_save
import level_tutorial
from battle_assets import BattleAssets
from battle_window import BattleWindow
from fonts import pixel_font
from level_assets import BTN_H, BTN_W, BUTTON_NAMES, LevelAssets
from level_lines import LevelLines, is_narration
from dialogue_box import TYPE_INTERVAL_MS
from level_bubble import paint_bubble, voice_kind
from pet_fx import BURROW_TOTAL_S, burrow_frame_index, whitened
from win_zorder import apply_topmost

W = rules.W
H = rules.H
SCALE = 2  # 关卡模式固定 2

MODE_SCRIPT = "script"  # 在播一串叙述/小花的话
MODE_MENU = "menu"  # 玩家回合:四个按钮
MODE_BAR = "bar"  # FIGHT:攻击条
MODE_MORPH = "morph"  # 文本框变形成弹幕框
MODE_WAVE = "wave"  # 小花的回合:一波弹幕
MODE_ACT = "act"  # ACT 子菜单:查看 / 威胁 / 调情
MODE_ITEM = "item"  # ITEM 子菜单:派
MODE_DYING = "dying"  # 心碎的动画
MODE_OVER = "over"  # game over:再来一次 / 退出
MODE_END = "end"  # 结局画面:腻了(只有退出)/ 通关(下一关 / 回时间线 / 退出)
MODE_TIMELINE = "timeline"  # 时间线:选第几关
ROW_MODES = (MODE_ACT, MODE_ITEM, MODE_OVER, MODE_END, MODE_TIMELINE)  # 在框里选行的画面

FRAME_MS = 16
CLICK_GRACE_S = 0.3
FS = 12
# 选项前的红心(物理 16x16,中心在上面 8 行)要和同一行文字(基线 r.y+13,字的墨迹在基线上 18 / 下 3 物理像素 -> 中心在基线上 7.5 物理像素)垂直居中:
# 心的上沿 = 基线 - 16 物理 = r.y + 13 - 8 = r.y + 5(逻辑)
HEART_DY = 5
HEART_DRAW_K = 0.5  # 第 10 轮: 战斗里的红心 / 碎心 / 碎片按 1:1 物理像素画(逻辑画布 x2,所以素材尺寸 x 0.5)
PELLET_DRAW_K = 0.5  # 颗粒画出来的大小减半(判定半径见 level_data.LEVEL_TUNE["hit_scale"])
FS_BIG = 24
WHITE = "#ffffff"
MUTED = "#8e8e8e"
YELLOW = "#ffe100"
HP_LOST = "#c4161c"

# 窗口布局(第 4 轮): 窗口贴在桌面小花脚下,从上到下只有 框的区域 / LV HP 行 / 四个按钮。框的底边固定(BOX_BOTTOM),
# 变高时往上长。坐标都是"视图坐标"(窗口内容区,左上角 0,0);预览模式(没有真小花)窗口上方多一条 PREVIEW_TOP 高的区域画小花。
LH = D.BOX_BOTTOM + 58  # 窗口内容区高度(逻辑像素): 框(3..175)、HP 行、按钮、下边距 = 233 -> 466 物理
PREVIEW_TOP = 112  # 预览模式窗口上方多出来的那一条(画真的小花图 + 白气泡)
PREVIEW_PET_SCALE = 0.5  # 预览里小花图的大小档(SpriteBank 的 pet_scale): 45x53 逻辑像素,上面留足地方飘伤害数字/MISS/血条
TEXT_BOX = D.TEXT_BOX  # 叙述框: 满宽 288 x BOX_H 的长方形,框顶紧贴窗口上沿(出招时高度不变,只往中间收窄成 ARENA_BOX)
ARENA_BOX = D.ARENA_BOX
STATUS_Y = D.BOX_BOTTOM + 18  # LV / HP 行的文字基线(逻辑)
BTN_PHYS_X = (32, 187, 342, 497)  # 四个按钮左上角(物理像素)
BTN_PHYS_Y = (D.BOX_BOTTOM + 24) * 2  # 按钮顶(物理像素)
BTN_LABELS = {"fight": "FIGHT", "act": "ACT", "item": "ITEM", "mercy": "MERCY"}

NARR_CPS = 40.0  # 叙述框打字速度(字/秒)
NARR_LINES = 3  # 文本框一页最多几行(框高 70,三行基线 18 / 33 / 48)
DEATH_HOLD_S = 0.8  # 致命一击之后碎心图停多久(之后是处决台词)
DEATH_SHARD_S = 1.4  # 碎片飞散多久
SHARD_GRAVITY = 260.0
SHATTER_S = 1.2  # MERCY 按钮碎裂动画
ACT_ROWS = ("* 查看", "* 威胁", "* 调情")
ITEM_ROWS = ("* 派",)
OVER_ROWS = ("再来一次", "退出")
BORED_ROWS = ("退出",)
TUT_OVER_ROWS = ("回时间线", "退出")  # 教学关死了
CLEAR_ROWS = ("下一关", "回时间线", "退出")
TIMELINE_NARR = "* 时间线"
END_KINDS = ("over", "bored", "clear", "timeline", "tut_over")  # 这些选项画面上面带一行标题/旁白
BAR_W = 562  # 攻击条(target.png)宽度,物理像素
BAR_FLASH_S = 0.35  # 按下之后光标停住闪一下
CURSOR_FLICKER_S = 0.08
SLASH_FRAME_S = 0.07  # 刀光每帧
GO_MIN_H = 212  # game over 画面需要的窗口高度(逻辑): 大字 120 + 叙述 + 两行选项 + 边距。框只有 70 高,窗口比它矮,这时临时撑高
GO_IMG_H = 120  # gameover.png 的高(逻辑像素;图是 640x240 物理,1x 画)
GO_ROW_H = 18
GO_TEXT_X = 20  # game over 下面小花的话: 左边界(逻辑像素)
GO_TEXT_W = 280  # 一行的宽度(逻辑像素);一页最多 GO_TEXT_LINES 行
GO_TEXT_LINES = 2
GO_ARROW_BLINK_S = 0.4  # 翻页小三角一亮一灭的半周期
FLOWEY_BOX = (137, 58, 45, 53)  # 预览用的小花图在窗口里的位置(窗口逻辑坐标;底边 y=111 = 地面)。x 是名义值: 真正的 x 按这一帧图里
# 有颜色的像素算,让小花身体的水平中心对准框的中心 160(见 LevelWindow._flowey_x0f),和桌面上的小花一个规则
BUBBLE_PREVIEW_X = 192  # 预览里白气泡主体的左边和宽(尖角在它左边,指向小花)
BUBBLE_PREVIEW_W = 120
BUBBLE_PREVIEW_LINES = 5
NUMBER_RISE_S = 0.9
FX_WAIT = {  # 演出之后等多久再播下面的台词/下一步
    "slash": 0.45, "hp_drop": 0.6, "reload": 0.5, "miss": 0.9, "dodge": BURROW_TOTAL_S, "shatter": 1.3, "heal": 0.5,  # dodge = 整个钻土/出土动画,fight_dodge 在他钻出来以后才说
}
SAY_MS_PER_CHAR = 0.038  # 小花的话在气泡里停多久 = 字数 x 38ms + 1100ms
SAY_BASE_S = 1.1
SAY_FAILSAFE_EXTRA_S = 3.0  # attached 模式等 say_finished() 的兜底 = say_seconds(文字) + 这个
MORPH_EPS = 0.6  # 框变形到离目标这么近就直接吸附

KEY_UP = (Qt.Key.Key_Up, Qt.Key.Key_W)
KEY_DOWN = (Qt.Key.Key_Down, Qt.Key.Key_S)
KEY_LEFT = (Qt.Key.Key_Left, Qt.Key.Key_A)
KEY_RIGHT = (Qt.Key.Key_Right, Qt.Key.Key_D)
KEY_OK = (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Z)
KEY_CANCEL = (Qt.Key.Key_X, Qt.Key.Key_Backspace)
KEY_PAUSE = (Qt.Key.Key_P, Qt.Key.Key_Escape)
KEY_BACK = (Qt.Key.Key_X, Qt.Key.Key_Backspace, Qt.Key.Key_Escape)  # 子菜单里的"返回"
KEYS_MOVE = KEY_UP + KEY_DOWN + KEY_LEFT + KEY_RIGHT


def say_seconds(text):
    return len(text) * SAY_MS_PER_CHAR + SAY_BASE_S


_PREVIEW_SPRITES = {}  # 预览窗口用的小花图(SpriteBank),所有窗口共用


class LevelWindow(QWidget):
    closed = pyqtSignal()
    said_line = pyqtSignal(str, object, str)  # attached 模式:小花要说的一段 (文字, 表情(或表情列表), 台词池名)
    choice_made = pyqtSignal(str)  # 玩家在菜单里选了哪个按钮 fight/act/item/mercy
    fx = pyqtSignal(str, object)  # 演出指令(预览里用占位框演,第 3 轮 PetFx 接这个)
    run_event = pyqtSignal(str, object)  # 流程事件:"death" / "clear" / "bored" / "retry" ...
    progress_changed = pyqtSignal()  # 存档(self.progress)刚改过,该写盘了
    zoom_changed = pyqtSignal(float)  # 用户拖边 / 角改完大小(鼠标松开)时发,参数 = 新的缩放倍数(1.0 = 默认大小);PetWindow 记进 config

    def __init__(self, level=1, scale=2, god=False, seed=None, always_on_top=True, assets=None, battle_assets=None,
                 parent=None, attached=False, sfx_play=None, sfx_stop=None, lines=None, ui_move=None,
                 ui_select=None, state=None, counters=None, progress=None, entry="level", voice_play=None, zoom=1.0):
        self._pin = always_on_top
        self._attached = bool(attached)
        self._resizable = not self._attached  # 第 8 轮: 整块黑窗口可以拖边 / 角等比例缩放;旧的附着布局(不再用)还是固定大小
        self._zoom = float(zoom) if isinstance(zoom, (int, float)) and not isinstance(zoom, bool) and zoom >= 1.0 else 1.0
        self._rs = None  # 正在拖边 / 角: {"edges", "g", "geo"};正在拖窗口: {"g", "pos"}
        self._drag = None
        self._oy = 0 if self._attached else PREVIEW_TOP  # 预览模式窗口上方多出来的高度(逻辑像素)
        self._draw_oy = 0.0  # 此刻画图用的竖直偏移(render_frame 里按画面设,_text / _phys_image 读它)
        self._sfx_play = sfx_play
        self._sfx_stop = sfx_stop
        self._voice_play = voice_play  # callable(kind, ch): 叙述框每打出一个字响一下("narr")
        self._ui_move = ui_move
        self._ui_select = ui_select
        super().__init__(parent, self._window_flags())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, False)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setMouseTracking(True)
        self.setWindowTitle("时间线")

        self.scale_px = SCALE  # 关卡模式固定 2,不管传什么
        self._god = bool(god)
        self._seed = seed
        self._assets = assets if assets is not None else LevelAssets()
        self._battle_assets = battle_assets if battle_assets is not None else BattleAssets()
        self._lines = lines if lines is not None else LevelLines()
        self._script_rng = random.Random(seed)  # 花样用的 rng(Battle 也用它);难度/绿颗粒用 LevelState 自己的
        if progress is None:  # 没给存档(测试/直接开某一关):教学已做完、解锁到这一关的内存存档
            progress = level_save.LevelProgress()
            progress.data["tutorial"] = level_save.TUTORIAL_DONE
            progress.data["unlocked"] = level
        self.progress = progress
        self._entry = entry
        if state is None and counters is None:
            counters = self._counters_from(progress)
        self.ls = state if state is not None else lr.LevelState(level, seed=None if seed is None else seed + 1000, counters=counters)
        self._pool_index = {}  # 池名 -> 固定取第几条(open_replay 按通关次数)
        self.ls.met = progress.data["pellets_met"]  # 蓝 / 橙 / 绿子弹见过几次按整个存档算

        self.mode = MODE_SCRIPT
        self._started = False
        self._paused = False
        self._paused_by_focus = False
        self._hover_close = False
        self._sel = 0  # 菜单里选中的按钮
        self._menu_sel_before = 0  # 点 ACT / ITEM 进子菜单之前选中的按钮(返回时放回去)
        self._menu_narr = ""  # 玩家回合叙述框里那句话(返回时放回去)
        self._opened_at = time.perf_counter()
        self._last = time.perf_counter()
        self._closing = False
        self._closed_emitted = False
        self._click_grace_s = CLICK_GRACE_S
        self._fonts = {}

        # 框:非弹幕阶段用它(叙述阶段 = 文本框;一波弹幕开始前变形成弹幕框)
        self._arena = rules.Arena(ARENA_BOX)
        self._set_arena_rect(TEXT_BOX)
        self._morph_done = None

        # 叙述框
        self._narr_pages = []
        self._narr_page = 0
        self._narr_shown = 0.0

        # game over 下面小花说的话(第 10 轮): None = 没有(教学关 / 缺池时用老的一行叙述)
        self._go_pages = None
        self._go_page = 0
        self._go_shown = 0.0
        self._go_t = 0.0  # 翻页小三角闪烁用的时间
        self._go_bag = []  # 第 4 次死亡起的洗牌袋(池里每条的序号)
        self._go_last = None
        self._go_rng = random.Random()
        self.go_overflow = []  # 超过一页放不下、被自动按宽度分页的原文(给检查用)

        # 脚本(一串步骤)
        self._steps = []
        self._then = None
        self._wait = None  # None | "ok" | ("timer", 剩余秒) | "say"
        self._say_failsafe = 0.0

        # 预览用的小花占位框 + 气泡 + 演出(抖/闪白/钻土/飘字/刀光/MISS/血条)
        self._bubble = None  # [text, 剩余秒]
        self._bubble_typed = 0.0  # 预览气泡已经打出几个字(和真小花的白气泡一样逐字打,速度 = 1000 / TYPE_INTERVAL_MS 字/秒)
        self._bubble_faces = ["neutral"]  # 这句话的表情(一句里可以换脸,平均摊在打字过程里);打字声按它选
        self._flowey_face = "neutral"
        self._pfx = self._new_pfx()
        self._show_flowey_hp = False

        # FIGHT 攻击条
        self._bar = None

        # 子菜单 / 结束画面的选项、死亡动画、MERCY 碎裂
        self._row_sel = 0
        self._rows_kind = None  # "act" | "item" | "over" | "bored" | "clear"
        self._dying = None
        self._shatter = None
        self._mercy_hold_normal = False  # 碎裂动画还没演之前,按钮先保持完好的样子
        self._shard_rng = random.Random(0)

        # 教学关:不为 None = 正在教学(值是当前这一波:level_tutorial.PELLET1 / PELLET2 / RING)
        self._tut_pellet = None  # 教学关里悬着 / 掉着的友谊颗粒(还没进框)
        self._tut = None
        self._unlocked_new = 0  # 这次通关新解锁的关号(0 = 没有新解锁),关窗以后小花说 unlock_next 用
        self._hp_override = None  # 不为 None 时 HP 行显示它(教学关被撞:台词说到一半血条才归零)
        self._after_dying = None  # 碎心动画放完之后做什么(None = game over 画面)

        # 一波弹幕
        self._battle = None
        self._plan = None
        self._keys = set()
        self._hit_cd = 0.0
        self._last_wave = None  # 上一波结束时的 wave_end 数据(测试/预览看)

        self._cur_h = LH + self._oy  # 窗口此刻的逻辑高度(game over 画面会临时撑高到 GO_MIN_H)
        self._apply_size(self._screen_dpr())
        self._frame = QImage(W * SCALE, self._cur_h * SCALE, QImage.Format.Format_ARGB32_Premultiplied)
        if not self._attached:  # 预览: 发射点 = 预览里小花图的头(夹到打得到框的范围)
            fx0, fy0, fw, fh = FLOWEY_BOX
            self._speaker_origin = BattleWindow.clamp_speaker_origin(self._flowey_x0f() + fw / 2.0, fy0 + fh * 0.3 - self._oy, arena=ARENA_BOX)

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._on_timer)

    # ------------------------------------------------------------ 窗口
    def _window_flags(self):
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if self._pin:
            flags |= Qt.WindowType.WindowStaysOnTopHint
        return flags

    def is_pinned(self):
        return self._pin

    def set_always_on_top(self, pin):
        if pin == self._pin:
            return
        self._pin = pin
        apply_topmost(self, pin)

    @property
    def attached(self):
        return self._attached

    @staticmethod
    def _screen_dpr():
        screen = QGuiApplication.primaryScreen()
        return screen.devicePixelRatio() if screen is not None else 1.0

    def _base_size(self, dpr=None):
        dpr = dpr if dpr and dpr > 0 else self._screen_dpr()
        return W * SCALE / dpr, self._cur_h * SCALE / dpr

    def _avail_rect(self):
        screen = (QGuiApplication.screenAt(self.geometry().center()) if self.isVisible() else None) or QGuiApplication.primaryScreen()
        return screen.availableGeometry() if screen is not None else QRect(0, 0, 1920, 1040)

    def _max_zoom(self, bw=None, bh=None):
        if bw is None:
            bw, bh = self._base_size()
        av = self._avail_rect()
        return max(1.0, min(av.width() / bw, av.height() / bh))

    def _apply_size(self, dpr):
        dpr = dpr if dpr and dpr > 0 else 1.0
        bw, bh = self._base_size(dpr)
        if not self._resizable:
            self.setFixedSize(int(round(bw)), int(round(bh)))
            return
        # 最小 = 默认大小,最大 = 屏幕可用区域(宽高比不变);画面照旧按逻辑分辨率画一帧,再最近邻放大到窗口大小(paintEvent)
        zmax = self._max_zoom(bw, bh)
        self._zoom = max(1.0, min(self._zoom, zmax))
        self.setMinimumSize(int(round(bw)), int(round(bh)))
        self.setMaximumSize(max(int(round(bw)), int(bw * zmax)), max(int(round(bh)), int(bh * zmax)))
        self.resize(int(round(bw * self._zoom)), int(round(bh * self._zoom)))

    @property
    def zoom(self):
        return self._zoom

    def set_zoom(self, zoom):
        """缩放到 zoom 倍(夹在 [1, 屏幕放得下的最大倍数]),窗口左上角不动、放不下就整体挪回屏幕内。"""
        if not self._resizable:
            return
        self._zoom = float(zoom)
        self._apply_size(self.devicePixelRatioF() if self.isVisible() else self._screen_dpr())
        self._clamp_to_screen()

    def _clamp_to_screen(self):
        if not self.isVisible():
            return
        av = self._avail_rect()
        x = max(av.left(), min(self.x(), av.right() + 1 - self.width()))
        y = max(av.top(), min(self.y(), av.bottom() + 1 - self.height()))
        if (x, y) != (self.x(), self.y()):
            self.move(x, y)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._resizable:
            bw, _ = self._base_size(self.devicePixelRatioF())
            if bw > 0:
                self._zoom = max(1.0, self.width() / bw)

    def _fit_height(self):
        """game over 画面(整窗黑底、大字 + 两行选项)比 70 高的框的窗口要高:进去时临时把窗口往下撑到放得下,出来(再来一次 / 换画面)
        再缩回去。顶边不动;撑高以后底边出了屏幕就整体往上挪。"""
        want = max(LH + self._oy, GO_MIN_H) if self._gameover_view() else LH + self._oy
        if want == self._cur_h:
            return
        self._cur_h = want
        self._frame = QImage(W * SCALE, want * SCALE, QImage.Format.Format_ARGB32_Premultiplied)
        self._apply_size(self._screen_dpr())
        if self._resizable:
            self._clamp_to_screen()
        elif self._attached and self.isVisible():
            screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
            if screen is not None:
                g = screen.availableGeometry()
                if self.y() + self.height() > g.bottom() + 1:
                    self.move(self.x(), max(g.top(), g.bottom() + 1 - self.height()))

    def center_on_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        g = screen.availableGeometry()
        self.move(g.x() + (g.width() - self.width()) // 2, g.y() + (g.height() - self.height()) // 2)

    def open_and_focus(self):
        QTimer.singleShot(0, self._open_now)

    def _open_now(self):
        if self._closing:
            return
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self.start()

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_size(self.devicePixelRatioF())
        self._opened_at = time.perf_counter()
        self._last = time.perf_counter()
        self._timer.start()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    def closeEvent(self, event):
        self._closing = True
        self._timer.stop()
        self._stop_music()
        self._keys.clear()
        if self._battle is not None:
            self._battle.inp.clear()
        super().closeEvent(event)
        if event.isAccepted() and not self._closed_emitted:
            self._closed_emitted = True
            self.closed.emit()

    def event(self, e):
        t = e.type()
        if t == QEvent.Type.WindowDeactivate:
            self._on_focus_lost()
        elif t == QEvent.Type.WindowActivate:
            self.update()
        return super().event(e)

    # ------------------------------------------------------------ 声音
    def _sfx(self, name):
        if self._sfx_play is not None and not self._closing:
            self._sfx_play(name)

    def _ui(self, kind):
        cb = self._ui_move if kind == "move" else self._ui_select
        if cb is not None and not self._closing:
            cb()

    def _stop_music(self):
        if self._sfx_stop is not None:
            self._sfx_stop()

    # ------------------------------------------------------------ 状态
    @property
    def paused(self):
        return self._paused

    @property
    def state(self):
        """LevelState(规则层)。"""
        return self.ls

    @property
    def arena_rect(self):
        return self._arena.rect()

    def _set_arena_rect(self, rect):
        a = self._arena
        a.x, a.y, a.w, a.h = [float(v) for v in rect]
        a.set_target(*rect)

    def morph_to(self, rect, done=None):
        """框变形成 rect(逻辑坐标),到位后调 done。"""
        self._arena.set_target(*rect)
        self._morph_done = done

    def _morphing(self):
        a = self._arena
        return any(abs(c - t) > MORPH_EPS for c, t in zip(a.rect(), a.target))

    def pause(self, by_focus=False):
        if self._paused or self.mode in (MODE_END, MODE_TIMELINE):
            return
        self._paused = True
        self._paused_by_focus = by_focus
        self._keys.clear()
        if self._battle is not None:
            self._battle.inp.clear()
        self.unsetCursor()
        self.update()

    def resume(self):
        if not self._paused:
            return
        self._paused = False
        self._paused_by_focus = False
        self._last = time.perf_counter()
        self._apply_cursor()
        self.update()

    def _on_focus_lost(self):
        self.pause(by_focus=True)

    # ------------------------------------------------------------ 预览演出(桌面小花第 3 轮才接,这里用占位框演)
    @staticmethod
    def _new_pfx():
        return {"shake": 0.0, "flash": 0.0, "burrow": None, "numbers": [], "miss": 0.0, "slash": None,
                "hp": float(D.FLOWEY_HP), "hp_anim": None, "face_t": 0.0}

    def _do_fx(self, name, args):
        """一条演出指令:对外发 fx 信号(第 3 轮 PetFx 接),同时在预览的占位框上演一遍,并放音效。"""
        self.fx.emit(name, tuple(args))
        pfx = self._pfx
        if name == "slash":
            pfx["slash"] = 0.0
            self._sfx("slash")
        elif name == "damage":
            pfx["numbers"].append({"text": str(args[0]), "t": 0.0})
            self._sfx("damage")
        elif name == "shake":
            pfx["shake"] = 0.5
        elif name == "flash":
            pfx["flash"] = 0.25
        elif name == "hp_drop":
            pfx["hp_anim"] = {"from": float(args[0]), "to": float(args[1]), "t": 0.0, "dur": 0.5}
        elif name == "reload":
            pfx["hp_anim"] = {"from": pfx["hp"], "to": float(D.FLOWEY_HP), "t": 0.0, "dur": 0.4}
        elif name == "grin":
            self._flowey_face = "grin"
            pfx["face_t"] = 3.0
        elif name == "miss":
            pfx["miss"] = 0.9
        elif name == "dodge":
            pfx["burrow"] = {"t": 0.0, "dur": BURROW_TOTAL_S}
        elif name == "heal":
            self._sfx("heal")
        elif name == "shatter":
            self._shatter = {"t": 0.0}
            self._sfx("heart_shatter")

    def _advance_pfx(self, dt):
        pfx = self._pfx
        pfx["shake"] = max(0.0, pfx["shake"] - dt)
        pfx["flash"] = max(0.0, pfx["flash"] - dt)
        pfx["miss"] = max(0.0, pfx["miss"] - dt)
        if pfx["face_t"] > 0:
            pfx["face_t"] -= dt
            if pfx["face_t"] <= 0:
                self._flowey_face = "neutral"
        if pfx["slash"] is not None:
            pfx["slash"] += dt
            if pfx["slash"] >= SLASH_FRAME_S * len(self._assets.slashes):
                pfx["slash"] = None
        for n in pfx["numbers"]:
            n["t"] += dt
        pfx["numbers"] = [n for n in pfx["numbers"] if n["t"] < NUMBER_RISE_S]
        a = pfx["hp_anim"]
        if a is not None:
            a["t"] += dt
            k = min(1.0, a["t"] / a["dur"])
            pfx["hp"] = a["from"] + (a["to"] - a["from"]) * k
            if k >= 1.0:
                pfx["hp"] = a["to"]
                pfx["hp_anim"] = None
        b = pfx["burrow"]
        if b is not None:
            b["t"] += dt
            if b["t"] >= b["dur"]:
                pfx["burrow"] = None

    # ------------------------------------------------------------ 流程入口
    def start(self):
        """打开关卡模式。只会开始一次。"""
        if self._started:
            return
        self._started = True
        if self._entry != "auto":
            self._begin_run()
            return
        kind, level = self.progress.opening()
        if kind == level_save.OPEN_TUTORIAL:
            self._enter_tutorial()
        elif kind == level_save.OPEN_RESUME:
            self._new_state(level)
            self._begin_run(returning=True)
        else:
            self._enter_timeline()

    # ------------------------------------------------------------ 存档
    @staticmethod
    def _counters_from(progress):
        c = lr.Counters()
        c.deaths_total = progress.deaths_total
        c.clears = {n: progress.clear_count(n) for n in D.LEVELS}
        c.pies_eaten = progress.pies_ever
        return c

    def _save(self):
        self.progress_changed.emit()

    def _new_state(self, level):
        """换一个新的 LevelState(换关/从时间线开挑战),计数沿用。"""
        seed = None if self._seed is None else self._seed + 1000 + level
        self.ls = lr.LevelState(level, seed=seed, counters=self.ls.counters)
        self.ls.met = self.progress.data["pellets_met"]  # 蓝 / 橙 / 绿子弹见过几次按整个存档算

    def _begin_run(self, returning=False):
        """开(或回到)当前这一关的挑战:记进存档,开场白,然后进玩家回合。"""
        level = self.ls.level
        self.progress.start_run(level)
        self.ls.deaths_run = self.progress.deaths_run
        clears = self.progress.clear_count(level)
        self.ls.replay = clears > 0
        self._pool_index = {"open_replay": level_save.replay_index(clears)}
        self._save()
        self._play_outcome(self.ls.open_outcome(returning=returning, replay=self.ls.replay), self._enter_menu)

    # ------------------------------------------------------------ 教学关
    def _enter_tutorial(self):
        """教学关(上次没做完就关了 = 直接上圈)。没有按钮,不计死亡。"""
        resume = self.progress.tutorial == level_save.TUTORIAL_MIDWAY
        self.progress.begin_tutorial()
        self._save()
        pool, wave = level_tutorial.opening(resume)
        self._tut_pellet = None
        self._tut = wave
        self.run_event.emit("tutorial", {"resume": resume})
        self._run(self._tut_pool_steps(pool), lambda: self._tut_morph(wave))

    def _tut_morph(self, wave):
        self._tut = wave
        self.mode = MODE_MORPH
        if self._tut_pellet is not None:  # 第 12 轮: 话说完了,悬着的友谊颗粒开始往下掉;框同时变形,两样都到位才开打
            self._tut_pellet["phase"] = "fall"
            self._tut_pellet["wave"] = wave
            self.morph_to(ARENA_BOX, self._tut_try_begin)
            return
        self.morph_to(ARENA_BOX, lambda: self._tut_begin(wave))

    def _tut_pellet_show(self):
        """友谊颗粒出现在小花脸旁边,悬着不动。"""
        ox, oy = self._speaker_origin
        self._tut_pellet = {"x": float(ox) + level_tutorial.HOVER_DX, "y": float(oy), "vy": 0.0, "phase": "hover", "wave": None}

    def _tut_pool_steps(self, pool):
        """教学关的台词: 池里到了该出现友谊颗粒的那一句,先让颗粒出现(悬在小花脸旁边)。"""
        steps = self._pool_steps(pool)
        at = level_tutorial.HOVER_AT.get(pool)
        if at is None:
            return steps
        n = -1
        for i, s in enumerate(steps):
            if s[0] == "say":
                n += 1
                if n == at:
                    steps.insert(i, ("call", self._tut_pellet_show))
                    break
        return steps

    def _advance_tut_pellet(self, dt):
        tp = self._tut_pellet
        if tp is None or tp["phase"] != "fall":
            return
        a = self._arena
        tp["vy"] += level_tutorial.GRAVITY * dt  # 重力: 越掉越快
        tp["y"] += tp["vy"] * dt
        tx = min(max(tp["x"], a.target[0] + 8.0), a.target[0] + a.target[2] - 8.0)  # 发射点离框太远时边掉边挪进框的宽度里
        tp["x"] += (tx - tp["x"]) * min(1.0, dt * 8.0)
        top = float(a.target[1])
        if tp["y"] >= top:
            tp["y"] = top
            tp["landed"] = True
        self._tut_try_begin()

    def _tut_try_begin(self):
        tp = self._tut_pellet
        if tp is None or tp.get("wave") is None or not tp.get("landed") or self._morphing() or self.mode != MODE_MORPH:
            return
        self._tut_begin(tp["wave"])

    def _tut_begin(self, wave):
        tp, self._tut_pellet = self._tut_pellet, None
        drop = (tp["x"], tp["y"]) if tp is not None else None
        self._battle = level_tutorial.make_battle(wave, self._script_rng, arena_box=ARENA_BOX, god=self._god, drop=drop)
        self._battle.start()
        self._keys.clear()
        self.mode = MODE_WAVE
        self._apply_cursor()

    def _tut_finished(self):
        """教学关有结局了:马上记进存档(之后台词播到一半关窗也不会再来一遍)。"""
        self.progress.finish_tutorial()
        self._save()

    def _tut_hit(self):
        """被打中(一下归零):定住、碎心图。颗粒 -> tut_hit 然后进第一关;圈 -> 心碎、tut_ring_death、game over。"""
        nxt = level_tutorial.after_wave(self._tut, True)
        snap = self._battle.snapshot()
        self._dying = {"pos": (snap.soul_x, snap.soul_y), "stage": "crack", "t": 0.0, "shards": []}
        self._keys.clear()
        self._battle.inp.clear()
        self._apply_cursor()
        self._tut_finished()
        hold = [("pause", DEATH_HOLD_S)]
        if nxt.end == level_tutorial.END_OVER:
            self._after_dying = lambda: self._run(self._pool_steps(nxt.pool), self._enter_over)
            self._run(hold, self._death_shatter)
            return
        steps = self._pool_steps(nxt.pool)
        # 血条:第一段话说完才归零
        self._hp_override = level_tutorial.HP
        first_say = next((i for i, s in enumerate(steps) if s[0] == "say"), -1)
        steps.insert(first_say + 1, ("call", self._tut_drop_hp))
        self._run(hold + steps, self._tut_to_level1)

    def _tut_drop_hp(self):
        self._hp_override = None

    def _tut_dodged(self):
        """这一波放完没被打中:下一波,或者(钻出了圈)进第一关。"""
        nxt = level_tutorial.after_wave(self._tut, False)
        arena = self._battle.arena.rect()
        self._battle = None
        self._keys.clear()
        self._set_arena_rect(arena)
        self.morph_to(TEXT_BOX)
        self._apply_cursor()
        if nxt.wave is not None:
            self._run(self._tut_pool_steps(nxt.pool), lambda: self._tut_morph(nxt.wave))
            return
        self._tut_finished()
        self._run(self._pool_steps(nxt.pool), self._tut_to_level1)

    def _tut_to_level1(self):
        self._reset_window_state()
        self._new_state(1)
        self._begin_run()

    def _enter_timeline(self):
        """时间线画面:一行一关,没解锁的置灰,通关过的标 ★ 和次数。"""
        self._stop_music()
        self._reset_window_state()
        self._rows_kind = "timeline"
        self._row_sel = max(i for i, (_, ok) in enumerate(self._rows()) if ok)
        self.mode = MODE_TIMELINE
        self._set_narr(TIMELINE_NARR)
        self._narr_shown = float(len(self._narr_pages[0]))
        self.morph_to(TEXT_BOX)
        self.run_event.emit("timeline", {})

    def _pick_from_timeline(self, level):
        # 第 10 轮: 打开关卡模式都先进时间线。从时间线选回存档里那一关(上次在这一关中途关了 / 死了关的)= 回到那一关:
        # 开场台词走"回来"那套(打到一半关了再回来 / 死了关了再回来),deaths_run 照旧接着算(放水照旧);选了别的关就按那一关自己的状态开场。
        returning = (self.progress.run_level == level and self.progress.last_exit in (level_save.EXIT_MIDRUN, level_save.EXIT_AFTER_DEATH))
        self._reset_window_state()
        self._new_state(level)
        self._begin_run(returning=returning)

    # ------------------------------------------------------------ 脚本:一串叙述 / 小花的话
    def _resolve_pool(self, pool):
        """第 12 轮: 有的台词整个存档只说一次,真正说哪个池在这里换(玩家第一次砍中他 = fight_first 代替 fight_reload / fight_crit;
        每关每阶段第一次到第 2 / 3 阶段 = 原来那句固定的 phaseN_enter_lvM,之后再到 = phaseN_enter_lvM_again 里随机)。记进存档。"""
        pr = self.progress
        if pool in ("fight_reload", "fight_crit") and not pr.fight_first_done and self._lines.has("fight_first"):
            pr.mark_fight_first()
            self._save()
            return "fight_first"
        m = re.fullmatch(r"phase([23])_enter_lv(\d)", pool)
        if m:
            ph, lv = int(m.group(1)), int(m.group(2))
            if pr.phase_seen(ph, lv):
                return pool + "_again" if self._lines.has(pool + "_again") else pool
            pr.mark_phase_seen(ph, lv)
            self._save()
        return pool

    def _pool_steps(self, pool):
        """台词池 -> 步骤:text 以 * 开头的段落是叙述,其它是小花说的话。缺池/空池 = 空(安静跳过)。"""
        steps = []
        pool = self._resolve_pool(pool)
        ctx = self._lines.context
        old_n = ctx.get("n")
        if pool == "open_retry_many":
            ctx["n"] = self.ls.deaths_run  # 第 12 轮: 这里的 {n} = 本关这次挑战的死亡次数(game over 那里的 {n} 是总死亡次数)
        try:
            segs = self._lines.segments_at(pool, self._pool_index[pool]) if pool in self._pool_index else self._lines.segments(pool)
        finally:
            if pool == "open_retry_many":
                if old_n is None:
                    ctx.pop("n", None)
                else:
                    ctx["n"] = old_n
        for seg in segs:
            if is_narration(seg["text"]):
                steps.append(("narr", seg["text"]))
            else:
                steps.append(("say", seg["text"], seg["face"], pool))
        return steps

    def _outcome_steps(self, outcome):
        """演出先于台词:fx 指令依次演(有的要等一会儿),然后是固定旁白和台词池。"""
        steps = []
        for f in outcome.fx:
            steps.append(("fx",) + tuple(f))
            wait = FX_WAIT.get(f[0], 0.0)
            if wait:
                steps.append(("pause", wait))
        if outcome.narr_fixed:
            steps.append(("narr", outcome.narr_fixed))
        for pool in outcome.lines:
            steps += self._pool_steps(pool)
        return steps

    def _play_outcome(self, outcome, then):
        if any(f[0] == "shatter" for f in outcome.fx):
            self._mercy_hold_normal = True  # LevelState 里已经"碎了",但画面要等碎裂动画演到那一步
        self._run(self._outcome_steps(outcome), then)

    def _run(self, steps, then):
        self.mode = MODE_SCRIPT
        self._steps = list(steps)
        self._then = then
        self._wait = None
        self._step_next()

    def _step_next(self):
        while self._steps:
            step = self._steps.pop(0)
            kind = step[0]
            if kind == "narr":
                self._set_narr(step[1])
                self._wait = "ok"
                return
            if kind == "say":
                self._speak(step[1], step[2], step[3])
                return
            if kind == "pause":
                self._wait = ("timer", float(step[1]))
                return
            if kind == "fx":
                self._do_fx(step[1], step[2:])
                continue
            if kind == "call":
                step[1]()
                continue
        self._wait = None
        then, self._then = self._then, None
        if then is not None:
            then()

    def _speak(self, text, face, pool):
        self._flowey_face = face[0] if isinstance(face, list) else face
        if self._attached:
            self._bubble = None
            self._wait = "say"
            self._say_failsafe = say_seconds(text) + SAY_FAILSAFE_EXTRA_S
            self.said_line.emit(text, face, pool)
        else:
            t = say_seconds(text)
            self._start_bubble(text, t, face)
            self._wait = ("timer", t)

    def _start_bubble(self, text, seconds, face):
        """预览里小花开始说一句(白气泡): 从第 0 个字开始逐字打出来。"""
        self._bubble = [text, seconds]
        self._bubble_typed = 0.0
        self._bubble_faces = list(face) if isinstance(face, list) and face else [face if isinstance(face, str) else "neutral"]

    def _bubble_face_at(self, n):
        """打到第 n 个字时的表情: 一句里有几个表情就把全文平均分成几段(和 DialogueBox 一样: 第 i 个在 total*i/n 处换)。"""
        faces = self._bubble_faces
        total = len(self._bubble[0]) if self._bubble else 0
        idx = 0
        for i in range(1, len(faces)):
            if n >= max(1, round(total * i / len(faces))):
                idx = i
        return faces[idx]

    def _advance_bubble_typing(self, dt):
        """预览气泡逐字打字: 每个新字按真桌宠同样的规则响(talk / evil / narr,空格标点和限流由 audio 管)。"""
        text = self._bubble[0]
        if self._bubble_typed >= len(text):
            return
        before = int(self._bubble_typed)
        self._bubble_typed = min(float(len(text)), self._bubble_typed + dt * 1000.0 / TYPE_INTERVAL_MS)
        for k in range(before, int(self._bubble_typed)):
            face = self._bubble_face_at(k + 1)
            self._flowey_face = face
            if self._voice_play is not None and not self._closing:
                self._voice_play(voice_kind(face, text), text[k])

    def say_finished(self):
        """attached 模式:小花把这句说完了(PetWindow 在气泡说完时调)。"""
        if self._wait == "say":
            self._wait = None
            self._step_next()

    # ------------------------------------------------------------ 叙述框
    def _set_narr(self, text):
        self._narr_pages = self._paginate(text)
        self._narr_page = 0
        self._narr_shown = 0.0

    def _paginate(self, text):
        if not text:
            return [""]
        lines = self._wrap(text, TEXT_BOX[2] - 24)
        pages = ["\n".join(lines[i:i + NARR_LINES]) for i in range(0, len(lines), NARR_LINES)]
        return pages or [""]

    def _narr_complete(self):
        return not self._narr_pages or self._narr_shown >= len(self._narr_pages[self._narr_page])

    def _press_ok(self):
        """确认键(Z/Space/Enter)或点文本框:脚本在等 OK 时,先打完字,再翻页,再下一步。"""
        if self.mode == MODE_SCRIPT and self._wait == "ok":
            if not self._narr_complete():
                self._narr_shown = float(len(self._narr_pages[self._narr_page]))
            elif self._narr_page + 1 < len(self._narr_pages):
                self._narr_page += 1
                self._narr_shown = 0.0
            else:
                self._wait = None
                self._step_next()
        elif self.mode == MODE_MENU:
            self._activate_button(self._sel)

    # ------------------------------------------------------------ 玩家回合
    def _enter_menu(self):
        self.mode = MODE_MENU
        self._apply_cursor()
        self._show_flowey_hp = False
        self._sel = 0
        pool = self.ls.begin_turn()
        segs = self._lines.segments(pool)
        text = ""
        for s in segs:
            if is_narration(s["text"]):
                text = s["text"]
                break
        self._menu_narr = text  # 从 ACT / ITEM 子菜单返回时原样放回(不重新抽一句)
        self._set_narr(text)
        self.morph_to(TEXT_BOX)

    def _button_state(self, name):
        """按钮外观:("normal"|"broken")。MERCY 在第二阶段点碎之后是 broken(第 7 提交);其它按钮不会碎。"""
        if name == "mercy" and self.ls.mercy_look == "broken" and not self._mercy_hold_normal and self._shatter is None:
            return True
        return False

    def _activate_button(self, i):
        name = BUTTON_NAMES[i]
        self._ui("select")
        self.choice_made.emit(name)
        handler = getattr(self, "_choose_" + name, None)
        if handler is not None:
            handler()

    # ------------------------------------------------------------ FIGHT:攻击条
    def _choose_act(self):
        self._open_rows("act")

    def _choose_item(self):
        self._open_rows("item")

    def _choose_mercy(self):
        out = self.ls.mercy()
        if out.end == "clear":
            self._unlocked_new = self.progress.record_clear(self.ls.level)
            self._save()
            self._play_outcome(out, self._enter_clear)
            return
        self._resolve_player(out)

    def _resolve_player(self, out):
        """玩家这一选择的结果播完:用掉回合 -> 小花出手;没用掉 -> 回到玩家回合。"""
        self._play_outcome(out, self._enemy_turn if out.turn else self._enter_menu)

    def _open_rows(self, kind):
        self._menu_sel_before = self._sel
        self.mode = MODE_ACT if kind == "act" else MODE_ITEM
        self._rows_kind = kind
        self._row_sel = 0
        self._set_narr("")

    def _rows(self):
        """当前画面上的可选行:[(标签, 是否可选)]。"""
        k = self._rows_kind
        if k == "act":
            return [(r, True) for r in ACT_ROWS]
        if k == "item":
            rows = [(r, True) for r in ITEM_ROWS]
            if self.ls.pasta > 0:
                rows.append((D.PASTA_ROW, True))  # 调情送的 Papyrus 的意面(送了、还没吃)
            return rows
        if k == "over":
            return [(r, True) for r in OVER_ROWS]
        if k == "bored":
            return [(r, True) for r in BORED_ROWS]
        if k == "tut_over":
            return [(r, True) for r in TUT_OVER_ROWS]
        if k == "clear":
            rows = []
            if self.ls.level < max(D.LEVELS):
                rows.append((CLEAR_ROWS[0], True))
            rows.append((CLEAR_ROWS[1], True))
            rows.append((CLEAR_ROWS[2], True))
            return rows
        if k == "timeline":
            rows = []
            for n, title in D.timeline_entries():
                clears = self.progress.clear_count(n)
                label = title + ("  ★ %d" % clears if clears else "")
                rows.append((label, n <= max(1, self.progress.unlocked)))  # 没解锁的置灰: 红心跳过、点了没反应
            return rows
        return []

    def _canvas_h(self):
        """画布(整个窗口)的逻辑高度。"""
        return self._cur_h

    def _view_oy(self):
        """视图坐标到窗口坐标的竖直偏移: 预览模式上方多一条小花区域;game over 画面整个窗口黑底,用窗口坐标。"""
        return 0 if self._gameover_view() else self._oy

    def _gameover_view(self):
        """死了之后的 game over 画面(含教学关圈里死了): 整个窗口黑底,不画框/HP 行/按钮。"""
        return self.mode == MODE_OVER and self._rows_kind in ("over", "tut_over")

    def _go_layout(self):
        """game over 画面从上到下: GAME OVER 大字、一行叙述、选项。返回 (图顶, 叙述基线, 第一行选项顶)(逻辑坐标),整块竖直居中。"""
        n = len(self._rows())
        total = GO_IMG_H + 16 + 14 + 14 + n * GO_ROW_H
        top = max(4, int((self._canvas_h() - total) / 2))
        narr_y = top + GO_IMG_H + 16 + 12
        return top, narr_y, narr_y + 14

    def _row_rects(self):
        if self._gameover_view():
            _, _, row0 = self._go_layout()
            return [QRectF(100, row0 + i * GO_ROW_H, 120, GO_ROW_H - 2) for i in range(len(self._rows()))]
        bx, by, bw, bh = TEXT_BOX
        rows = self._rows()
        if self._rows_kind == "timeline":
            return [QRectF(bx + 84, by + self._timeline_baseline(i) - 13, 120, 13) for i in range(len(rows))]
        if self._rows_kind in ("act", "item"):
            return [QRectF(bx + 30, by + 8 + i * 19, 150, 17) for i in range(len(rows))]
        return [QRectF(bx + 84, by + 21 + i * 14, 120, 13) for i in range(len(rows))]

    def _timeline_baseline(self, i):
        """时间线第 i 行(从 0 数;i == 关数 是最下面灰色的"待续"行)文字基线,相对框顶。标题 + 各关 + 待续一共塞进框高(70):
        基线从 14 起、行距 14,关多了行距收紧(最紧 10),框里塞不下再多就得做滚动了(现在 3 关,行距 13)。"""
        lines = len(self._rows()) + 2  # 标题 + 各关 + 待续
        step = max(10.0, min(14.0, (TEXT_BOX[3] - 4 - 14) / float(lines - 1)))
        return 14 + step * (i + 1)

    def _move_row(self, delta):
        rows = self._rows()
        if not rows:
            return
        before = self._row_sel
        i = self._row_sel
        for _ in range(len(rows)):  # 跳过置灰的行
            i = (i + delta) % len(rows)
            if rows[i][1]:
                break
        self._row_sel = i
        if self._row_sel != before:
            self._ui("move")
        self.update()

    def _confirm_row(self, i=None):
        rows = self._rows()
        i = self._row_sel if i is None else i
        if not (0 <= i < len(rows)) or not rows[i][1]:
            return
        label = rows[i][0]
        k = self._rows_kind
        if self._gameover_view() and not self._go_options_visible():
            return
        self._ui("select")
        if k == "act":
            ls = self.ls
            if i == 0:
                out = ls.act_check(has_pool=self._lines.has)
            elif i == 1:
                out = ls.act_threat()
            else:
                out = ls.act_flirt()
            self._rows_kind = None
            self._resolve_player(out)
        elif k == "item":
            if label == D.PASTA_ROW:
                out = self.ls.item_pasta()
            else:
                had = self.ls.pie
                out = self.ls.item()
                if self.ls.pie < had:
                    self.progress.record_pie()
                    self._save()
            self._rows_kind = None
            self._resolve_player(out)
        elif label == "再来一次":
            self._retry()
        elif k == "timeline":
            self._pick_from_timeline(D.timeline_entries()[i][0])
        elif label == "下一关":
            self._next_level()
        elif label == "回时间线":
            self._enter_timeline()
        elif label == "退出":
            self.close()

    def _cancel_rows(self):
        """ACT / ITEM 子菜单 -> 回到四个按钮那一层:还是刚才的叙述、红心还在刚才点的那个按钮上;不用掉回合、不动存档。"""
        if self._rows_kind in ("act", "item"):
            self._rows_kind = None
            self.mode = MODE_MENU
            self._sel = getattr(self, "_menu_sel_before", 0)
            self._set_narr(self._menu_narr)
            self._narr_shown = float(len(self._narr_pages[self._narr_page])) if self._narr_pages else 0.0  # 文字直接显示全(不重新打字)
            self._ui("move")
            self.update()

    def _choose_fight(self):
        out = self.ls.fight_start()
        if out is not None:  # 第 8 刀:腻了结局
            self.progress.leave_run()
            self._save()
            self._play_outcome(out, self._enter_bored)
            return
        self.mode = MODE_BAR
        self._bar = {"t": 0.0, "stop": None, "flash": 0.0, "res": None}
        self._show_flowey_hp = True
        self._set_narr("")

    def _bar_stop(self, x=None):
        """按下确认键停刀(x=None 表示光标走出右端还没按 = MISS)。"""
        bar = self._bar
        if x is None:
            x = BAR_W + 1.0
        bar["stop"] = x
        bar["res"] = lr.attack_damage(x, BAR_W, self.ls.rng)
        bar["flash"] = BAR_FLASH_S

    def _bar_resolve(self):
        res = self._bar["res"]
        damage, crit = res if res is not None else (None, False)
        self._bar = None
        out = self.ls.fight_resolve(damage, crit)
        self._play_outcome(out, self._enemy_turn)

    def _advance_bar(self, dt):
        bar = self._bar
        if bar is None:
            return
        if bar["stop"] is None:
            bar["t"] += dt
            if lr.cursor_x(bar["t"], BAR_W) > BAR_W:
                self._bar_stop(None)
        else:
            bar["flash"] -= dt
            if bar["flash"] <= 0:
                self._bar_resolve()

    # ------------------------------------------------------------ 小花的回合:一波弹幕
    def _enemy_turn(self):
        """出手前那句话(最多一句)-> 文本框变形成弹幕框 -> 放一波。"""
        plan = self.ls.plan_wave(self._script_rng)
        self._plan = plan
        steps = self._pool_steps(plan.pre_say) if plan.pre_say else []
        self._run(steps, lambda: self._morph_for_wave(plan))

    def _morph_for_wave(self, plan):
        self.mode = MODE_MORPH
        self._show_flowey_hp = False
        self.morph_to(plan.arena_box, lambda: self._begin_wave(plan))  # 框从文本框变形成这一波的形状(底边固定、往上长)

    def _begin_wave(self, plan):
        speaker = rules.Speaker(self._speaker_origin)
        self._battle = lr.make_battle(plan, self._script_rng, speakers=[speaker], god=self._god)
        self._battle.start()
        self._keys.clear()
        self._hit_cd = 0.0
        self._wave_hits = 0
        self.mode = MODE_WAVE
        self._apply_cursor()

    def _apply_cursor(self):
        if self.mode == MODE_WAVE and not self._paused:
            self.setCursor(Qt.CursorShape.BlankCursor)
        else:
            self.unsetCursor()

    _speaker_origin = D.SPEAKER_ORIGIN

    @property
    def speaker_origin(self):
        return self._speaker_origin

    def screen_to_logic(self, gx, gy):
        """屏幕坐标 -> 画布的逻辑坐标(320x300)。"""
        return ((gx - self.x()) * W / float(max(1, self.width())),
                (gy - self.y()) * self._canvas_h() / float(max(1, self.height())) - self._oy)

    def set_speaker_from_screen(self, gx, gy):
        """用小花在屏幕上的位置设发射点(窗口必须已经摆好位置)。先换算、再夹到打得到弹幕框的范围(沿"框中心 -> 发射点"
        射线收);算出来落在弹幕框里面(小花恰好在窗口里框的位置)就用 SPEAKER_ORIGIN(框顶上方),免得颗粒从框里冒出来。
        只影响之后新放的一波。返回最终的逻辑坐标。"""
        lx, ly = self.screen_to_logic(gx, gy)
        ox, oy = BattleWindow.clamp_speaker_origin(lx, ly, arena=ARENA_BOX)
        ax, ay, aw, ah = ARENA_BOX
        if ax <= ox <= ax + aw and ay <= oy <= ay + ah:
            ox, oy = D.SPEAKER_ORIGIN
        self._speaker_origin = (float(ox), float(oy))
        return self._speaker_origin

    @property
    def unlocked_new(self):
        return self._unlocked_new

    def close_reason(self):
        """关窗这一刻的状况,决定关窗以后桌面上的小花说哪句(PetWindow 在 closed 之后问):
        "win" 刚通关(在通关画面关的);"death" 在 game over 画面关的;"bored" 腻了结局之后关的;
        "quit" 打到一半关的(存档里这次挑战还没结束);None = 其它(在时间线画面关、教学关里关)都不说。"""
        if self._tut is not None or self.mode == MODE_TIMELINE:
            return None
        k = self._rows_kind
        if self.mode == MODE_END and k == "clear":
            return "win"
        if self.mode == MODE_OVER and k == "over":
            return "death"
        if self.mode == MODE_END and k == "bored":
            return "bored"
        if self.progress.run_level > 0:
            return "quit"
        return None

    def _advance_wave(self, dt):
        b = self._battle
        if b is None:
            return
        if self._hit_cd > 0:
            self._hit_cd -= dt
        for e in b.step(dt):
            self._handle_wave_event(e)
            if self._battle is None or self.mode != MODE_WAVE:
                break

    def _handle_wave_event(self, e):
        k = e.kind
        if k == rules.EV_HIT:
            self._sfx("heart_crack" if e.data["fatal"] else "hurt")
            if not e.data["fatal"] and self._hit_cd <= 0 and self.ls.rng.random() < 0.5:
                self._hit_cd = 8.0  # 被打中 50% 概率说一句 hit,冷却 8 秒(按游戏时间)
                self._say_now("hit")
        elif k == rules.EV_HEAL:
            self._sfx("heal")
        elif k == rules.EV_SOUL_BLUE:
            self._sfx("soul_blue_fall")
        elif k == rules.EV_DEATH:
            if self._tut is not None:
                self._tut_hit()
            else:
                self._on_death(e.data)
        elif k == "wave_end":
            if self._tut is not None:
                self._tut_dodged()
            else:
                self._end_wave(e.data)
        # Battle 自己发的 say 事件(start/hit/death...)一律忽略:关卡台词只由关卡层决定

    def _say_now(self, pool):
        """弹幕进行中插一句小花的话(不经过脚本、不等它说完):预览里进气泡,attached 时发 said_line。"""
        for seg in self._lines.segments(pool):
            if is_narration(seg["text"]):
                continue
            if self._attached:
                self.said_line.emit(seg["text"], seg["face"], pool)
            else:
                self._start_bubble(seg["text"], say_seconds(seg["text"]), seg["face"])
            return

    def _end_wave(self, data):
        hits = data["hits"]
        hp = data["hp"]
        self._last_wave = dict(data)
        end = self.ls.finish_wave(hits, hp)
        arena = self._battle.arena.rect()
        self._battle = None
        self._keys.clear()
        self._set_arena_rect(arena)
        self.morph_to(TEXT_BOX)
        self._apply_cursor()
        steps = []
        for pool in end.say:
            steps += self._pool_steps(pool)
        self._run(steps, self._enter_menu)

    def _on_death(self, data):
        """致命一击(heart_crack 已经在 hit 事件里响过):画面定住、碎心图停一下 -> 处决台词 execute_pN ->
        心碎(heart_shatter)-> game over(gameover.wav)-> 叙述框 gameover_narr + 选项。"""
        snap = self._battle.snapshot()
        self._dying = {"pos": (snap.soul_x, snap.soul_y), "stage": "crack", "t": 0.0, "shards": []}
        self._keys.clear()
        self._battle.inp.clear()
        self._apply_cursor()
        out = self.ls.on_death()
        self.progress.record_death()
        self._save()
        self.run_event.emit("death", {"phase": self.ls.phase, "deaths_run": self.ls.deaths_run,
                                      "deaths_total": self.ls.counters.deaths_total, "level": self.ls.level})
        steps = [("pause", DEATH_HOLD_S)] + self._outcome_steps(out)
        self._run(steps, self._death_shatter)

    def _death_shatter(self):
        self.mode = MODE_DYING
        self._dying["stage"] = "shatter"
        self._dying["t"] = 0.0
        x, y = self._dying["pos"]
        self._dying["shards"] = [
            {"i": i, "x": x, "y": y, "vx": self._shard_rng.uniform(-80.0, 80.0), "vy": self._shard_rng.uniform(-130.0, -40.0)}
            for i in range(len(self._battle_assets.shards))
        ]
        self._sfx("heart_shatter")

    def _advance_dying(self, dt):
        d = self._dying
        if d is None:
            return
        d["t"] += dt
        for s in d["shards"]:
            s["vy"] += SHARD_GRAVITY * dt
            s["x"] += s["vx"] * dt
            s["y"] += s["vy"] * dt
        if d["t"] >= DEATH_SHARD_S:
            after, self._after_dying = self._after_dying, None
            if after is not None:
                after()
            else:
                self._enter_over()

    def _show_rows(self, kind, mode, pool):
        """结束类画面:叙述框里放一句旁白(池 pool 的第一条叙述),下面是选项。"""
        self._rows_kind = kind
        self._row_sel = next((i for i, (_, ok) in enumerate(self._rows()) if ok), 0)  # 第一个能选的行
        self.mode = mode
        text = ""
        for s in self._lines.segments(pool) if pool else []:
            if is_narration(s["text"]):
                text = s["text"]
                break
        self._set_narr(text)

    def _sync_lines_context(self):
        """台词里的 {n} = 总死亡次数(教学关不算)。"""
        self._lines.context["n"] = self.progress.deaths_total

    def _enter_over(self):
        self._sync_lines_context()
        if self._battle is not None:
            self._set_arena_rect(self._battle.arena.rect())
        self._battle = None
        self._dying = None
        self._sfx("gameover")
        self.morph_to(TEXT_BOX)
        self._go_pages = None
        entry = self._go_pick_entry() if self._tut is None else None
        self._show_rows("tut_over" if self._tut is not None else "over", MODE_OVER, "" if entry else "gameover_narr")
        if entry:  # 关卡里死了: 下面是小花翻页说的话(没有表情、没有小花的图);教学关 / 缺池走老的一行叙述
            texts = entry["text"]
            self._go_pages = self._go_make_pages(texts if isinstance(texts, list) else [texts])
            self._go_page = 0
            self._go_shown = 0.0
            self._go_t = 0.0
        self.run_event.emit("over", {"level": self.ls.level})

    def _reset_window_state(self):
        """再来一次 / 下一关 / 换画面:窗口这边的演出、弹幕、计时全部清掉。"""
        self._tut = None
        self._tut_pellet = None
        self._hp_override = None
        self._after_dying = None
        self._battle = None
        self._plan = None
        self._dying = None
        self._shatter = None
        self._mercy_hold_normal = False
        self._bar = None
        self._rows_kind = None
        self._go_pages = None
        self._bubble = None
        self._flowey_face = "neutral"
        self._pfx = self._new_pfx()
        self._show_flowey_hp = False
        self._keys.clear()
        self._hit_cd = 0.0
        self._set_arena_rect(TEXT_BOX)
        self._apply_cursor()

    def _retry(self):
        """再来一次 = 本关从头重打:旁白"* 你充满了决心。" + 开场台词(死 1、2 次 open_retry,3 次以上 open_retry_many)。"""
        self._stop_music()
        self._reset_window_state()
        out = self.ls.restart()
        self.progress.retry()
        self._save()
        self.run_event.emit("retry", {"level": self.ls.level, "deaths_run": self.ls.deaths_run})
        self._play_outcome(out, self._enter_menu)

    def _next_level(self):
        """通关后"下一关":同一个窗口、同一份计数直接开下一关。"""
        nxt = self.ls.level + 1
        if nxt not in D.LEVELS:
            return
        self._stop_music()
        self._reset_window_state()
        self._new_state(nxt)
        self.run_event.emit("next", {"level": nxt})
        self._begin_run()

    def _enter_bored(self):
        """第 8 刀:腻了结局。不算赢、不解锁、不算死亡,结束画面只有"退出"。"""
        self._show_flowey_hp = False
        self._show_rows("bored", MODE_END, None)
        self.run_event.emit("bored", {"level": self.ls.level})

    def _enter_clear(self):
        """通关(第三阶段点了 MERCY,饶恕台词已经播完):直接给选项(通关后的话是关窗以后桌面小花说的)。"""
        self.run_event.emit("clear", {"level": self.ls.level, "deaths_run": self.ls.deaths_run,
                                      "clears": self.ls.counters.clears[self.ls.level]})
        self._show_rows("clear", MODE_END, None)

    def _move_selection(self, delta):
        n = len(BUTTON_NAMES)
        before = self._sel
        self._sel = (self._sel + delta) % n
        if self._sel != before:
            self._ui("move")
        self.update()

    # ------------------------------------------------------------ 循环
    def _on_timer(self):
        now = time.perf_counter()
        dt = now - self._last
        self._last = now
        self.advance(dt)

    def advance(self, dt):
        """推进一帧。真实运行由 QTimer 带 perf_counter 的 dt 调用;测试直接喂 dt。"""
        self._fit_height()
        if self._paused or self._closing:
            self.update()
            return
        dt = min(dt, rules.MAX_DT * 4)  # 卡住一下不要一步跳太多
        self._advance_pfx(dt)
        self._advance_arena(dt)
        if self._shatter is not None:
            self._shatter["t"] += dt
            if self._shatter["t"] >= SHATTER_S:
                self._shatter = None
                self._mercy_hold_normal = False
        self._advance_tut_pellet(dt)
        if self.mode == MODE_WAVE:
            self._advance_wave(dt)
        elif self.mode == MODE_BAR:
            self._advance_bar(dt)
        elif self.mode == MODE_DYING:
            self._advance_dying(dt)
        self._advance_narr(dt)
        self._advance_go(dt)
        self._advance_wait(dt)
        if self._bubble is not None:
            self._advance_bubble_typing(dt)
            self._bubble[1] -= dt
            if self._bubble[1] <= 0:
                self._bubble = None
                if self._pfx["face_t"] <= 0:
                    self._flowey_face = "neutral"
        self.update()

    def _advance_arena(self, dt):
        if self._morphing():
            self._arena.step(dt)
            if not self._morphing():
                a = self._arena
                a.x, a.y, a.w, a.h = a.target
                done, self._morph_done = self._morph_done, None
                if done is not None:
                    done()

    # ------------------------------------------------------------ game over 的话(翻页)
    def _go_pick_entry(self):
        """第 1 / 2 / 3 次死亡各一句固定的;第 4 次起从池里洗牌袋抽(一轮抽完才重洗,不连续两次一样)。没有池返回 None。"""
        n = self.progress.deaths_total
        pools = self._lines.pools
        if 1 <= n <= 3:
            entries = pools.get("gameover_say_%d" % n)
            return entries[0] if entries else None
        entries = pools.get("gameover_say_pool")
        if not entries:
            return None
        if not self._go_bag:
            bag = list(range(len(entries)))
            self._go_rng.shuffle(bag)
            if len(bag) > 1 and bag[-1] == self._go_last:
                bag[0], bag[-1] = bag[-1], bag[0]
            self._go_bag = bag
        self._go_last = self._go_bag.pop()
        return entries[self._go_last]

    def _go_make_pages(self, texts):
        """每页以 "* " 开头(原稿没有就补上、有了不重复),{n} = 总死亡次数。放不下一页(GO_TEXT_LINES 行)的按宽度自动分页。"""
        n = str(self.progress.deaths_total)
        pages = []
        for raw in texts:
            s = raw.replace("{n}", n).strip()
            if s.startswith("*"):
                s = s[1:].lstrip()
            lines = self._wrap("* " + s, GO_TEXT_W)
            if len(lines) > GO_TEXT_LINES:
                self.go_overflow.append(raw)
            for i in range(0, len(lines), GO_TEXT_LINES):
                chunk = lines[i:i + GO_TEXT_LINES]
                if i > 0:
                    chunk[0] = "* " + chunk[0]
                pages.append("\n".join(chunk))
        return pages

    def _go_options_visible(self):
        """再来一次 / 退出 什么时候出现: 没有翻页的话(教学关 / 老路径)一直在;有的话要最后一页打完。"""
        if self._go_pages is None:
            return True
        return self._go_page >= len(self._go_pages) - 1 and self._go_shown >= len(self._go_pages[-1])

    def _go_arrow_shown(self):
        """右下角的小三角: 后面还有页、而且这一页已经打完。"""
        return (self._go_pages is not None and self._go_page + 1 < len(self._go_pages)
                and self._go_shown >= len(self._go_pages[self._go_page]))

    def _go_press(self):
        """确认键 / 点一下: 这一页还在打字 -> 打完;打完了 -> 翻到下一页;最后一页打完选项自己就出来了。"""
        if self._go_pages is None:
            return
        page = self._go_pages[self._go_page]
        if self._go_shown < len(page):
            self._go_shown = float(len(page))
        elif self._go_page + 1 < len(self._go_pages):
            self._go_page += 1
            self._go_shown = 0.0

    def _advance_go(self, dt):
        if self._go_pages is None or not self._gameover_view():
            return
        self._go_t += dt
        page = self._go_pages[self._go_page]
        if self._go_shown < len(page):
            before = int(self._go_shown)
            self._go_shown = min(float(len(page)), self._go_shown + NARR_CPS * dt)
            if self._voice_play is not None and not self._closing:
                for ch in page[before:int(self._go_shown)]:
                    self._voice_play("talk", ch)  # 小花平时说话的声音(snd_floweytalk1)

    def _advance_narr(self, dt):
        if self._morphing():
            return  # 框还在变形,字等它到位再打
        if self._narr_pages and not self._narr_complete():
            before = int(self._narr_shown)
            page = self._narr_pages[self._narr_page]
            self._narr_shown = min(float(len(page)), self._narr_shown + NARR_CPS * dt)
            if self._voice_play is not None and not self._closing:
                for ch in page[before:int(self._narr_shown)]:
                    self._voice_play("narr", ch)  # 叙述打字声: 空格 / 标点不响、限流都在 audio 里

    def _advance_wait(self, dt):
        w = self._wait
        if isinstance(w, tuple) and w[0] == "timer":
            left = w[1] - dt
            if left <= 0:
                self._wait = None
                self._step_next()
            else:
                self._wait = ("timer", left)
        elif w == "say":
            self._say_failsafe -= dt
            if self._say_failsafe <= 0:
                self.say_finished()

    # ------------------------------------------------------------ 输入
    def _to_logic(self, pos):
        return (pos.x() * W / float(max(1, self.width())),
                pos.y() * self._canvas_h() / float(max(1, self.height())) - self._view_oy())

    def _button_rect(self, i):
        """按钮的逻辑矩形(物理 / SCALE)。"""
        return QRectF(BTN_PHYS_X[i] / float(SCALE), BTN_PHYS_Y / float(SCALE), BTN_W / float(SCALE), BTN_H / float(SCALE))

    def _close_rect(self):
        return QRectF(296, 2 - self._view_oy(), 22, 22)  # 视图坐标(×画在窗口右上角)

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            event.accept()
            return
        key = event.key()
        if self._paused:
            if key in KEY_PAUSE:
                self.resume()
            event.accept()
            return
        if self.mode in (MODE_ACT, MODE_ITEM) and key in KEY_BACK:
            self._cancel_rows()  # ACT / ITEM 子菜单里 X / Esc = 回到四个按钮那一层(Esc 在这里不关窗口,框里也不加提示)
            event.accept()
            return
        if key in KEY_PAUSE:
            if key == Qt.Key.Key_P or self.mode == MODE_WAVE:
                self.pause()
            else:
                self.close()
            event.accept()
            return
        if self.mode == MODE_WAVE:
            if key == Qt.Key.Key_Space:
                self._battle.press_jump()
            elif key in KEYS_MOVE:
                self._keys.add(key)
                self._sync_keys()
            event.accept()
            return
        if self.mode == MODE_BAR:
            if key in KEY_OK and self._bar is not None and self._bar["stop"] is None:
                self._bar_stop(lr.cursor_x(self._bar["t"], BAR_W))
            event.accept()
            return
        if self._gameover_view() and not self._go_options_visible():
            if key in KEY_OK:
                self._go_press()  # 翻页期间: 打完这页 / 下一页;选项还没出来,不会点到"再来一次"
            event.accept()
            return
        if self.mode in ROW_MODES:
            if key in KEY_UP or key in KEY_LEFT:
                self._move_row(-1)
            elif key in KEY_DOWN or key in KEY_RIGHT:
                self._move_row(1)
            elif key in KEY_OK:
                self._confirm_row()
            elif key in KEY_CANCEL:
                self._cancel_rows()
            event.accept()
            return
        if self.mode == MODE_MENU:
            if key in KEY_LEFT or key in KEY_UP:
                self._move_selection(-1)
            elif key in KEY_RIGHT or key in KEY_DOWN:
                self._move_selection(1)
            elif key in KEY_OK:
                self._press_ok()
        elif self.mode == MODE_SCRIPT and key in KEY_OK:
            self._press_ok()
        event.accept()

    def keyReleaseEvent(self, event):
        if event.isAutoRepeat():
            event.accept()
            return
        self._keys.discard(event.key())
        self._sync_keys()
        event.accept()

    def _sync_keys(self):
        if self._battle is None:
            return
        inp = self._battle.inp
        inp.up = any(k in self._keys for k in KEY_UP)
        inp.down = any(k in self._keys for k in KEY_DOWN)
        inp.left = any(k in self._keys for k in KEY_LEFT)
        inp.right = any(k in self._keys for k in KEY_RIGHT)

    # ------------------------------------------------------------ 拖边 / 角缩放、按住小花那块区域拖动窗口
    DRAG_THRESHOLD = 4  # 按住小花那条挪动不到这么多窗口像素 = 点击,不是拖窗口
    RESIZE_EDGE = 6  # 边缘感应区宽度(窗口像素);右上角 × 按钮优先,不被感应区挡住
    EDGE_L, EDGE_R, EDGE_T, EDGE_B = 1, 2, 4, 8

    def _wave_controls_mouse(self):
        """弹幕进行中鼠标拿来控制红心: 这时不缩放、不拖窗口。"""
        return self.mode == MODE_WAVE and not self._paused and self._battle is not None

    def _on_close_button(self, pos):
        x, y = self._to_logic(pos)
        return self._close_rect().contains(QPointF(x, y))

    def _edge_at(self, pos):
        if not self._resizable or self._on_close_button(pos):
            return 0
        m, w, h = self.RESIZE_EDGE, self.width(), self.height()
        e = 0
        if pos.x() < m:
            e |= self.EDGE_L
        elif pos.x() >= w - m:
            e |= self.EDGE_R
        if pos.y() < m:
            e |= self.EDGE_T
        elif pos.y() >= h - m:
            e |= self.EDGE_B
        return e

    def _in_flowey_strip(self, pos):
        """窗口上方画小花的那一块(拖动窗口的把手)。game over 画面整窗黑底、没有这一块。"""
        if not self._resizable or self._attached or self._gameover_view() or self._on_close_button(pos):
            return False
        return pos.y() * self._canvas_h() / float(max(1, self.height())) < self._oy

    def _hover_cursor(self, pos):
        e = self._edge_at(pos)
        if e in (self.EDGE_L, self.EDGE_R):
            return Qt.CursorShape.SizeHorCursor
        if e in (self.EDGE_T, self.EDGE_B):
            return Qt.CursorShape.SizeVerCursor
        if e in (self.EDGE_L | self.EDGE_T, self.EDGE_R | self.EDGE_B):
            return Qt.CursorShape.SizeFDiagCursor
        if e:
            return Qt.CursorShape.SizeBDiagCursor
        return None

    def _begin_resize_or_drag(self, event):
        """左键按下: 在边 / 角上 -> 开始缩放;在小花那块区域 -> 开始拖窗口。返回 True = 这一下被它吃掉了。"""
        if not self._resizable or self._wave_controls_mouse():
            return False
        gp = event.globalPosition()
        e = self._edge_at(event.position())
        if e:
            self._rs = {"edges": e, "g": gp, "geo": QRect(self.geometry())}
            return True
        if self._in_flowey_strip(event.position()):
            # 按下后挪不到 DRAG_THRESHOLD 窗口像素就松开 = 普通点击(mouseReleaseEvent 里补做原来的点击逻辑);挪够了才开始拖窗口
            self._drag = {"g": gp, "pos": QPoint(self.x(), self.y()), "moved": False, "press": QPointF(event.position())}
            return True
        return False

    def _do_resize(self, gp):
        s = self._rs
        g = s["geo"]
        e = s["edges"]
        bw, bh = self._base_size(self.devicePixelRatioF())
        ratio = bh / bw
        dx, dy = gp.x() - s["g"].x(), gp.y() - s["g"].y()
        cands = []
        if e & (self.EDGE_L | self.EDGE_R):
            cands.append(g.width() + (dx if e & self.EDGE_R else -dx))
        if e & (self.EDGE_T | self.EDGE_B):
            cands.append((g.height() + (dy if e & self.EDGE_B else -dy)) / ratio)
        w = max(cands, key=lambda v: abs(v - g.width())) if cands else g.width()
        w = int(max(self.minimumWidth(), min(self.maximumWidth(), round(w))))
        h = int(round(w * ratio))
        x = g.right() + 1 - w if e & self.EDGE_L else g.x()
        y = g.bottom() + 1 - h if e & self.EDGE_T else g.y()
        self.setGeometry(x, y, w, h)

    def _end_resize_or_drag(self):
        was = self._rs is not None
        d = self._drag
        self._rs = None
        self._drag = None
        if d is not None and not d["moved"]:
            self._handle_click(d["press"])  # 没挪够: 当普通点击处理(和第 8 轮之前一样,比如脚本画面点一下推进台词)
        if was:
            self._clamp_to_screen()
            self.zoom_changed.emit(float(self._zoom))
        return was

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and (self._rs is not None or self._drag is not None):
            self._end_resize_or_drag()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event):
        if self._rs is None and not self._wave_controls_mouse():
            self.unsetCursor()
        super().leaveEvent(event)

    def mouseMoveEvent(self, event):
        if self._rs is not None:
            self._do_resize(event.globalPosition())
            return
        if self._drag is not None:
            d = self._drag
            delta = event.globalPosition() - d["g"]
            if not d["moved"]:
                if (delta.x() ** 2 + delta.y() ** 2) ** 0.5 < self.DRAG_THRESHOLD:
                    return
                d["moved"] = True
            self.move(d["pos"] + delta.toPoint())
            return
        if self._resizable and not self._wave_controls_mouse():
            cur = self._hover_cursor(event.position())
            if cur is not None:
                self.setCursor(cur)
            else:
                self._apply_cursor()
        x, y = self._to_logic(event.position())
        if self.mode == MODE_WAVE and not self._paused and self._battle is not None:
            self._battle.point_to(x, y)
            return
        hover = self._close_rect().contains(QPointF(x, y))
        if hover != self._hover_close:
            self._hover_close = hover
            self.update()
        if self.mode in ROW_MODES and not self._paused:
            for i, r in enumerate(self._row_rects()):
                if r.contains(QPointF(x, y)) and i != self._row_sel and self._rows()[i][1]:
                    self._row_sel = i
                    self._ui("move")
                    self.update()
                    break
        if self.mode == MODE_MENU and not self._paused:
            for i in range(len(BUTTON_NAMES)):
                if self._button_rect(i).contains(QPointF(x, y)) and i != self._sel:
                    self._sel = i
                    self._ui("move")
                    self.update()
                    break

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if self._begin_resize_or_drag(event):
            return
        self._handle_click(event.position())

    def _handle_click(self, pos):
        x, y = self._to_logic(pos)
        pt = QPointF(x, y)
        if time.perf_counter() - self._opened_at < self._click_grace_s:
            return
        if self._paused:
            self.resume()
            return
        if self.mode == MODE_WAVE and self._battle is not None:
            self._battle.press_jump()
            self._battle.point_to(x, y)
            return
        if self.mode == MODE_BAR:
            if self._bar is not None and self._bar["stop"] is None:
                self._bar_stop(lr.cursor_x(self._bar["t"], BAR_W))
            return
        if self._close_rect().contains(pt):
            self._ui("select")
            self.close()
            return
        if self._gameover_view() and not self._go_options_visible():
            self._go_press()
            return
        if self.mode in ROW_MODES:
            for i, r in enumerate(self._row_rects()):
                if r.contains(pt):
                    if self._rows()[i][1]:  # 置灰的行点了没反应(也不选中)
                        self._row_sel = i
                        self._confirm_row(i)
                    return
            return
        if self.mode == MODE_MENU:
            for i in range(len(BUTTON_NAMES)):
                if self._button_rect(i).contains(pt):
                    self._sel = i
                    self._activate_button(i)
                    return
        elif self.mode == MODE_SCRIPT:
            self._press_ok()

    # ------------------------------------------------------------ 绘制
    def paintEvent(self, event):
        img = self.render_frame()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.drawImage(QRect(0, 0, self.width(), self.height()), img)
        p.end()

    def _font(self, size):
        f = self._fonts.get(size)
        if f is None:
            font = pixel_font(int(round(size * SCALE)))
            f = (font, QFontMetrics(font))
            self._fonts[size] = f
        return f

    def _text_width(self, s, size=FS):
        return self._font(size)[1].horizontalAdvance(s) / float(SCALE)

    def _text(self, p, s, x, y, size=FS, color=WHITE, align="left", alpha=1.0):
        font, fm = self._font(size)
        px = int(round(x * SCALE))
        py = int(round((y + self._draw_oy) * SCALE))
        if align == "center":
            px -= fm.horizontalAdvance(s) // 2
        elif align == "right":
            px -= fm.horizontalAdvance(s)
        p.save()
        p.resetTransform()
        p.setFont(font)
        p.setPen(QColor(color))
        if alpha < 1.0:
            p.setOpacity(max(0.0, alpha))
        p.drawText(QPoint(px, py), s)
        p.restore()

    @staticmethod
    def _wrap_tokens(para):
        """切成换行的最小单位: 一串连续的英文字母 / 数字 / 标点(中间没有空格)算一个词,不拆;空格单独一块;汉字等其它字符一个字一块(逐字换行)。"""
        toks, word = [], ""
        for ch in para:
            if ch == " " or ord(ch) > 0x2E7F or ch in "\t":
                if word:
                    toks.append(word)
                    word = ""
                toks.append(ch)
            else:
                word += ch
        if word:
            toks.append(word)
        return toks

    def _wrap(self, s, max_w):
        """按宽度折行: 英文在空格处换("Howdy! I'm FLOWEY." 不会断成 FLOWE / Y),单词比一整行还长才硬拆;中文逐字换。行首不留空格。"""
        lines = []
        for para in s.split("\n"):
            cur = ""
            for tok in self._wrap_tokens(para):
                if tok == " " and not cur:
                    continue  # 折行后行首的空格不要
                t = cur + tok
                if self._text_width(t.rstrip(" ")) <= max_w:
                    cur = t
                    continue
                if tok == " ":  # 空格放不下: 这一行到此为止,空格丢掉
                    lines.append(cur)
                    cur = ""
                    continue
                if cur.strip():
                    lines.append(cur.rstrip(" "))
                    cur = ""
                # 这个词自己占不满也许放得下一行; 放不下(比一行还长)才逐字硬拆
                if self._text_width(tok) <= max_w:
                    cur = tok
                    continue
                for ch in tok:
                    if cur and self._text_width(cur + ch) > max_w:
                        lines.append(cur)
                        cur = ch
                    else:
                        cur += ch
            lines.append(cur.rstrip(" "))
        return lines

    def _phys_image(self, p, img, x, y):
        """按物理像素 1x 画位图(不受 p.scale 影响)。"""
        p.save()
        p.resetTransform()
        p.drawImage(QPoint(int(x), int(y + self._draw_oy * SCALE)), img)
        p.restore()

    def render_frame(self):
        """把当前画面画进 320*2 x 300*2 的 QImage 并返回(测试直接用它取色)。"""
        self._fit_height()
        img = self._frame
        img.fill(QColor(0, 0, 0))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.scale(SCALE, SCALE)
        self._draw_oy = 0.0
        if self._gameover_view():
            self._draw_gameover(p)
            self._draw_overlay(p)
            self._draw_close(p)
            p.end()
            return img
        voy = self._view_oy()
        self._draw_oy = float(voy)
        p.translate(0, voy)
        fighting = self._in_fight_view()
        if fighting:
            self._draw_status(p)
        bx, by, bw, bh = [int(round(v)) for v in self._cur_arena_rect()]
        white = QColor(WHITE)
        p.fillRect(bx - 3, by - 3, bw + 6, 3, white)
        p.fillRect(bx - 3, by + bh, bw + 6, 3, white)
        p.fillRect(bx - 3, by - 3, 3, bh + 6, white)
        p.fillRect(bx + bw, by - 3, 3, bh + 6, white)
        self._draw_box_content(p, bx, by, bw, bh)
        if fighting and self._tut is None:
            self._draw_buttons(p)
        p.translate(0, -voy)
        self._draw_oy = 0.0
        if not self._attached:
            self._draw_flowey_preview(p)
            self._draw_speaker_pellets(p)
        self._draw_tut_pellet(p)
        self._draw_overlay(p)
        self._draw_close(p)
        p.end()
        return img

    def _draw_gameover(self, p):
        """原版 GAME OVER 大字 + 一行叙述 + 选项(选中项前面放红心);黑底,别的都不画。"""
        img_y, narr_y, row0 = self._go_layout()
        self._phys_image(p, self._assets.gameover, 0, img_y * SCALE)
        if self._go_pages is not None:
            shown = self._go_pages[self._go_page][:int(self._go_shown)]
            for i, line in enumerate(shown.split("\n")[:GO_TEXT_LINES]):
                self._text(p, line, GO_TEXT_X, narr_y + i * 14, FS, WHITE, "left")
            if self._go_arrow_shown() and int(self._go_t / GO_ARROW_BLINK_S) % 2 == 0:
                self._draw_go_arrow(p, narr_y)
        elif self._narr_pages:
            lines = self._narr_pages[0].split("\n")
            for i, line in enumerate(lines[:2]):
                self._text(p, line, 160, narr_y + i * 14, FS, WHITE, "center")
        if not self._go_options_visible():
            return
        for i, ((label, enabled), r) in enumerate(zip(self._rows(), self._row_rects())):
            sel = i == self._row_sel and enabled
            self._text(p, label, 160, r.y() + 13, FS, YELLOW if sel else WHITE, "center")
            if sel:
                w = self._text_width(label)
                self._phys_image(p, self._battle_assets.heart, int((160 - w / 2.0 - 22) * SCALE), int((r.y() + HEART_DY) * SCALE))

    def _go_arrow_rect(self, narr_y):
        """翻页小三角(逻辑坐标): 文字区右下角,比字小(6 x 5)。"""
        right = GO_TEXT_X + GO_TEXT_W
        bottom = narr_y + (GO_TEXT_LINES - 1) * 14 + 3
        return QRectF(right - 6, bottom - 5, 6, 5)

    def _draw_go_arrow(self, p, narr_y):
        r = self._go_arrow_rect(narr_y)
        p.save()
        p.resetTransform()
        k = SCALE
        y0 = (r.y() + self._draw_oy) * k
        from PyQt6.QtGui import QPolygonF
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(WHITE))
        p.drawPolygon(QPolygonF([QPointF(r.x() * k, y0), QPointF((r.x() + r.width()) * k, y0),
                                 QPointF((r.x() + r.width() / 2.0) * k, y0 + r.height() * k)]))
        p.restore()

    def _in_fight_view(self):
        """要不要画 LV/HP 行、按钮、预览里的小花占位框(时间线画面上都没有)。"""
        return self._rows_kind != "timeline"

    def _cur_arena_rect(self):
        """画的那个框:一波弹幕进行中是 Battle 自己的框(会缩),其余时候是窗口自己的框(叙述/变形)。"""
        if self._battle is not None:
            return self._battle.arena.rect()
        return self._arena.rect()

    def _shown_hp(self):
        if self._hp_override is not None:
            return self._hp_override
        return self._battle.hp if self._battle is not None else self.ls.hp

    def _draw_status(self, p):
        ls = self.ls
        hp = self._shown_hp()
        self._text(p, "LV %d" % D.LV_DISPLAY, 16, STATUS_Y)
        self._text(p, "HP", 76, STATUS_Y)
        bar_w = int(round(ls.max_hp * 1.5))
        x = 96
        p.fillRect(x, STATUS_Y - 11, bar_w, 12, QColor(HP_LOST))
        fill = int(round(bar_w * max(0, hp) / float(ls.max_hp)))
        if fill > 0:
            p.fillRect(x, STATUS_Y - 11, fill, 12, QColor(YELLOW))
        self._text(p, "%d / %d" % (max(0, hp), ls.max_hp), x + bar_w + 8, STATUS_Y)

    def _draw_box_content(self, p, bx, by, bw, bh):
        """框里的东西:叙述阶段 = 叙述文字(打字机);FIGHT = 攻击条 + 光标;一波弹幕 = 警告线/颗粒/红心。"""
        if self._morphing():
            return
        if self._battle is not None:
            self._draw_wave(p, bx, by, bw, bh)
            return
        if self.mode == MODE_BAR and self._bar is not None:
            self._draw_bar(p, bx, by)
            return
        if self._rows_kind is not None and self.mode in ROW_MODES:
            self._draw_rows(p, bx, by, bw, bh)
            return
        if self._narr_pages:
            page = self._narr_pages[self._narr_page]
            shown = page[: int(self._narr_shown)]
            for i, line in enumerate(shown.split("\n")):
                self._text(p, line, bx + 12, by + 18 + i * 15, FS, WHITE)
            if self._narr_complete() and self.mode == MODE_SCRIPT and self._wait == "ok":
                self._text(p, "▼", bx + bw - 14, by + bh - 6, FS, MUTED)

    def _draw_rows(self, p, bx, by, bw, bh):
        """子菜单/结束画面的选项行(选中的前面放红心);结束类画面上面先放一行旁白。"""
        if self._rows_kind in END_KINDS and self._narr_pages:
            first = self._narr_pages[0].split("\n")[0]
            self._text(p, first, bx + 12, by + (14 if self._rows_kind == "timeline" else 16), FS, WHITE)
        for i, ((label, enabled), r) in enumerate(zip(self._rows(), self._row_rects())):
            color = WHITE if enabled else "#505050"
            self._text(p, label, r.x() + 4, r.y() + 13, FS, color)
            if i == self._row_sel and enabled:
                self._phys_image(p, self._battle_assets.heart, int((r.x() - 14) * SCALE), int((r.y() + HEART_DY) * SCALE))
        if self._rows_kind == "timeline":  # 最下面一行灰色的"待续": 不是选项(不在 _rows 里),红心不会停在它上面、点它没反应
            rects = self._row_rects()
            last = rects[-1] if rects else QRectF(bx + 84, by + 21, 120, 13)
            y = by + self._timeline_baseline(len(rects))
            self._text(p, D.TIMELINE_TAIL, last.x() + 4, y, FS, "#505050")

    def _draw_bar(self, p, bx, by):
        """攻击条:target.png 贴在文本框正中(物理像素 1x),光标从左走到右。"""
        ox = bx * SCALE + (TEXT_BOX[2] * SCALE - BAR_W) // 2
        oy = by * SCALE + (TEXT_BOX[3] * SCALE - self._assets.target.height()) // 2
        self._phys_image(p, self._assets.target, ox, oy)
        bar = self._bar
        x = lr.cursor_x(bar["t"], BAR_W) if bar["stop"] is None else min(bar["stop"], BAR_W)
        period = CURSOR_FLICKER_S if bar["stop"] is None else CURSOR_FLICKER_S / 2
        flick = int(bar["flash"] / period) % 2 if bar["stop"] is not None else int(bar["t"] / period) % 2
        cur = self._assets.cursors[flick]
        self._phys_image(p, cur, ox + int(x) - cur.width() // 2, oy)

    def _draw_wave(self, p, bx, by, bw, bh):
        snap = self._battle.snapshot()
        p.save()
        p.setClipRect(QRect(bx, by, bw, bh))
        self._draw_warnings(p, snap)
        self._draw_pellets(p, snap, speaker=False)  # 不是从小花发出的: 只在框里画
        p.restore()
        self._draw_soul(p, snap)

    def _draw_tut_pellet(self, p):
        """教学关悬着 / 掉着的友谊颗粒(还没进框): 画在小花脸旁边到框顶之间,到框顶就交给战斗(那时它已经是战斗里的颗粒)。"""
        tp = getattr(self, "_tut_pellet", None)
        if tp is None or self._gameover_view():
            return
        img = self._battle_assets.pellet("white")
        half = 6.0 * D.LEVEL_TUNE["pellet_size"] * PELLET_DRAW_K
        p.save()
        p.translate(0, self._view_oy())
        p.translate(tp["x"], tp["y"])
        p.rotate(90.0)
        p.drawImage(QRectF(-half, -half, half * 2, half * 2), img)
        p.restore()

    def _draw_speaker_pellets(self, p):
        """从小花(发射点)发出的颗粒(fan 等): 在小花和框之间那一段也画出来,看得见它们从小花那里飞进框。画在小花图下面一条之外、
        白气泡之上(小花图画完以后再画,所以盖在小花图上: 出生点在他身上也看得见)。裁剪: 左右仍限在框的宽度内、框下面照旧裁掉,
        只把上沿放宽到窗口最上面。判定不变(红心只在框里,框外的颗粒打不到人)。p 此时在窗口坐标(没有 view 偏移)。"""
        if self._battle is None or self._morphing() or self._gameover_view():
            return
        snap = self._battle.snapshot()
        if not any(pv.from_speaker for pv in snap.pellets):
            return
        bx, by, bw, bh = [int(round(v)) for v in self._cur_arena_rect()]
        voy = self._view_oy()
        p.save()
        p.translate(0, voy)
        p.setClipRect(QRect(bx, -voy, bw, by + bh + voy))
        self._draw_pellets(p, snap, speaker=True)
        p.restore()

    def _draw_warnings(self, p, snap):
        color = QColor(YELLOW)
        for line, t in snap.warnings:
            if int(math.floor(t * 10)) % 2:
                continue
            x1, y1, x2, y2 = [int(round(v)) for v in line]
            if y1 == y2:
                for x in range(min(x1, x2), max(x1, x2), 7):
                    p.fillRect(x, y1, 4, 1, color)
            else:
                for y in range(min(y1, y2), max(y1, y2), 7):
                    p.fillRect(x1, y, 1, 4, color)

    def _draw_pellets(self, p, snap, speaker=None):
        """speaker: None = 全画;False = 只画不是从小花发出的;True = 只画从小花发出的。"""
        blink_off = int(math.floor(snap.el * 10)) % 2 == 0
        for pv in snap.pellets:
            if speaker is not None and bool(pv.from_speaker) != speaker:
                continue
            if pv.waiting and blink_off:
                continue
            img = self._battle_assets.pellet(pv.color)
            half = 6.0 * pv.size * PELLET_DRAW_K
            p.save()
            p.translate(pv.x, pv.y)
            p.rotate(math.degrees(pv.ang) + 90.0)
            p.drawImage(QRectF(-half, -half, half * 2, half * 2), img)
            p.restore()

    def _draw_soul(self, p, snap):
        if self._dying is not None:
            self._draw_dying(p)
            return
        if snap.iframe > 0 and int(math.floor(snap.iframe * 12)) % 2 == 0:
            return
        img = self._battle_assets.heart_blue if snap.blue else self._battle_assets.heart
        h = HEART_DRAW_K * img.width() / 2.0  # 素材 16x16 按 1:1 物理像素画(逻辑画布上 8x8)
        p.drawImage(QRectF(round(snap.soul_x - h), round(snap.soul_y - h), 2 * h, 2 * h), img)

    def _draw_dying(self, p):
        a = self._battle_assets
        d = self._dying
        if d["stage"] == "crack":
            x, y = d["pos"]
            k = HEART_DRAW_K
            p.drawImage(QRectF(round(x - 10 * k), round(y - 8 * k), a.heart_broken.width() * k, a.heart_broken.height() * k), a.heart_broken)
        else:
            for s in d["shards"]:
                k = HEART_DRAW_K
                sh = a.shards[s["i"]]
                p.drawImage(QRectF(round(s["x"] - 5 * k), round(s["y"] - 5 * k), sh.width() * k, sh.height() * k), sh)

    def _draw_buttons(self, p):
        a = self._assets
        for i, name in enumerate(BUTTON_NAMES):
            if name == "mercy" and self._shatter is not None:
                self._draw_shatter(p, BTN_PHYS_X[i], BTN_PHYS_Y)
                continue
            selected = self.mode == MODE_MENU and i == self._sel
            broken = self._button_state(name)
            img = a.button(name, selected=selected, broken=broken)
            x, y = BTN_PHYS_X[i], BTN_PHYS_Y
            if img.width() != BTN_W or img.height() != BTN_H:  # act_broken 是 112x44:按中心对齐
                x -= (img.width() - BTN_W) // 2
                y -= (img.height() - BTN_H) // 2
            self._phys_image(p, img, x, y)
            if selected:  # 选中的按钮左边那块空白位置放红心(物理 16x16)
                self._phys_image(p, self._battle_assets.heart, BTN_PHYS_X[i] + 12, BTN_PHYS_Y + 13)

    def _draw_shatter(self, p, x0, y0):
        """MERCY 按钮碎成 11 片:每片带着自己的速度飞开(物理像素),受重力往下掉。"""
        t = self._shatter["t"]
        for i, s in enumerate(self._assets.mercy_shards):
            vx = (i - 5) * 26.0
            vy = -90.0 + (i % 4) * 22.0
            dx = vx * t
            dy = vy * t + 0.5 * 600.0 * t * t
            self._phys_image(p, s, int(x0 + dx), int(y0 + dy))

    @staticmethod
    def _preview_sprites():
        """预览用的小花图(compositor.SpriteBank,第一次用到才加载,所有窗口共用一份)。"""
        s = _PREVIEW_SPRITES.get("s")
        if s is None:
            from compositor import SpriteBank

            s = SpriteBank(PREVIEW_PET_SCALE)
            _PREVIEW_SPRITES["s"] = s
        return s

    # ------------------------------------------------------------ 窗口里的小花 <-> 桌面真小花对位
    FEET_Y = FLOWEY_BOX[1] + FLOWEY_BOX[3]  # 窗口里小花脚底的 y(逻辑坐标;小花图的底边 = 地面)

    def flowey_anchor_screen(self):
        """窗口里画的那朵小花此刻在屏幕上的位置: (身体水平中心, 脚底) 的屏幕坐标。身体中心 = 框的中心 BOX_CX(见 _flowey_x0f),
        所以只和窗口位置、窗口缩放有关,换表情 / 抖动不影响。"""
        return (self.x() + D.BOX_CX * self.width() / float(W),
                self.y() + self.FEET_Y * self.height() / float(max(1, self._canvas_h())))

    def move_flowey_to(self, cx, feet_y, avail=None):
        """把窗口摆到"窗口里的小花正好落在屏幕上的 (cx, feet_y)"(像小花没动、他身后一下子变黑);放不下就夹回 avail(屏幕可用区域,
        QRect)里,这时小花会跟着偏一点。返回最终窗口左上角。"""
        x = int(round(cx - D.BOX_CX * self.width() / float(W)))
        y = int(round(feet_y - self.FEET_Y * self.height() / float(max(1, self._canvas_h()))))
        if avail is not None:
            x = max(avail.left(), min(x, avail.right() + 1 - self.width()))
            y = max(avail.top(), min(y, avail.bottom() + 1 - self.height()))
        self.move(x, y)
        return x, y

    def _flowey_x0f(self):
        """预览里小花图的左边(逻辑坐标,浮点): 让小花身体的水平中心(neutral 那一帧里有颜色的像素的左右边界中点)正好落在框的
        中心 BOX_CX。进窗口时算一次,之后固定(换表情 / 钻土 / 抖动都不改它)。"""
        v = getattr(self, "_flowey_x0_cache", None)
        if v is None:
            try:
                from pet_fx import body_center_x

                bcx = body_center_x(self._preview_sprites().get_face("neutral", 0)) / float(SCALE)
            except Exception:
                bcx = FLOWEY_BOX[2] / 2.0
            v = D.BOX_CX - bcx
            self._flowey_x0_cache = v
        return v

    def _flowey_dx(self):
        """预览里小花图被打时的抖动偏移(逻辑像素)。"""
        pfx = self._pfx
        if pfx["shake"] > 0:
            return int(round(4 * math.sin(pfx["shake"] * 60) * min(1.0, pfx["shake"] / 0.5)))
        return 0

    def _flowey_burrow_index(self):
        """预览里钻土进行到哪一帧(appear_neutral 的帧序号);没在钻 None。和桌面小花同一个节奏(pet_fx.burrow_frame_index)。"""
        b = self._pfx["burrow"]
        return None if b is None else burrow_frame_index(b["t"], len(self._preview_sprites().appear_neutral_frames))

    def _draw_flowey_preview(self, p):
        """预览(没有真小花): 窗口上方那一条画真的小花图(assets/faces 的表情)+ 白气泡 + 挨刀时的演出。"""
        x0f = self._flowey_x0f()
        x0, y0, w, h = int(x0f), FLOWEY_BOX[1], FLOWEY_BOX[2], FLOWEY_BOX[3]
        sprites = self._preview_sprites()
        pfx = self._pfx
        dx = self._flowey_dx()
        idx = self._flowey_burrow_index()
        face = self._flowey_face if isinstance(self._flowey_face, str) else "neutral"
        if idx is not None:
            pm = sprites.appear_neutral_frames[idx]
        elif face == "neutral":
            pm = sprites.get_face("smile", 0)  # 默认表情 = 桌面上那张正常的 smile(静止,不做待机动画);台词里写 neutral 的也画 smile
        else:
            pm = sprites.get_face(face, 0)  # 台词 / 演出指定了别的表情: 照旧换,说完(face 回到 "neutral")再回 smile
        if pfx["flash"] > 0 and int(pfx["flash"] * 40) % 2 == 0:
            pm = whitened(pm)
        p.save()
        p.setClipRect(QRect(0, 0, W, y0 + h))  # 地面以下遮住(图的底边 = 地面)
        p.resetTransform()
        p.drawPixmap(int(round((x0f + dx) * SCALE)), int(y0 * SCALE), pm)
        p.restore()
        self._draw_flowey_fx(p, x0, y0, w, h)
        if self._bubble is not None:
            bx, bw = BUBBLE_PREVIEW_X, BUBBLE_PREVIEW_W
            lines = self._wrap(self._bubble[0], bw - 24)[:BUBBLE_PREVIEW_LINES]
            bh = 20 + len(lines) * 14
            by = int(y0 + h * 0.3 - bh / 2.0)  # 尖角正对小花的头
            p.save()
            p.resetTransform()  # 原版式白气泡(白底黑边、侧面正中一个指向小花的尖角),和桌面上的 LevelBubble 同一个画法
            paint_bubble(p, QRectF(bx * SCALE, by * SCALE, bw * SCALE, bh * SCALE).adjusted(1, 1, -1, -1), "left", 2.0)
            p.restore()
            left = int(self._bubble_typed)  # 逐字打出来: 整句先排好版,字一个一个出现
            for i, line in enumerate(lines):
                self._text(p, line[:max(0, left)], bx + 12, by + 19 + i * 14, FS, "#000000")
                left -= len(line)

    def _draw_flowey_fx(self, p, x0, y0, w, h):
        pfx = self._pfx
        dx = self._flowey_dx()
        if self._show_flowey_hp:
            p.fillRect(x0, y0 - 7, w, 4, QColor(HP_LOST))
            fill = int(round(w * max(0.0, pfx["hp"]) / D.FLOWEY_HP))
            if fill > 0:
                p.fillRect(x0, y0 - 7, fill, 4, QColor("#00c000"))
        for n in pfx["numbers"]:
            k = n["t"] / NUMBER_RISE_S
            self._text(p, n["text"], x0 + w / 2.0 + dx, y0 - 10 - k * 26, FS_BIG, "#ff3030", "center", alpha=1.0 - k * 0.6)
        if pfx["slash"] is not None:
            i = min(len(self._assets.slashes) - 1, int(pfx["slash"] / SLASH_FRAME_S))
            img = self._assets.slashes[i]
            self._phys_image(p, img, int((x0 + w / 2.0) * SCALE) - img.width() // 2, int((y0 + h / 2.0) * SCALE) - img.height() // 2)
        if pfx["miss"] > 0:
            m = self._assets.miss
            rise = (0.9 - pfx["miss"]) * 20
            self._phys_image(p, m, int((x0 + w / 2.0) * SCALE) - m.width() // 2, int((y0 - 12 - rise) * SCALE) - m.height())

    def _draw_overlay(self, p):
        if not self._paused:
            return
        p.fillRect(0, 0, W, self._canvas_h(), QColor(0, 0, 0, 205))
        self._text(p, "暂停中", 160, 120, FS_BIG, WHITE, "center")
        msg = "点一下窗口继续" if self._paused_by_focus else "P 或 Esc 继续"
        self._text(p, msg, 160, 146, FS, MUTED, "center")

    def _draw_close(self, p):
        color = YELLOW if self._hover_close else MUTED
        self._text(p, "×", 307, 20, FS_BIG, color, "center")

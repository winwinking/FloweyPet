# -*- coding: utf-8 -*-
"""躲颗粒战斗窗口:绘制 + 输入 + 游戏循环。规则全部在 battle_rules.py,这里
不复制任何规则,只把键鼠翻译成 Battle 的输入、把 Battle 的事件/快照画出来。

窗口类型照 ChatBox:Frameless|Tool,不用 Popup(Popup 点外面就关),
StrongFocus,不带 WindowDoesNotAcceptFocus / WA_ShowWithoutActivating
(要键盘焦点);关掉 WA_InputMethodEnabled,免得中文输入法吞掉 WASD。

画面:逻辑画布 320x300 不变,整数倍(scale,默认 2)放大、最近邻。scale 是
"物理像素倍数":窗口的 Qt 尺寸 = 320*scale / devicePixelRatio,所以系统缩放
125% 时 scale=2 仍然是每个逻辑像素 2x2 个物理像素。(dpr 为 1.5 这类除不尽的
情况窗口尺寸会四舍五入,最多错半个物理像素。)文字在 resetTransform 之后按
物理字号用 pixel_font 画。

本模块不知道 PetWindow、AudioManager、台词 JSON、stats、config(声音只是 PetWindow 传进来的
四个回调:sfx_play(名字) / sfx_stop(),菜单画面的 ui_move() / ui_select())。两种用法:
- 单独预览(tools/battle_preview.py):画虚线"小花"占位框和窗口内的占位气泡;
- 附着在小花上(attached=True,由 PetWindow 打开):不画占位框和窗口内气泡,
  say 事件只通过 said 信号交给小花本人用对话框说;发射点(speakers[0].origin)
  由 set_speaker_from_screen 用小花的屏幕位置换算,并夹到打得到框的范围内。
一局结束只发 run_finished 信号(无敌模式不发);三档历史最高由 PetWindow 在开窗时传进来、
结束时通过信号交回去存盘,窗口自己不落盘。
"""
import math
import random
import time

from PyQt6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFontMetrics, QGuiApplication, QImage, QPainter, QPolygonF
from PyQt6.QtWidgets import QWidget

import battle_rules as rules
from battle_assets import BattleAssets
from battle_lines import join_text
from fonts import pixel_font
from win_zorder import apply_topmost

W = rules.W
H = rules.H

STATE_READY = "ready"
STATE_PLAYING = "playing"
STATE_DYING = "dying"
STATE_OVER = "over"

DIFF_LABELS = rules.DIFFICULTY_LABELS  # gentle=一级 normal=二级 evil=三级(只改显示名)
STAR_GAP = 8  # READY 画面每一行"* 一级"里星号和字之间的空隙(逻辑像素)
SAY_PLACEHOLDER = "【占位】%s"
BUBBLE_SECONDS = 2.8

FRAME_MS = 16
CLICK_GRACE_S = 0.3  # 窗口刚打开的这段时间忽略鼠标点击(别把点菜单的那一下当成开局)

DEATH_HOLD_S = 0.8  # 碎心图停多久
DEATH_SHARD_S = 1.4  # 碎片飞散多久
SHARD_GRAVITY = 260.0

SPEAKER_REACH = 110  # 发射点离战斗框边缘最远这么多逻辑像素(再远颗粒飞到框之前就会被"飞太远"回收)

FS = 12  # 基础字号(逻辑像素)。fusion-pixel 的原生网格是 12px,12*整数倍最清晰
FS_BIG = 24

WHITE = "#ffffff"
MUTED = "#8e8e8e"
YELLOW = "#ffe100"
HP_LOST = "#c4161c"

KEY_UP = (Qt.Key.Key_Up, Qt.Key.Key_W)
KEY_DOWN = (Qt.Key.Key_Down, Qt.Key.Key_S)
KEY_LEFT = (Qt.Key.Key_Left, Qt.Key.Key_A)
KEY_RIGHT = (Qt.Key.Key_Right, Qt.Key.Key_D)
KEY_OK = (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Z)
KEY_PAUSE = (Qt.Key.Key_P, Qt.Key.Key_Escape)


class BattleWindow(QWidget):
    closed = pyqtSignal()
    run_finished = pyqtSignal(str, float, bool)  # 难度, 坚持秒数, 是否打破旧纪录
    difficulty_chosen = pyqtSignal(str)  # 开一局时发:这一局选的难度(PetWindow 用它记住上次的难度)
    said = pyqtSignal(str)  # 规则层的 say 事件(台词池名,如 "hit"),附着在小花上时由小花来说

    def __init__(self, difficulty="normal", practice="auto", god=False, scale=2, seed=None,
                 always_on_top=True, assets=None, parent=None, attached=False, sfx_play=None, sfx_stop=None,
                 lines=None, best=None, ui_move=None, ui_select=None):
        if difficulty not in rules.DIFF:
            raise ValueError("unknown difficulty: %r" % (difficulty,))
        if int(scale) < 1:
            raise ValueError("scale must be a positive integer")
        self._pin = always_on_top
        self._attached = bool(attached)
        self._lines = lines  # 预览用:battle_lines.BattleLines,没有就退回占位文字
        self._sfx_play = sfx_play  # callable(name) 或 None(预览没有声音)
        self._sfx_stop = sfx_stop  # callable() 立刻停掉 game over 音乐,或 None
        self._ui_move = ui_move  # callable() 菜单里移动选中项的声音(AudioManager.play_menu_move),或 None
        self._ui_select = ui_select  # callable() 确认/点 × 的声音(play_menu_select),或 None
        self._speaker_origin = (160.0, 96.0)  # 逻辑坐标;默认是网页版小花占位框的位置
        super().__init__(parent, self._window_flags())
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled, False)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self.setMouseTracking(True)
        self.setWindowTitle("躲颗粒")

        self.scale_px = int(scale)  # 物理像素倍数
        self._practice = practice
        self._god = bool(god)
        self._seed = seed
        self._assets = assets if assets is not None else BattleAssets()
        self._difficulty = difficulty
        # 难度 -> 最高坚持秒数。开窗时由 PetWindow 按 stats 里存的三档传进来(窗口自己不落盘);
        # 之后每局结束更新。
        self._best = self._clean_best(best)
        self._games = 0

        self._state = STATE_READY
        self._paused = False
        self._paused_by_focus = False
        self._menu_index = rules.DIFFICULTY_ORDER.index(difficulty)
        self._hover_close = False
        self._keys = set()
        self._bubble = None  # [text, 剩余秒数]
        self._death_t = 0.0
        self._death_pos = (0.0, 0.0)
        self._shards = []
        self._last_result = None  # (秒数, 是否破纪录)
        self._shard_rng = random.Random(0)
        self._click_grace_s = CLICK_GRACE_S
        self._opened_at = time.perf_counter()
        self._last = time.perf_counter()
        self._closing = False
        self._closed_emitted = False
        self._fonts = {}

        self._battle = self._new_battle()  # 未开始的一局,只用来给 READY 画面出快照
        self._apply_size(self._screen_dpr())
        self._frame = QImage(W * self.scale_px, H * self.scale_px, QImage.Format.Format_ARGB32_Premultiplied)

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
        """运行时切置顶:直接改 Win32 Z 序(不 setWindowFlags,免得窗口被销毁重建、闪一下),
        和 ChatBox 一样。"""
        if pin == self._pin:
            return
        self._pin = pin
        apply_topmost(self, pin)

    @property
    def attached(self):
        return self._attached

    @property
    def speaker_origin(self):
        return self._speaker_origin

    @staticmethod
    def clamp_speaker_origin(x, y, arena=rules.BASE_BOX, reach=SPEAKER_REACH):
        """把发射点夹到"颗粒飞得到框"的范围内:超出时沿"框中心 -> 发射点"这条射线
        往回收,方向不变(小花在哪个方向,颗粒就从哪个方向来)。"""
        ax, ay, aw, ah = arena
        cx, cy = ax + aw / 2.0, ay + ah / 2.0
        dx, dy = x - cx, y - cy
        k = max(abs(dx) / (aw / 2.0 + reach), abs(dy) / (ah / 2.0 + reach))
        if k > 1.0:
            dx, dy = dx / k, dy / k
        return cx + dx, cy + dy

    def screen_to_logic(self, gx, gy):
        """屏幕坐标 -> 战斗画布的逻辑坐标(320x300)。"""
        return (gx - self.x()) * W / float(max(1, self.width())), (gy - self.y()) * H / float(max(1, self.height()))

    def set_speaker_from_screen(self, gx, gy):
        """用小花在屏幕上的位置设发射点(窗口必须已经摆好位置)。返回夹过之后的逻辑坐标。
        只影响之后新开的一局;READY/结束画面时马上生效。"""
        lx, ly = self.screen_to_logic(gx, gy)
        self._speaker_origin = self.clamp_speaker_origin(lx, ly)
        if self._state in (STATE_READY, STATE_OVER) or not self._battle.running:
            self._battle = self._new_battle()
        return self._speaker_origin

    @staticmethod
    def _screen_dpr():
        screen = QGuiApplication.primaryScreen()
        return screen.devicePixelRatio() if screen is not None else 1.0

    def _sfx(self, name):
        if self._sfx_play is not None and not self._closing:  # 窗口一关就不会再有声音
            self._sfx_play(name)

    def _ui(self, kind):
        """READY / 暂停 / 结束画面的界面音效(和右键菜单同一套,受"界面音效"开关管、有去抖,
        这些都在 AudioManager 里)。局中不会走到这里。"""
        cb = self._ui_move if kind == "move" else self._ui_select
        if cb is not None and not self._closing:
            cb()

    def _stop_music(self):
        if self._sfx_stop is not None:
            self._sfx_stop()

    def _apply_size(self, dpr):
        dpr = dpr if dpr and dpr > 0 else 1.0
        self.setFixedSize(int(round(W * self.scale_px / dpr)), int(round(H * self.scale_px / dpr)))

    def center_on_screen(self):
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        g = screen.availableGeometry()
        self.move(g.x() + (g.width() - self.width()) // 2, g.y() + (g.height() - self.height()) // 2)

    def open_and_focus(self):
        """推迟到下一轮事件循环再 show/raise_/activateWindow/setFocus(和 ChatBox
        一样:避开菜单点击还没处理完的时刻)。只该由用户的明确操作触发。"""
        QTimer.singleShot(0, self._open_now)

    def _open_now(self):
        if self._closing:
            return
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)

    def showEvent(self, event):
        super().showEvent(event)
        self._apply_size(self.devicePixelRatioF())
        self._opened_at = time.perf_counter()
        self._last = time.perf_counter()
        self._timer.start()

    def closeEvent(self, event):
        self._closing = True
        self._timer.stop()
        self._stop_music()
        self._keys.clear()
        self._battle.inp.clear()
        super().closeEvent(event)
        if event.isAccepted() and not self._closed_emitted:
            self._closed_emitted = True
            self.closed.emit()

    def hideEvent(self, event):
        super().hideEvent(event)
        self._timer.stop()

    def event(self, e):
        t = e.type()
        if t == QEvent.Type.WindowDeactivate:
            self._on_focus_lost()
        elif t == QEvent.Type.WindowActivate:
            self.update()
        return super().event(e)

    # ------------------------------------------------------------ 状态
    @property
    def state(self):
        return self._state

    @property
    def paused(self):
        return self._paused

    @property
    def battle(self):
        return self._battle

    @property
    def difficulty(self):
        return self._difficulty

    @staticmethod
    def _clean_best(best):
        out = {}
        if isinstance(best, dict):  # 不是 dict(比如测试替身上的 MagicMock)就当没有
            for d in rules.DIFFICULTY_ORDER:
                v = best.get(d)
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0:
                    out[d] = float(v)
        return out

    def best_for(self, difficulty):
        return self._best.get(difficulty, 0.0)

    def _new_battle(self, seed=None):
        return rules.Battle(self._difficulty, seed=seed, practice=self._practice, god=self._god,
                            best=self._best.get(self._difficulty, 0.0),
                            speakers=[rules.Speaker(self._speaker_origin)])

    def start_game(self, point=None):
        seed = None if self._seed is None else self._seed + self._games
        self._games += 1
        self._battle = self._new_battle(seed)
        self._keys.clear()
        self._bubble = None
        self._paused = False
        self._paused_by_focus = False
        self._state = STATE_PLAYING
        self._stop_music()  # 结束画面点"再来一局"时 game over 音乐立刻停
        self.difficulty_chosen.emit(self._difficulty)
        events = self._battle.start()
        if point is not None:
            self._battle.point_to(point[0], point[1])
        self._last = time.perf_counter()
        self._handle_events(events)
        self._apply_cursor()
        self.update()

    def pause(self, by_focus=False):
        if self._state != STATE_PLAYING or self._paused:
            return
        self._paused = True
        self._paused_by_focus = by_focus
        self._keys.clear()
        self._battle.inp.clear()
        self._menu_index = 0
        self._apply_cursor()
        self.update()

    def resume(self):
        if not self._paused:
            return
        self._paused = False
        self._paused_by_focus = False
        self._last = time.perf_counter()  # 恢复时重置计时,别一帧跳太多
        self._apply_cursor()
        self.update()

    def _on_focus_lost(self):
        self._keys.clear()
        self._battle.inp.clear()
        self.pause(by_focus=True)

    def _apply_cursor(self):
        if self._state == STATE_PLAYING and not self._paused:
            self.setCursor(Qt.CursorShape.BlankCursor)
        else:
            self.unsetCursor()

    def _enter_over(self):
        self._sfx("gameover")
        self._state = STATE_OVER
        self._menu_index = 0
        self._apply_cursor()

    # ------------------------------------------------------------ 循环
    def _on_timer(self):
        now = time.perf_counter()
        dt = now - self._last
        self._last = now
        self.advance(dt)

    def advance(self, dt):
        """推进一帧。真实运行由 QTimer 带 perf_counter 的 dt 调用;测试直接喂 dt。"""
        if self._state == STATE_PLAYING and not self._paused:
            self._handle_events(self._battle.step(dt))
        elif self._state == STATE_DYING:
            self._advance_death(dt)
        if self._bubble is not None and not self._paused:
            self._bubble[1] -= dt
            if self._bubble[1] <= 0:
                self._bubble = None
        self.update()

    def _handle_events(self, events):
        for e in events:
            if e.kind == rules.EV_SAY:
                if not self._attached:
                    self._bubble = [self._bubble_text(e.data["line"]), BUBBLE_SECONDS]
                self.said.emit(e.data["line"])
            elif e.kind == rules.EV_HIT:
                self._sfx("heart_crack" if e.data["fatal"] else "hurt")
            elif e.kind == rules.EV_HEAL:
                self._sfx("heal")
            elif e.kind == rules.EV_SOUL_BLUE:
                self._sfx("soul_blue_fall")
            elif e.kind == rules.EV_DEATH:
                self._on_death(e.data)

    def _bubble_text(self, line):
        """预览窗口里气泡的文字:有台词池就抽一句,读不到再退回占位文字。"""
        if self._lines is not None:
            entry = self._lines.pick(line)
            if entry is not None:
                return join_text(entry)  # 各段拼起来显示
        return SAY_PLACEHOLDER % line

    def _on_death(self, data):
        snap = self._battle.snapshot()
        self._death_pos = (snap.soul_x, snap.soul_y)
        self._death_t = 0.0
        self._shards = []
        self._state = STATE_DYING
        self._keys.clear()
        self._battle.inp.clear()
        self._best[self._difficulty] = self._battle.best
        self._last_result = (data["time"], bool(data["is_record"]))
        self._apply_cursor()
        if not self._god:  # 无敌(测试)模式不记纪录
            self.run_finished.emit(self._difficulty, float(data["time"]), bool(data["is_record"]))

    def _advance_death(self, dt):
        before = self._death_t
        self._death_t += dt
        if before < DEATH_HOLD_S <= self._death_t:
            self._sfx("heart_shatter")  # 和碎片出现在画面上同一帧
            x, y = self._death_pos
            for i in range(len(self._assets.shards)):
                self._shards.append({
                    "i": i, "x": x, "y": y,
                    "vx": self._shard_rng.uniform(-80.0, 80.0),
                    "vy": self._shard_rng.uniform(-130.0, -40.0),
                })
        if self._death_t >= DEATH_HOLD_S:
            for s in self._shards:
                s["vy"] += SHARD_GRAVITY * dt
                s["x"] += s["vx"] * dt
                s["y"] += s["vy"] * dt
        if self._death_t >= DEATH_HOLD_S + DEATH_SHARD_S:
            self._enter_over()

    # ------------------------------------------------------------ 菜单行
    def _rows(self):
        """当前画面上的可选行:[(标签, 逻辑矩形)]。绘制和鼠标命中共用。"""
        if self._state == STATE_READY:
            labels, y0, step = [DIFF_LABELS[d] for d in rules.DIFFICULTY_ORDER], 192, 28
        elif self._state == STATE_PLAYING and self._paused:
            labels, y0, step = ["继续", "退出"], 204, 36
        elif self._state == STATE_OVER:
            labels, y0, step = ["再来一局", "退出"], 222, 32
        else:
            return []
        return [(lab, QRectF(76, y0 + i * step - 22, 168, 28)) for i, lab in enumerate(labels)]

    def _close_rect(self):
        return QRectF(296, 2, 22, 22)

    def _close_visible(self):
        return not (self._state == STATE_PLAYING and not self._paused)

    def _activate_row(self, index):
        rows = self._rows()
        if not (0 <= index < len(rows)):
            return
        label = rows[index][0]
        self._ui("select")
        if self._state == STATE_READY:
            self._difficulty = rules.DIFFICULTY_ORDER[index]
            self._menu_index = index
            self._battle = self._new_battle()
            self.start_game()
        elif self._state == STATE_PLAYING and self._paused:
            if label == "继续":
                self.resume()
            else:
                self.close()
        elif self._state == STATE_OVER:
            if label == "再来一局":
                self.start_game()
            else:
                self.close()

    def _move_selection(self, delta):
        rows = self._rows()
        if not rows:
            return
        before = self._menu_index
        self._menu_index = (self._menu_index + delta) % len(rows)
        if self._menu_index != before:
            self._ui("move")
        if self._state == STATE_READY:
            self._difficulty = rules.DIFFICULTY_ORDER[self._menu_index]
            self._battle = self._new_battle()
        self.update()

    # ------------------------------------------------------------ 输入
    def _to_logic(self, pos):
        return pos.x() * W / float(max(1, self.width())), pos.y() * H / float(max(1, self.height()))

    def _sync_keys(self):
        inp = self._battle.inp
        inp.up = any(k in self._keys for k in KEY_UP)
        inp.down = any(k in self._keys for k in KEY_DOWN)
        inp.left = any(k in self._keys for k in KEY_LEFT)
        inp.right = any(k in self._keys for k in KEY_RIGHT)

    def keyPressEvent(self, event):
        if event.isAutoRepeat():
            event.accept()
            return
        key = event.key()
        playing = self._state == STATE_PLAYING and not self._paused
        if playing:
            if key in KEY_PAUSE:
                self.pause()
            elif key == Qt.Key.Key_Space:
                self._battle.press_jump()
            elif key in KEY_UP + KEY_DOWN + KEY_LEFT + KEY_RIGHT:
                self._keys.add(key)
                self._sync_keys()
            event.accept()
            return
        if self._state == STATE_DYING:
            event.accept()
            return
        if key in KEY_UP:
            self._move_selection(-1)
        elif key in KEY_DOWN:
            self._move_selection(1)
        elif key in KEY_OK:
            self._activate_row(self._menu_index)
        elif key == Qt.Key.Key_Escape:
            if self._state == STATE_PLAYING and self._paused:
                self.resume()
            else:  # READY / OVER:退出
                self.close()
        elif key == Qt.Key.Key_P and self._state == STATE_PLAYING and self._paused:
            self.resume()
        event.accept()

    def keyReleaseEvent(self, event):
        if event.isAutoRepeat():
            event.accept()
            return
        self._keys.discard(event.key())
        self._sync_keys()
        event.accept()

    def mouseMoveEvent(self, event):
        x, y = self._to_logic(event.position())
        if self._state == STATE_PLAYING and not self._paused:
            self._battle.point_to(x, y)
            return
        hover = self._close_visible() and self._close_rect().contains(QPointF(x, y))
        if hover != self._hover_close:
            self._hover_close = hover
            self.update()
        for i, (_, r) in enumerate(self._rows()):
            if r.contains(QPointF(x, y)) and i != self._menu_index:
                self._menu_index = i
                self._ui("move")
                if self._state == STATE_READY:
                    self._difficulty = rules.DIFFICULTY_ORDER[i]
                    self._battle = self._new_battle()
                self.update()
                break

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        x, y = self._to_logic(event.position())
        pt = QPointF(x, y)
        if self._state == STATE_PLAYING and not self._paused:
            self._battle.press_jump()
            self._battle.point_to(x, y)
            return
        if time.perf_counter() - self._opened_at < self._click_grace_s:
            return
        if self._close_visible() and self._close_rect().contains(pt):
            self._ui("select")
            self.close()
            return
        for i, (_, r) in enumerate(self._rows()):
            if r.contains(pt):
                self._menu_index = i
                self._activate_row(i)
                return
        if self._state == STATE_PLAYING and self._paused:
            self.resume()  # 暂停时点任何别处 = 继续
        # READY / OVER 点空白处不做事:只有点行才开局,避免误触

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
            font = pixel_font(int(round(size * self.scale_px)))
            f = (font, QFontMetrics(font))
            self._fonts[size] = f
        return f

    def _text_width(self, s, size=FS):
        return self._font(size)[1].horizontalAdvance(s) / float(self.scale_px)

    def _text(self, p, s, x, y, size=FS, color=WHITE, align="left", alpha=1.0):
        """在 resetTransform 之后按物理像素/物理字号画字。x,y 是逻辑坐标(y 是基线)。"""
        font, fm = self._font(size)
        px = int(round(x * self.scale_px))
        py = int(round(y * self.scale_px))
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

    def render_frame(self):
        """把当前画面画进 320*scale x 300*scale 的 QImage 并返回(测试直接用它取色)。"""
        S = self.scale_px
        img = self._frame
        img.fill(QColor(0, 0, 0))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        p.scale(S, S)
        snap = self._battle.snapshot()
        bx, by = int(round(snap.arena[0])), int(round(snap.arena[1]))
        bw, bh = int(round(snap.arena[2])), int(round(snap.arena[3]))

        self._draw_hud(p, snap)
        if not self._attached:
            self._draw_speaker_box(p)
            self._draw_bubble(p)
        # 战斗框:3 像素白边画在框外面
        white = QColor(WHITE)
        p.fillRect(bx - 3, by - 3, bw + 6, 3, white)
        p.fillRect(bx - 3, by + bh, bw + 6, 3, white)
        p.fillRect(bx - 3, by - 3, 3, bh + 6, white)
        p.fillRect(bx + bw, by - 3, 3, bh + 6, white)

        p.save()
        p.setClipRect(QRect(bx, by, bw, bh))
        if self._state != STATE_OVER:  # 结束画面不再画停在那儿的颗粒
            self._draw_warnings(p, snap)
            self._draw_pellets(p, snap)
        p.restore()
        self._draw_soul(p, snap)

        if snap.flash_t > 0 and snap.flash:
            self._text(p, snap.flash, bx + bw / 2.0, by + 22, FS, WHITE, "center", alpha=min(1.0, snap.flash_t))
        self._draw_overlay(p, snap, bx, by, bw, bh)
        self._draw_close(p)
        self._draw_bottom(p, snap)
        p.end()
        return img

    def _draw_hud(self, p, snap):
        x = 8
        self._text(p, "HP %d / %d" % (snap.hp, snap.max_hp), x, 18)
        p.fillRect(x, 22, 104, 10, QColor(HP_LOST))
        fill = int(round(104 * max(0, snap.hp) / float(snap.max_hp)))
        if fill > 0:
            p.fillRect(x, 22, fill, 10, QColor(YELLOW))
        self._text(p, "坚持 %.1f 秒" % snap.el, x, 54)
        shown_best = max(self._best.get(self._difficulty, 0.0),
                         snap.el if (snap.running and not snap.god) else 0.0)
        self._text(p, "最高 %.1f 秒" % shown_best, x, 72, FS, MUTED)
        tag = DIFF_LABELS.get(snap.difficulty, snap.difficulty) + ("·无敌" if snap.god else "")
        if self._practice != "auto":
            tag += "·练" + self._practice
        self._text(p, tag, x, 90, FS, MUTED)

    def _draw_speaker_box(self, p):
        color = QColor("#6a6a6a")
        x0, y0, w, h = 126, 10, 68, 86
        for x in range(x0, x0 + w, 6):
            seg = min(3, x0 + w - x)
            p.fillRect(x, y0, seg, 1, color)
            p.fillRect(x, y0 + h - 1, seg, 1, color)
        for y in range(y0, y0 + h, 6):
            seg = min(3, y0 + h - y)
            p.fillRect(x0, y, 1, seg, color)
            p.fillRect(x0 + w - 1, y, 1, seg, color)
        self._text(p, "小花", x0 + w / 2.0, 50, FS, MUTED, "center")
        self._text(p, "占位", x0 + w / 2.0, 68, FS, "#6a6a6a", "center")

    def _wrap(self, s, max_w):
        lines, cur = [], ""
        for ch in s:
            t = cur + ch
            if self._text_width(t) > max_w and cur:
                lines.append(cur)
                cur = ch
            else:
                cur = t
        if cur:
            lines.append(cur)
        return lines[:4]

    def _draw_bubble(self, p):
        if self._bubble is None:
            return
        bx, by, bw = 204, 14, 92
        lines = self._wrap(self._bubble[0], bw - 14)
        bh = 14 + len(lines) * 14
        p.fillRect(bx, by, bw, bh, QColor(WHITE))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(WHITE))
        p.drawPolygon(QPolygonF([QPointF(bx, by + 12), QPointF(bx - 8, by + 18), QPointF(bx, by + 22)]))
        for i, line in enumerate(lines):
            self._text(p, line, bx + 7, by + 18 + i * 14, FS, "#000000")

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

    def _draw_pellets(self, p, snap):
        blink_off = int(math.floor(snap.el * 10)) % 2 == 0
        for pv in snap.pellets:
            if pv.waiting and blink_off:
                continue
            img = self._assets.pellet(pv.color)
            half = 6.0 * pv.size
            p.save()
            p.translate(pv.x, pv.y)
            p.rotate(math.degrees(pv.ang) + 90.0)  # 颗粒固定跟着运动方向转
            p.drawImage(QRectF(-half, -half, half * 2, half * 2), img)
            p.restore()

    def _draw_soul(self, p, snap):
        a = self._assets
        if self._state == STATE_DYING:
            x, y = self._death_pos
            if self._death_t < DEATH_HOLD_S:
                p.drawImage(QPoint(int(round(x - 10)), int(round(y - 8))), a.heart_broken)
            else:
                for s in self._shards:
                    p.drawImage(QPoint(int(round(s["x"] - 5)), int(round(s["y"] - 5))), a.shards[s["i"]])
            return
        if self._state == STATE_OVER or self._state == STATE_READY or (self._state == STATE_PLAYING and self._paused):
            return  # 菜单画面里不画红心(选中行前面那颗是菜单光标)
        if snap.iframe > 0 and int(math.floor(snap.iframe * 12)) % 2 == 0:
            return
        img = a.heart_blue if snap.blue else a.heart
        p.drawImage(QPoint(int(round(snap.soul_x - 8)), int(round(snap.soul_y - 8))), img)

    def _draw_overlay(self, p, snap, bx, by, bw, bh):
        if self._state == STATE_READY:
            title = "躲颗粒"
        elif self._state == STATE_PLAYING and self._paused:
            title = "暂停中"
        elif self._state == STATE_OVER:
            title = "被打倒了"
        else:
            return
        p.fillRect(bx, by, bw, bh, QColor(0, 0, 0, 205))
        cx = bx + bw / 2.0
        self._text(p, title, cx, by + 30, FS_BIG, WHITE, "center")
        if self._state == STATE_READY:
            self._text(p, "选难度,空格或点击开始", cx, by + 52, FS, MUTED, "center")
        elif self._state == STATE_OVER and self._last_result is not None:
            secs, record = self._last_result
            self._text(p, "坚持了 %.1f 秒" % secs, cx, by + 52, FS, WHITE, "center")
            if record:
                self._text(p, "新纪录!", cx, by + 70, FS, YELLOW, "center")
        elif self._paused:
            msg = "点一下窗口继续" if self._paused_by_focus else "P 或 Esc 继续"
            self._text(p, msg, cx, by + 52, FS, MUTED, "center")
        for i, (label, r) in enumerate(self._rows()):
            selected = i == self._menu_index
            base = r.y() + 22
            if self._state == STATE_READY:
                # 照原版菜单:每行是"* 一级",选中的那行红心画在星号的位置上、盖住星号
                star_w = self._text_width("*", FS_BIG)
                x0 = 160 - (star_w + STAR_GAP + self._text_width(label, FS_BIG)) / 2.0
                if selected:
                    p.drawImage(QPoint(int(round(x0 + star_w / 2.0 - 8)), int(round(base - 14))), self._assets.heart)
                else:
                    self._text(p, "*", x0, base, FS_BIG, WHITE)
                self._text(p, label, x0 + star_w + STAR_GAP, base, FS_BIG, YELLOW if selected else WHITE)
                continue
            self._text(p, label, 160, base, FS_BIG, YELLOW if selected else WHITE, "center")
            if selected:
                p.drawImage(QPoint(int(r.x()) + 8, int(r.y()) + 6), self._assets.heart)

    def _draw_close(self, p):
        if not self._close_visible():
            return
        color = YELLOW if self._hover_close else MUTED
        self._text(p, "×", 307, 20, FS_BIG, color, "center")

    def _draw_bottom(self, p, snap):
        if not self.isActiveWindow():
            self._text(p, "点一下窗口就能用键盘", 160, 297, FS, YELLOW, "center")
            return
        if self._state == STATE_PLAYING and not self._paused:
            if snap.breather:
                msg = "喘口气"
            elif snap.active_names:
                msg = "现在:" + " + ".join(snap.active_names)
            else:
                msg = "躲开颗粒"
        elif self._state == STATE_READY:
            msg = "↑↓选择 空格开始 Esc退出"
        else:
            msg = ""
        self._text(p, msg, 160, 297, FS, MUTED, "center")

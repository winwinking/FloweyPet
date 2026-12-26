# -*- coding: utf-8 -*-
"""Keeps the pet, pomodoro display and dialogue bubble on top of other
topmost windows. Windows lets any other WS_EX_TOPMOST window that was
raised later cover ours, so the user's "置顶" checkbox alone isn't enough:
once a second, every visible window the user pinned gets re-raised with a
raw SetWindowPos (see win_zorder.py -- no Qt window teardown, no flicker).

Bubble goes last so it always lands above the pet. The whole tick is
skipped while a game-egg TopmostGuard cycle is running (it owns z-order
then) and while the app is quitting.
"""
from PyQt6.QtCore import QObject, QTimer

from level_bubble import LevelBubble
from win_zorder import apply_topmost

DEFAULT_INTERVAL_MS = 1000


class TopmostKeeper(QObject):
    def __init__(self, pet, guard_active, interval_ms=DEFAULT_INTERVAL_MS):
        """pet: PetWindow (exposes pomodoro_display / dialogue_box /
        is_pinned_on_top() / is_exiting()). guard_active: zero-arg callable,
        True while a TopmostGuard cycle is in progress."""
        super().__init__(pet)
        self._pet = pet
        self._guard_active = guard_active
        self._timer = QTimer(self)
        self._timer.setInterval(max(100, int(interval_ms)))
        self._timer.timeout.connect(self._tick)

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()

    def _tick(self):
        try:
            if self._pet.is_exiting() or self._guard_active():
                return
            pet = self._pet
            widgets = []
            # 战斗窗口放在最前面:这一轮最后 apply 的在最上面,所以小花本体和他的
            # 对话框(排在后面)会盖在战斗窗口上面。
            battle = getattr(pet, "_battle_win", None)
            if battle is not None:
                widgets.append((battle, battle.is_pinned))
            widgets += [
                (pet, pet.is_pinned_on_top),
                (pet.pomodoro_display, pet.pomodoro_display.is_pinned),
                (pet.dialogue_box, pet.dialogue_box.is_pinned),
            ]
            bubble = getattr(pet, "level_bubble", None)
            if isinstance(bubble, LevelBubble):  # 关卡模式的白气泡(盖在关卡窗口和小花上面)
                widgets.append((bubble, bubble.is_pinned))
            chat = getattr(pet, "_chat_box", None)
            if chat is not None:
                widgets.append((chat, chat.is_pinned))
            api_panel = getattr(pet, "_api_panel", None)
            if api_panel is not None:
                widgets.append((api_panel, api_panel.is_pinned))
            for widget, pinned in widgets:
                if widget.isVisible() and pinned():
                    apply_topmost(widget, True)
        except Exception:
            pass  # a keep-alive must never raise into the event loop

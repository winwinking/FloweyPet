# -*- coding: utf-8 -*-
"""教学关的规则 —— 纯逻辑,不依赖 Qt。窗口层照着它播台词、放那两三波弹幕。

流程:开场(tut_intro) -> 第一颗友谊颗粒 -> (没撞)第二颗 -> (还没撞)圈。
  颗粒:撞上就归零 -> tut_hit -> 直接进第一关。
  圈:钻出去 -> tut_ring_escape -> 进第一关;被碰到 -> tut_ring_death -> game over。
教学关没做完就关窗,下次打开:tut_quit_return -> 直接上圈。
不计死亡、不吃派、没有按钮。
"""
from collections import namedtuple

import battle_rules as br
import level_data as D
from level_director import ScriptedDirector

HP = 20
DAMAGE = 20  # 撞上就归零

PELLET1 = "pellet1"
PELLET2 = "pellet2"
RING = "ring"

END_LEVEL = "level1"  # 直接进第一关(满血,不算死亡)
END_OVER = "gameover"

PELLET_DURATION = 4.0  # 一颗慢颗粒从发射点(框顶上方 20)飘过整个 70 高的框(约 2.2 秒)再多留一会
RING_GAP = 5
RING_SPEED = 0.6
RING_DURATION = 3.6  # 圈(半径 70)在大约 2.4 秒缩到中心:这时还没被碰到 = 钻出去了

# pool: 这一波之后播的台词池;wave: 接着放哪一波(None = 结束);end: None / END_LEVEL / END_OVER
Next = namedtuple("Next", "pool wave end")

_AFTER = {
    (PELLET1, True): Next("tut_hit", None, END_LEVEL),
    (PELLET1, False): Next("tut_miss1", PELLET2, None),
    (PELLET2, True): Next("tut_hit", None, END_LEVEL),
    (PELLET2, False): Next("tut_miss2_ring", RING, None),
    (RING, True): Next("tut_ring_death", None, END_OVER),
    (RING, False): Next("tut_ring_escape", None, END_LEVEL),
}


def opening(resume):
    """开场:(台词池, 第一波)。resume=True:上次没做完就关了。"""
    return ("tut_quit_return", RING) if resume else ("tut_intro", PELLET1)


def after_wave(wave, hit):
    return _AFTER[(wave, bool(hit))]


def make_battle(wave, rng, arena_box=D.ARENA_BOX, god=False, drop=None):
    """drop: (x, y) = 友谊颗粒从这里进框(窗口里先从小花脸旁边掉下来,掉到这里);None = 老办法,从发射点出来。"""
    if wave == RING:
        director = ScriptedDirector([(0.3, "ring", {"gap": RING_GAP})], RING_DURATION)
        speed, count = RING_SPEED, 1.0
    elif wave in (PELLET1, PELLET2):
        director = ScriptedDirector([(0.0 if drop else 0.3, "drift")], PELLET_DURATION)
        speed, count = 1.0, 0.25  # drift 默认 4 颗,x0.25 = 1 颗
    else:
        raise ValueError("unknown tutorial wave: %r" % (wave,))
    b = br.Battle(
        "normal", rng=rng, god=god, speakers=[br.Speaker(D.SPEAKER_ORIGIN)], director=director, arena_box=arena_box,
        diff={"dmg": DAMAGE}, max_hp=HP, hp=HP, speed_mult=speed * D.LEVEL_SPEED_MULT, count_mult=count, endless=False, tune=D.LEVEL_TUNE,
    )
    if drop is not None and wave in (PELLET1, PELLET2):
        b.drop_from = (float(drop[0]), float(drop[1]))
    return b

# 第 12 轮: 友谊颗粒在窗口里先悬在小花脸旁边(说到哪一句时出现: 池名 -> 第几个 say 段),话说完后像有重力一样越掉越快掉进框里
HOVER_AT = {"tut_intro": 2, "tut_miss1": 1}  # 第一颗: "看见这个白色的东西了吗？这是友谊颗粒";第二颗: "好心的我再给你一颗"
HOVER_DX = -26.0  # 悬在发射点(小花的头)左边 26 逻辑像素(右边是白气泡)
GRAVITY = 320.0  # 逻辑像素 / 秒^2: 从脸旁边落到框顶(约 60 像素)约 0.6 秒,到框顶时 v 约 190 像素/秒

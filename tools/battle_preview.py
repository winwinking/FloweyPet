# -*- coding: utf-8 -*-
"""开发用预览:不启动小花本体,单独打开躲颗粒战斗窗口。

    python tools/battle_preview.py
    python tools/battle_preview.py --difficulty evil --scale 3
    python tools/battle_preview.py --practice laser --god --seed 1

关卡模式(时间线,回合制;固定 scale=2):
    python tools/battle_preview.py --mode levels                    # 时间线(内存存档:教学已做完、解锁第 1 关)
    python tools/battle_preview.py --mode levels --fresh            # 全新内存存档(先打教学)
    python tools/battle_preview.py --mode levels --tutorial         # 直接打教学关
    python tools/battle_preview.py --mode levels --level 1          # 直接进第 1 关
    python tools/battle_preview.py --mode levels --level 2 --god    # 无敌看第 2 关
    python tools/battle_preview.py --mode levels --level 1 --phase 2 --round 3 --difficulty-k 1.3

不读写 config.json / stats.json,不存纪录(最高秒数/关卡计数都只在窗口开着时记在内存里)。
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import level_data  # noqa: E402
import battle_rules  # noqa: E402  (纯逻辑,不依赖 Qt,先导入拿到可选值)


def _positive_int(s):
    v = int(s)
    if v < 1:
        raise argparse.ArgumentTypeError("必须 >= 1")
    return v


def _k_value(s):
    v = float(s)
    if not (0.7 <= v <= 1.3):
        raise argparse.ArgumentTypeError("难度系数要在 0.7~1.3 之间")
    return v


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="躲颗粒战斗窗口预览(不启动小花)")
    ap.add_argument("--difficulty", choices=list(battle_rules.DIFFICULTY_ORDER), default="normal",
                    help="开局默认选中的难度(READY 画面里还能改;gentle=一级 normal=二级 evil=三级)")
    ap.add_argument("--practice", default="auto", choices=["auto"] + list(battle_rules.PRACTICE_KEYS),
                    help="只反复练某个花样;默认 auto = 正常无尽模式")
    ap.add_argument("--god", action="store_true", help="无敌(测花样用,不记纪录)")
    ap.add_argument("--scale", type=int, choices=[2, 3], default=2, help="物理像素放大倍数")
    ap.add_argument("--seed", type=int, default=None, help="随机种子(同 seed 同花样序列)")
    ap.add_argument("--no-topmost", action="store_true", help="不置顶")
    ap.add_argument("--sound", action="store_true", help="带音效(走和小花一样的 AudioManager;日志写到临时目录,不碰真的用户数据)")
    ap.add_argument("--mode", choices=["endless", "levels"], default="endless", help="endless = 躲颗粒无尽模式(默认);levels = 关卡模式(时间线)")
    ap.add_argument("--level", type=int, choices=sorted(level_data.LEVELS), default=None, help="levels 模式:直接进第几关(不给 = 时间线)")
    ap.add_argument("--fresh", action="store_true", help="levels 模式:内存里用全新存档(从教学关开始)")
    ap.add_argument("--tutorial", action="store_true", help="levels 模式:直接打教学关")
    ap.add_argument("--tutorial-return", action="store_true", dest="tutorial_return",
                    help="levels 模式:模拟'教学关没做完就关了、这次又打开'(内存存档是 midway):tut_quit_return -> 直接上圈")
    ap.add_argument("--phase", type=int, choices=[1, 2, 3], default=None, help="levels 模式:直接跳到第几阶段(1 装友善 / 2 撕破脸 / 3 动摇)")
    ap.add_argument("--round", type=_positive_int, default=None, dest="round", help="levels 模式:跳到该阶段的第几回合(>=1)")
    ap.add_argument("--difficulty-k", type=_k_value, default=None, dest="difficulty_k", help="levels 模式:强制难度系数(0.7~1.3)")
    return ap.parse_args(argv)


def make_level_window(args, sfx=None):
    """关卡模式(时间线)的预览窗口:不读写 config/stats,存档只在内存里。
    给了 --level/--phase/--round/--difficulty-k 就直接进那一关;否则按内存存档走(时间线,--fresh 时是教学关)。
    返回还没 show 的 LevelWindow(调用方负责 center_on_screen / open_and_focus)。"""
    import level_rules
    import level_save
    from level_lines import LevelLines
    from level_window import LevelWindow

    direct = not args.tutorial and not args.tutorial_return and any(v is not None for v in (args.level, args.phase, args.round, args.difficulty_k))
    level = args.level or 1
    progress = level_save.LevelProgress()
    if args.tutorial_return:
        progress.data["tutorial"] = level_save.TUTORIAL_MIDWAY  # 上次教学关没做完就关了
    elif direct or not (args.fresh or args.tutorial):
        progress.data["tutorial"] = level_save.TUTORIAL_DONE
        progress.data["unlocked"] = level
    state = None
    if direct:
        state = level_rules.LevelState(level, seed=None if args.seed is None else args.seed + 1000)
        if args.phase is not None or args.round is not None:
            state.jump_to(args.phase or 1, args.round or 1)
        if args.difficulty_k is not None:
            state.k_override = args.difficulty_k
    return LevelWindow(level=level, god=args.god, seed=args.seed, always_on_top=not args.no_topmost, lines=LevelLines(),
                       state=state, progress=progress, entry="level" if direct else "auto", **(sfx or {}))


def main(argv=None):
    args = parse_args(argv)
    if (args.sound or args.mode == "levels") and not os.environ.get("FLOWEYPET_DATA_DIR"):
        import tempfile

        os.environ["FLOWEYPET_DATA_DIR"] = tempfile.mkdtemp(prefix="floweypet_preview_")  # before anything imports paths
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from battle_lines import BattleLines
    from battle_window import BattleWindow

    audio = None
    sfx = {}
    if args.sound or args.mode == "levels":  # 关卡预览默认有声(不加开关): 音效 + 小花白气泡 / 叙述框的打字声,和真桌宠同一个 AudioManager
        from audio import AudioManager

        audio = AudioManager()
        sfx = {"sfx_play": audio.play_battle_sfx, "sfx_stop": audio.stop_battle_music,
               "ui_move": audio.play_menu_move, "ui_select": audio.play_menu_select}
        if args.mode == "levels":
            sfx["voice_play"] = audio.play_level_voice
    if args.mode == "levels":
        win = make_level_window(args, sfx)
        win.closed.connect(app.quit)
        if audio is not None:
            win.closed.connect(audio.release_battle_sounds)
        win.center_on_screen()
        win.open_and_focus()
        return app.exec()
    win = BattleWindow(difficulty=args.difficulty, practice=args.practice, god=args.god,
                       scale=args.scale, seed=args.seed, always_on_top=not args.no_topmost, lines=BattleLines(), **sfx)
    win.closed.connect(app.quit)
    if audio is not None:
        win.closed.connect(audio.release_battle_sounds)
    win.center_on_screen()
    win.open_and_focus()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""开发用预览:不启动小花本体,单独打开躲颗粒战斗窗口。

    python tools/battle_preview.py
    python tools/battle_preview.py --difficulty evil --scale 3
    python tools/battle_preview.py --practice laser --god --seed 1

不读写 config.json / stats.json,不存纪录(最高秒数只在窗口开着时记在内存里)。
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import battle_rules  # noqa: E402  (纯逻辑,不依赖 Qt,先导入拿到可选值)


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
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if args.sound and not os.environ.get("FLOWEYPET_DATA_DIR"):
        import tempfile

        os.environ["FLOWEYPET_DATA_DIR"] = tempfile.mkdtemp(prefix="floweypet_preview_")  # before anything imports paths
    from PyQt6.QtWidgets import QApplication

    app = QApplication(sys.argv[:1])
    from battle_lines import BattleLines
    from battle_window import BattleWindow

    audio = None
    sfx = {}
    if args.sound:
        from audio import AudioManager

        audio = AudioManager()
        sfx = {"sfx_play": audio.play_battle_sfx, "sfx_stop": audio.stop_battle_music,
               "ui_move": audio.play_menu_move, "ui_select": audio.play_menu_select}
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

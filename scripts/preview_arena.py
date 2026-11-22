#!/usr/bin/env python3
"""Preview the standard competition arena without loading any robot."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Preview the standard visual sorting competition arena.")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mode", choices=["color", "shape"], default="color")
    parser.add_argument("--stage", choices=["prelim", "final"], default="prelim")
    parser.add_argument("--save-dir", type=str, default=None, help="Save overview/top preview PNGs to this directory")
    from isaaclab.app import AppLauncher
    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    args.enable_cameras = True

    app = AppLauncher(args).app
    try:
        from PIL import Image
        from arena.env import SortingArenaEnv

        env = SortingArenaEnv(robot_config_path=None, seed=args.seed, mode=args.mode, stage=args.stage)
        print(f"[Arena] Loaded mode={args.mode}, stage={args.stage}, seed={args.seed}")
        print(f"[Arena] Bin bottom stickers (0..2): {env.spec['bin_categories']}")
        if args.save_dir:
            out = Path(args.save_dir)
            out.mkdir(parents=True, exist_ok=True)
            views = env.render_spectator_views()
            for k, img in views.items():
                p = out / f"arena_{args.mode}_{args.stage}_{k}.png"
                Image.fromarray(img).save(p)
                print(f"[Arena] Saved {p}")
        if not getattr(args, "headless", False):
            print("[Arena] Close the Isaac Sim window to exit.")
            while app.is_running():
                env.step(substeps=1, render=True)
    finally:
        if getattr(args, "headless", False):
            os._exit(0)
        app.close()


if __name__ == "__main__":
    main()

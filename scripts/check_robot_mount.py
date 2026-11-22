#!/usr/bin/env python3
"""Validate a team's custom robot_config.yaml, mount both arms, and capture initial wrist camera frames."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> None:
    parser = argparse.ArgumentParser(description="Check custom dual-arm mount and wrist cameras.")
    parser.add_argument("--robot", required=True, help="Path to your robot_config.yaml")
    parser.add_argument("--mode", choices=["color", "shape"], default="color")
    parser.add_argument("--stage", choices=["prelim", "final"], default="prelim")
    parser.add_argument("--save-dir", default="outputs/mount_check")
    from isaaclab.app import AppLauncher
    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    args.enable_cameras = True

    from arena.layout import load_arena_config
    from arena.robot_mount import load_robot_config, validate_robot_config

    layout, _ = load_arena_config()
    rcfg = load_robot_config(args.robot)
    errs = validate_robot_config(rcfg, layout)
    if errs:
        print("[FAIL] Robot config violated competition rules:")
        for e in errs:
            print("  -", e)
        sys.exit(1)
    print(f"[PASS] Rule compliance check passed for robot '{rcfg.name}'.")

    app = AppLauncher(args).app
    try:
        from PIL import Image
        from arena.env import SortingArenaEnv

        env = SortingArenaEnv(robot_config_path=args.robot, mode=args.mode, stage=args.stage)
        obs = env.get_observations()
        out = Path(args.save_dir)
        out.mkdir(parents=True, exist_ok=True)
        for cname, cdata in obs["cameras"].items():
            Image.fromarray(cdata["rgb"]).save(out / f"{cname}_rgb.png")
            print(f"[OK] Saved {out / f'{cname}_rgb.png'} shape={cdata['rgb'].shape} depth={'depth' in cdata}")
        for k, img in env.render_spectator_views().items():
            Image.fromarray(img).save(out / f"spectator_{k}.png")
        print(f"[OK] Robot mount check finished. Inspect images in: {out}")
    finally:
        if getattr(args, "headless", False):
            os._exit(0)
        app.close()


if __name__ == "__main__":
    main()

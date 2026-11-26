#!/usr/bin/env python3
"""Validate a team's custom robot_config.yaml, instantiate both arms, verify DoF & reach, and capture wrist frames."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def main() -> None:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--backend", choices=["auto", "isaac", "mujoco"], default="auto")
    pre_args, _ = pre.parse_known_args()

    from arena import resolve_backend
    from arena.layout import load_arena_config
    from arena.robot_mount import load_robot_config, validate_robot_config

    backend = resolve_backend(pre_args.backend)

    parser = argparse.ArgumentParser(description="Check custom dual-arm mount and wrist cameras.")
    parser.add_argument("--backend", choices=["auto", "isaac", "mujoco"], default=backend)
    parser.add_argument("--robot", required=True, help="Path to your robot_config.yaml")
    parser.add_argument("--mode", choices=["color", "shape"], default="color")
    parser.add_argument("--stage", choices=["prelim", "final"], default="prelim")
    parser.add_argument("--save-dir", default="outputs/mount_check")

    if backend == "mujoco":
        parser.add_argument("--headless", action="store_true")
        args = parser.parse_args()
    else:
        from isaaclab.app import AppLauncher

        AppLauncher.add_app_launcher_args(parser)
        args = parser.parse_args()
        args.enable_cameras = True

    layout, _ = load_arena_config()
    rcfg = load_robot_config(args.robot)
    errs = validate_robot_config(rcfg, layout)
    if errs:
        print("[FAIL] Static robot config / model check violated competition rules:")
        for e in errs:
            print("  -", e)
        sys.exit(1)
    print(f"[INFO] Static pre-check passed for '{rcfg.name}'. Instantiating in {backend} for full runtime verification...")

    if backend == "mujoco":
        from PIL import Image
        from arena.mujoco_env import MujocoSortingArenaEnv

        env = MujocoSortingArenaEnv(robot_config_path=args.robot, mode=args.mode, stage=args.stage)
        try:
            obs = env.get_observations()
            out = Path(args.save_dir)
            out.mkdir(parents=True, exist_ok=True)
            for cname, cdata in obs["cameras"].items():
                Image.fromarray(cdata["rgb"]).save(out / f"{cname}_rgb.png")
                print(f"[OK] Saved {out / f'{cname}_rgb.png'} shape={cdata['rgb'].shape} depth={'depth' in cdata}")
            for k, img in env.render_spectator_views().items():
                Image.fromarray(img).save(out / f"spectator_{k}.png")
            print(f"[PASS] Full compliance & instantiation check passed for '{rcfg.name}' on MuJoCo. Inspect images in: {out}")
        finally:
            env.close()
        return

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
        print(f"[PASS] Full compliance & instantiation check passed for '{rcfg.name}' on Isaac Sim. Inspect images in: {out}")
    finally:
        if getattr(args, "headless", False):
            os._exit(0)
        app.close()


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Minimal starter controller template (NO grasping or planning solution included).

Works identically on both Isaac Sim (`--backend isaac`) and MuJoCo (`--backend mujoco`).
Teams should replace the TODO sections with their own perception, grasping, and dual-arm control logic.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _run_loop(env, steps: int) -> None:
    obs = env.reset(seed=env.spec["seed"], mode=env.spec["mode"], stage=env.spec["stage"])
    left_hold = obs["robots"]["left"]["joint_pos"].copy()
    right_hold = obs["robots"]["right"]["joint_pos"].copy()

    for step_idx in range(steps):
        # 1. Read rule-compliant wrist RGB-D images & joint encoder states
        wrist_left_rgb = obs["cameras"]["wrist_left"]["rgb"]
        wrist_right_rgb = obs["cameras"]["wrist_right"]["rgb"]
        left_q = obs["robots"]["left"]["joint_pos"]
        right_q = obs["robots"]["right"]["joint_pos"]

        # 2. TODO: Insert your own visual perception, grasp planning & dual-arm control here!
        #    Never read simulation ground-truth object poses inside the control loop.
        left_cmd = left_hold
        right_cmd = right_hold

        # 3. Send joint targets and advance simulation
        obs = env.step(left_joint_target=left_cmd, right_joint_target=right_cmd, substeps=4, render=True)
        if step_idx == 0:
            print(
                f"[Template] left_rgb={wrist_left_rgb.shape}, right_rgb={wrist_right_rgb.shape}, "
                f"left_dof={len(left_q)}, right_dof={len(right_q)}"
            )

    # 4. Evaluate episode after completion using the official referee
    report = env.evaluate()
    print("[Referee Report]", report)


def main() -> None:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--backend", choices=["auto", "isaac", "mujoco"], default="auto")
    pre_args, _ = pre.parse_known_args()

    from arena import resolve_backend

    backend = resolve_backend(pre_args.backend)

    parser = argparse.ArgumentParser(description="Minimal starter loop for SortingArenaEnv / MujocoSortingArenaEnv.")
    parser.add_argument("--backend", choices=["auto", "isaac", "mujoco"], default=backend)
    parser.add_argument("--robot", required=True, help="Path to team robot_config.yaml")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mode", choices=["color", "shape"], default="color")
    parser.add_argument("--stage", choices=["prelim", "final"], default="prelim")
    parser.add_argument("--steps", type=int, default=240)

    if backend == "mujoco":
        parser.add_argument("--headless", action="store_true")
        args = parser.parse_args()
        from arena.mujoco_env import MujocoSortingArenaEnv

        env = MujocoSortingArenaEnv(
            robot_config_path=args.robot,
            seed=args.seed,
            mode=args.mode,
            stage=args.stage,
        )
        try:
            _run_loop(env, args.steps)
        finally:
            env.close()
        return

    from isaaclab.app import AppLauncher

    AppLauncher.add_app_launcher_args(parser)
    args = parser.parse_args()
    args.enable_cameras = True

    app = AppLauncher(args).app
    try:
        from arena.env import SortingArenaEnv

        env = SortingArenaEnv(
            robot_config_path=args.robot,
            seed=args.seed,
            mode=args.mode,
            stage=args.stage,
        )
        _run_loop(env, args.steps)
    finally:
        if getattr(args, "headless", False):
            os._exit(0)
        app.close()


if __name__ == "__main__":
    main()

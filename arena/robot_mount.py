from __future__ import annotations

from dataclasses import dataclass, field
import math
from pathlib import Path
from typing import Any

from .layout import REPO_ROOT


@dataclass
class WristCameraSpec:
    name: str
    parent_link: str
    offset_xyz: tuple[float, float, float]
    offset_rpy_deg: tuple[float, float, float]
    width: int = 640
    height: int = 480
    focal_length_mm: float = 14.0
    horizontal_aperture_mm: float = 20.955
    enable_depth: bool = True


@dataclass
class RobotMountConfig:
    name: str
    asset_path: Path
    asset_type: str
    declared_flange_reach_m: float
    left_base_xy: tuple[float, float]
    right_base_xy: tuple[float, float]
    left_base_yaw_deg: float
    right_base_yaw_deg: float
    mount_height_m: float
    mount_size_xy: tuple[float, float]
    arm_joint_names: list[str]
    gripper_joint_names: list[str]
    default_left_arm_pos: list[float]
    default_right_arm_pos: list[float]
    default_gripper_pos: list[float]
    arm_stiffness: float = 4000.0
    arm_damping: float = 200.0
    gripper_stiffness: float = 400.0
    gripper_damping: float = 20.0
    cameras: dict[str, WristCameraSpec] = field(default_factory=dict)


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ImportError as exc:
        raise ImportError("Please install PyYAML (`pip install pyyaml`) to load robot_config.yaml") from exc
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_robot_config(path: str | Path) -> RobotMountConfig:
    cfg_path = Path(path)
    raw = _load_yaml(cfg_path)
    rc = raw["robot"]
    mc = rc["mount"]
    jc = rc["joints"]
    ac = rc.get("actuators", {})

    asset_p = Path(rc["asset_path"])
    if not asset_p.is_absolute():
        asset_p = (REPO_ROOT / asset_p).resolve()

    cams: dict[str, WristCameraSpec] = {}
    for cname, cc in raw.get("cameras", {}).items():
        cams[cname] = WristCameraSpec(
            name=cname,
            parent_link=str(cc["parent_link"]),
            offset_xyz=tuple(float(v) for v in cc["offset_xyz"]),
            offset_rpy_deg=tuple(float(v) for v in cc["offset_rpy_deg"]),
            width=int(cc.get("width", 640)),
            height=int(cc.get("height", 480)),
            focal_length_mm=float(cc.get("focal_length_mm", 14.0)),
            horizontal_aperture_mm=float(cc.get("horizontal_aperture_mm", 20.955)),
            enable_depth=bool(cc.get("enable_depth", True)),
        )

    return RobotMountConfig(
        name=str(rc.get("name", "custom_dual_arm")),
        asset_path=asset_p,
        asset_type=str(rc.get("asset_type", "urdf")).lower(),
        declared_flange_reach_m=float(rc.get("declared_flange_reach_m", 0.0)),
        left_base_xy=(float(mc["left_base_xy"][0]), float(mc["left_base_xy"][1])),
        right_base_xy=(float(mc["right_base_xy"][0]), float(mc["right_base_xy"][1])),
        left_base_yaw_deg=float(mc.get("left_base_yaw_deg", 90.0)),
        right_base_yaw_deg=float(mc.get("right_base_yaw_deg", 90.0)),
        mount_height_m=float(mc.get("mount_height_m", 0.0)),
        mount_size_xy=(float(mc.get("mount_size_xy", [0.12, 0.12])[0]), float(mc.get("mount_size_xy", [0.12, 0.12])[1])),
        arm_joint_names=list(jc["arm_joint_names"]),
        gripper_joint_names=list(jc.get("gripper_joint_names", [])),
        default_left_arm_pos=[float(v) for v in jc["default_left_arm_pos"]],
        default_right_arm_pos=[float(v) for v in jc["default_right_arm_pos"]],
        default_gripper_pos=[float(v) for v in jc.get("default_gripper_pos", [])],
        arm_stiffness=float(ac.get("arm_stiffness", 4000.0)),
        arm_damping=float(ac.get("arm_damping", 200.0)),
        gripper_stiffness=float(ac.get("gripper_stiffness", 400.0)),
        gripper_damping=float(ac.get("gripper_damping", 20.0)),
        cameras=cams,
    )


def validate_robot_config(cfg: RobotMountConfig, layout: dict[str, Any]) -> list[str]:
    """Validate team robot configuration against official competition hard limits."""
    errors: list[str] = []
    rules = layout["robot_mount_zones"]

    if cfg.asset_type not in ("urdf", "usd"):
        errors.append(f"asset_type must be 'urdf' or 'usd', got {cfg.asset_type!r}")
    if not cfg.asset_path.exists():
        errors.append(f"Robot asset file not found: {cfg.asset_path}")

    req_dof = int(rules["dof_per_arm"])
    if len(cfg.arm_joint_names) != req_dof:
        errors.append(f"Rule violation: each arm must have exactly {req_dof} DoF, got {len(cfg.arm_joint_names)}")

    max_reach = float(rules["max_reach_flange_m"])
    if cfg.declared_flange_reach_m <= 0.0 or cfg.declared_flange_reach_m > max_reach:
        errors.append(f"Rule violation: declared_flange_reach_m ({cfg.declared_flange_reach_m:.3f} m) must be in (0, {max_reach:.2f}] m")

    spacing = math.hypot(
        cfg.right_base_xy[0] - cfg.left_base_xy[0],
        cfg.right_base_xy[1] - cfg.left_base_xy[1],
    )
    lo_s, hi_s = [float(v) for v in rules["base_spacing_range_m"]]
    if not (lo_s <= spacing <= hi_s):
        errors.append(f"Rule violation: base spacing {spacing:.3f} m outside [{lo_s:.2f}, {hi_s:.2f}] m")

    box_w, box_h = [float(v) for v in rules["base_box_size_xy"]]
    for side, xy, rec in (
        ("left", cfg.left_base_xy, rules["recommended_base_xy"][0]),
        ("right", cfg.right_base_xy, rules["recommended_base_xy"][1]),
    ):
        if abs(xy[0] - rec[0]) + cfg.mount_size_xy[0] / 2.0 > box_w / 2.0 + 1e-6 or abs(xy[1] - rec[1]) + cfg.mount_size_xy[1] / 2.0 > box_h / 2.0 + 1e-6:
            errors.append(f"Rule violation: {side} robot mount exceeds the 150x150 mm base bounding box at {rec}")

    if set(cfg.cameras.keys()) != {"wrist_left", "wrist_right"}:
        errors.append(f"Rule violation: cameras must contain exactly 'wrist_left' and 'wrist_right' (2 wrist cameras total), got {sorted(cfg.cameras.keys())}")

    return errors

from __future__ import annotations

import math
from typing import Any

import numpy as np


class ArenaReferee:
    """Automatic rule-compliant competition scorer (offline / post-episode evaluation only)."""

    def __init__(self, layout: dict[str, Any], spec: dict[str, Any]):
        self.layout = layout
        self.spec = spec
        self.inter_robot_collisions = 0
        self.bin_collisions = 0
        self.obstacle_collisions = 0
        self._in_robot_contact = False
        self._in_bin_contact = False
        self._in_obs_contact = False

    def update_contacts(
        self,
        inter_robot_force: float,
        bin_max_shift_m: float,
        obstacle_shift_m: float,
        force_threshold_n: float = 2.0,
        shift_threshold_m: float = 0.015,
    ) -> None:
        if inter_robot_force > force_threshold_n:
            if not self._in_robot_contact:
                self.inter_robot_collisions += 1
                self._in_robot_contact = True
        else:
            self._in_robot_contact = False

        if bin_max_shift_m > shift_threshold_m:
            if not self._in_bin_contact:
                self.bin_collisions += 1
                self._in_bin_contact = True
        else:
            self._in_bin_contact = False

        if obstacle_shift_m > shift_threshold_m:
            if not self._in_obs_contact:
                self.obstacle_collisions += 1
                self._in_obs_contact = True
        else:
            self._in_obs_contact = False

    def evaluate(
        self,
        object_states: dict[str, tuple[list[float], list[float]]],
        bin_positions: list[list[float]],
        elapsed_time_s: float,
        handover_verified_bars: set[str] | None = None,
    ) -> dict[str, Any]:
        top_z = float(self.layout["table"]["top_z"])
        bin_sx, bin_sy, bin_sz = [float(v) for v in self.layout["bins"]["size"]]
        slot_centers = self.layout["slots"]["centers"]
        slot_sx, slot_sy = [float(v) for v in self.layout["slots"]["size"]]
        mode = self.spec["mode"]
        bin_cats = self.spec["bin_categories"]

        small_correct = 0
        small_wrong_bin = 0
        small_floor_drop = 0
        bar_in_slot = 0
        bar_floor_drop = 0
        used_slots: set[int] = set()

        for item in self.spec["objects"]:
            oid = item["id"]
            pos, quat = object_states[oid]
            px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])

            if pz < top_z - 0.15:
                if item["kind"] == "small":
                    small_floor_drop += 1
                else:
                    bar_floor_drop += 1
                continue

            if item["kind"] == "small":
                expected_cat = item["color"] if mode == "color" else item["shape"]
                placed_bin = None
                for b_idx, bpos in enumerate(bin_positions):
                    if (
                        abs(px - bpos[0]) <= bin_sx / 2.0 - 0.004
                        and abs(py - bpos[1]) <= bin_sy / 2.0 - 0.004
                        and top_z <= pz <= top_z + bin_sz + 0.06
                    ):
                        placed_bin = b_idx
                        break
                if placed_bin is not None:
                    if bin_cats[placed_bin] == expected_cat:
                        small_correct += 1
                    else:
                        small_wrong_bin += 1
            else:
                yaw = 2.0 * math.atan2(float(quat[3]), float(quat[0]))
                ex = 0.100 * abs(math.cos(yaw)) + 0.020 * abs(math.sin(yaw))
                ey = 0.100 * abs(math.sin(yaw)) + 0.020 * abs(math.cos(yaw))
                for s_idx, (sx, sy) in enumerate(slot_centers):
                    if s_idx in used_slots:
                        continue
                    if (
                        abs(px - sx) + ex <= slot_sx / 2.0 + 0.002
                        and abs(py - sy) + ey <= slot_sy / 2.0 + 0.002
                        and abs(pz - (top_z + 0.010)) < 0.015
                    ):
                        if handover_verified_bars is None or oid in handover_verified_bars:
                            bar_in_slot += 1
                            used_slots.add(s_idx)
                        break

        penalties = (
            2 * small_wrong_bin
            + 2 * small_floor_drop
            + 3 * bar_floor_drop
            + 20 * self.inter_robot_collisions
            + 10 * self.bin_collisions
            + 10 * self.obstacle_collisions
        )
        completion_bonus = 10 if (small_correct == 18 and bar_in_slot == 3 and penalties == 0) else 0
        raw_score = 3 * small_correct + 12 * bar_in_slot + completion_bonus - penalties

        return {
            "mode": mode,
            "stage": self.spec["stage"],
            "elapsed_time_s": round(float(elapsed_time_s), 2),
            "small_correct": small_correct,
            "small_wrong_bin": small_wrong_bin,
            "small_floor_drop": small_floor_drop,
            "bar_in_slot": bar_in_slot,
            "bar_floor_drop": bar_floor_drop,
            "inter_robot_collisions": self.inter_robot_collisions,
            "bin_collisions": self.bin_collisions,
            "obstacle_collisions": self.obstacle_collisions,
            "penalties": penalties,
            "completion_bonus": completion_bonus,
            "total_score": max(0, int(raw_score)),
        }

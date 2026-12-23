"""Character animation state machine with squash-and-stretch, stride cycles, and pose selection."""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Any


@dataclass
class PoseTransform:
    """Resolved sprite key & procedural transform for the current frame."""

    sprite_key: str
    state: str
    scale_x: float = 1.0
    scale_y: float = 1.0
    angle: float = 0.0
    offset_x: float = 0.0
    offset_y: float = 0.0
    footstep_triggered: bool = False
    landed_triggered: bool = False
    jumped_triggered: bool = False


class CharacterAnimator:
    """Drives multi-pose character animation & squash-and-stretch from Player physics."""

    def __init__(self) -> None:
        self.state: str = "idle"
        self.run_phase: float = 0.0
        self.squash_x: float = 1.0
        self.squash_y: float = 1.0
        self._prev_on_ground: bool = True
        self._prev_vy: float = 0.0
        self._prev_dashing: bool = False
        self._prev_step_half: int = 0
        self._last_time: float | None = None

    def update(self, player: Any, time_s: float) -> PoseTransform:
        if self._last_time is None:
            dt = 1.0 / 60.0
        else:
            dt = max(0.0, min(0.08, time_s - self._last_time))
        self._last_time = time_s

        vx = float(getattr(player, "vx", 0.0))
        vy = float(getattr(player, "vy", 0.0))
        facing = 1 if getattr(player, "facing", 1) >= 0 else -1
        on_ground = bool(getattr(player, "on_ground", True))
        on_wall = int(getattr(player, "on_wall", 0))
        is_gliding = bool(getattr(player, "is_gliding", False))
        is_dashing = bool(getattr(player, "is_dashing", False))
        ws = getattr(player, "weapon_system", None)
        swing_timer = float(getattr(ws, "swing_arc_timer", 0.0)) if ws is not None else 0.0
        combo_step = int(getattr(ws, "combo_step", 0)) if ws is not None else 0

        footstep_triggered = False
        landed_triggered = False
        jumped_triggered = False

        # Detect takeoff / landing / dash impulse for snappy squash-and-stretch
        if self._prev_on_ground and not on_ground and vy < -90.0:
            self.squash_x = 0.84
            self.squash_y = 1.18
            jumped_triggered = True
        elif not self._prev_on_ground and on_ground:
            impact = min(1.0, abs(self._prev_vy) / 680.0)
            self.squash_x = 1.14 + 0.14 * impact
            self.squash_y = 0.86 - 0.12 * impact
            landed_triggered = True
        elif is_dashing and not self._prev_dashing:
            self.squash_x = 1.24
            self.squash_y = 0.84

        # Spring squash/stretch smoothly back toward (1.0, 1.0)
        relax = min(1.0, dt * 14.0)
        self.squash_x += (1.0 - self.squash_x) * relax
        self.squash_y += (1.0 - self.squash_y) * relax

        # Determine animation state, sprite pose, and secondary motion
        sprite_key = "player_mage"
        angle = 0.0
        off_x = 0.0
        off_y = 0.0
        extra_sx = 1.0
        extra_sy = 1.0

        if swing_timer > 0.0:
            self.state = "attack"
            sprite_key = "player_mage_attack"
            lunge = min(1.0, swing_timer / 0.16)
            off_x = facing * (6.0 * lunge)
            angle = -facing * (6.0 if combo_step % 2 == 0 else -4.0) * lunge
            extra_sx = 1.0 + 0.08 * lunge
            extra_sy = 1.0 - 0.04 * lunge
        elif is_dashing:
            self.state = "dash"
            sprite_key = "player_mage_run"
            angle = -facing * 12.0
            extra_sx = 1.12
            extra_sy = 0.90
        elif not on_ground:
            if on_wall != 0 and vy > 0.0:
                self.state = "wall_slide"
                sprite_key = "player_mage_jump"
                angle = on_wall * 10.0
                off_x = on_wall * 4.0
                extra_sx = 0.94
                extra_sy = 1.04
            elif is_gliding:
                self.state = "glide"
                sprite_key = "player_mage_jump"
                angle = -facing * 5.0 + math.sin(time_s * 4.5) * 3.5
                off_y = math.sin(time_s * 5.0) * 3.0
                extra_sx = 1.08
                extra_sy = 0.96
            elif vy < -60.0:
                self.state = "jump_rise"
                sprite_key = "player_mage_jump"
                angle = -facing * 6.0
                extra_sx = 0.95
                extra_sy = 1.06
            else:
                self.state = "fall"
                sprite_key = "player_mage_jump"
                angle = facing * 4.0
                extra_sx = 0.97
                extra_sy = 1.03
        elif abs(vx) > 25.0:
            self.state = "run"
            speed_norm = min(1.35, abs(vx) / 300.0)
            self.run_phase += dt * (9.5 + 4.5 * speed_norm)
            half_cycle = int(self.run_phase / math.pi)
            if half_cycle != self._prev_step_half:
                self._prev_step_half = half_cycle
                footstep_triggered = True
            # Alternate between full sprint stride pose and contact passing pose
            stride_wave = math.sin(self.run_phase)
            sprite_key = "player_mage_run" if abs(stride_wave) > 0.35 else "player_mage"
            off_y = -abs(stride_wave) * (5.0 * speed_norm)
            angle = -facing * (4.5 + 4.5 * speed_norm) + stride_wave * 2.5
            extra_sx = 1.0 + 0.04 * abs(stride_wave)
            extra_sy = 1.0 - 0.03 * abs(stride_wave)
        else:
            self.state = "idle"
            sprite_key = "player_mage"
            breath = math.sin(time_s * 2.6)
            extra_sy = 1.0 + 0.025 * breath
            extra_sx = 1.0 - 0.015 * breath
            off_y = -breath * 1.0

        self._prev_on_ground = on_ground
        self._prev_vy = vy
        self._prev_dashing = is_dashing

        return PoseTransform(
            sprite_key=sprite_key,
            state=self.state,
            scale_x=self.squash_x * extra_sx,
            scale_y=self.squash_y * extra_sy,
            angle=angle,
            offset_x=off_x,
            offset_y=off_y,
            footstep_triggered=footstep_triggered,
            landed_triggered=landed_triggered,
            jumped_triggered=jumped_triggered,
        )

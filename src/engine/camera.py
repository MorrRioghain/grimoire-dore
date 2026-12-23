"""Camera with smooth tracking, screen shake, and combat hitstop."""

from __future__ import annotations

import math
import random
import pygame


class Camera:
    """2D side-scrolling camera with exponential follow, shake, and hitstop."""

    def __init__(self, width: int, height: int) -> None:
        self.width: int = int(width)
        self.height: int = int(height)
        self.x: float = 0.0
        self.y: float = 0.0
        self.shake: float = 0.0
        self._hitstop_timer: float = 0.0
        self._shake_ox: float = 0.0
        self._shake_oy: float = 0.0
        self._smoothing: float = 8.5
        self._shake_decay: float = 34.0
        self._rng = random.Random(1832)  # Gustave Dore's birth year

    def follow(
        self,
        target_x: float,
        target_y: float,
        dt: float,
        bounds: pygame.Rect,
    ) -> None:
        """Smoothly center the camera on (target_x, target_y) clamped to bounds."""
        desired_x = target_x - self.width * 0.5
        desired_y = target_y - self.height * 0.5

        if dt > 0.0:
            alpha = 1.0 - math.exp(-self._smoothing * dt)
            self.x += (desired_x - self.x) * alpha
            self.y += (desired_y - self.y) * alpha
        else:
            self.x = desired_x
            self.y = desired_y

        self._clamp_to_bounds(bounds)

    def _clamp_to_bounds(self, bounds: pygame.Rect) -> None:
        if bounds.width <= self.width:
            self.x = bounds.centerx - self.width * 0.5
        else:
            min_x = float(bounds.left)
            max_x = float(bounds.right - self.width)
            self.x = max(min_x, min(max_x, self.x))

        if bounds.height <= self.height:
            self.y = bounds.centery - self.height * 0.5
        else:
            min_y = float(bounds.top)
            max_y = float(bounds.bottom - self.height)
            self.y = max(min_y, min(max_y, self.y))

    def add_shake(self, amount: float) -> None:
        """Add trauma/shake amplitude in pixels."""
        if amount <= 0.0:
            return
        self.shake = min(42.0, self.shake + float(amount))

    def trigger_hitstop(self, duration: float) -> None:
        """Freeze gameplay simulation for `duration` seconds on heavy impact."""
        if duration <= 0.0:
            return
        self._hitstop_timer = max(self._hitstop_timer, float(duration))

    def update(self, dt: float) -> float:
        """Update shake and hitstop. Returns effective dt (0.0 during hitstop)."""
        dt = max(0.0, float(dt))

        if self.shake > 0.0:
            self._shake_ox = self._rng.uniform(-self.shake, self.shake)
            self._shake_oy = self._rng.uniform(-self.shake, self.shake)
            self.shake = max(0.0, self.shake - self._shake_decay * dt)
        else:
            self._shake_ox = 0.0
            self._shake_oy = 0.0

        if self._hitstop_timer > 0.0:
            self._hitstop_timer = max(0.0, self._hitstop_timer - dt)
            return 0.0

        return dt

    def world_to_screen(self, x: float, y: float) -> tuple[int, int]:
        """Convert world coordinates to integer screen coordinates."""
        sx = int(round(x - self.x + self._shake_ox))
        sy = int(round(y - self.y + self._shake_oy))
        return (sx, sy)

    def apply_rect(self, rect: pygame.Rect) -> pygame.Rect:
        """Return a screen-space copy of a world-space pygame.Rect."""
        sx, sy = self.world_to_screen(rect.x, rect.y)
        return pygame.Rect(sx, sy, rect.width, rect.height)

"""Woodcut-styled particle system for ink flecks, glyphs, embers, ash, solar & abyss FX."""

from __future__ import annotations

import math
import random
from typing import Optional
import pygame

from src.config import PALETTE
from src.contracts import Particle
from src.engine.camera import Camera


_DEFAULT_KIND_COLORS: dict[str, tuple[int, int, int]] = {
    "ink": PALETTE["ink_deep"],
    "spark": PALETTE["vellum"],
    "glyph": PALETTE["glyph_silver"],
    "ember": PALETTE["ember_orange"],
    "ash": PALETTE["ash_light"],
    "solar": PALETTE["solar_gold"],
    "abyss": PALETTE["abyss_crimson"],
}


class ParticleSystem:
    """Manages and draws Gustave Dore ink/arcane particles."""

    MAX_PARTICLES = 650

    def __init__(self) -> None:
        self.particles: list[Particle] = []
        self._rng = random.Random(1861)

    def emit(
        self,
        x: float,
        y: float,
        count: int,
        kind: str = "ink",
        color: Optional[tuple[int, int, int]] = None,
        speed_range: tuple[float, float] = (40, 180),
        life_range: tuple[float, float] = (0.25, 0.7),
        size_range: tuple[float, float] = (2, 5),
        gravity: float = 0.0,
        angle_range: tuple[float, float] = (0, 6.283),
    ) -> None:
        """Spawn `count` particles at (x, y) with randomized velocity, life, and size."""
        if count <= 0:
            return
        base_color = color if color is not None else _DEFAULT_KIND_COLORS.get(kind, PALETTE["parchment"])
        lo_spd, hi_spd = speed_range
        lo_life, hi_life = life_range
        lo_sz, hi_sz = size_range
        lo_ang, hi_ang = angle_range

        for _ in range(int(count)):
            angle = self._rng.uniform(lo_ang, hi_ang)
            speed = self._rng.uniform(lo_spd, hi_spd)
            life = max(0.05, self._rng.uniform(lo_life, hi_life))
            size = max(1.0, self._rng.uniform(lo_sz, hi_sz))
            spin = self._rng.uniform(-5.5, 5.5) if kind in ("glyph", "ash", "abyss") else 0.0
            self.particles.append(
                Particle(
                    x=float(x),
                    y=float(y),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    life=life,
                    max_life=life,
                    size=size,
                    color=base_color,
                    kind=kind,
                    gravity=float(gravity),
                    angle=self._rng.uniform(0.0, math.tau),
                    spin=spin,
                )
            )

        if len(self.particles) > self.MAX_PARTICLES:
            overflow = len(self.particles) - self.MAX_PARTICLES
            del self.particles[:overflow]

    def emit_glyph_ring(
        self,
        x: float,
        y: float,
        radius: float,
        color: tuple[int, int, int],
    ) -> None:
        """Emit an expanding circular ring of arcane glyph particles."""
        count = max(10, min(32, int(radius * 0.45)))
        for i in range(count):
            theta = (i / count) * math.tau
            px = x + math.cos(theta) * radius
            py = y + math.sin(theta) * radius
            drift = 28.0 + (i % 3) * 14.0
            life = 0.45 + (i % 4) * 0.07
            self.particles.append(
                Particle(
                    x=px,
                    y=py,
                    vx=math.cos(theta) * drift,
                    vy=math.sin(theta) * drift,
                    life=life,
                    max_life=life,
                    size=3.5 if i % 2 == 0 else 2.5,
                    color=color,
                    kind="glyph",
                    gravity=0.0,
                    angle=theta,
                    spin=3.2 if i % 2 == 0 else -3.2,
                )
            )

        if len(self.particles) > self.MAX_PARTICLES:
            overflow = len(self.particles) - self.MAX_PARTICLES
            del self.particles[:overflow]

    def update(self, dt: float) -> None:
        """Advance all particles and cull expired ones."""
        if dt <= 0.0:
            return
        alive: list[Particle] = []
        drag = max(0.0, 1.0 - 2.2 * dt)
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.vy += p.gravity * dt
            if p.kind in ("ink", "glyph", "ash"):
                p.vx *= drag
                if p.gravity == 0.0:
                    p.vy *= drag
            p.x += p.vx * dt
            p.y += p.vy * dt
            p.angle += p.spin * dt
            alive.append(p)
        self.particles = alive

    def draw(self, surface: pygame.Surface, camera: Camera) -> None:
        """Render active particles onto `surface` in woodcut/arcane style."""
        sw, sh = surface.get_size()
        margin = 24
        ink_void = PALETTE["ink_void"]
        solar_white = PALETTE["solar_white"]
        abyss_violet = PALETTE["abyss_violet"]

        for p in self.particles:
            sx, sy = camera.world_to_screen(p.x, p.y)
            if sx < -margin or sx > sw + margin or sy < -margin or sy > sh + margin:
                continue

            ratio = max(0.0, min(1.0, p.life / p.max_life)) if p.max_life > 0 else 0.0
            rad = max(1, int(round(p.size * (0.35 + 0.65 * ratio))))
            col = p.color

            if p.kind == "ink":
                pygame.draw.circle(surface, col, (sx, sy), rad)
                if rad >= 3:
                    pygame.draw.line(surface, PALETTE["slate_etch"], (sx - rad, sy), (sx + rad, sy), 1)
            elif p.kind == "spark":
                tail_x = int(sx - p.vx * 0.025)
                tail_y = int(sy - p.vy * 0.025)
                pygame.draw.line(surface, col, (tail_x, tail_y), (sx, sy), max(1, rad // 2))
                pygame.draw.circle(surface, solar_white, (sx, sy), max(1, rad // 2))
            elif p.kind == "glyph":
                ca = math.cos(p.angle)
                sa = math.sin(p.angle)
                r = rad + 1
                pts = [
                    (int(sx + ca * r), int(sy + sa * r)),
                    (int(sx - sa * r), int(sy + ca * r)),
                    (int(sx - ca * r), int(sy - sa * r)),
                    (int(sx + sa * r), int(sy - ca * r)),
                ]
                pygame.draw.polygon(surface, col, pts, 1)
                pygame.draw.circle(surface, PALETTE["vellum"], (sx, sy), 1)
            elif p.kind == "ember":
                pts = [
                    (sx, sy - rad - 1),
                    (sx + rad, sy),
                    (sx, sy + rad + 1),
                    (sx - rad, sy),
                ]
                pygame.draw.polygon(surface, col, pts)
                pygame.draw.circle(surface, PALETTE["solar_gold"], (sx, sy), max(1, rad // 2))
            elif p.kind == "solar":
                pygame.draw.circle(surface, col, (sx, sy), rad + 1)
                pygame.draw.circle(surface, solar_white, (sx, sy), max(1, rad // 2))
                pygame.draw.line(surface, solar_white, (sx - rad - 2, sy), (sx + rad + 2, sy), 1)
                pygame.draw.line(surface, solar_white, (sx, sy - rad - 2), (sx, sy + rad + 2), 1)
            elif p.kind == "abyss":
                ca = math.cos(p.angle)
                sa = math.sin(p.angle)
                r = rad + 2
                pts = [
                    (int(sx + ca * r), int(sy + sa * r)),
                    (int(sx - sa * (r * 0.6)), int(sy + ca * (r * 0.6))),
                    (int(sx - ca * r), int(sy - sa * r)),
                    (int(sx + sa * (r * 0.6)), int(sy - ca * (r * 0.6))),
                ]
                pygame.draw.polygon(surface, ink_void, pts)
                pygame.draw.polygon(surface, col, pts, 1)
                if rad >= 3:
                    pygame.draw.circle(surface, abyss_violet, (sx, sy), 1)
            else:
                # "ash" and any other custom kind
                pygame.draw.rect(surface, col, (sx - rad // 2, sy - rad // 2, max(1, rad), max(1, rad)))

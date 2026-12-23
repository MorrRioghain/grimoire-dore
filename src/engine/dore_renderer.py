"""Procedural Gustave Dore woodcut/engraving & chiaroscuro renderer for Grimoire Dore."""

from __future__ import annotations

import math
import random
from typing import Any
import pygame

from src.config import PALETTE
from src.contracts import (
    AirSigilPlatform,
    EnchantmentType,
    LightSource,
    NPCData,
    SpellId,
    TomePickup,
    WeaponType,
)
from src.engine.animator import CharacterAnimator, PoseTransform
from src.engine.art_loader import DoreArtAtlas
from src.engine.camera import Camera


_ENCHANT_COLORS: dict[EnchantmentType, tuple[int, int, int]] = {
    EnchantmentType.NONE: PALETTE["parchment"],
    EnchantmentType.EMBER: PALETTE["ember_orange"],
    EnchantmentType.BLINK: PALETTE["glyph_silver"],
    EnchantmentType.GRAVITY: PALETTE["gravity_indigo"],
    EnchantmentType.AETHER: PALETTE["solar_white"],
}


class DoreRenderer:
    """Procedural woodcut/engraving renderer with chiaroscuro lighting & gothic parallax."""

    def __init__(self, width: int, height: int) -> None:
        self.width: int = int(width)
        self.height: int = int(height)
        self.patterns: dict[str, pygame.Surface] = self._bake_hatch_patterns()
        self._bg_cache: dict[str, pygame.Surface] = {}
        self._light_scale: int = 2
        self._lw: int = max(1, self.width // self._light_scale)
        self._lh: int = max(1, self.height // self._light_scale)
        self._darkness_surf = pygame.Surface((self._lw, self._lh), pygame.SRCALPHA)
        self._glow_surf = pygame.Surface((self._lw, self._lh))
        self._scaled_dark = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self._scaled_glow = pygame.Surface((self.width, self.height))
        self._sun_ray_surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        self._afterimage_surf = pygame.Surface((64, 80), pygame.SRCALPHA)
        self._radial_cutout_cache: dict[tuple[int, int], pygame.Surface] = {}
        self._radial_glow_cache: dict[tuple[int, tuple[int, int, int]], pygame.Surface] = {}
        self._frame_overlay: pygame.Surface = self._bake_engraving_frame()
        self._ash_seeds: list[tuple[float, float, float, float]] = self._init_ash_seeds()
        self._last_mage_world_pos: tuple[float, float] | None = None
        self.atlas: DoreArtAtlas = DoreArtAtlas()
        self._flipped_bg_cache: dict[str, pygame.Surface] = {}
        self.player_animator: CharacterAnimator = CharacterAnimator()
        self.last_pose: PoseTransform | None = None

    # ------------------------------------------------------------------
    # Pre-baked procedural textures (woodcut hatching, vignette, paper)
    # ------------------------------------------------------------------
    def _bake_hatch_patterns(self, size: int = 64) -> dict[str, pygame.Surface]:
        ink = (*PALETTE["ink_void"], 145)
        slate = (*PALETTE["slate_etch"], 115)
        ash = (*PALETTE["ash_light"], 70)

        # Horizontal engraving lines
        horiz = pygame.Surface((size, size), pygame.SRCALPHA)
        for y in range(0, size, 4):
            col = ink if (y // 4) % 2 == 0 else slate
            pygame.draw.line(horiz, col, (0, y), (size, y), 1)

        # Diagonal burin strokes
        diag = pygame.Surface((size, size), pygame.SRCALPHA)
        for offset in range(-size, size * 2, 6):
            pygame.draw.line(diag, ink, (offset, 0), (offset - size, size), 1)

        # Crosshatch (dense shadow shading)
        cross = pygame.Surface((size, size), pygame.SRCALPHA)
        for offset in range(-size, size * 2, 6):
            pygame.draw.line(cross, ink, (offset, 0), (offset - size, size), 1)
            pygame.draw.line(cross, slate, (offset, 0), (offset + size, size), 1)

        # Stipple (engraved stone & paper tooth)
        stipple = pygame.Surface((size, size), pygame.SRCALPHA)
        rng = random.Random(1866)
        for _ in range(110):
            px = rng.randrange(0, size)
            py = rng.randrange(0, size)
            stipple.set_at((px, py), ash if rng.random() < 0.45 else ink)

        return {
            "horizontal": horiz,
            "diagonal": diag,
            "cross": cross,
            "stipple": stipple,
        }

    def _bake_engraving_frame(self) -> pygame.Surface:
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        w, h = self.width, self.height

        # Subtle chiaroscuro edge vignette
        steps = 10
        for i in range(steps):
            alpha = int(110 * ((steps - i) / steps) ** 2)
            pad = i * 6
            rect = pygame.Rect(pad, pad, max(1, w - pad * 2), max(1, h - pad * 2))
            pygame.draw.rect(surf, (*PALETTE["ink_void"], alpha), rect, 6)

        # Fine engraved plate double border
        outer = pygame.Rect(8, 8, w - 16, h - 16)
        inner = pygame.Rect(14, 14, w - 28, h - 28)
        pygame.draw.rect(surf, (*PALETTE["parchment"], 120), outer, 1)
        pygame.draw.rect(surf, (*PALETTE["slate_etch"], 140), inner, 1)

        # Gothic corner filigree flourishes
        corners = [
            (14, 14, 1, 1),
            (w - 14, 14, -1, 1),
            (14, h - 14, 1, -1),
            (w - 14, h - 14, -1, -1),
        ]
        filigree_col = (*PALETTE["parchment"], 155)
        for cx, cy, dx, dy in corners:
            pygame.draw.line(surf, filigree_col, (cx, cy), (cx + dx * 28, cy), 2)
            pygame.draw.line(surf, filigree_col, (cx, cy), (cx, cy + dy * 28), 2)
            pygame.draw.line(surf, filigree_col, (cx + dx * 6, cy + dy * 6), (cx + dx * 18, cy + dy * 6), 1)
            pygame.draw.line(surf, filigree_col, (cx + dx * 6, cy + dy * 6), (cx + dx * 6, cy + dy * 18), 1)
            pygame.draw.circle(surf, filigree_col, (cx + dx * 10, cy + dy * 10), 2)

        # Light paper-grain stipple across plate
        rng = random.Random(1883)
        for _ in range(420):
            gx = rng.randrange(16, max(17, w - 16))
            gy = rng.randrange(16, max(17, h - 16))
            col = (*PALETTE["parchment"], 22) if rng.random() < 0.5 else (*PALETTE["ink_void"], 28)
            surf.set_at((gx, gy), col)

        return surf

    def _init_ash_seeds(self) -> list[tuple[float, float, float, float]]:
        rng = random.Random(1870)
        return [
            (
                rng.uniform(0.0, float(self.width)),
                rng.uniform(0.0, float(self.height)),
                rng.uniform(14.0, 42.0),
                rng.uniform(0.6, 2.2),
            )
            for _ in range(42)
        ]

    def _get_zone_backdrop(self, zone_id: str) -> pygame.Surface:
        if zone_id in self._bg_cache:
            return self._bg_cache[zone_id]

        surf = pygame.Surface((self.width, self.height))
        # Zone-specific chiaroscuro sky tone
        if zone_id == "belfry_of_eclipses":
            top_col = PALETTE["ink_void"]
            mid_col = (34, 30, 40)
            bot_col = PALETTE["charcoal"]
        elif zone_id == "sunken_scriptorium":
            top_col = PALETTE["ink_void"]
            mid_col = (24, 28, 34)
            bot_col = (38, 42, 48)
        elif zone_id == "abyssal_ossuary":
            top_col = PALETTE["ink_void"]
            mid_col = (28, 16, 24)
            bot_col = (44, 24, 32)
        else:
            # nave_of_ash & default
            top_col = PALETTE["ink_void"]
            mid_col = PALETTE["ink_deep"]
            bot_col = PALETTE["charcoal"]

        h = self.height
        for y in range(h):
            t = y / max(1, h - 1)
            if t < 0.55:
                u = t / 0.55
                c = tuple(int(top_col[i] + (mid_col[i] - top_col[i]) * u) for i in range(3))
            else:
                u = (t - 0.55) / 0.45
                c = tuple(int(mid_col[i] + (bot_col[i] - mid_col[i]) * u) for i in range(3))
            pygame.draw.line(surf, c, (0, y), (self.width, y))

        # Horizontal engraving sky lines (Dore sky etching feel)
        for y in range(0, h, 5):
            if (y // 5) % 3 == 0:
                pygame.draw.line(surf, PALETTE["ink_void"], (0, y), (self.width, y), 1)

        self._bg_cache[zone_id] = surf
        return surf

    def _tile_pattern(self, surface: pygame.Surface, rect: pygame.Rect, pattern_name: str) -> None:
        pat = self.patterns.get(pattern_name)
        if pat is None or rect.width <= 0 or rect.height <= 0:
            return
        viewport = surface.get_rect()
        visible = rect.clip(viewport)
        if visible.width <= 0 or visible.height <= 0:
            return
        pw, ph = pat.get_size()
        prev_clip = surface.get_clip()
        clip_rect = visible.clip(prev_clip) if prev_clip else visible
        if clip_rect.width <= 0 or clip_rect.height <= 0:
            return
        surface.set_clip(clip_rect)
        start_x = (clip_rect.left // pw) * pw
        start_y = (clip_rect.top // ph) * ph
        for y in range(start_y, clip_rect.bottom, ph):
            for x in range(start_x, clip_rect.right, pw):
                surface.blit(pat, (x, y))
        surface.set_clip(prev_clip)

    # ------------------------------------------------------------------
    # Parallax Gothic Background
    # ------------------------------------------------------------------
    def draw_parallax_bg(
        self,
        surface: pygame.Surface,
        camera: Camera,
        zone_id: str,
        time_s: float,
    ) -> None:
        """Render Gustave Dore gothic cathedral/ossuary engraving plate with parallax & ash."""
        plate = self.atlas.get_zone_plate(zone_id)
        w, h = self.width, self.height
        if plate is not None:
            pw, ph = plate.get_size()
            if pw != w or ph != h:
                plate = pygame.transform.smoothscale(plate, (w, h))
            flipped = self._flipped_bg_cache.get(zone_id)
            if flipped is None or flipped.get_size() != (w, h):
                flipped = pygame.transform.flip(plate, True, False)
                self._flipped_bg_cache[zone_id] = flipped
            # Mirror-seamless horizontal parallax across the 2*w span
            span = w * 2
            ox = int(camera.x * 0.14) % span
            oy = max(-36, min(36, int(-camera.y * 0.04)))
            surface.blit(plate, (-ox, oy))
            surface.blit(flipped, (w - ox, oy))
            if span - ox < w:
                surface.blit(plate, (span - ox, oy))
            # Subtle drifting engraved ash motes
            for sx_n, sy_n, speed, radius in self._ash_seeds:
                ax = int((sx_n * w - camera.x * 0.25 - time_s * speed * 14.0) % w)
                ay = int((sy_n * h + time_s * speed * 18.0) % h)
                pygame.draw.circle(surface, PALETTE["parchment"], (ax, ay), max(1, int(radius)))
            return

        backdrop = self._get_zone_backdrop(zone_id)
        surface.blit(backdrop, (0, 0))

        w, h = self.width, self.height

        # Celestial moon / eclipse focal point (0.04x parallax)
        moon_x = int(w * 0.72 - camera.x * 0.04) % (w + 260) - 100
        moon_y = int(h * 0.22 - camera.y * 0.03)
        moon_y = max(70, min(h // 2, moon_y))
        is_eclipse = zone_id in ("belfry_of_eclipses", "abyssal_ossuary")

        # Concentric engraved moon halo rings
        for r, col in ((135, PALETTE["charcoal"]), (104, PALETTE["slate_etch"]), (76, PALETTE["stone_mid"])):
            pygame.draw.circle(surface, col, (moon_x, moon_y), r, 1)

        if is_eclipse:
            corona = PALETTE["solar_gold"] if zone_id == "belfry_of_eclipses" else PALETTE["abyss_crimson"]
            pygame.draw.circle(surface, corona, (moon_x, moon_y), 52)
            pygame.draw.circle(surface, PALETTE["ink_void"], (moon_x + 4, moon_y - 2), 48)
            for i in range(16):
                ang = i * (math.tau / 16.0) + time_s * 0.08
                r1, r2 = 52, 72 + (i % 2) * 18
                pygame.draw.line(
                    surface,
                    corona,
                    (int(moon_x + math.cos(ang) * r1), int(moon_y + math.sin(ang) * r1)),
                    (int(moon_x + math.cos(ang) * r2), int(moon_y + math.sin(ang) * r2)),
                    1,
                )
        else:
            pygame.draw.circle(surface, PALETTE["parchment"], (moon_x, moon_y), 46)
            pygame.draw.circle(surface, PALETTE["vellum"], (moon_x - 6, moon_y - 6), 34)
            # Etched lunar shading
            for dy in range(-36, 37, 6):
                span = int(math.sqrt(max(0, 44 * 44 - dy * dy)))
                pygame.draw.line(
                    surface,
                    PALETTE["ash_light"],
                    (moon_x + span // 4, moon_y + dy),
                    (moon_x + span, moon_y + dy),
                    1,
                )

        # Drifting engraved cloud strata (0.08x parallax)
        cloud_shift = (camera.x * 0.08 + time_s * 8.0) % 360
        for i in range(-1, w // 360 + 3):
            cx = int(i * 360 - cloud_shift)
            cy = int(h * 0.28 + (i % 2) * 42)
            pygame.draw.ellipse(surface, PALETTE["charcoal"], (cx, cy, 240, 34))
            pygame.draw.ellipse(surface, PALETTE["slate_etch"], (cx + 18, cy + 4, 200, 14), 1)

        # Far gothic pointed cathedral arches (0.16x parallax)
        arch_span = 260
        far_ox = int(camera.x * 0.16) % arch_span
        for i in range(-1, w // arch_span + 3):
            ax = i * arch_span - far_ox
            self._draw_pointed_arch(surface, ax, 60, arch_span, h - 60, PALETTE["ink_deep"], PALETTE["slate_etch"])

        # Mid-ground zone-themed gothic columns & details (0.34x parallax)
        col_span = 320
        mid_ox = int(camera.x * 0.34) % col_span
        for i in range(-1, w // col_span + 3):
            px = i * col_span - mid_ox
            pillar_rect = pygame.Rect(px, 0, 44, h)
            pygame.draw.rect(surface, PALETTE["ink_deep"], pillar_rect)
            pygame.draw.line(surface, PALETTE["slate_etch"], (px + 4, 0), (px + 4, h), 1)
            pygame.draw.line(surface, PALETTE["charcoal"], (px + 14, 0), (px + 14, h), 1)
            pygame.draw.line(surface, PALETTE["stone_mid"], (px + 41, 0), (px + 41, h), 1)

            if zone_id == "sunken_scriptorium":
                # Recessed tall library bookshelves between pillars
                shelf_x = px + 68
                for sy in range(150, h - 80, 72):
                    pygame.draw.line(surface, PALETTE["charcoal"], (shelf_x, sy), (shelf_x + 190, sy), 3)
                    for bx in range(shelf_x + 6, shelf_x + 184, 14):
                        bh = 26 + ((bx * 7 + sy) % 18)
                        pygame.draw.rect(surface, PALETTE["ink_deep"], (bx, sy - bh, 10, bh))
                        pygame.draw.rect(surface, PALETTE["slate_etch"], (bx, sy - bh, 10, bh), 1)
            elif zone_id == "belfry_of_eclipses":
                # Hanging chains & cathedral bell silhouette
                chain_x = px + 160
                pygame.draw.line(surface, PALETTE["slate_etch"], (chain_x, 0), (chain_x, 220), 2)
                bell_pts = [
                    (chain_x - 14, 220),
                    (chain_x + 14, 220),
                    (chain_x + 32, 278),
                    (chain_x - 32, 278),
                ]
                pygame.draw.polygon(surface, PALETTE["ink_deep"], bell_pts)
                pygame.draw.polygon(surface, PALETTE["stone_mid"], bell_pts, 1)
            elif zone_id == "abyssal_ossuary":
                # Ribbed bone-like pointed catacomb alcoves
                alc_x = px + 100
                pygame.draw.ellipse(surface, PALETTE["ink_void"], (alc_x, 220, 120, 220))
                pygame.draw.ellipse(surface, PALETTE["abyss_violet"], (alc_x, 220, 120, 220), 1)
            else:
                # Nave of Ash: tattered cathedral banners
                bx = px + 146
                sway = int(math.sin(time_s * 1.4 + i) * 7)
                banner = [
                    (bx, 70),
                    (bx + 36, 70),
                    (bx + 34 + sway, 250),
                    (bx + 18 + sway, 218),
                    (bx + 2 + sway, 255),
                ]
                pygame.draw.polygon(surface, PALETTE["ink_deep"], banner)
                pygame.draw.polygon(surface, PALETTE["slate_etch"], banner, 1)

        # Falling ash motes (engraving atmosphere)
        for sx0, sy0, spd, phase in self._ash_seeds:
            ax = int((sx0 - camera.x * 0.25 + math.sin(time_s * 0.9 + phase) * 28.0) % w)
            ay = int((sy0 + time_s * spd - camera.y * 0.15) % h)
            col = PALETTE["ash_light"] if phase > 1.4 else PALETTE["slate_etch"]
            pygame.draw.rect(surface, col, (ax, ay, 2, 2))

    def _draw_pointed_arch(
        self,
        surface: pygame.Surface,
        x: int,
        top_y: int,
        span: int,
        height: int,
        fill_col: tuple[int, int, int],
        line_col: tuple[int, int, int],
    ) -> None:
        mid_x = x + span // 2
        spring_y = top_y + int(height * 0.36)
        # Left & right spandrel ribs
        pts_left = [
            (x, top_y),
            (mid_x, top_y),
            (mid_x, top_y + 24),
            (x + span // 5, spring_y - 24),
            (x + 18, spring_y),
            (x + 18, top_y + height),
            (x, top_y + height),
        ]
        pts_right = [
            (x + span, top_y),
            (mid_x, top_y),
            (mid_x, top_y + 24),
            (x + span - span // 5, spring_y - 24),
            (x + span - 18, spring_y),
            (x + span - 18, top_y + height),
            (x + span, top_y + height),
        ]
        pygame.draw.polygon(surface, fill_col, pts_left)
        pygame.draw.polygon(surface, fill_col, pts_right)
        pygame.draw.lines(surface, line_col, False, pts_left[2:6], 1)
        pygame.draw.lines(surface, line_col, False, pts_right[2:6], 1)
        # Subtle rose-window tracery ring in arch crown
        pygame.draw.circle(surface, line_col, (mid_x, top_y + 78), 26, 1)

    # ------------------------------------------------------------------
    # Tiles & Architecture
    # ------------------------------------------------------------------
    def draw_tile(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        tile_kind: str,
        camera: Camera,
    ) -> None:
        """Draw an engraved stone, gothic pillar, one-way platform, or altar tile."""
        srect = camera.apply_rect(rect)
        viewport = pygame.Rect(-4, -4, self.width + 8, self.height + 8)
        if not srect.colliderect(viewport):
            return
        vrect = srect.clip(surface.get_rect())
        if vrect.width <= 0 or vrect.height <= 0:
            return

        kind = (tile_kind or "stone").lower()
        if kind in ("pillar", "gothic_pillar"):
            if self.atlas.tile_pillar is not None:
                self._blit_tiled_surface(surface, vrect, self.atlas.tile_pillar)
            else:
                pygame.draw.rect(surface, PALETTE["charcoal"], vrect)
                self._tile_pattern(surface, vrect, "horizontal")
                for fx in range(srect.left + 6, srect.right - 4, 8):
                    if vrect.left <= fx <= vrect.right:
                        pygame.draw.line(surface, PALETTE["ink_void"], (fx, vrect.top), (fx, vrect.bottom), 1)
                        pygame.draw.line(surface, PALETTE["stone_mid"], (fx + 2, vrect.top), (fx + 2, vrect.bottom), 1)
            # Carved capital & base plinth
            cap = pygame.Rect(srect.left - 4, srect.top, srect.width + 8, min(12, srect.height))
            base = pygame.Rect(srect.left - 4, srect.bottom - min(12, srect.height), srect.width + 8, min(12, srect.height))
            if cap.colliderect(vrect):
                pygame.draw.rect(surface, PALETTE["stone_mid"], cap)
                pygame.draw.rect(surface, PALETTE["ink_void"], cap, 2)
                pygame.draw.line(surface, PALETTE["parchment"], (cap.left, cap.top + 1), (cap.right, cap.top + 1), 1)
            if base.colliderect(vrect):
                pygame.draw.rect(surface, PALETTE["stone_mid"], base)
                pygame.draw.rect(surface, PALETTE["ink_void"], base, 2)
            pygame.draw.rect(surface, PALETTE["ink_void"], vrect, 1)
        elif kind in ("platform", "oneway"):
            if self.atlas.tile_platform is not None:
                pw, ph = self.atlas.tile_platform.get_size()
                slab = pygame.Rect(srect.left, srect.top, srect.width, ph)
                vslab = slab.clip(surface.get_rect())
                if vslab.width > 0 and vslab.height > 0:
                    old_clip = surface.get_clip()
                    surface.set_clip(vslab)
                    start_x = srect.left + max(0, ((vslab.left - srect.left) // pw)) * pw
                    for bx in range(start_x, vslab.right, pw):
                        surface.blit(self.atlas.tile_platform, (bx, srect.top))
                    surface.set_clip(old_clip)
            else:
                h = min(18, max(8, srect.height))
                slab = pygame.Rect(srect.left, srect.top, srect.width, h)
                vslab = slab.clip(surface.get_rect())
                pygame.draw.rect(surface, PALETTE["slate_etch"], vslab)
                self._tile_pattern(surface, vslab, "diagonal")
                pygame.draw.line(surface, PALETTE["parchment"], (vslab.left, vslab.top), (vslab.right, vslab.top), 2)
                pygame.draw.line(surface, PALETTE["ink_void"], (vslab.left, vslab.bottom), (vslab.right, vslab.bottom), 2)
        elif kind == "altar":
            if self.atlas.tile_stone is not None:
                self._blit_tiled_surface(surface, vrect, self.atlas.tile_stone)
            else:
                pygame.draw.rect(surface, PALETTE["charcoal"], vrect)
                self._tile_pattern(surface, vrect, "cross")
            pygame.draw.rect(surface, PALETTE["parchment"], srect, 2)
            cx, cy = srect.center
            r = max(6, min(srect.width, srect.height) // 3)
            pygame.draw.circle(surface, PALETTE["solar_gold"], (cx, cy), r, 1)
            pygame.draw.line(surface, PALETTE["solar_gold"], (cx - r - 4, cy), (cx + r + 4, cy), 1)
            pygame.draw.line(surface, PALETTE["solar_gold"], (cx, cy - r - 4), (cx, cy + r + 4), 1)
            pygame.draw.line(surface, PALETTE["vellum"], (vrect.left, srect.top), (vrect.right, srect.top), 2)
        else:
            # Solid carved Dore masonry stone
            if self.atlas.tile_stone is not None:
                self._blit_tiled_surface(surface, vrect, self.atlas.tile_stone)
            else:
                pygame.draw.rect(surface, PALETTE["charcoal"], vrect)
                self._tile_pattern(surface, vrect, "cross")
            # Ashlar stone block joints clipped to viewport
            bh = 24
            first_row = max(0, (vrect.top - srect.top) // bh)
            for row_i in range(first_row, (vrect.bottom - srect.top) // bh + 1):
                by = srect.top + row_i * bh
                if vrect.top <= by <= vrect.bottom:
                    pygame.draw.line(surface, PALETTE["ink_void"], (vrect.left, by), (vrect.right, by), 1)
                offset = 24 if row_i % 2 else 0
                start_x = srect.left + offset + max(0, ((vrect.left - (srect.left + offset)) // 48)) * 48
                for bx in range(start_x, vrect.right, 48):
                    if vrect.left <= bx <= vrect.right:
                        pygame.draw.line(surface, PALETTE["ink_void"], (bx, max(vrect.top, by)), (bx, min(vrect.bottom, by + bh)), 1)
            # Top parchment highlight edge (chiaroscuro rim light)
            if vrect.top <= srect.top + 2 <= vrect.bottom:
                pygame.draw.line(surface, PALETTE["parchment"], (vrect.left, srect.top + 1), (vrect.right, srect.top + 1), 2)
            pygame.draw.rect(surface, PALETTE["ink_void"], vrect, 1)

    def _blit_tiled_surface(self, surface: pygame.Surface, target_rect: pygame.Rect, tile: pygame.Surface) -> None:
        tw, th = tile.get_size()
        if tw <= 0 or th <= 0:
            return
        old_clip = surface.get_clip()
        surface.set_clip(target_rect)
        for y in range(target_rect.top, target_rect.bottom, th):
            for x in range(target_rect.left, target_rect.right, tw):
                surface.blit(tile, (x, y))
        surface.set_clip(old_clip)

    # ------------------------------------------------------------------
    # Environmental Map Props, Gothic Portal Arches & Volumetric God-Rays
    # ------------------------------------------------------------------
    def draw_map_prop(
        self,
        surface: pygame.Surface,
        prop: dict[str, Any],
        camera: Camera,
        time_s: float,
    ) -> None:
        """Render a Gustave Dore / Trench Crusade environmental prop with subtle motion."""
        kind = str(prop.get("kind", ""))
        sx, sy = camera.world_to_screen(float(prop.get("x", 0.0)), float(prop.get("y", 0.0)))
        if sx < -200 or sx > self.width + 200 or sy < -240 or sy > self.height + 240:
            return
        sprite = self.atlas.get_prop(kind, bool(prop.get("flip", False)))
        if sprite is None:
            return

        anchor = str(prop.get("anchor", "bottom"))
        draw_surf = sprite
        if kind == "banner":
            sway = math.sin(time_s * 1.9 + float(prop.get("x", 0.0)) * 0.01) * 3.5
            draw_surf = pygame.transform.rotate(sprite, sway)
        elif kind == "bell":
            sway = math.sin(time_s * 1.2 + float(prop.get("x", 0.0)) * 0.008) * 5.0
            draw_surf = pygame.transform.rotate(sprite, sway)

        if anchor == "top":
            dest = draw_surf.get_rect(midtop=(sx, sy))
        else:
            dest = draw_surf.get_rect(midbottom=(sx, sy))
        surface.blit(draw_surf, dest)

        if kind == "candelabra":
            # Flickering candlelight glow on top of candelabra
            flicker = 1.0 + math.sin(time_s * 13.0 + float(prop.get("x", 0.0))) * 0.14
            glow = self._get_radial_glow(int(48 * flicker), PALETTE["solar_gold"])
            surface.blit(
                glow,
                (sx - glow.get_width() // 2, dest.top + 16 - glow.get_height() // 2),
                special_flags=pygame.BLEND_RGB_ADD,
            )

    def draw_portal_arch(
        self,
        surface: pygame.Surface,
        portal: Any,
        camera: Camera,
        time_s: float,
    ) -> None:
        """Render a pointed Gothic cathedral doorway marking a room transition."""
        prect = camera.apply_rect(portal.rect)
        if prect.right < -80 or prect.left > self.width + 80:
            return
        arch = self.atlas.get_prop("portal_arch")
        if arch is not None:
            dest = arch.get_rect(midbottom=(prect.centerx, prect.bottom + 2))
            pulse = int(40 + 18 * math.sin(time_s * 3.0))
            glow = self._get_radial_glow(64, PALETTE["glyph_silver"])
            surface.blit(
                glow,
                (prect.centerx - glow.get_width() // 2, prect.centery - glow.get_height() // 2),
                special_flags=pygame.BLEND_RGB_ADD,
            )
            surface.blit(arch, dest)
            # Shimmering threshold runes inside doorway
            ry = prect.centery + int(math.sin(time_s * 2.4) * 8)
            pygame.draw.circle(surface, PALETTE["solar_gold"], (prect.centerx, ry), 8, 1)
            pygame.draw.circle(surface, (pulse + 160, pulse + 180, pulse + 190), (prect.centerx, ry), 3)
        else:
            pygame.draw.rect(surface, PALETTE["ink_void"], prect)
            pygame.draw.rect(surface, PALETTE["glyph_silver"], prect, 2)

    def draw_atmosphere_overlay(
        self,
        surface: pygame.Surface,
        camera: Camera,
        zone_id: str,
        time_s: float,
    ) -> None:
        """Subtle diagonal Gustave Dore volumetric god-rays and drifting floor mist."""
        self._sun_ray_surf.fill((0, 0, 0, 0))
        ray_col = PALETTE["solar_gold"] if zone_id == "belfry_of_eclipses" else PALETTE["parchment"]
        if zone_id == "abyssal_ossuary":
            ray_col = PALETTE["abyss_crimson"]
        # 3 wide diagonal shafts of cathedral light scrolling slowly with parallax
        for idx, base_x in enumerate((260, 760, 1220)):
            rx = int((base_x - camera.x * 0.22 + math.sin(time_s * 0.4 + idx) * 18) % (self.width + 360)) - 180
            pts = [
                (rx, 0),
                (rx + 120, 0),
                (rx - 140, self.height),
                (rx - 300, self.height),
            ]
            pygame.draw.polygon(self._sun_ray_surf, (*ray_col, 14), pts)
        surface.blit(self._sun_ray_surf, (0, 0))

    # ------------------------------------------------------------------
    # Air Sigil Platform (Witch Hat Atelier ink-drawn mid-air footing)
    # ------------------------------------------------------------------
    def draw_air_sigil(
        self,
        surface: pygame.Surface,
        sigil: AirSigilPlatform,
        camera: Camera,
        time_s: float,
    ) -> None:
        srect = camera.apply_rect(sigil.rect)
        if srect.right < -20 or srect.left > self.width + 20:
            return

        ratio = max(0.0, min(1.0, sigil.remaining / max(0.001, sigil.max_duration)))
        # Flicker softly when about to expire
        if ratio < 0.25 and int(time_s * 18) % 2 == 0:
            col = PALETTE["slate_etch"]
            core = PALETTE["ash_light"]
        else:
            col = PALETTE["glyph_silver"]
            core = PALETTE["vellum"]

        cy = srect.centery
        pygame.draw.line(surface, PALETTE["ink_void"], (srect.left - 2, cy + 2), (srect.right + 2, cy + 2), 5)
        pygame.draw.line(surface, col, (srect.left, cy), (srect.right, cy), 3)
        pygame.draw.line(surface, core, (srect.left + 4, cy - 1), (srect.right - 4, cy - 1), 1)

        # Inscribed rune circles at center and ends
        for rx, rad in ((srect.left + 4, 5), (srect.centerx, 9), (srect.right - 4, 5)):
            pygame.draw.circle(surface, col, (rx, cy), rad, 1)
            ang = time_s * 2.5 + sigil.glyph_seed * 0.7
            dx = int(math.cos(ang) * rad)
            dy = int(math.sin(ang) * rad)
            pygame.draw.line(surface, core, (rx - dx, cy - dy), (rx + dx, cy + dy), 1)

    # ------------------------------------------------------------------
    # Player Mage (Witch Hat Atelier inspired agile silhouette)
    # ------------------------------------------------------------------
    def draw_mage(
        self,
        surface: pygame.Surface,
        player: Any,
        camera: Camera,
        time_s: float,
    ) -> None:
        # 1. Dash afterimages (reusing pre-allocated scratch surface)
        afterimages = getattr(player, "afterimages", None) or []
        rect = player.rect
        self._last_mage_world_pos = (float(rect.centerx), float(rect.centery))
        gw = rect.width + 16
        gh = rect.height + 16
        if gw > self._afterimage_surf.get_width() or gh > self._afterimage_surf.get_height():
            self._afterimage_surf = pygame.Surface((gw, gh), pygame.SRCALPHA)
        for item in afterimages:
            if len(item) >= 3:
                ax, ay, alpha_val = item[0], item[1], item[2]
            else:
                continue
            sx, sy = camera.world_to_screen(ax, ay)
            self._afterimage_surf.fill((0, 0, 0, 0))
            a = int(max(25, min(140, alpha_val * 160 if alpha_val <= 1.0 else alpha_val)))
            pygame.draw.polygon(
                self._afterimage_surf,
                (*PALETTE["glyph_silver"], a),
                [
                    (rect.width // 2 + 8, 2),
                    (rect.width + 12, rect.height + 12),
                    (4, rect.height + 12),
                ],
            )
            surface.blit(self._afterimage_surf, (sx - 8, sy - 8), area=pygame.Rect(0, 0, gw, gh))

        srect = camera.apply_rect(rect)
        facing = 1 if getattr(player, "facing", 1) >= 0 else -1
        vx = float(getattr(player, "vx", 0.0))
        vy = float(getattr(player, "vy", 0.0))
        is_gliding = bool(getattr(player, "is_gliding", False))
        invuln = float(getattr(player, "invuln_timer", 0.0))

        # Use Gustave Dore x Trench Crusade engraved pilgrim-mage multi-pose animation
        pose = self.player_animator.update(player, time_s)
        self.last_pose = pose
        mage_sprite = self.atlas.get_sprite(pose.sprite_key, facing)
        if mage_sprite is not None:
            # Sprite-based ink dash afterimages matching current pose
            for item in afterimages:
                if len(item) >= 3:
                    ax, ay, alpha_val = item[0], item[1], item[2]
                    asx, asy = camera.world_to_screen(ax + rect.width * 0.5, ay + rect.height)
                    a = int(max(30, min(155, alpha_val * 170 if alpha_val <= 1.0 else alpha_val)))
                    ghost = self.atlas.get_tinted_silhouette(pose.sprite_key, facing, PALETTE["glyph_silver"], a)
                    if ghost is not None:
                        gr = ghost.get_rect(midbottom=(asx, asy + 4))
                        surface.blit(ghost, gr)

            # Ground contact shadow (shrinks when airborne)
            shadow_scale = 1.0 if getattr(player, "on_ground", True) else 0.58
            sw = int(46 * shadow_scale)
            shadow_r = pygame.Rect(srect.centerx - sw // 2, srect.bottom - 5, sw, max(4, int(10 * shadow_scale)))
            pygame.draw.ellipse(surface, PALETTE["ink_void"], shadow_r)

            # Animated billowing tattered scarf / cloak ribbons trailing behind shoulders
            shoulder_x = srect.centerx - facing * 10 + int(pose.offset_x)
            shoulder_y = srect.bottom - 62 + int(pose.offset_y)
            wind_x = max(-42.0, min(42.0, -vx * 0.11 - facing * (22.0 if is_gliding else 12.0)))
            wind_y = max(-24.0, min(28.0, -vy * 0.04 + (8.0 if is_gliding else 4.0)))
            for r_idx, (thick, col) in enumerate(((4, PALETTE["ink_deep"]), (2, PALETTE["parchment"]))):
                pts = [(shoulder_x, shoulder_y + r_idx * 4)]
                for seg in range(1, 5):
                    t = seg / 4.0
                    wave = math.sin(time_s * (12.0 if abs(vx) > 30 or is_gliding else 4.0) - seg * 1.1 + r_idx) * (6.0 * t)
                    pts.append((
                        int(shoulder_x + wind_x * t),
                        int(shoulder_y + r_idx * 4 + wind_y * t + wave),
                    ))
                pygame.draw.lines(surface, col, False, pts, thick)

            # Soft parchment chiaroscuro halo behind protagonist for crisp figure-ground readability
            rim_glow = self._get_radial_glow(54, PALETTE["parchment"])
            surface.blit(
                rim_glow,
                (srect.centerx - rim_glow.get_width() // 2, srect.centery - 18 - rim_glow.get_height() // 2),
                special_flags=pygame.BLEND_RGB_ADD,
            )

            # Apply squash-and-stretch + dynamic lean anchored cleanly to midbottom
            bw, bh = mage_sprite.get_size()
            tw = max(12, int(round(bw * pose.scale_x)))
            th = max(12, int(round(bh * pose.scale_y)))
            draw_surf = pygame.transform.smoothscale(mage_sprite, (tw, th)) if (tw != bw or th != bh) else mage_sprite
            if abs(pose.angle) > 0.8:
                draw_surf = pygame.transform.rotate(draw_surf, pose.angle)

            anchor_x = srect.centerx + int(pose.offset_x)
            anchor_y = srect.bottom + 4 + int(pose.offset_y)
            dest = draw_surf.get_rect(midbottom=(anchor_x, anchor_y))
            surface.blit(draw_surf, dest)

            # Brief white flash during invulnerability frames
            if invuln > 0.0 and int(time_s * 20) % 2 == 0:
                flash = self.atlas.get_tinted_silhouette(pose.sprite_key, facing, PALETTE["solar_white"], 145)
                if flash is not None:
                    fscaled = pygame.transform.smoothscale(flash, (tw, th)) if (tw != bw or th != bh) else flash
                    if abs(pose.angle) > 0.8:
                        fscaled = pygame.transform.rotate(fscaled, pose.angle)
                    fdest = fscaled.get_rect(midbottom=(anchor_x, anchor_y))
                    surface.blit(fscaled, fdest)

            # Active weapon slash arc & enchantment aura (skip placeholder stick dagger since sprite holds dagger)
            ws = getattr(player, "weapon_system", None)
            if ws is not None:
                self._draw_mage_weapon(surface, srect, facing, ws, time_s, sprite_mode=True)
            return
        if invuln > 0.0 and int(time_s * 20) % 2 == 0:
            # Brief chiaroscuro flicker during invulnerability frames
            outline_col = PALETTE["solar_white"]
        else:
            outline_col = PALETTE["parchment"]

        cx = srect.centerx
        top_y = srect.top
        bot_y = srect.bottom

        # 2. Flowing ink-etched cloak (flares wide when gliding, trails opposite velocity)
        billow = max(-18, min(18, int(-vx * 0.045)))
        flutter = int(math.sin(time_s * 9.0) * (4 if abs(vx) > 20 or is_gliding else 1.5))
        wing_spread = 16 if is_gliding else 6
        cloak_pts = [
            (cx - facing * 4, top_y + 16),
            (cx + facing * 6, top_y + 16),
            (cx + facing * (10 + wing_spread) + billow // 2, bot_y - 2 + flutter),
            (cx + billow, bot_y),
            (cx - facing * (12 + wing_spread) + billow, bot_y - 3 - flutter),
        ]
        pygame.draw.polygon(surface, PALETTE["ink_deep"], cloak_pts)
        pygame.draw.polygon(surface, outline_col, cloak_pts, 1)
        # Inner cloak fold lines (woodcut detail)
        pygame.draw.line(surface, PALETTE["slate_etch"], (cx, top_y + 18), (cx + billow // 2, bot_y - 4), 1)
        pygame.draw.line(surface, PALETTE["slate_etch"], (cx - facing * 3, top_y + 20), (cx - facing * 8 + billow, bot_y - 5), 1)

        # 3. Tunic collar & scarf ribbon
        pygame.draw.line(surface, PALETTE["parchment"], (cx - 6, top_y + 17), (cx + 6, top_y + 17), 2)
        ribbon_end_x = cx - facing * 14 + billow
        ribbon_end_y = top_y + 22 + flutter
        pygame.draw.line(surface, PALETTE["glyph_silver"], (cx - facing * 2, top_y + 17), (ribbon_end_x, ribbon_end_y), 2)

        # 4. Head & glowing arcane eyes
        head_y = top_y + 12
        pygame.draw.circle(surface, PALETTE["ink_void"], (cx, head_y), 6)
        eye_x = cx + facing * 3
        pygame.draw.circle(surface, PALETTE["solar_white"], (eye_x, head_y), 2)

        # 5. Pointed Witch Hat Atelier hat with wide brim & bent spire tip
        brim_y = top_y + 8
        pygame.draw.line(surface, PALETTE["ink_void"], (cx - 17, brim_y + 1), (cx + 17, brim_y + 1), 4)
        pygame.draw.line(surface, outline_col, (cx - 17, brim_y), (cx + 17, brim_y), 2)
        tip_lean = -facing * 12 + int(max(-8, min(8, -vx * 0.02)))
        hat_pts = [
            (cx - 10, brim_y),
            (cx + 10, brim_y),
            (cx + tip_lean // 2, top_y - 10),
            (cx + tip_lean, top_y - 16 + int(max(-4, min(4, -vy * 0.008)))),
        ]
        pygame.draw.polygon(surface, PALETTE["ink_deep"], hat_pts)
        pygame.draw.polygon(surface, outline_col, hat_pts, 1)
        # Hat glyph band
        pygame.draw.line(surface, PALETTE["solar_gold"], (cx - 8, brim_y - 2), (cx + 8, brim_y - 2), 2)

        # 6. Equipped weapon & enchanted swing arc
        ws = getattr(player, "weapon_system", None)
        if ws is not None:
            self._draw_mage_weapon(surface, srect, facing, ws, time_s)

    def _draw_mage_weapon(
        self,
        surface: pygame.Surface,
        srect: pygame.Rect,
        facing: int,
        ws: Any,
        time_s: float,
        sprite_mode: bool = False,
    ) -> None:
        weapon = getattr(ws, "active_weapon", WeaponType.DAGGER)
        enchant = getattr(ws, "active_enchantment", EnchantmentType.NONE)
        swing_timer = float(getattr(ws, "swing_arc_timer", 0.0))
        swing_dir = int(getattr(ws, "swing_dir", facing)) or facing
        accent = _ENCHANT_COLORS.get(enchant, PALETTE["parchment"])

        hand_x = srect.centerx + facing * 10
        hand_y = srect.centery + 4

        # Resting / held blade silhouette (in sprite_mode, only draw Greatsword or enchantment glint)
        if weapon == WeaponType.GREATSWORD:
            tip_x = hand_x + facing * 34
            tip_y = hand_y - 26
            pygame.draw.line(surface, PALETTE["ink_void"], (hand_x, hand_y), (tip_x, tip_y), 7)
            pygame.draw.line(surface, PALETTE["parchment"], (hand_x, hand_y), (tip_x, tip_y), 3)
            if enchant != EnchantmentType.NONE:
                pygame.draw.line(surface, accent, (hand_x + facing * 4, hand_y - 3), (tip_x, tip_y), 2)
        elif not sprite_mode:
            tip_x = hand_x + facing * 15
            tip_y = hand_y - 5
            pygame.draw.line(surface, PALETTE["parchment"], (hand_x, hand_y), (tip_x, tip_y), 2)
            if enchant != EnchantmentType.NONE:
                pygame.draw.line(surface, accent, (hand_x, hand_y), (tip_x, tip_y), 1)
        elif enchant != EnchantmentType.NONE:
            # Subtle glowing enchantment sigil at the dagger tip
            pygame.draw.circle(surface, accent, (hand_x + facing * 22, hand_y - 6), 5, 1)
            pygame.draw.circle(surface, PALETTE["solar_white"], (hand_x + facing * 22, hand_y - 6), 2)

        # Active slash arc (woodcut motion crescent)
        if swing_timer > 0.0:
            arc_r = 56 if weapon == WeaponType.GREATSWORD else 34
            arc_rect = pygame.Rect(
                srect.centerx - arc_r + swing_dir * 12,
                srect.centery - arc_r,
                arc_r * 2,
                arc_r * 2,
            )
            if swing_dir >= 0:
                start_a, end_a = -1.15, 1.15
            else:
                start_a, end_a = math.pi - 1.15, math.pi + 1.15

            width_px = 6 if weapon == WeaponType.GREATSWORD else 3
            pygame.draw.arc(surface, accent, arc_rect, start_a, end_a, width_px)
            inner_rect = arc_rect.inflate(-10, -10)
            pygame.draw.arc(surface, PALETTE["vellum"], inner_rect, start_a + 0.15, end_a - 0.15, max(1, width_px - 2))

    # ------------------------------------------------------------------
    # Enemies & Bosses (5 Gustave Dore archetypes)
    # ------------------------------------------------------------------
    def draw_enemy(
        self,
        surface: pygame.Surface,
        enemy: Any,
        camera: Camera,
        time_s: float,
    ) -> None:
        if getattr(enemy, "dead", False):
            return

        srect = camera.apply_rect(enemy.rect)
        if srect.right < -80 or srect.left > self.width + 80 or srect.bottom < -80 or srect.top > self.height + 80:
            return

        kind = str(getattr(enemy, "kind", "ink_wraith")).lower()
        facing = 1 if getattr(enemy, "facing", -1) >= 0 else -1
        hurt = float(getattr(enemy, "hurt_timer", 0.0)) > 0.0
        burning = float(getattr(enemy, "burn_timer", 0.0)) > 0.0
        state = str(getattr(enemy, "state", "idle")).lower()
        rim = PALETTE["solar_white"] if hurt else PALETTE["parchment"]
        cx, cy = srect.center

        # Use Trench Crusade x Gustave Dore engraved enemy & boss sprites when available
        enemy_sprite = self.atlas.get_sprite(kind, facing)
        if enemy_sprite is not None:
            is_boss = bool(getattr(enemy, "is_boss", False))
            is_flying = kind in ("ink_wraith", "gargoyle")
            bob = int(math.sin(time_s * (4.6 if is_flying else 2.8) + cx * 0.02) * (6 if is_flying else 2))

            # Ground contact shadow
            sw = max(36, int(enemy_sprite.get_width() * 0.55))
            pygame.draw.ellipse(surface, PALETTE["ink_void"], (cx - sw // 2, srect.bottom - 5, sw, 10))

            # Subtle boss / attack telegraph aura behind sprite
            if is_boss or state in ("windup", "attack", "lunge", "slam", "charge"):
                aura_col = PALETTE["solar_gold"] if kind == "eclipse_warden" else PALETTE["abyss_crimson"]
                aura = self._get_radial_glow(96 if is_boss else 56, aura_col)
                surface.blit(aura, (cx - aura.get_width() // 2, cy - aura.get_height() // 2), special_flags=pygame.BLEND_RGB_ADD)

            dest = enemy_sprite.get_rect(midbottom=(cx, srect.bottom + 4 + bob))
            surface.blit(enemy_sprite, dest)

            if hurt:
                flash = self.atlas.get_tinted_silhouette(kind, facing, PALETTE["solar_white"], 165)
                if flash is not None:
                    surface.blit(flash, dest)

            if burning:
                for i in range(4):
                    fx = dest.left + int((i + 0.5) * dest.width / 4)
                    fy = dest.top + 12 - int(abs(math.sin(time_s * 12 + i)) * 10)
                    pygame.draw.circle(surface, PALETTE["ember_orange"], (fx, fy), 4)

            hp = float(getattr(enemy, "hp", 1.0))
            max_hp = float(getattr(enemy, "max_hp", 1.0))
            if not is_boss and max_hp > 0 and hp < max_hp:
                bw = max(36, srect.width)
                bx = cx - bw // 2
                by = dest.top - 10
                pygame.draw.rect(surface, PALETTE["ink_void"], (bx - 1, by - 1, bw + 2, 6))
                fill_w = max(0, int(bw * max(0.0, min(1.0, hp / max_hp))))
                pygame.draw.rect(surface, PALETTE["abyss_crimson"], (bx, by, fill_w, 4))
            return

        if kind == "ink_wraith":
            bob = int(math.sin(time_s * 4.5 + cx * 0.02) * 5)
            body = [
                (cx, srect.top + bob),
                (srect.right + 4, cy + 4 + bob),
                (srect.right - 2, srect.bottom + bob),
                (cx + 4, srect.bottom - 8 + bob),
                (cx - 5, srect.bottom + 2 + bob),
                (srect.left + 2, srect.bottom - 6 + bob),
                (srect.left - 4, cy + 4 + bob),
            ]
            pygame.draw.polygon(surface, PALETTE["ink_void"], body)
            pygame.draw.polygon(surface, rim, body, 1)
            pygame.draw.circle(surface, PALETTE["glyph_silver"], (cx + facing * 4, srect.top + 14 + bob), 3)
            pygame.draw.circle(surface, PALETTE["glyph_silver"], (cx - facing * 2, srect.top + 14 + bob), 2)

        elif kind == "gargoyle":
            flap = int(math.sin(time_s * 8.0) * 14)
            # Ribbed bat wings
            lw = [(cx - 6, cy - 4), (srect.left - 20, srect.top - 6 + flap), (srect.left - 12, cy + 10)]
            rw = [(cx + 6, cy - 4), (srect.right + 20, srect.top - 6 + flap), (srect.right + 12, cy + 10)]
            pygame.draw.polygon(surface, PALETTE["charcoal"], lw)
            pygame.draw.polygon(surface, rim, lw, 1)
            pygame.draw.polygon(surface, PALETTE["charcoal"], rw)
            pygame.draw.polygon(surface, rim, rw, 1)
            # Carved stone torso & horns
            pygame.draw.rect(surface, PALETTE["slate_etch"], srect, border_radius=4)
            pygame.draw.rect(surface, rim, srect, 1, border_radius=4)
            pygame.draw.line(surface, rim, (cx - 6, srect.top), (cx - 11, srect.top - 10), 2)
            pygame.draw.line(surface, rim, (cx + 6, srect.top), (cx + 11, srect.top - 10), 2)
            pygame.draw.circle(surface, PALETTE["ember_orange"], (cx + facing * 5, srect.top + 10), 2)

        elif kind == "censer_knight":
            # Tall gothic armored sentinel
            pygame.draw.rect(surface, PALETTE["charcoal"], srect)
            self._tile_pattern(surface, srect, "diagonal")
            pygame.draw.rect(surface, rim, srect, 2)
            # Pointed sallet helm
            helm = [(cx - 10, srect.top + 6), (cx + 10, srect.top + 6), (cx, srect.top - 14)]
            pygame.draw.polygon(surface, PALETTE["slate_etch"], helm)
            pygame.draw.polygon(surface, rim, helm, 1)
            # Swinging burning censer
            swing_x = cx + facing * (20 + int(math.sin(time_s * 5.0) * 10))
            swing_y = cy + 8 + int(abs(math.cos(time_s * 5.0)) * 8)
            pygame.draw.line(surface, PALETTE["ash_light"], (cx + facing * 10, cy - 6), (swing_x, swing_y), 1)
            pygame.draw.circle(surface, PALETTE["ember_orange"], (swing_x, swing_y), 6)
            pygame.draw.circle(surface, PALETTE["solar_gold"], (swing_x, swing_y), 3)

        elif kind == "eclipse_warden":
            # BOSS: Towering winged solar-eclipse seraph/knight
            halo_y = srect.top - 10
            pygame.draw.circle(surface, PALETTE["solar_gold"], (cx, halo_y), 36, 2)
            pygame.draw.circle(surface, PALETTE["ink_void"], (cx, halo_y), 24)
            pygame.draw.circle(surface, PALETTE["solar_white"], (cx, halo_y), 25, 1)
            # Radiating eclipse spikes
            for i in range(12):
                a = i * (math.tau / 12.0) + time_s * 0.7
                pygame.draw.line(
                    surface,
                    PALETTE["solar_gold"],
                    (int(cx + math.cos(a) * 26), int(halo_y + math.sin(a) * 26)),
                    (int(cx + math.cos(a) * 48), int(halo_y + math.sin(a) * 48)),
                    2,
                )
            # Grand engraved wings
            wing_flap = int(math.sin(time_s * 3.0) * 10)
            for side in (-1, 1):
                wpts = [
                    (cx + side * 12, cy - 18),
                    (cx + side * 66, srect.top - 12 + wing_flap),
                    (cx + side * 52, cy + 20),
                    (cx + side * 14, cy + 12),
                ]
                pygame.draw.polygon(surface, PALETTE["ink_deep"], wpts)
                pygame.draw.polygon(surface, PALETTE["solar_gold"], wpts, 2)
            # Armored robed figure
            pygame.draw.rect(surface, PALETTE["charcoal"], srect)
            self._tile_pattern(surface, srect, "cross")
            pygame.draw.rect(surface, rim, srect, 2)
            # Solar lance
            pygame.draw.line(
                surface,
                PALETTE["solar_white"],
                (cx - facing * 14, cy + 16),
                (cx + facing * 52, cy - 28),
                3,
            )

        elif kind == "hollow_engraver":
            # BOSS: Colossal hooded burin-wielding abyssal engraver
            # Orbiting engraved copper/crimson plates
            for i in range(4):
                ang = time_s * 1.4 + i * (math.tau / 4.0)
                px = int(cx + math.cos(ang) * (srect.width * 0.75))
                py = int(cy + math.sin(ang) * (srect.height * 0.55))
                pr = pygame.Rect(px - 8, py - 11, 16, 22)
                pygame.draw.rect(surface, PALETTE["ink_deep"], pr)
                pygame.draw.rect(surface, PALETTE["abyss_crimson"], pr, 1)

            # Hunched monumental cloak
            body = [
                (cx, srect.top - 12),
                (srect.right + 12, cy - 4),
                (srect.right + 6, srect.bottom),
                (srect.left - 6, srect.bottom),
                (srect.left - 12, cy - 4),
            ]
            pygame.draw.polygon(surface, PALETTE["ink_void"], body)
            pygame.draw.polygon(surface, PALETTE["abyss_crimson"] if not hurt else PALETTE["solar_white"], body, 2)
            # Glowing abyssal core & eyes
            pygame.draw.circle(surface, PALETTE["abyss_violet"], (cx, cy), 14)
            pygame.draw.circle(surface, PALETTE["abyss_crimson"], (cx, cy), 8)
            pygame.draw.circle(surface, PALETTE["solar_white"], (cx - 6, srect.top + 14), 3)
            pygame.draw.circle(surface, PALETTE["solar_white"], (cx + 6, srect.top + 14), 3)

        else:
            pygame.draw.rect(surface, PALETTE["charcoal"], srect)
            pygame.draw.rect(surface, rim, srect, 2)

        # Burn indicator
        if burning:
            for i in range(3):
                fx = srect.left + int((i + 0.5) * srect.width / 3)
                fy = srect.top - 4 - int(abs(math.sin(time_s * 12 + i)) * 8)
                pygame.draw.circle(surface, PALETTE["ember_orange"], (fx, fy), 3)

        # Compact engraved HP bar for damaged non-boss enemies
        hp = float(getattr(enemy, "hp", 1.0))
        max_hp = float(getattr(enemy, "max_hp", 1.0))
        is_boss = bool(getattr(enemy, "is_boss", False))
        if not is_boss and max_hp > 0 and hp < max_hp:
            bw = max(28, srect.width)
            bx = cx - bw // 2
            by = srect.top - 12
            pygame.draw.rect(surface, PALETTE["ink_void"], (bx - 1, by - 1, bw + 2, 6))
            fill_w = max(0, int(bw * max(0.0, min(1.0, hp / max_hp))))
            pygame.draw.rect(surface, PALETTE["abyss_crimson"], (bx, by, fill_w, 4))

    # ------------------------------------------------------------------
    # NPCs & Illuminated Tomes
    # ------------------------------------------------------------------
    def draw_npc(
        self,
        surface: pygame.Surface,
        npc: NPCData,
        camera: Camera,
        time_s: float,
    ) -> None:
        sx, sy = camera.world_to_screen(npc.x, npc.y)
        if sx < -60 or sx > self.width + 60 or sy < -80 or sy > self.height + 80:
            return

        bob = int(math.sin(time_s * 2.2) * 2)
        npc_base = self.atlas.get_sprite("player_mage", -1)
        if npc_base is not None:
            glow = self._get_radial_glow(64, PALETTE["solar_gold"])
            surface.blit(glow, (sx - glow.get_width() // 2, sy - 50 - glow.get_height() // 2), special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.ellipse(surface, PALETTE["ink_void"], (sx - 24, sy - 5, 48, 10))
            tinted = npc_base.copy()
            tinted.fill((220, 190, 130, 255), special_flags=pygame.BLEND_RGBA_MULT)
            ndest = tinted.get_rect(midbottom=(sx, sy + 4 + bob))
            surface.blit(tinted, ndest)
            iy = sy - 118 + int(math.sin(time_s * 3.8) * 3)
            pts = [(sx, iy - 7), (sx + 7, iy), (sx, iy + 7), (sx - 7, iy)]
            pygame.draw.polygon(surface, PALETTE["ink_void"], pts)
            pygame.draw.polygon(surface, PALETTE["solar_gold"], pts, 2)
            return
        # Tall robed scholar silhouette (anchor at feet/center-bottom or center)
        robe = [
            (sx, sy - 42 + bob),
            (sx + 13, sy - 20 + bob),
            (sx + 16, sy),
            (sx - 16, sy),
            (sx - 13, sy - 20 + bob),
        ]
        pygame.draw.polygon(surface, PALETTE["ink_deep"], robe)
        pygame.draw.polygon(surface, PALETTE["parchment"], robe, 1)
        # Hood & face shadow
        pygame.draw.circle(surface, PALETTE["ink_void"], (sx, sy - 36 + bob), 9)
        pygame.draw.circle(surface, PALETTE["parchment"], (sx, sy - 36 + bob), 9, 1)
        # Held lantern / scroll glow
        lx, ly = sx + 14, sy - 20 + bob
        pygame.draw.circle(surface, PALETTE["solar_gold"], (lx, ly), 5)
        pygame.draw.circle(surface, PALETTE["solar_white"], (lx, ly), 2)

        # Floating diamond interaction sigil above NPC
        iy = sy - 58 + int(math.sin(time_s * 3.8) * 3)
        pts = [(sx, iy - 6), (sx + 6, iy), (sx, iy + 6), (sx - 6, iy)]
        pygame.draw.polygon(surface, PALETTE["ink_void"], pts)
        pygame.draw.polygon(surface, PALETTE["solar_gold"], pts, 1)

    def draw_tome(
        self,
        surface: pygame.Surface,
        tome: TomePickup,
        camera: Camera,
        time_s: float,
    ) -> None:
        if tome.collected:
            return
        sx, sy = camera.world_to_screen(tome.x, tome.y)
        if sx < -50 or sx > self.width + 50 or sy < -50 or sy > self.height + 50:
            return

        hover = int(math.sin(time_s * 3.4 + tome.x * 0.05) * 5)
        cy = sy + hover

        # Color-coded arcane aura
        if tome.spell_id in (SpellId.SUMMON_SUN,):
            aura = PALETTE["solar_gold"]
        elif tome.spell_id in (SpellId.SUMMON_MONSTROSITY,) or (tome.quest_item and "plate" in tome.quest_item.lower()):
            aura = PALETTE["abyss_crimson"]
        elif tome.quest_item and "lens" in tome.quest_item.lower():
            aura = PALETTE["solar_gold"]
        elif tome.enchantment is not None:
            aura = _ENCHANT_COLORS.get(tome.enchantment, PALETTE["ember_orange"])
        else:
            aura = PALETTE["glyph_silver"]

        # Rotating outer glyph ring
        r = 18 + int(math.sin(time_s * 4.0) * 2)
        pygame.draw.circle(surface, aura, (sx, cy), r, 1)
        for i in range(4):
            a = time_s * 2.0 + i * (math.tau / 4.0)
            pygame.draw.circle(surface, PALETTE["vellum"], (int(sx + math.cos(a) * r), int(cy + math.sin(a) * r)), 2)

        # Open illuminated grimoire pages
        left_page = [(sx, cy - 5), (sx - 12, cy - 8), (sx - 11, cy + 7), (sx, cy + 9)]
        right_page = [(sx, cy - 5), (sx + 12, cy - 8), (sx + 11, cy + 7), (sx, cy + 9)]
        pygame.draw.polygon(surface, PALETTE["vellum"], left_page)
        pygame.draw.polygon(surface, PALETTE["parchment"], right_page)
        pygame.draw.polygon(surface, PALETTE["ink_void"], left_page, 1)
        pygame.draw.polygon(surface, PALETTE["ink_void"], right_page, 1)
        pygame.draw.line(surface, aura, (sx, cy - 5), (sx, cy + 9), 2)

    # ------------------------------------------------------------------
    # Spell Effects & Grand Forbidden Spells (Sun + Monstrosity)
    # ------------------------------------------------------------------
    def draw_spell_effects(
        self,
        surface: pygame.Surface,
        spell_system: Any,
        camera: Camera,
        time_s: float,
        player: Any = None,
    ) -> None:
        """Render standard spell projectiles, Aegis Halo rings, plus full-scale Dore Grand Forbidden engravings."""
        if spell_system is None:
            return

        # 1. Grand Forbidden Spell: SUMMON_SUN (Sol Invictus)
        active_sun = getattr(spell_system, "active_sun", None)
        if active_sun:
            self._draw_summon_sun(surface, active_sun, camera, time_s)

        # 2. Grand Forbidden Spell: SUMMON_MONSTROSITY (Abyssus, Leviathan of the Deep Plate)
        active_monstrosity = getattr(spell_system, "active_monstrosity", None)
        if active_monstrosity:
            self._draw_summon_monstrosity(surface, active_monstrosity, camera, time_s)

        # 3. Active Aegis Halo orbiting engraved glyph rings (driven directly by active_halo_timer)
        halo_timer = float(getattr(spell_system, "active_halo_timer", 0.0))
        if halo_timer > 0.0:
            self._draw_aegis_halo(surface, spell_system, camera, time_s, player)

        # 3. Standard spell projectiles
        projectiles = getattr(spell_system, "projectiles", None) or []
        for proj in projectiles:
            sx, sy = camera.world_to_screen(proj.x, proj.y)
            rad = max(4, int(round(proj.radius)))
            if sx < -rad - 40 or sx > self.width + rad + 40 or sy < -rad - 40 or sy > self.height + rad + 40:
                continue

            sid = proj.spell_id
            if sid == SpellId.LUMINOUS_QUILL:
                ang = math.atan2(proj.vy, proj.vx) if (proj.vx or proj.vy) else 0.0
                tip = (int(sx + math.cos(ang) * (rad + 14)), int(sy + math.sin(ang) * (rad + 14)))
                tail = (int(sx - math.cos(ang) * (rad + 16)), int(sy - math.sin(ang) * (rad + 16)))
                perp_x, perp_y = -math.sin(ang) * 5, math.cos(ang) * 5
                pts = [
                    tip,
                    (int(sx + perp_x), int(sy + perp_y)),
                    tail,
                    (int(sx - perp_x), int(sy - perp_y)),
                ]
                pygame.draw.polygon(surface, PALETTE["vellum"], pts)
                pygame.draw.polygon(surface, PALETTE["glyph_silver"], pts, 1)
                pygame.draw.line(surface, PALETTE["solar_white"], tail, tip, 2)

            elif sid == SpellId.GALE_SIGIL:
                for ring_i in range(3):
                    ry = sy + ring_i * 10 - 10
                    rw = max(12, rad * 2 - ring_i * 6)
                    pygame.draw.ellipse(surface, PALETTE["glyph_silver"], (sx - rw // 2, ry - 5, rw, 10), 2)
                pygame.draw.circle(surface, PALETTE["vellum"], (sx, sy), max(3, rad // 3), 1)

            elif sid == SpellId.IRON_BRAMBLE:
                # Jagged woodcut thorn eruption
                pts = [
                    (sx - rad, sy + rad),
                    (sx - rad // 2, sy - rad),
                    (sx, sy + rad // 3),
                    (sx + rad // 2, sy - rad - 6),
                    (sx + rad, sy + rad),
                ]
                pygame.draw.polygon(surface, PALETTE["ink_void"], pts)
                pygame.draw.polygon(surface, PALETTE["parchment"], pts, 2)

            elif sid == SpellId.AEGIS_HALO:
                pygame.draw.circle(surface, PALETTE["glyph_silver"], (sx, sy), rad, 2)
                pygame.draw.circle(surface, PALETTE["solar_white"], (sx, sy), max(2, rad // 2), 1)

            else:
                pygame.draw.circle(surface, PALETTE["solar_gold"], (sx, sy), rad)
                pygame.draw.circle(surface, PALETTE["vellum"], (sx, sy), max(2, rad // 2))

    def _draw_aegis_halo(
        self,
        surface: pygame.Surface,
        spell_system: Any,
        camera: Camera,
        time_s: float,
        player: Any = None,
    ) -> None:
        """Render orbiting engraved glyph rings around the mage while Aegis Halo is active."""
        if player is not None and hasattr(player, "rect"):
            wx, wy = float(player.rect.centerx), float(player.rect.centery)
        elif getattr(spell_system, "active_halo_pos", None) is not None:
            pos = spell_system.active_halo_pos
            wx, wy = float(pos[0]), float(pos[1])
        elif self._last_mage_world_pos is not None:
            wx, wy = self._last_mage_world_pos
        else:
            wx, wy = camera.x + self.width * 0.5, camera.y + self.height * 0.5

        sx, sy = camera.world_to_screen(wx, wy)
        orbit_r = 64.0
        base_ang = float(getattr(spell_system, "_halo_angle", time_s * 4.5))

        # Subtle outer engraved ward circle
        pygame.draw.circle(surface, PALETTE["slate_etch"], (sx, sy), int(orbit_r), 1)
        pygame.draw.circle(surface, PALETTE["glyph_silver"], (sx, sy), int(orbit_r) - 4, 1)

        # 3 orbiting glyph nodes matching SpellSystem's 3-orb geometry
        for i in range(3):
            ang = base_ang + i * (math.tau / 3.0)
            ox = int(sx + math.cos(ang) * orbit_r)
            oy = int(sy + math.sin(ang) * orbit_r)
            pygame.draw.circle(surface, PALETTE["ink_void"], (ox, oy), 12)
            pygame.draw.circle(surface, PALETTE["glyph_silver"], (ox, oy), 12, 2)
            pygame.draw.circle(surface, PALETTE["solar_white"], (ox, oy), 5, 1)
            # Rotating inscribed cross-glyph
            ca, sa = math.cos(-ang * 2.0) * 9, math.sin(-ang * 2.0) * 9
            pygame.draw.line(surface, PALETTE["vellum"], (int(ox - ca), int(oy - sa)), (int(ox + ca), int(oy + sa)), 1)
            pygame.draw.line(surface, PALETTE["vellum"], (int(ox + sa), int(oy - ca)), (int(ox - sa), int(oy + ca)), 1)

    def _draw_summon_sun(
        self,
        surface: pygame.Surface,
        sun: dict[str, Any],
        camera: Camera,
        time_s: float,
    ) -> None:
        """Full-scale Gustave Dore woodcut miniature blazing sun with god-rays & prominences."""
        sx, sy = camera.world_to_screen(float(sun.get("x", 0.0)), float(sun.get("y", 0.0)))
        timer = float(sun.get("timer", 1.0))
        max_timer = max(0.001, float(sun.get("max_timer", 6.5)))
        base_radius = float(sun.get("radius", 68.0))
        pulse_timer = float(sun.get("pulse_timer", 0.0))

        # Smooth grow-in and fade-out envelope
        life_frac = max(0.0, min(1.0, timer / max_timer))
        env = min(1.0, (1.0 - life_frac) * 7.0) * min(1.0, life_frac * 5.0)
        core_r = max(14, int(base_radius * (0.72 + 0.28 * env) + math.sin(time_s * 9.0) * 4.0))

        # 1. Sweeping chiaroscuro god-rays across the engraving plate (reusing pre-allocated scratch surface)
        num_rays = 24
        self._sun_ray_surf.fill((0, 0, 0, 0))
        for i in range(num_rays):
            ang = (i / num_rays) * math.tau + time_s * 0.28
            spread = 0.055 if i % 2 == 0 else 0.03
            length = (460 if i % 2 == 0 else 310) * (0.5 + 0.5 * env)
            p1 = (sx, sy)
            p2 = (int(sx + math.cos(ang - spread) * length), int(sy + math.sin(ang - spread) * length))
            p3 = (int(sx + math.cos(ang + spread) * length), int(sy + math.sin(ang + spread) * length))
            col = (*PALETTE["solar_gold"], 58) if i % 2 == 0 else (*PALETTE["solar_white"], 40)
            pygame.draw.polygon(self._sun_ray_surf, col, [p1, p2, p3])
        surface.blit(self._sun_ray_surf, (0, 0))

        # 2. Expanding solar heatwave pulse ring (pulse_timer counts up 0 -> 0.65s)
        pulse_r = int(core_r + (pulse_timer / 0.65) * 240.0)
        pygame.draw.circle(surface, PALETTE["solar_gold"], (sx, sy), pulse_r, 2)
        pygame.draw.circle(surface, PALETTE["solar_white"], (sx, sy), max(4, pulse_r - 12), 1)

        # 3. Coronal prominences (woodcut flame arcs)
        for i in range(12):
            ang = (i / 12.0) * math.tau - time_s * 0.9
            px = int(sx + math.cos(ang) * (core_r + 12))
            py = int(sy + math.sin(ang) * (core_r + 12))
            tip_r = core_r + 28 + int(math.sin(time_s * 7.0 + i * 1.3) * 10)
            tx = int(sx + math.cos(ang + 0.14) * tip_r)
            ty = int(sy + math.sin(ang + 0.14) * tip_r)
            pygame.draw.line(surface, PALETTE["ember_orange"], (px, py), (tx, ty), 3)
            pygame.draw.line(surface, PALETTE["solar_white"], (px, py), (tx, ty), 1)

        # 4. Blazing sun disc & engraved celestial astrolabe plate
        sun_sprite = self.atlas.get_sprite("spell_sun", 1)
        if sun_sprite is not None:
            sun_scale = max(0.35, min(1.15, (0.65 + 0.45 * env) * (base_radius / 68.0)))
            rot_sun = pygame.transform.rotozoom(sun_sprite, -time_s * 14.0, sun_scale)
            sdest = rot_sun.get_rect(center=(sx, sy))
            surface.blit(rot_sun, sdest, special_flags=pygame.BLEND_RGB_ADD)
            surface.blit(rot_sun, sdest)
            return

        pygame.draw.circle(surface, PALETTE["ember_orange"], (sx, sy), core_r + 8)
        pygame.draw.circle(surface, PALETTE["solar_gold"], (sx, sy), core_r)
        pygame.draw.circle(surface, PALETTE["solar_white"], (sx, sy), int(core_r * 0.72))
        pygame.draw.circle(surface, PALETTE["ink_void"], (sx, sy), core_r + 8, 2)
        pygame.draw.circle(surface, PALETTE["ink_deep"], (sx, sy), int(core_r * 1.28), 1)

        # Fine engraved radial woodcut lines inside corona
        for i in range(32):
            ang = (i / 32.0) * math.tau + time_s * 0.15
            r_in = int(core_r * 0.74)
            r_out = core_r + 6
            pygame.draw.line(
                surface,
                PALETTE["ink_deep"],
                (int(sx + math.cos(ang) * r_in), int(sy + math.sin(ang) * r_in)),
                (int(sx + math.cos(ang) * r_out), int(sy + math.sin(ang) * r_out)),
                1,
            )

    def _draw_summon_monstrosity(
        self,
        surface: pygame.Surface,
        monstrosity: dict[str, Any],
        camera: Camera,
        time_s: float,
    ) -> None:
        """Full-scale Gustave Dore engraving of Abyssus, Leviathan of the Deep Plate."""
        sx, sy = camera.world_to_screen(float(monstrosity.get("x", 0.0)), float(monstrosity.get("y", 0.0)))
        timer = float(monstrosity.get("timer", 1.0))
        max_timer = max(0.001, float(monstrosity.get("max_timer", 6.5)))
        slam_timer = float(monstrosity.get("slam_timer", 0.0))

        life_frac = max(0.0, min(1.0, timer / max_timer))
        env = min(1.0, (1.0 - life_frac) * 6.0) * min(1.0, life_frac * 4.5)
        scale = 0.55 + 0.45 * env

        # 1. Tearing abyssal rift portal behind the leviathan
        rift_w = int(170 * scale)
        rift_h = int(210 * scale)
        rift_pts = [
            (sx, sy - rift_h),
            (sx + int(rift_w * 0.55), sy - int(rift_h * 0.45)),
            (sx + rift_w, sy),
            (sx + int(rift_w * 0.48), sy + int(rift_h * 0.52)),
            (sx, sy + rift_h),
            (sx - int(rift_w * 0.48), sy + int(rift_h * 0.52)),
            (sx - rift_w, sy),
            (sx - int(rift_w * 0.55), sy - int(rift_h * 0.45)),
        ]
        pygame.draw.polygon(surface, PALETTE["ink_void"], rift_pts)
        pygame.draw.polygon(surface, PALETTE["abyss_violet"], rift_pts, 3)
        pygame.draw.polygon(surface, PALETTE["abyss_crimson"], rift_pts, 1)

        # 2. Colossal crosshatched tentacles (supports x/y dicts, offset_x/length/angle/slamming dicts, tuples, or procedural)
        mon_x = float(monstrosity.get("x", 0.0))
        mon_y = float(monstrosity.get("y", 0.0))
        tentacles = monstrosity.get("tentacles") or []
        if tentacles:
            for idx, tent in enumerate(tentacles):
                if isinstance(tent, dict):
                    if "x" in tent and "y" in tent:
                        tx, ty = camera.world_to_screen(float(tent["x"]), float(tent["y"]))
                        base_x, base_y = sx, sy + 20
                    else:
                        off_x = float(tent.get("offset_x", 0.0))
                        length = float(tent.get("length", 180.0)) * scale
                        angle = float(tent.get("angle", 0.0))
                        phase = float(tent.get("phase", float(idx)))
                        slamming = bool(tent.get("slamming", False))
                        world_tip_x = mon_x + off_x + math.sin(angle + phase * 0.5) * length * 0.42
                        world_tip_y = mon_y + length * (1.15 if slamming else 0.78)
                        tx, ty = camera.world_to_screen(world_tip_x, world_tip_y)
                        base_x, base_y = camera.world_to_screen(mon_x + off_x * 0.28, mon_y + 18.0)
                elif isinstance(tent, (tuple, list)) and len(tent) >= 2:
                    tx, ty = camera.world_to_screen(float(tent[0]), float(tent[1]))
                    base_x, base_y = sx, sy + 20
                else:
                    continue
                self._draw_etched_tentacle(surface, base_x, base_y, tx, ty, time_s, idx)
        else:
            for idx in range(6):
                side = -1 if idx % 2 == 0 else 1
                reach_x = sx + side * int((130 + (idx // 2) * 85) * scale)
                slam_y = sy + int((95 + math.sin(time_s * 5.2 + idx * 1.4) * 48) * scale)
                self._draw_etched_tentacle(surface, sx + side * 24, sy + 18, reach_x, slam_y, time_s, idx)

        # 3. Colossal Gustave Dore engraved Leviathan plate
        lev_sprite = self.atlas.get_sprite("spell_leviathan", 1)
        if lev_sprite is not None:
            lev_scale = max(0.45, min(1.15, scale * 0.92))
            scaled_lev = pygame.transform.rotozoom(lev_sprite, math.sin(time_s * 2.0) * 2.5, lev_scale)
            rise_offset = int((1.0 - env) * 90)
            ldest = scaled_lev.get_rect(center=(sx, sy - 20 + rise_offset))
            surface.blit(scaled_lev, ldest)
            if 0.0 < slam_timer < 0.35:
                shock_r = max(8, int(slam_timer * 900.0))
                pygame.draw.circle(surface, PALETTE["abyss_crimson"], (sx, sy + 40), shock_r, 3)
            return

        # 3. Leviathan crowned head & ribbed carapace
        head_r = max(24, int(68 * scale))
        head_rect = pygame.Rect(sx - head_r, sy - int(head_r * 0.9), head_r * 2, int(head_r * 1.7))
        pygame.draw.ellipse(surface, PALETTE["ink_deep"], head_rect)
        self._tile_pattern(surface, head_rect, "cross")
        pygame.draw.ellipse(surface, PALETTE["parchment"], head_rect, 2)

        # Abyssal horns / dorsal spines
        for side in (-1, 1):
            horn = [
                (sx + side * int(head_r * 0.55), sy - int(head_r * 0.5)),
                (sx + side * int(head_r * 1.35), sy - int(head_r * 1.35)),
                (sx + side * int(head_r * 0.85), sy - int(head_r * 0.15)),
            ]
            pygame.draw.polygon(surface, PALETTE["ink_void"], horn)
            pygame.draw.polygon(surface, PALETTE["abyss_crimson"], horn, 2)

        # Multiple glowing eldritch eyes
        eye_offsets = [
            (-26, -12, 7),
            (26, -12, 7),
            (-14, -26, 5),
            (14, -26, 5),
            (0, -18, 9),
            (-18, 4, 4),
            (18, 4, 4),
        ]
        for ex, ey, er in eye_offsets:
            px = sx + int(ex * scale)
            py = sy + int(ey * scale)
            rr = max(2, int(er * scale))
            pygame.draw.circle(surface, PALETTE["abyss_crimson"], (px, py), rr)
            pygame.draw.circle(surface, PALETTE["solar_white"], (px, py), max(1, rr // 2))

        # Expanding slam shockwave ring (slam_timer counts up from 0 after each slam)
        if 0.0 < slam_timer < 0.35:
            shock_r = max(8, int(slam_timer * 900.0))
            pygame.draw.circle(surface, PALETTE["abyss_crimson"], (sx, sy + 40), shock_r, 2)

    def _draw_etched_tentacle(
        self,
        surface: pygame.Surface,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        time_s: float,
        seed: int,
    ) -> None:
        segments = 8
        prev = (x0, y0)
        for s in range(1, segments + 1):
            t = s / segments
            wave = math.sin(time_s * 6.0 + t * 5.0 + seed) * 22.0 * math.sin(t * math.pi)
            nx = int(x0 + (x1 - x0) * t + wave * 0.35)
            ny = int(y0 + (y1 - y0) * t + wave)
            thickness = max(3, int(18 * (1.0 - t * 0.78)))
            pygame.draw.line(surface, PALETTE["ink_void"], prev, (nx, ny), thickness + 3)
            pygame.draw.line(surface, PALETTE["charcoal"], prev, (nx, ny), thickness)
            pygame.draw.line(surface, PALETTE["abyss_crimson"], prev, (nx, ny), max(1, thickness // 4))
            # Crosshatch rib notch
            pygame.draw.circle(surface, PALETTE["parchment"], (nx, ny), max(1, thickness // 4), 1)
            prev = (nx, ny)

    # ------------------------------------------------------------------
    # Chiaroscuro Darkness & Dynamic Light Pools
    # ------------------------------------------------------------------
    def _get_radial_cutout(self, radius: int, intensity: float = 1.0) -> pygame.Surface:
        q = max(16, (radius // 16) * 16)
        iq = max(0, min(16, int(round(max(0.0, min(1.0, intensity)) * 16.0))))
        key = (q, iq)
        if key in self._radial_cutout_cache:
            return self._radial_cutout_cache[key]

        surf = pygame.Surface((q * 2, q * 2), pygame.SRCALPHA)
        scale_i = iq / 16.0
        steps = 16
        for i in range(steps):
            frac = 1.0 - (i / steps)
            r = max(1, int(q * frac))
            # Smooth radial falloff in alpha channel pre-scaled by quantized intensity
            alpha = int(255 * scale_i * (((i + 1) / steps) ** 1.65))
            pygame.draw.circle(surf, (0, 0, 0, alpha), (q, q), r)
        self._radial_cutout_cache[key] = surf
        return surf

    def _get_radial_glow(self, radius: int, color: tuple[int, int, int]) -> pygame.Surface:
        q = max(16, (radius // 16) * 16)
        key = (q, (color[0], color[1], color[2]))
        if key in self._radial_glow_cache:
            return self._radial_glow_cache[key]

        surf = pygame.Surface((q * 2, q * 2))
        surf.fill((0, 0, 0))
        steps = 10
        for i in range(steps):
            frac = 1.0 - (i / steps)
            r = max(1, int(q * frac))
            strength = 0.22 * (((i + 1) / steps) ** 2.0)
            col = (
                int(color[0] * strength),
                int(color[1] * strength),
                int(color[2] * strength),
            )
            pygame.draw.circle(surf, col, (q, q), r)
        self._radial_glow_cache[key] = surf
        return surf

    def apply_chiaroscuro(
        self,
        surface: pygame.Surface,
        lights: list[LightSource],
        camera: Camera,
        ambient_darkness: int = 165,
    ) -> None:
        """Overlay dramatic chiaroscuro darkness punctured by dynamic light sources."""
        dark_alpha = max(0, min(115, int(ambient_darkness * 0.65)))
        self._darkness_surf.fill((*PALETTE["ink_void"], dark_alpha))
        self._glow_surf.fill((0, 0, 0))

        scale = self._light_scale
        has_glow = False

        for light in lights:
            sx, sy = camera.world_to_screen(light.x, light.y)
            rad = float(light.radius)
            if light.flicker > 0.0:
                rad *= 1.0 + math.sin((light.x + light.y) * 0.03 + rad) * (light.flicker * 0.12)
            rad_s = max(12, int(rad / scale))
            lx, ly = sx // scale, sy // scale

            if lx + rad_s < 0 or lx - rad_s > self._lw or ly + rad_s < 0 or ly - rad_s > self._lh:
                continue

            intensity = max(0.0, min(1.0, float(light.intensity)))
            cutout = self._get_radial_cutout(rad_s, intensity)
            cw = cutout.get_width() // 2

            self._darkness_surf.blit(cutout, (lx - cw, ly - cw), special_flags=pygame.BLEND_RGBA_SUB)

            # Selective arcane/warm color tint glow (premultiplied RGB additive)
            if light.color != PALETTE["ink_void"]:
                glow = self._get_radial_glow(int(rad_s * 0.85), light.color)
                gw = glow.get_width() // 2
                self._glow_surf.blit(glow, (lx - gw, ly - gw), special_flags=pygame.BLEND_RGB_ADD)
                has_glow = True

        pygame.transform.smoothscale(self._darkness_surf, (self.width, self.height), self._scaled_dark)
        surface.blit(self._scaled_dark, (0, 0))

        if has_glow:
            pygame.transform.smoothscale(self._glow_surf, (self.width, self.height), self._scaled_glow)
            surface.blit(self._scaled_glow, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # ------------------------------------------------------------------
    # Engraved Plate Frame & Paper Grain
    # ------------------------------------------------------------------
    def draw_engraving_frame(self, surface: pygame.Surface) -> None:
        """Overlay pre-baked etched double border, corner filigree, vignette, and paper grain."""
        surface.blit(self._frame_overlay, (0, 0))

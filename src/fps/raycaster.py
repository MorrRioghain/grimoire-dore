"""NumPy-vectorized 3D Gustave Dore raycaster, billboard engine, and Mage Arena FPS viewmodels."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any
import numpy as np
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.engine.art_loader import DoreArtAtlas
from src.fps.customization import CharacterCustomization

_VFX_DIR = Path(__file__).resolve().parents[2] / "assets" / "vfx"


_ENCHANT_COLORS: dict[EnchantmentType, tuple[int, int, int]] = {
    EnchantmentType.NONE: PALETTE["parchment"],
    EnchantmentType.EMBER: PALETTE["ember_orange"],
    EnchantmentType.BLINK: PALETTE["glyph_silver"],
    EnchantmentType.GRAVITY: PALETTE["gravity_indigo"],
    EnchantmentType.AETHER: PALETTE["solar_white"],
}


class FPSRenderer:
    """Renders the 3D Gustave Dore cathedral arena, Trench Crusade billboards, and FPS hands."""

    def __init__(self, width: int, height: int, atlas: DoreArtAtlas, internal_w: int = 320, internal_h: int = 180) -> None:
        self.width = width
        self.height = height
        self.atlas = atlas
        self.rw = internal_w
        self.rh = internal_h
        self.fov = math.radians(68.0)

        self._fb = np.zeros((self.rw, self.rh, 3), dtype=np.uint8)
        self._render_surf = pygame.Surface((self.rw, self.rh))
        self._zbuffer = np.full(self.rw, 100.0, dtype=np.float32)

        # Pre-compute per-column camera X in [-1, 1]
        self._cam_x = (2.0 * np.arange(self.rw, dtype=np.float32) / float(self.rw)) - 1.0
        self._y_idx = np.arange(self.rh, dtype=np.int32)

        # Load 64x64 NumPy wall textures from Gustave Dore atlas
        self._tex_size = 64
        self._wall_textures: dict[int, np.ndarray] = self._build_wall_textures()
        self._sky_strip: np.ndarray = self._build_sky_strip()
        self._vfx_sprites: dict[str, pygame.Surface] = self._load_vfx_sprites()

    def _load_vfx_sprites(self) -> dict[str, pygame.Surface]:
        out: dict[str, pygame.Surface] = {}
        mapping = {
            "quill": "vfx_quill.png",
            "bramble": "vfx_bramble.png",
            "gale": "vfx_gale.png",
            "ember": "vfx_ember.png",
            "abyss": "vfx_abyss.png",
        }
        for key, fname in mapping.items():
            p = _VFX_DIR / fname
            if p.is_file():
                try:
                    img = pygame.image.load(str(p))
                    if pygame.display.get_surface() is not None:
                        img = img.convert_alpha()
                    out[key] = img
                except (pygame.error, OSError):
                    pass
        return out

    def _surf_to_tex(self, surf: pygame.Surface | None, fallback_col: tuple[int, int, int]) -> np.ndarray:
        ts = self._tex_size
        if surf is None:
            arr = np.zeros((ts, ts, 3), dtype=np.uint8)
            arr[:, :] = fallback_col
            for y in range(0, ts, 8):
                arr[:, y] = (18, 16, 20)
            return arr
        rgb_surf = pygame.Surface((surf.get_width(), surf.get_height()))
        rgb_surf.fill(PALETTE["ink_deep"])
        rgb_surf.blit(surf, (0, 0))
        scaled = pygame.transform.smoothscale(rgb_surf, (ts, ts))
        return pygame.surfarray.array3d(scaled).astype(np.uint8)

    def _build_wall_textures(self) -> dict[int, np.ndarray]:
        return {
            1: self._surf_to_tex(self.atlas.tile_stone, PALETTE["charcoal"]),
            2: self._surf_to_tex(self.atlas.tile_pillar, PALETTE["stone_mid"]),
            3: self._surf_to_tex(self.atlas.get_prop("ossuary_alcove"), PALETTE["slate_etch"]),
            4: self._surf_to_tex(self.atlas.get_prop("bookshelf"), (48, 36, 32)),
            5: self._surf_to_tex(self.atlas.get_prop("iron_gate"), PALETTE["ink_deep"]),
        }

    def _build_sky_strip(self) -> np.ndarray:
        """Create a panoramic 360-degree Dore cathedral sky texture (width = rw*4, height = rh)."""
        plate = self.atlas.get_zone_plate("nave_of_ash")
        sw = self.rw * 4
        if plate is None:
            sky = np.zeros((sw, self.rh, 3), dtype=np.uint8)
            sky[:, :] = PALETTE["ink_deep"]
            return sky
        half_w = self.rw * 2
        rgb_plate = pygame.Surface(plate.get_size())
        rgb_plate.blit(plate, (0, 0))
        p1 = pygame.transform.smoothscale(rgb_plate, (half_w, self.rh))
        p2 = pygame.transform.flip(p1, True, False)
        full = pygame.Surface((sw, self.rh))
        full.blit(p1, (0, 0))
        full.blit(p2, (half_w, 0))
        return pygame.surfarray.array3d(full).astype(np.uint8)

    def render_world(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        """Raytrace 3D walls, sky/floor, chiaroscuro fog, and Z-buffered billboards."""
        px = float(world.player_x)
        py = float(world.player_y)
        pz = float(world.player_z)
        yaw = float(world.player_yaw)
        pitch = float(world.player_pitch)

        dir_x = math.cos(yaw)
        dir_y = math.sin(yaw)
        fov_scale = math.tan(self.fov * 0.5)
        plane_x = -dir_y * fov_scale
        plane_y = dir_x * fov_scale

        horizon = int(self.rh * 0.5 + pitch * (self.rh * 0.38) + pz * 32.0)
        horizon_clamped = max(1, min(self.rh - 1, horizon))

        # 1. Sky panoramic strip + engraved stone floor gradient
        sky_w = self._sky_strip.shape[0]
        sky_shift = int(((yaw % math.tau) / math.tau) * sky_w)
        sky_cols = (np.arange(self.rw) + sky_shift) % sky_w
        self._fb[:, :horizon_clamped, :] = self._sky_strip[sky_cols, :horizon_clamped, :]

        # Floor chiaroscuro gradient (dark ink at horizon -> weathered flagstone near feet)
        floor_rows = self.rh - horizon_clamped
        if floor_rows > 0:
            t = np.linspace(0.0, 1.0, floor_rows, dtype=np.float32)[None, :, None]
            # Subtle engraved stone perspective bands
            band = ((np.arange(floor_rows, dtype=np.int32) // 4) % 2).astype(np.float32)[None, :, None]
            base_floor = np.array([28.0, 25.0, 24.0], dtype=np.float32) + t * np.array([46.0, 41.0, 36.0], dtype=np.float32)
            base_floor *= (0.92 + 0.08 * band)
            self._fb[:, horizon_clamped:, :] = np.clip(base_floor, 0, 255).astype(np.uint8)

        # Grand spell global lighting tint
        sun_active = world.active_sun is not None
        mon_active = world.active_monstrosity is not None
        fog_strength = 0.085 if sun_active else 0.145
        ambient_boost = 1.28 if sun_active else (0.88 if mon_active else 1.0)

        # 2. Vectorized DDA Raycasting for all 320 columns
        grid = world.grid
        gh, gw = grid.shape
        ray_dx = dir_x + plane_x * self._cam_x
        ray_dy = dir_y + plane_y * self._cam_x

        map_x = np.full(self.rw, int(px), dtype=np.int32)
        map_y = np.full(self.rw, int(py), dtype=np.int32)

        with np.errstate(divide="ignore"):
            delta_x = np.where(ray_dx == 0.0, 1e30, np.abs(1.0 / ray_dx))
            delta_y = np.where(ray_dy == 0.0, 1e30, np.abs(1.0 / ray_dy))

        step_x = np.where(ray_dx < 0, -1, 1).astype(np.int32)
        step_y = np.where(ray_dy < 0, -1, 1).astype(np.int32)

        side_x = np.where(ray_dx < 0, (px - map_x) * delta_x, (map_x + 1.0 - px) * delta_x)
        side_y = np.where(ray_dy < 0, (py - map_y) * delta_y, (map_y + 1.0 - py) * delta_y)

        hit = np.zeros(self.rw, dtype=bool)
        side = np.zeros(self.rw, dtype=np.int32)
        wall_id = np.ones(self.rw, dtype=np.int32)

        for _ in range(38):
            active = ~hit
            if not np.any(active):
                break
            go_x = active & (side_x < side_y)
            go_y = active & (~go_x)

            side_x = np.where(go_x, side_x + delta_x, side_x)
            map_x = np.where(go_x, map_x + step_x, map_x)
            side = np.where(go_x, 0, side)

            side_y = np.where(go_y, side_y + delta_y, side_y)
            map_y = np.where(go_y, map_y + step_y, map_y)
            side = np.where(go_y, 1, side)

            oob = (map_x < 0) | (map_x >= gw) | (map_y < 0) | (map_y >= gh)
            cx = np.clip(map_x, 0, gw - 1)
            cy = np.clip(map_y, 0, gh - 1)
            cell = grid[cy, cx]
            newly_hit = active & (oob | (cell > 0))
            wall_id = np.where(newly_hit, np.where(oob, 1, cell), wall_id)
            hit |= newly_hit

        perp_dist = np.where(side == 0, side_x - delta_x, side_y - delta_y)
        perp_dist = np.maximum(0.08, perp_dist)
        self._zbuffer[:] = perp_dist

        wall_x = np.where(side == 0, py + perp_dist * ray_dy, px + perp_dist * ray_dx)
        wall_x = wall_x - np.floor(wall_x)
        tex_x = np.clip((wall_x * self._tex_size).astype(np.int32), 0, self._tex_size - 1)

        line_h = (self.rh / perp_dist).astype(np.int32)
        v_shift = int(pz * 36.0)
        draw_start = np.clip(horizon - line_h // 2 + v_shift, 0, self.rh)
        draw_end = np.clip(horizon + line_h // 2 + v_shift, 0, self.rh)
        raw_start = horizon - line_h // 2 + v_shift

        # Shade factor per column (chiaroscuro fog + side contrast)
        fog = np.exp(-perp_dist * fog_strength) * ambient_boost
        shade = np.where(side == 1, fog * 0.72, fog)
        shade = np.clip(shade, 0.08, 1.35)

        # Draw textured vertical wall columns
        ts = self._tex_size
        fog_rgb = np.array([12.0, 10.0, 14.0], dtype=np.float32)
        if sun_active:
            fog_rgb = np.array([48.0, 36.0, 18.0], dtype=np.float32)
        elif mon_active:
            fog_rgb = np.array([32.0, 10.0, 16.0], dtype=np.float32)

        for x in range(self.rw):
            y0 = int(draw_start[x])
            y1 = int(draw_end[x])
            if y1 <= y0:
                continue
            lh = max(1, int(line_h[x]))
            tex = self._wall_textures.get(int(wall_id[x]), self._wall_textures[1])
            tx = int(tex_x[x])
            ys = self._y_idx[y0:y1]
            ty = np.clip(((ys - int(raw_start[x])) * ts) // lh, 0, ts - 1)
            col_rgb = tex[tx, ty, :].astype(np.float32)
            sh = float(shade[x])
            blended = col_rgb * sh + fog_rgb * max(0.0, 1.0 - sh)
            self._fb[x, y0:y1, :] = np.clip(blended, 0, 255).astype(np.uint8)

        # Blit internal 3D framebuffer scaled up to full screen
        pygame.surfarray.blit_array(self._render_surf, self._fb)
        pygame.transform.scale(self._render_surf, (self.width, self.height), surface)

        # 3. 3D Sky Grand Spells (Sol Invictus Sun & Abyssus Leviathan)
        self._draw_grand_spells_3d(surface, world, px, py, dir_x, dir_y, plane_x, plane_y, horizon, time_s)

        # 4. Z-Buffered 3D Billboards (Enemies, Bosses, Tomes, Candelabras, Projectiles)
        self._draw_billboards(surface, world, px, py, pz, dir_x, dir_y, plane_x, plane_y, horizon, time_s)

        # 5. Screen-space Spell Burst VFX (Gale Cyclone, Aegis Ward Plates, Cast Eruption)
        self._draw_screen_spell_vfx(surface, world, custom, time_s)

        # 6. Mage Arena First-Person Dual-Hand Viewmodels (Left Grimoire/Sigil, Right Enchanted Blade)
        self._draw_viewmodels(surface, world, custom, time_s)

    def _draw_screen_spell_vfx(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        w, h = self.width, self.height
        # Orbiting engraved ward shields when Aegis Halo is active
        if world.active_halo_timer > 0.0:
            vfx_q = self._vfx_sprites.get("quill")
            if vfx_q is not None:
                for i in range(4):
                    ang = time_s * 2.2 + i * (math.tau / 4.0)
                    ox = int(w * 0.5 + math.cos(ang) * (w * 0.38))
                    oy = int(h * 0.5 + math.sin(ang) * (h * 0.34))
                    rot = pygame.transform.rotozoom(vfx_q, -time_s * 120.0, 0.72)
                    surface.blit(rot, rot.get_rect(center=(ox, oy)), special_flags=pygame.BLEND_RGB_ADD)

        # Dramatic first-person cast eruption from the Grimoire hand
        if world.cast_anim_timer > 0.0:
            p = world.cast_anim_timer / 0.28
            eq = world.equipped_spell
            key = "gale" if eq == SpellId.GALE_SIGIL else ("bramble" if eq == SpellId.IRON_BRAMBLE else ("ember" if eq == SpellId.SUMMON_SUN else ("abyss" if eq == SpellId.SUMMON_MONSTROSITY else "quill")))
            spr = self._vfx_sprites.get(key)
            if spr is not None:
                scale = 0.8 + (1.0 - p) * 2.1
                rot = pygame.transform.rotozoom(spr, (1.0 - p) * 210.0, scale)
                rot.set_alpha(int(235 * p))
                surface.blit(rot, rot.get_rect(center=(int(w * 0.34), int(h * 0.56))), special_flags=pygame.BLEND_RGB_ADD)

        # Colossal crimson abyssal tendrils lashing screen edges during Abyssus
        if world.active_monstrosity is not None:
            bramble = self._vfx_sprites.get("bramble")
            if bramble is not None:
                for side in (-1, 1):
                    sway = math.sin(time_s * 4.5 + side) * 18.0
                    t_spr = pygame.transform.rotozoom(bramble, side * 32.0 + sway, 1.85)
                    tx = int(w * (0.08 if side < 0 else 0.92))
                    surface.blit(t_spr, t_spr.get_rect(center=(tx, int(h * 0.72))))

    def _project_point(
        self,
        wx: float,
        wy: float,
        px: float,
        py: float,
        dir_x: float,
        dir_y: float,
        plane_x: float,
        plane_y: float,
    ) -> tuple[float, float] | None:
        sx = wx - px
        sy = wy - py
        inv_det = 1.0 / (plane_x * dir_y - dir_x * plane_y)
        tx = inv_det * (dir_y * sx - dir_x * sy)
        ty = inv_det * (-plane_y * sx + plane_x * sy)
        if ty <= 0.15:
            return None
        return (tx, ty)

    def _draw_grand_spells_3d(
        self,
        surface: pygame.Surface,
        world: Any,
        px: float,
        py: float,
        dir_x: float,
        dir_y: float,
        plane_x: float,
        plane_y: float,
        horizon: int,
        time_s: float,
    ) -> None:
        scale_y = self.height / float(self.rh)
        horizon_px = int(horizon * scale_y)

        if world.active_sun is not None:
            sun = world.active_sun
            sun_spr = self.atlas.get_sprite("spell_sun", 1)
            # Blazing miniature sun high in the cathedral sky in front of cast direction
            proj = self._project_point(sun["x"], sun["y"], px, py, dir_x, dir_y, plane_x, plane_y)
            if proj is not None and sun_spr is not None:
                tx, ty = proj
                screen_x = int((self.width * 0.5) * (1.0 + tx / ty))
                screen_y = max(120, horizon_px - int(190 / max(0.7, ty * 0.35)))
                sz = max(160, min(520, int(680 / max(1.2, ty * 0.6))))
                rot = pygame.transform.rotozoom(sun_spr, -time_s * 18.0, sz / max(1, sun_spr.get_width()))
                surface.blit(rot, rot.get_rect(center=(screen_x, screen_y)), special_flags=pygame.BLEND_RGB_ADD)
                surface.blit(rot, rot.get_rect(center=(screen_x, screen_y)))

            # Warm golden atmospheric wash
            wash = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
            pulse = int(28 + 16 * math.sin(time_s * 7.0))
            wash.fill((*PALETTE["solar_gold"], pulse))
            surface.blit(wash, (0, 0))

        if world.active_monstrosity is not None:
            mon = world.active_monstrosity
            lev_spr = self.atlas.get_sprite("spell_leviathan", 1)
            proj = self._project_point(mon["x"], mon["y"], px, py, dir_x, dir_y, plane_x, plane_y)
            if proj is not None and lev_spr is not None:
                tx, ty = proj
                screen_x = int((self.width * 0.5) * (1.0 + tx / ty))
                sz = max(200, min(620, int(1150 / max(1.1, ty))))
                rot = pygame.transform.rotozoom(lev_spr, math.sin(time_s * 2.5) * 3.0, sz / max(1, lev_spr.get_height()))
                dest = rot.get_rect(center=(screen_x, horizon_px - 20))
                surface.blit(rot, dest)

    def _draw_billboards(
        self,
        surface: pygame.Surface,
        world: Any,
        px: float,
        py: float,
        pz: float,
        dir_x: float,
        dir_y: float,
        plane_x: float,
        plane_y: float,
        horizon: int,
        time_s: float,
    ) -> None:
        items: list[tuple[float, str, Any]] = []
        for e in world.enemies:
            if not e.dead:
                d2 = (e.x - px) ** 2 + (e.y - py) ** 2
                items.append((d2, "enemy", e))
        for t in world.tomes:
            if not t.collected:
                d2 = (t.x - px) ** 2 + (t.y - py) ** 2
                items.append((d2, "tome", t))
        for prop in world.props:
            d2 = (prop["x"] - px) ** 2 + (prop["y"] - py) ** 2
            items.append((d2, "prop", prop))
        for proj_obj in world.projectiles:
            d2 = (proj_obj.x - px) ** 2 + (proj_obj.y - py) ** 2
            items.append((d2, "projectile", proj_obj))

        items.sort(key=lambda it: it[0], reverse=True)
        scale_x = self.width / float(self.rw)
        scale_y = self.height / float(self.rh)
        horizon_px = int(horizon * scale_y)
        v_shift_px = int(pz * 36.0 * scale_y)

        for _, kind, obj in items:
            ox = obj["x"] if isinstance(obj, dict) else obj.x
            oy = obj["y"] if isinstance(obj, dict) else obj.y
            proj = self._project_point(ox, oy, px, py, dir_x, dir_y, plane_x, plane_y)
            if proj is None:
                continue
            tx, ty = proj
            if ty > 24.0:
                continue
            screen_x = int((self.width * 0.5) * (1.0 + tx / ty))
            col_idx = max(0, min(self.rw - 1, int(screen_x / scale_x)))
            if ty >= float(self._zbuffer[col_idx]) + 0.15:
                continue

            if kind == "enemy":
                spr = self.atlas.get_sprite(obj.kind, 1)
                if spr is None:
                    continue
                height_mult = 1.45 if obj.is_boss else 0.92
                spr_h = max(18, min(int(self.height * 1.15), int((self.height / ty) * height_mult)))
                spr_w = max(14, int(spr_h * (spr.get_width() / max(1, spr.get_height()))))
                bob = int(math.sin(time_s * 4.5 + obj.x) * (12 / max(1.0, ty))) if obj.kind in ("ink_wraith", "gargoyle") else 0
                scaled = pygame.transform.smoothscale(spr, (spr_w, spr_h))
                # Distance darkening
                fog_v = max(55, min(255, int(255 * math.exp(-ty * 0.11))))
                if fog_v < 245:
                    scaled.fill((fog_v, fog_v, fog_v, 255), special_flags=pygame.BLEND_RGBA_MULT)
                foot_y = horizon_px + int((self.height * 0.5) / ty) + v_shift_px
                dest = scaled.get_rect(midbottom=(screen_x, foot_y + bob))
                surface.blit(scaled, dest)

                if obj.hurt_timer > 0.0:
                    flash = self.atlas.get_tinted_silhouette(obj.kind, 1, PALETTE["solar_white"], 160)
                    if flash is not None:
                        surface.blit(pygame.transform.smoothscale(flash, (spr_w, spr_h)), dest)

                # Floating HP bar above damaged enemy
                if not obj.is_boss and obj.hp < obj.max_hp:
                    bw = max(36, min(110, spr_w))
                    bx = screen_x - bw // 2
                    by = dest.top - 12
                    pygame.draw.rect(surface, PALETTE["ink_void"], (bx - 1, by - 1, bw + 2, 7))
                    fw = int(bw * max(0.0, obj.hp / max(1.0, obj.max_hp)))
                    pygame.draw.rect(surface, PALETTE["abyss_crimson"], (bx, by, fw, 5))

            elif kind == "prop":
                spr = self.atlas.get_prop(obj["kind"])
                if spr is None:
                    continue
                spr_h = max(16, min(self.height, int((self.height / ty) * 0.85)))
                spr_w = max(10, int(spr_h * (spr.get_width() / max(1, spr.get_height()))))
                scaled = pygame.transform.smoothscale(spr, (spr_w, spr_h))
                foot_y = horizon_px + int((self.height * 0.5) / ty) + v_shift_px
                dest = scaled.get_rect(midbottom=(screen_x, foot_y))
                surface.blit(scaled, dest)

            elif kind == "tome":
                r = max(10, min(46, int(130 / ty)))
                bob = int(math.sin(time_s * 3.8 + obj.x) * (14 / max(1.0, ty)))
                cy = horizon_px + int((self.height * 0.12) / ty) + v_shift_px + bob
                col = PALETTE["solar_gold"] if obj.quest_item else PALETTE["glyph_silver"]
                pygame.draw.circle(surface, col, (screen_x, cy), r + 6, 2)
                pygame.draw.rect(surface, PALETTE["ink_deep"], (screen_x - r, cy - int(r * 0.75), r * 2, int(r * 1.5)))
                pygame.draw.rect(surface, PALETTE["vellum"], (screen_x - r, cy - int(r * 0.75), r * 2, int(r * 1.5)), 2)
                pygame.draw.line(surface, col, (screen_x, cy - int(r * 0.75)), (screen_x, cy + int(r * 0.75)), 2)

            elif kind == "projectile":
                sz = max(24, min(220, int(280 / ty)))
                cy = horizon_px + v_shift_px
                # Choose rich engraved VFX sprite by spell type (no plain circles!)
                vfx_key = "abyss" if obj.source == "enemy" else "quill"
                if obj.spell_id == SpellId.IRON_BRAMBLE:
                    vfx_key = "bramble"
                elif obj.spell_id == SpellId.GALE_SIGIL:
                    vfx_key = "gale"
                elif obj.spell_id is None and obj.source == "player":
                    vfx_key = "ember"
                vfx_spr = self._vfx_sprites.get(vfx_key)
                if vfx_spr is not None:
                    spin = time_s * (260.0 if vfx_key in ("quill", "gale") else 95.0)
                    rot = pygame.transform.rotozoom(vfx_spr, spin, sz / max(1, vfx_spr.get_width()))
                    dest = rot.get_rect(center=(screen_x, cy))
                    surface.blit(rot, dest, special_flags=pygame.BLEND_RGB_ADD)
                    surface.blit(rot, dest)
                else:
                    r = max(8, sz // 4)
                    pygame.draw.circle(surface, obj.color, (screen_x, cy), r)

    def _draw_viewmodels(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        """Mage Arena style first-person dual hands: Left Grimoire/Sigil, Right Enchanted Blade."""
        w, h = self.width, self.height
        moving = world.is_moving
        bob_x = math.sin(time_s * 8.5) * (14.0 if moving else 2.5)
        bob_y = abs(math.cos(time_s * 8.5)) * (14.0 if moving else 3.0) + world.player_z * 38.0

        sleeve = custom.sleeve_color
        ink = custom.ink_color
        enchant_col = _ENCHANT_COLORS.get(world.active_enchantment, PALETTE["parchment"])

        # --- LEFT HAND: Grimoire & Floating Arcane Spell Sigil ---
        cast_p = min(1.0, world.cast_anim_timer / 0.28) if world.cast_anim_timer > 0 else 0.0
        lx = int(w * 0.17 - bob_x * 0.7 + cast_p * 68)
        ly = int(h * 0.84 + bob_y - cast_p * 54)

        # Liturgical robe sleeve (or bare forearm if unclad) + optional iron gauntlet plates
        sleeve_pts = [(lx - 130, h + 20), (lx - 44, ly - 10), (lx + 38, ly + 22), (lx + 10, h + 20)]
        pygame.draw.polygon(surface, sleeve, sleeve_pts)
        pygame.draw.polygon(surface, PALETTE["ink_void"], sleeve_pts, 3)
        if custom.has_armor:
            # Iron vambrace cuff
            pygame.draw.polygon(surface, (112, 108, 106), [(lx - 52, ly + 4), (lx - 40, ly - 14), (lx + 42, ly + 18), (lx + 28, ly + 38)])
            pygame.draw.polygon(surface, PALETTE["parchment"], [(lx - 52, ly + 4), (lx - 40, ly - 14), (lx + 42, ly + 18), (lx + 28, ly + 38)], 2)
        elif custom.robe_id != "none":
            pygame.draw.line(surface, PALETTE["parchment"], (lx - 44, ly - 10), (lx + 38, ly + 22), 4)

        # Open Engraved Grimoire held in left palm
        book_r = pygame.Rect(lx - 48, ly - 68, 108, 66)
        pygame.draw.rect(surface, PALETTE["ink_deep"], book_r)
        pygame.draw.rect(surface, PALETTE["parchment"], book_r, 2)
        pygame.draw.line(surface, PALETTE["solar_gold"], (book_r.centerx, book_r.top), (book_r.centerx, book_r.bottom), 2)
        for line_i in range(4):
            gy = book_r.top + 12 + line_i * 12
            pygame.draw.line(surface, PALETTE["ash_light"], (book_r.left + 10, gy), (book_r.centerx - 8, gy), 1)
            pygame.draw.line(surface, PALETTE["ash_light"], (book_r.centerx + 8, gy), (book_r.right - 10, gy), 1)

        # Levitating engraved spell vortex/flare above Grimoire (using real VFX sprite!)
        sig_x, sig_y = book_r.centerx + int(cast_p * 28), book_r.top - 40 - int(cast_p * 24)
        eq = world.equipped_spell
        vfx_key = "gale" if eq == SpellId.GALE_SIGIL else ("bramble" if eq == SpellId.IRON_BRAMBLE else ("ember" if eq == SpellId.SUMMON_SUN else ("abyss" if eq == SpellId.SUMMON_MONSTROSITY else "quill")))
        hand_vfx = self._vfx_sprites.get(vfx_key)
        if hand_vfx is not None:
            sc = 0.56 + cast_p * 0.45 + math.sin(time_s * 5.0) * 0.04
            rot = pygame.transform.rotozoom(hand_vfx, time_s * 75.0, sc)
            surface.blit(rot, rot.get_rect(center=(sig_x, sig_y)), special_flags=pygame.BLEND_RGB_ADD)
            surface.blit(rot, rot.get_rect(center=(sig_x, sig_y)))

        # --- RIGHT HAND: Enchanted Relic Dagger or Cathedral Greatsword ---
        swing_p = min(1.0, world.swing_anim_timer / 0.24) if world.swing_anim_timer > 0 else 0.0
        swing_arc = math.sin(swing_p * math.pi)
        rx = int(w * 0.80 + bob_x - swing_arc * 240)
        ry = int(h * 0.84 + bob_y - swing_arc * 95)

        # Right liturgical sleeve / bare forearm + optional iron gauntlet
        rsleeve = [(rx + 150, h + 20), (rx + 56, ry - 12), (rx - 32, ry + 26), (rx + 10, h + 20)]
        pygame.draw.polygon(surface, sleeve, rsleeve)
        pygame.draw.polygon(surface, PALETTE["ink_void"], rsleeve, 3)
        if custom.has_armor:
            pygame.draw.polygon(surface, (112, 108, 106), [(rx + 60, ry + 6), (rx + 52, ry - 14), (rx - 34, ry + 24), (rx - 22, ry + 42)])
            pygame.draw.polygon(surface, PALETTE["parchment"], [(rx + 60, ry + 6), (rx + 52, ry - 14), (rx - 34, ry + 24), (rx - 22, ry + 42)], 2)
        elif custom.robe_id != "none":
            pygame.draw.line(surface, PALETTE["parchment"], (rx + 56, ry - 12), (rx - 32, ry + 26), 4)

        is_great = world.active_weapon == WeaponType.GREATSWORD
        blade_len = 290 if is_great else 185
        blade_w = 24 if is_great else 13
        tip_x = rx - int((110 if is_great else 75) + swing_arc * 180)
        tip_y = ry - int(blade_len - swing_arc * 70)

        # Crossguard & pommel
        pygame.draw.line(surface, PALETTE["solar_gold"], (rx - 30, ry - 8), (rx + 32, ry + 14), 7 if is_great else 5)
        pygame.draw.line(surface, PALETTE["ink_void"], (rx - 30, ry - 8), (rx + 32, ry + 14), 2)

        # Engraved metallic blade polygon
        dx, dy = tip_x - rx, tip_y - ry
        length = max(1.0, math.hypot(dx, dy))
        nx, ny = -dy / length, dx / length
        blade_poly = [
            (rx + int(nx * blade_w * 0.6), ry + int(ny * blade_w * 0.6)),
            (tip_x, tip_y),
            (rx - int(nx * blade_w * 0.6), ry - int(ny * blade_w * 0.6)),
        ]
        pygame.draw.polygon(surface, PALETTE["stone_mid"], blade_poly)
        pygame.draw.polygon(surface, PALETTE["vellum"], blade_poly, 2)
        pygame.draw.line(surface, enchant_col, (rx, ry), (tip_x, tip_y), 3 if world.active_enchantment != EnchantmentType.NONE else 1)

        # Animated enchantment VFX licking along the blade (Ember flame / Blink spark / Gravity void / Aether quill)
        if world.active_enchantment != EnchantmentType.NONE:
            ekey = "ember" if world.active_enchantment == EnchantmentType.EMBER else ("abyss" if world.active_enchantment == EnchantmentType.GRAVITY else "quill")
            espr = self._vfx_sprites.get(ekey)
            if espr is not None:
                for frac in (0.45, 0.78):
                    ex = int(rx + dx * frac + math.sin(time_s * 12.0 + frac * 6) * 5)
                    ey = int(ry + dy * frac + math.cos(time_s * 10.0 + frac * 6) * 5)
                    erot = pygame.transform.rotozoom(espr, time_s * 110.0 + frac * 90.0, 0.34 if is_great else 0.24)
                    surface.blit(erot, erot.get_rect(center=(ex, ey)), special_flags=pygame.BLEND_RGB_ADD)

        # Sweeping enchanted slash crescent across center of screen during attack
        if swing_p > 0.05:
            arc_r = pygame.Rect(w // 2 - 220, h // 2 - 140, 440, 280)
            pygame.draw.arc(surface, enchant_col, arc_r, 0.3, 2.7, 7 if is_great else 4)
            pygame.draw.arc(surface, PALETTE["solar_white"], arc_r.inflate(-14, -14), 0.45, 2.55, 2)

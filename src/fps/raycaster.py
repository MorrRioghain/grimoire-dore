"""NumPy-vectorized 3D Gustave Dore raycaster, billboard engine, and Mage Arena FPS viewmodels."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any
import numpy as np
import pygame

from src.fps import textures
from src.fps.arc_fx import draw_arcs
from src.fps.seals import draw_seals
from src.fps.chapters import TINTS
from src.fps.textures import campaign_floor
from src.fps.folio import PAGES, RELIC_TIERS, TIERS
from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.engine.art_loader import DoreArtAtlas
from src.fps.customization import CharacterCustomization
from src.fps.mesh3d import MeshyModelBank

_VFX_DIR = Path(__file__).resolve().parents[2] / "assets" / "vfx"
_FPS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fps"
_ITEMS_DIR = Path(__file__).resolve().parents[2] / "assets" / "items"

_ZONE_TINTS: dict[str, tuple[float, float, float]] = {
    **TINTS,
    "nave_of_ash": (1.0, 0.96, 0.88),
    "sunken_scriptorium": (0.82, 0.92, 1.05),
    "belfry_of_eclipses": (1.08, 0.95, 0.74),
    "abyssal_ossuary": (1.05, 0.80, 0.82),
}


_ENCHANT_COLORS: dict[EnchantmentType, tuple[int, int, int]] = {
    EnchantmentType.NONE: PALETTE["parchment"],
    EnchantmentType.EMBER: PALETTE["ember_orange"],
    EnchantmentType.BLINK: PALETTE["glyph_silver"],
    EnchantmentType.GRAVITY: PALETTE["gravity_indigo"],
    EnchantmentType.AETHER: PALETTE["solar_white"],
}


class FPSRenderer:
    """Renders the 3D Gustave Dore cathedral arena, Trench Crusade billboards, and FPS hands."""

    def __init__(self, width: int, height: int, atlas: DoreArtAtlas, internal_w: int = 480, internal_h: int = 270) -> None:
        self.width = width
        self.height = height
        self.atlas = atlas
        self.rw = internal_w
        self.rh = internal_h
        self.fov = math.radians(90.0)

        self._fb = np.zeros((self.rw, self.rh, 3), dtype=np.uint8)
        self._render_surf = pygame.Surface((self.rw, self.rh))
        self._zbuffer = np.full(self.rw, 100.0, dtype=np.float32)

        # Pre-compute per-column camera X in [-1, 1]
        self._cam_x = (2.0 * np.arange(self.rw, dtype=np.float32) / float(self.rw)) - 1.0
        self._y_idx = np.arange(self.rh, dtype=np.int32)

        # Load 128x128 high-res NumPy wall, floor & vaulted ceiling textures
        self._tex_size = 128
        self._wall_textures: dict[int, np.ndarray] = self._build_wall_textures()
        self._floor_tex: np.ndarray = self._wall_textures[0]
        self._ceiling_tex: np.ndarray = self._wall_textures[9]
        self._sky_strips: dict[str, np.ndarray] = {}
        self._sky_strip: np.ndarray = self._get_sky_strip("nave_of_ash")
        self._vfx_sprites: dict[str, pygame.Surface] = self._load_vfx_sprites()
        self._fps_sprites: dict[str, pygame.Surface] = self._load_fps_sprites()
        self._item_sprites: dict[str, pygame.Surface] = self._load_item_sprites()
        self._mesh_bank = MeshyModelBank()

    def _load_item_sprites(self) -> dict[str, pygame.Surface]:
        out: dict[str, pygame.Surface] = {}
        if not _ITEMS_DIR.is_dir():
            return out
        for p in _ITEMS_DIR.glob("*.png"):
            try:
                img = pygame.image.load(str(p))
                if pygame.display.get_surface() is not None:
                    img = img.convert_alpha()
                out[p.stem.lower()] = img
            except (pygame.error, OSError):
                pass
        return out

    def _load_fps_sprites(self) -> dict[str, pygame.Surface]:
        out: dict[str, pygame.Surface] = {}
        for key, fname in (
            ("vm_greatsword", "vm_greatsword.png"),
            ("vm_dagger", "vm_dagger.png"),
            ("vm_tome", "vm_tome.png"),
            ("world_tome", "world_tome.png"),
        ):
            p = _FPS_DIR / fname
            if p.is_file():
                try:
                    img = pygame.image.load(str(p))
                    if pygame.display.get_surface() is not None:
                        img = img.convert_alpha()
                    out[key] = img
                except (pygame.error, OSError):
                    pass
        return out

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

    def _build_wall_textures(self) -> dict[int, np.ndarray]:
        makers = {0: textures.make_floor_flagstone_tex, 1: textures.make_ashlar_wall_tex,
                  2: textures.make_pillar_tex, 3: textures.make_ossuary_tex,
                  4: textures.make_bookshelf_tex, 5: textures.make_stained_glass_tex,
                  6: textures.make_boss_altar_wall_tex, 9: textures.make_vaulted_ceiling_tex}
        n = self._tex_size
        return {k: np.frombuffer(make(n), np.uint8).reshape(n,n,3)[::-1].transpose(1,0,2)
                for k, make in makers.items()}

    def _get_sky_strip(self, zone_id: str) -> np.ndarray:
        if zone_id in self._sky_strips:
            return self._sky_strips[zone_id]
        plate = self.atlas.get_zone_plate(zone_id)
        sw = self.rw * 4
        if plate is None:
            sky = np.zeros((sw, self.rh, 3), dtype=np.uint8)
            sky[:, :] = PALETTE["ink_deep"]
            self._sky_strips[zone_id] = sky
            return sky
        half_w = self.rw * 2
        rgb_plate = pygame.Surface(plate.get_size())
        rgb_plate.blit(plate, (0, 0))
        p1 = pygame.transform.smoothscale(rgb_plate, (half_w, self.rh))
        p2 = pygame.transform.flip(p1, True, False)
        full = pygame.Surface((sw, self.rh))
        full.blit(p1, (0, 0))
        full.blit(p2, (half_w, 0))
        arr = pygame.surfarray.array3d(full).astype(np.uint8)
        self._sky_strips[zone_id] = arr
        return arr

    def render_world(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        """Raytrace 3D walls, sky/floor, chiaroscuro fog, and Z-buffered billboards."""
        if getattr(self,"_floor_stage",None) != world.layer_index:
            self._floor_stage = world.layer_index
            n = self._tex_size
            self._floor_tex = np.frombuffer(campaign_floor(world.layer_index,n),np.uint8).reshape(n,n,3).transpose(1,0,2)
        px = float(world.player_x)
        py = float(world.player_y)
        slide_drop = -0.32 if getattr(world, "is_sliding", False) else 0.0
        pz = float(world.player_z) + slide_drop
        yaw = float(world.player_yaw)
        pitch = float(world.player_pitch)

        dir_x = math.cos(yaw)
        dir_y = math.sin(yaw)
        fov_scale = math.tan(self.fov * 0.5)
        plane_x = -dir_y * fov_scale
        plane_y = dir_x * fov_scale

        horizon = int(self.rh * 0.5 + pitch * (self.rh * 0.38) + pz * 32.0)
        horizon_clamped = max(1, min(self.rh - 1, horizon))

        # 1. CLOSED DUNGEON: True vectorized 3D perspective textured vaulted ceiling & stone floor!
        zone_tint = np.array(_ZONE_TINTS.get(getattr(world, "zone_id", "nave_of_ash"), (1.0, 0.96, 0.88)), dtype=np.float32)
        ray0_x, ray0_y = dir_x - plane_x, dir_y - plane_y
        ray1_x, ray1_y = dir_x + plane_x, dir_y + plane_y
        col_frac = (np.arange(self.rw, dtype=np.float32) / float(self.rw))[:, None]
        ts = self._tex_size

        # Vaulted Gothic Stone Ceiling (top half of closed dungeon)
        if horizon_clamped > 0:
            pc_arr = np.maximum(1.0, (horizon - np.arange(0, horizon_clamped, dtype=np.float32) + 0.5))
            pos_zc = (0.5 * self.rh) - pz * 36.0
            crow_dist = np.clip(pos_zc / pc_arr, 0.2, 24.0)
            cx_w = px + crow_dist[None, :] * (ray0_x + col_frac * (ray1_x - ray0_x))
            cy_w = py + crow_dist[None, :] * (ray0_y + col_frac * (ray1_y - ray0_y))
            ctx = (np.floor(cx_w * ts).astype(np.int32)) & (ts - 1)
            cty = (np.floor(cy_w * ts).astype(np.int32)) & (ts - 1)
            ceil_rgb = self._ceiling_tex[ctx, cty, :].astype(np.float32) * zone_tint[None, None, :]
            c_fog = np.clip(np.exp(-crow_dist * 0.16), 0.08, 1.0)[None, :, None]
            ceil_rgb = ceil_rgb * c_fog + np.array([10.0, 9.0, 12.0], dtype=np.float32) * (1.0 - c_fog)
            self._fb[:, :horizon_clamped, :] = np.clip(ceil_rgb, 0, 255).astype(np.uint8)

        # Engraved Cathedral Flagstone Floor (bottom half of closed dungeon)
        floor_rows = self.rh - horizon_clamped
        if floor_rows > 0:
            p_arr = np.maximum(1.0, (np.arange(horizon_clamped, self.rh, dtype=np.float32) - horizon + 0.5))
            pos_z = (0.5 * self.rh) + pz * 36.0
            row_dist = np.clip(pos_z / p_arr, 0.2, 24.0)
            fx = px + row_dist[None, :] * (ray0_x + col_frac * (ray1_x - ray0_x))
            fy = py + row_dist[None, :] * (ray0_y + col_frac * (ray1_y - ray0_y))
            tx = (np.floor(fx * ts).astype(np.int32)) & (ts - 1)
            ty = (np.floor(fy * ts).astype(np.int32)) & (ts - 1)
            floor_rgb = self._floor_tex[tx, ty, :].astype(np.float32) * zone_tint[None, None, :]
            f_fog = np.clip(np.exp(-row_dist * 0.13), 0.12, 1.0)[None, :, None]
            floor_rgb = floor_rgb * f_fog * 0.85 + np.array([12.0, 10.0, 14.0], dtype=np.float32) * (1.0 - f_fog)
            self._fb[:, horizon_clamped:, :] = np.clip(floor_rgb, 0, 255).astype(np.uint8)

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

        # Full-height enclosed dungeon walls sealed cleanly from vaulted ceiling to flagstone floor
        line_h = (self.rh / perp_dist).astype(np.int32)
        v_shift = int(pz * 36.0)
        raw_start = horizon - line_h // 2 + v_shift
        draw_start = np.clip(raw_start, 0, self.rh)
        draw_end = np.clip(horizon + line_h // 2 + v_shift, 0, self.rh)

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
            col_rgb = tex[tx, ty, :].astype(np.float32) * zone_tint[None, :]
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

        def project(x, y):
            point = self._project_point(x, y, px, py, dir_x, dir_y, plane_x, plane_y)
            if point:
                tx, ty = point
                return self.width*.5*(1+tx/ty), horizon*self.height/self.rh + (pz*140-26)/ty
        draw_seals(surface,world,project)
        if world.arcs:
            draw_arcs(surface, world.arcs, project)

        # 5. Screen-space Spell Burst VFX + Active Skin Ambient Effect Particles
        self._draw_screen_spell_vfx(surface, world, custom, time_s)
        self._draw_skin_ambient_vfx(surface, world, custom, time_s)

        # 6. Mage Arena First-Person Dual-Hand Viewmodels (Left Grimoire/Sigil, Right Enchanted Blade)
        self._draw_viewmodels(surface, world, custom, time_s)

    def _draw_skin_ambient_vfx(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        """Dead Cells-style skin-specific first-person ambient aura, dash flare, and particles."""
        skin = custom.skin
        w, h = self.width, self.height
        col = skin.accent_color
        # Subtle animated skin particles drifting near screen edges (intensifies during dash/jump)
        intensity = 14 if (world.dash_timer > 0.0 or world.player_z > 0.05) else 6
        for i in range(intensity):
            seed = i * 1.73
            px = int((math.sin(time_s * 1.3 + seed * 3.1) * 0.48 + 0.5) * w)
            py = int((h - ((time_s * 75.0 + i * 97.0) % (h * 0.55))) if skin.particle_kind in ("embers", "solar", "runes") else ((time_s * 55.0 + i * 83.0) % h))
            sz = 4 if world.dash_timer > 0.0 else 3
            if skin.particle_kind == "feathers":
                pygame.draw.ellipse(surface, col, (px - 6, py - 2, 12, 4))
            elif skin.particle_kind == "solar":
                pygame.draw.line(surface, col, (px - 6, py), (px + 6, py), 1)
                pygame.draw.line(surface, col, (px, py - 6), (px, py + 6), 1)
            elif skin.particle_kind == "abyss":
                pygame.draw.polygon(surface, col, [(px, py - 6), (px + 4, py), (px, py + 6), (px - 4, py)])
            else:
                pygame.draw.circle(surface, col, (px, py), sz)
        # Signature colored edge flash when Glyph-Dashing
        if world.dash_timer > 0.0:
            edge = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(edge, (*col, 55), (0, 0, w, h), 14)
            surface.blit(edge, (0, 0))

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

        # Brimstone Chalice Crimson Blood-Laser Beam!
        for beam in getattr(world, "active_beams", []):
            p = beam.remaining / max(0.01, beam.max_life)
            thick = max(6, int(44 * p))
            cx, cy = w // 2, h // 2
            pygame.draw.line(surface, (180, 22, 38), (int(w * 0.24), int(h * 0.72)), (cx, cy), thick + 16)
            pygame.draw.line(surface, beam.color, (int(w * 0.24), int(h * 0.72)), (cx, cy), thick)
            pygame.draw.line(surface, PALETTE["solar_white"], (int(w * 0.24), int(h * 0.72)), (cx, cy), max(2, thick // 3))
            espr = self._vfx_sprites.get("abyss")
            if espr is not None:
                rot = pygame.transform.rotozoom(espr, time_s * 300.0, 1.3 * p)
                surface.blit(rot, rot.get_rect(center=(cx, cy)), special_flags=pygame.BLEND_RGB_ADD)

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
        for ped in getattr(world, "pedestals", []):
            if not ped.collected:
                d2 = (ped.x - px) ** 2 + (ped.y - py) ** 2
                items.append((d2, "pedestal", ped))
        if getattr(world, "descent_gate", None) is not None:
            gx, gy = world.descent_gate
            items.append(((gx - px) ** 2 + (gy - py) ** 2, "descent_gate", {"x": gx, "y": gy}))
        for ex in getattr(world, "explosions", []):
            items.append(((ex.x - px) ** 2 + (ex.y - py) ** 2, "explosion", ex))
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
                # Use real 3D Meshy .obj turntable view if imported, else animated Dore sprite
                rel_ang = math.atan2(py - obj.y, px - obj.x) - getattr(obj, "facing_yaw", 0.0)
                spr = self._mesh_bank.get_view(obj.kind, rel_ang) or self.atlas.get_sprite(obj.kind, 1)
                if spr is None:
                    continue
                height_mult = 1.25 if obj.is_boss else 0.80
                spr_h = max(18, min(int(self.height * 0.92), int((self.height / max(0.85, ty)) * height_mult)))
                spr_w = max(14, int(spr_h * (spr.get_width() / max(1, spr.get_height()))))

                # Smooth Enemy Animation State Machine (walk stride, windup coil, attack lunge, hurt squash, hover)
                astate = getattr(obj, "anim_state", "idle")
                atime = float(getattr(obj, "anim_time", time_s))
                sx_m, sy_m, tilt, bob = 1.0, 1.0, 0.0, 0
                if obj.kind in ("ink_wraith", "gargoyle"):
                    bob = int(math.sin(atime * 4.8 + obj.x) * (16 / max(1.0, ty)))
                if astate == "idle":
                    sy_m += .018*math.sin(3*atime)
                    tilt = 1.6*math.sin(1.8*atime)
                if obj.kind == "gargoyle":
                    sx_m += .095*math.cos(8*atime)
                if obj.kind == "ink_wraith":
                    tilt += 4*math.sin(3*atime)
                if astate == "walk":
                    stride = math.sin(atime * 9.0 + obj.x)
                    bob -= int(abs(stride) * (10 / max(1.0, ty)))
                    tilt = stride * 5.5
                elif astate == "windup":
                    sx_m, sy_m, tilt = 1.12, 0.90, -8.0
                elif astate == "attack":
                    strike = math.sin(math.pi*obj.attack_anim_timer/.25)
                    sx_m, sy_m, tilt = 1+.19*strike, 1+.11*strike, 11*strike
                elif astate == "hurt":
                    sx_m, sy_m, tilt = 0.88, 1.12, -12.0

                aw = max(12, int(spr_w * sx_m))
                ah = max(16, int(spr_h * sy_m))
                scaled = pygame.transform.smoothscale(spr, (aw, ah))
                if abs(tilt) > 1.0:
                    scaled = pygame.transform.rotate(scaled, tilt)

                # Distance darkening
                fog_v = max(70, min(255, int(255 * math.exp(-ty * 0.095))))
                if fog_v < 245:
                    scaled.fill((fog_v, fog_v, fog_v, 255), special_flags=pygame.BLEND_RGBA_MULT)

                foot_y = horizon_px + int((self.height * 0.5) / ty) + v_shift_px - int((getattr(obj, "z", 0.0) * 140.0) / ty)

                # 3D Ground Shadow & Engraved Targeting Ring beneath feet (instant 3D depth readability!)
                ring_w = max(24, min(180, int(spr_w * 0.82)))
                ring_h = max(8, int(ring_w * 0.28))
                ring_col = PALETTE["solar_gold"] if (obj.is_boss or astate == "windup") else PALETTE["abyss_crimson"]
                pygame.draw.ellipse(surface, PALETTE["ink_void"], (screen_x - ring_w // 2, foot_y - ring_h // 2, ring_w, ring_h))
                pygame.draw.ellipse(surface, ring_col, (screen_x - ring_w // 2, foot_y - ring_h // 2, ring_w, ring_h), 2)

                # Attack Windup Telegraph Glow (clear parry/dodge cue!)
                if astate == "windup":
                    tel = self._vfx_sprites.get("ember" if obj.kind == "eclipse_warden" else "abyss")
                    if tel is not None:
                        trot = pygame.transform.rotozoom(tel, time_s * 180.0, (spr_h * 0.85) / max(1, tel.get_width()))
                        surface.blit(trot, trot.get_rect(center=(screen_x, foot_y - ah // 2)), special_flags=pygame.BLEND_RGB_ADD)

                dest = scaled.get_rect(midbottom=(screen_x, foot_y + bob))
                surface.blit(scaled, dest)

                if obj.hurt_timer > 0.0:
                    flash = self.atlas.get_tinted_silhouette(obj.kind, 1, PALETTE["solar_white"], 155)
                    if flash is not None:
                        surface.blit(pygame.transform.smoothscale(flash, dest.size), dest)

                # Crisp HP bar above enemy (always shown for bosses or damaged foes)
                if obj.is_boss or obj.hp < obj.max_hp:
                    bw = max(44, min(140, spr_w))
                    bx = screen_x - bw // 2
                    by = dest.top - 14
                    pygame.draw.rect(surface, PALETTE["ink_void"], (bx - 1, by - 1, bw + 2, 8))
                    fw = int(bw * max(0.0, obj.hp / max(1.0, obj.max_hp)))
                    pygame.draw.rect(surface, PALETTE["solar_gold"] if obj.is_boss else PALETTE["abyss_crimson"], (bx, by, fw, 6))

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
                bob = int(math.sin(time_s * 3.8 + obj.x) * (16 / max(1.0, ty)))
                cy = horizon_px + int((self.height * 0.10) / ty) + v_shift_px + bob
                wtome = self._fps_sprites.get("world_tome")
                if wtome is not None:
                    sz = max(24, min(210, int(260 / ty)))
                    sc = sz / max(1, wtome.get_width())
                    tw = max(16, int(wtome.get_width() * sc))
                    th = max(12, int(wtome.get_height() * sc))
                    if obj.spell_id:
                        pygame.draw.circle(surface, TIERS[PAGES[obj.spell_id][0]], (screen_x,cy), sz//2, 2)
                    # Subtle arcane aura behind the real engraved tome
                    aura_key = "ember" if obj.quest_item else "quill"
                    aura = self._vfx_sprites.get(aura_key)
                    if aura is not None:
                        arot = pygame.transform.rotozoom(aura, time_s * 45.0, (sz * 1.15) / max(1, aura.get_width()))
                        surface.blit(arot, arot.get_rect(center=(screen_x, cy)), special_flags=pygame.BLEND_RGB_ADD)
                    scaled_tome = pygame.transform.smoothscale(wtome, (tw, th))
                    surface.blit(scaled_tome, scaled_tome.get_rect(center=(screen_x, cy)))
                else:
                    r = max(10, min(46, int(130 / ty)))
                    col = PALETTE["solar_gold"] if obj.quest_item else PALETTE["glyph_silver"]
                    pygame.draw.circle(surface, col, (screen_x, cy), r + 6, 2)

            elif kind == "pedestal":
                # Real Engraved Gothic Stone Pedestal + Bespoke Isaac Relic Artifact Model!
                foot_y = horizon_px + int((self.height * 0.5) / ty) + v_shift_px
                ped_spr = self._item_sprites.get("pedestal")
                item_spr = self._item_sprites.get(obj.relic.id)
                ped_h = max(24, min(155, int(165 / ty)))
                if ped_spr is not None:
                    sc_ped = pygame.transform.smoothscale(ped_spr, (ped_h, ped_h))
                    surface.blit(sc_ped, sc_ped.get_rect(midbottom=(screen_x, foot_y)))
                bob = int(math.sin(time_s * 3.8 + obj.x) * (12 / max(1.0, ty)))
                ry = foot_y - ped_h - max(10, int(36 / ty)) + bob
                item_sz = max(22, min(135, int(145 / ty)))
                aura = self._vfx_sprites.get("ember" if obj.relic.brimstone or obj.relic.explosive else "quill")
                if aura is not None:
                    ar = pygame.transform.rotozoom(aura, time_s * 70.0, (item_sz * 1.15) / max(1, aura.get_width()))
                    surface.blit(ar, ar.get_rect(center=(screen_x, ry)), special_flags=pygame.BLEND_RGB_ADD)
                pygame.draw.circle(surface, TIERS[RELIC_TIERS[obj.relic.id]], (screen_x,ry), item_sz//2, 2)
                if item_spr is not None:
                    sc_item = pygame.transform.smoothscale(item_spr, (item_sz, item_sz))
                    surface.blit(sc_item, sc_item.get_rect(center=(screen_x, ry)))
                else:
                    pygame.draw.circle(surface, obj.relic.color, (screen_x, ry), max(8, item_sz // 3))

            elif kind == "descent_gate":
                arch = self.atlas.get_prop("portal_arch")
                foot_y = horizon_px + int((self.height * 0.5) / ty) + v_shift_px
                if arch is not None:
                    sh = max(40, min(self.height, int((self.height / ty) * 1.1)))
                    sw = max(24, int(sh * (arch.get_width() / max(1, arch.get_height()))))
                    sc = pygame.transform.smoothscale(arch, (sw, sh))
                    surface.blit(sc, sc.get_rect(midbottom=(screen_x, foot_y)))
                aura = self._vfx_sprites.get("ember")
                if aura is not None:
                    ar = pygame.transform.rotozoom(aura, -time_s * 60.0, max(0.3, 1.5 / ty))
                    surface.blit(ar, ar.get_rect(center=(screen_x, foot_y - int(160 / ty))), special_flags=pygame.BLEND_RGB_ADD)

            elif kind == "explosion":
                p = obj.remaining / max(0.01, obj.max_life)
                sz = max(36, min(420, int((480 * (1.25 - p * 0.6)) / ty)))
                cy = horizon_px + v_shift_px
                espr = self._vfx_sprites.get("ember")
                if espr is not None:
                    rot = pygame.transform.rotozoom(espr, time_s * 180.0, sz / max(1, espr.get_width()))
                    rot.set_alpha(int(240 * p))
                    surface.blit(rot, rot.get_rect(center=(screen_x, cy)), special_flags=pygame.BLEND_RGB_ADD)

            elif kind == "projectile":
                p_scale = float(getattr(obj, "scale", 1.0))
                sz = max(24, min(280, int((280 * p_scale) / ty)))
                pz_off = int((float(getattr(obj, "z", 0.0)) * 145.0) / ty)
                cy = horizon_px + v_shift_px - pz_off

                # Tapered 3D glowing ribbon trail showing corkscrew, mortar arc, & homing curves!
                trail = getattr(obj, "trail", None) or []
                if len(trail) >= 2:
                    t_pts: list[tuple[int, int]] = []
                    for tx_w, ty_w, tz_w in trail:
                        tp = self._project_point(tx_w, ty_w, px, py, dir_x, dir_y, plane_x, plane_y)
                        if tp is not None and tp[1] > 0.2:
                            tsx = int((self.width * 0.5) * (1.0 + tp[0] / tp[1]))
                            tsy = horizon_px + v_shift_px - int((tz_w * 145.0) / tp[1])
                            t_pts.append((tsx, tsy))
                    t_pts.append((screen_x, cy))
                    for ti in range(len(t_pts) - 1):
                        frac = (ti + 1) / max(1, len(t_pts))
                        tw_px = max(2, int((10 * p_scale * frac) / max(0.8, ty * 0.5)))
                        pygame.draw.line(surface, obj.color, t_pts[ti], t_pts[ti + 1], tw_px)
                        if tw_px >= 4:
                            pygame.draw.line(surface, PALETTE["solar_white"], t_pts[ti], t_pts[ti + 1], max(1, tw_px // 3))

                # Choose rich engraved VFX sprite by spell type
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

        # --- LEFT HAND: Real Engraved Illuminated Grimoire Tome & Floating Spell VFX ---
        cast_p = min(1.0, world.cast_anim_timer / 0.28) if world.cast_anim_timer > 0 else 0.0
        lx = int(w * 0.14 - bob_x * 0.6 + cast_p * 68)
        ly = int(h * 0.89 + bob_y - cast_p * 52)

        vm_tome = self._fps_sprites.get("vm_tome")
        if vm_tome is not None:
            tome_rot = pygame.transform.rotozoom(vm_tome, -6.0 + cast_p * 12.0, 0.84 + cast_p * 0.10)
            tome_dest = tome_rot.get_rect(center=(lx + 14, ly - 10))
            surface.blit(tome_rot, tome_dest)
            sig_x, sig_y = tome_dest.centerx + int(cast_p * 22), tome_dest.top - 18 - int(cast_p * 20)
        else:
            book_r = pygame.Rect(lx - 48, ly - 68, 108, 66)
            pygame.draw.rect(surface, PALETTE["ink_deep"], book_r)
            pygame.draw.rect(surface, PALETTE["parchment"], book_r, 2)
            sig_x, sig_y = book_r.centerx + int(cast_p * 28), book_r.top - 40 - int(cast_p * 24)

        # Levitating engraved spell vortex/flare above Grimoire
        eq = world.equipped_spell
        vfx_key = "gale" if eq == SpellId.GALE_SIGIL else ("bramble" if eq == SpellId.IRON_BRAMBLE else ("ember" if eq == SpellId.SUMMON_SUN else ("abyss" if eq == SpellId.SUMMON_MONSTROSITY else "quill")))
        hand_vfx = self._vfx_sprites.get(vfx_key)
        if hand_vfx is not None:
            sc = 0.50 + cast_p * 0.44 + math.sin(time_s * 5.0) * 0.04
            rot = pygame.transform.rotozoom(hand_vfx, time_s * 75.0, sc)
            surface.blit(rot, rot.get_rect(center=(sig_x, sig_y)), special_flags=pygame.BLEND_RGB_ADD)
            surface.blit(rot, rot.get_rect(center=(sig_x, sig_y)))

        # --- RIGHT HAND: Real Engraved Relic Dagger or Cathedral Executioner Greatsword ---
        swing_p = min(1.0, world.swing_anim_timer / 0.24) if world.swing_anim_timer > 0 else 0.0
        swing_arc = math.sin(swing_p * math.pi)
        is_great = world.active_weapon == WeaponType.GREATSWORD
        vm_key = "vm_greatsword" if is_great else "vm_dagger"
        vm_weapon = self._fps_sprites.get(vm_key)

        rx = int(w * 0.84 + bob_x * 0.8 - swing_arc * 240)
        ry = int(h * 0.87 + bob_y - swing_arc * 88)

        if vm_weapon is not None:
            rot_deg = swing_arc * 48.0 + math.sin(time_s * 3.0) * 1.8
            w_surf = pygame.transform.rotozoom(vm_weapon, rot_deg, 0.88 if is_great else 0.84)
            w_dest = w_surf.get_rect(center=(rx, ry - (34 if is_great else 12)))
            surface.blit(w_surf, w_dest)

            # Animated enchantment VFX licking along the real blade
            if world.active_enchantment != EnchantmentType.NONE:
                ekey = "ember" if world.active_enchantment == EnchantmentType.EMBER else ("abyss" if world.active_enchantment == EnchantmentType.GRAVITY else "quill")
                espr = self._vfx_sprites.get(ekey)
                if espr is not None:
                    for fx, fy in ((0.28, 0.24), (0.48, 0.44)):
                        ex = int(w_dest.left + w_dest.width * fx + math.sin(time_s * 12.0 + fx * 8) * 5)
                        ey = int(w_dest.top + w_dest.height * fy + math.cos(time_s * 10.0 + fy * 8) * 5)
                        erot = pygame.transform.rotozoom(espr, time_s * 110.0 + fx * 120.0, 0.36 if is_great else 0.26)
                        surface.blit(erot, erot.get_rect(center=(ex, ey)), special_flags=pygame.BLEND_RGB_ADD)

        # Sweeping enchanted slash crescent across center of screen during attack
        if swing_p > 0.05:
            arc_r = pygame.Rect(w // 2 - 220, h // 2 - 140, 440, 280)
            pygame.draw.arc(surface, enchant_col, arc_r, 0.3, 2.7, 7 if is_great else 4)
            pygame.draw.arc(surface, PALETTE["solar_white"], arc_r.inflate(-14, -14), 0.45, 2.55, 2)

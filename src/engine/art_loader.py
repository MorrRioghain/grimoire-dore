"""Asset loader & sprite effects cache for Gustave Dore & Trench Crusade plates."""

from __future__ import annotations

from pathlib import Path
from typing import Optional
import pygame


_ASSETS_DIR = Path(__file__).resolve().parents[2] / "assets"


class DoreArtAtlas:
    """Loads and caches engraved PNG plates, directional flips, silhouettes, and rim halos."""

    def __init__(self, assets_dir: Optional[Path] = None) -> None:
        self.assets_dir: Path = assets_dir or _ASSETS_DIR
        self._raw: dict[str, pygame.Surface] = {}
        self._flipped: dict[str, pygame.Surface] = {}
        self._silhouettes: dict[tuple[str, bool, tuple[int, int, int]], pygame.Surface] = {}
        self._zone_plates: dict[str, pygame.Surface] = {}
        self._props: dict[str, pygame.Surface] = {}
        self._props_flipped: dict[str, pygame.Surface] = {}
        self.tile_stone: Optional[pygame.Surface] = None
        self.tile_platform: Optional[pygame.Surface] = None
        self.tile_pillar: Optional[pygame.Surface] = None
        self._load_all()

    def _safe_load(self, filename: str, alpha: bool = True) -> Optional[pygame.Surface]:
        path = self.assets_dir / filename
        if not path.is_file():
            return None
        try:
            img = pygame.image.load(str(path))
            if pygame.display.get_surface() is not None:
                return img.convert_alpha() if alpha else img.convert()
            return img
        except (pygame.error, OSError):
            return None

    def _load_all(self) -> None:
        sprite_files = {
            "player_mage": "player_mage.png",
            "player_mage_run": "player_mage_run.png",
            "player_mage_jump": "player_mage_jump.png",
            "player_mage_attack": "player_mage_attack.png",
            "ink_wraith": "enemy_ink_wraith.png",
            "gargoyle": "enemy_gargoyle.png",
            "censer_knight": "enemy_censer_knight.png",
            "eclipse_warden": "boss_eclipse_warden.png",
            "hollow_engraver": "boss_hollow_engraver.png",
            "spell_sun": "spell_sun.png",
            "spell_leviathan": "spell_leviathan.png",
            "hero_ashen_pilgrim": "skins/hero_ashen_pilgrim.png",
            "hero_solar_inquisitor": "skins/hero_solar_inquisitor.png",
            "hero_blood_anchorite": "skins/hero_blood_anchorite.png",
            "hero_astral_atelier": "skins/hero_astral_atelier.png",
            "hero_brimstone_penitent": "skins/hero_brimstone_penitent.png",
            "hero_gilded_specter": "skins/hero_gilded_specter.png",
        }
        for key, fname in sprite_files.items():
            surf = self._safe_load(fname, alpha=True)
            if surf is not None:
                self._raw[key] = surf
                self._flipped[key] = pygame.transform.flip(surf, True, False)

        zone_files = {
            "nave_of_ash": "bg_nave_of_ash.png",
            "sunken_scriptorium": "bg_sunken_scriptorium.png",
            "belfry_of_eclipses": "bg_belfry_of_eclipses.png",
            "abyssal_ossuary": "bg_abyssal_ossuary.png",
        }
        for zkey, fname in zone_files.items():
            surf = self._safe_load(fname, alpha=False)
            if surf is not None:
                self._zone_plates[zkey] = surf

        self.tile_stone = self._safe_load("tile_stone.png", alpha=False)
        self.tile_platform = self._safe_load("tile_platform.png", alpha=True)
        self.tile_pillar = self._safe_load("tile_pillar.png", alpha=False)

        prop_files = {
            "ossuary_alcove": "prop_ossuary_alcove.png",
            "candelabra": "prop_candelabra.png",
            "banner": "prop_banner.png",
            "iron_gate": "prop_iron_gate.png",
            "bookshelf": "prop_bookshelf.png",
            "bell": "prop_bell.png",
            "rubble": "prop_rubble.png",
            "portal_arch": "prop_portal_arch.png",
        }
        for pkey, fname in prop_files.items():
            surf = self._safe_load(fname, alpha=True)
            if surf is not None:
                self._props[pkey] = surf
                self._props_flipped[pkey] = pygame.transform.flip(surf, True, False)

    def get_prop(self, key: str, flip: bool = False) -> Optional[pygame.Surface]:
        if key not in self._props:
            return None
        return self._props_flipped[key] if flip else self._props[key]

    def get_sprite(self, key: str, facing: int = 1) -> Optional[pygame.Surface]:
        """Return sprite oriented toward `facing` (+1 right, -1 left)."""
        if key not in self._raw:
            if key.startswith("player_mage") and "player_mage" in self._raw:
                key = "player_mage"
            else:
                return None
        return self._raw[key] if facing >= 0 else self._flipped[key]

    def get_tinted_silhouette(
        self,
        key: str,
        facing: int,
        color: tuple[int, int, int],
        alpha: int = 180,
    ) -> Optional[pygame.Surface]:
        """Return a cached solid-tinted silhouette copy (for hurt flashes, afterimages, rim glows)."""
        base = self.get_sprite(key, facing)
        if base is None:
            return None
        ck = (key, facing >= 0, (color[0], color[1], color[2]))
        cached = self._silhouettes.get(ck)
        if cached is None:
            sil = base.copy()
            # Zero RGB and add target color while keeping original alpha mask
            sil.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
            sil.fill((color[0], color[1], color[2], 0), special_flags=pygame.BLEND_RGBA_ADD)
            self._silhouettes[ck] = sil
            cached = sil
        out = cached.copy()
        out.set_alpha(max(0, min(255, int(alpha))))
        return out

    def get_zone_plate(self, zone_id: str) -> Optional[pygame.Surface]:
        """Return the Gustave Dore background plate for `zone_id` (defaults to nave_of_ash)."""
        if zone_id in self._zone_plates:
            return self._zone_plates[zone_id]
        return self._zone_plates.get("nave_of_ash")

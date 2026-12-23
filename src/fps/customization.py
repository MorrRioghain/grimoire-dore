"""Layered paper-doll character customization (bare base template + robes, armor, hats, cloaks, weapons)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
from typing import Any, Optional
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType


_DOLL_DIR = Path(__file__).resolve().parents[2] / "assets" / "doll"

# (id, display_label, filename_or_None, sleeve_rgb_override)
ROBE_ITEMS: list[tuple[str, str, Optional[str], tuple[int, int, int]]] = [
    ("none", "None (Bare Body)", None, (196, 184, 166)),
    ("pilgrim_cassock", "Pilgrim Cassock", "robe_pilgrim_cassock.png", (76, 70, 66)),
    ("inquisitor_trench", "Inquisitor Trench-Coat", "robe_inquisitor_trench.png", (42, 38, 44)),
    ("ossuary_shroud", "Blood Ossuary Shroud", "robe_ossuary_shroud.png", (112, 28, 38)),
    ("anchorite_mantle", "Gilded Solar Mantle", "robe_anchorite_mantle.png", (164, 134, 78)),
]

ARMOR_ITEMS: list[tuple[str, str, Optional[str]]] = [
    ("none", "None (Unarmored)", None),
    ("barbed_pauldrons", "Barbed-Wire Pauldrons", "armor_barbed_pauldrons.png"),
    ("ribbed_cuirass", "Gothic Ribbed Plate", "armor_ribbed_cuirass.png"),
    ("reliquary_harness", "Reliquary Cage Harness", "armor_reliquary_harness.png"),
]

HAT_ITEMS: list[tuple[str, str, Optional[str]]] = [
    ("none", "None (Bare Head)", None),
    ("witch_mitre", "Witch-Mitre Brim", "hat_witch_mitre.png"),
    ("iron_capirote", "Iron Capirote Helm", "hat_iron_capirote.png"),
    ("thorncrown", "Crown of Iron Nails", "hat_thorncrown.png"),
    ("solar_monstrance", "Solar Monstrance Mask", "hat_solar_monstrance.png"),
]

CLOAK_ITEMS: list[tuple[str, str, Optional[str]]] = [
    ("none", "None", None),
    ("tattered_cloak", "Frayed Ink Cloak", "back_tattered_cloak.png"),
    ("seraph_wings", "Iron-Bone Seraph Wings", "back_seraph_wings.png"),
]

INK_COLORS: list[tuple[str, str, tuple[int, int, int]]] = [
    ("silver", "Vellum Silver", PALETTE["glyph_silver"]),
    ("solar", "Solar Gold", PALETTE["solar_gold"]),
    ("crimson", "Abyss Crimson", PALETTE["abyss_crimson"]),
    ("ember", "Ember Orange", PALETTE["ember_orange"]),
    ("violet", "Void Violet", (164, 96, 196)),
]

START_WEAPONS: list[tuple[str, str, str]] = [
    (WeaponType.DAGGER.value, "Engraver's Dagger", "weapon_dagger.png"),
    (WeaponType.GREATSWORD.value, "Cathedral Greatsword", "weapon_greatsword.png"),
]

START_ENCHANTS: list[tuple[str, str]] = [
    (EnchantmentType.EMBER.value, "Ember Edge"),
    (EnchantmentType.BLINK.value, "Blink-Sigil"),
    (EnchantmentType.GRAVITY.value, "Gravity Well"),
    (EnchantmentType.AETHER.value, "Aether Resonance"),
]

START_SPELLS: list[tuple[str, str]] = [
    (SpellId.LUMINOUS_QUILL.value, "Luminous Quill"),
    (SpellId.GALE_SIGIL.value, "Gale Sigil"),
    (SpellId.IRON_BRAMBLE.value, "Bramble of Iron"),
]


@dataclass
class CharacterCustomization:
    name: str = "Penitent Scribe"
    robe_index: int = 2
    armor_index: int = 1
    hat_index: int = 1
    cloak_index: int = 1
    weapon_index: int = 0
    enchant_index: int = 0
    ink_index: int = 0
    spell_index: int = 0

    @property
    def robe_id(self) -> str:
        return ROBE_ITEMS[self.robe_index % len(ROBE_ITEMS)][0]

    @property
    def robe_label(self) -> str:
        return ROBE_ITEMS[self.robe_index % len(ROBE_ITEMS)][1]

    @property
    def robe_file(self) -> Optional[str]:
        return ROBE_ITEMS[self.robe_index % len(ROBE_ITEMS)][2]

    @property
    def sleeve_color(self) -> tuple[int, int, int]:
        return ROBE_ITEMS[self.robe_index % len(ROBE_ITEMS)][3]

    @property
    def armor_id(self) -> str:
        return ARMOR_ITEMS[self.armor_index % len(ARMOR_ITEMS)][0]

    @property
    def armor_label(self) -> str:
        return ARMOR_ITEMS[self.armor_index % len(ARMOR_ITEMS)][1]

    @property
    def armor_file(self) -> Optional[str]:
        return ARMOR_ITEMS[self.armor_index % len(ARMOR_ITEMS)][2]

    @property
    def has_armor(self) -> bool:
        return self.armor_id != "none"

    @property
    def hat_id(self) -> str:
        return HAT_ITEMS[self.hat_index % len(HAT_ITEMS)][0]

    @property
    def hat_label(self) -> str:
        return HAT_ITEMS[self.hat_index % len(HAT_ITEMS)][1]

    @property
    def hat_file(self) -> Optional[str]:
        return HAT_ITEMS[self.hat_index % len(HAT_ITEMS)][2]

    @property
    def cloak_id(self) -> str:
        return CLOAK_ITEMS[self.cloak_index % len(CLOAK_ITEMS)][0]

    @property
    def cloak_label(self) -> str:
        return CLOAK_ITEMS[self.cloak_index % len(CLOAK_ITEMS)][1]

    @property
    def cloak_file(self) -> Optional[str]:
        return CLOAK_ITEMS[self.cloak_index % len(CLOAK_ITEMS)][2]

    @property
    def ink_label(self) -> str:
        return INK_COLORS[self.ink_index % len(INK_COLORS)][1]

    @property
    def ink_color(self) -> tuple[int, int, int]:
        return INK_COLORS[self.ink_index % len(INK_COLORS)][2]

    @property
    def weapon_type(self) -> WeaponType:
        return WeaponType(START_WEAPONS[self.weapon_index % len(START_WEAPONS)][0])

    @property
    def weapon_label(self) -> str:
        return START_WEAPONS[self.weapon_index % len(START_WEAPONS)][1]

    @property
    def weapon_file(self) -> str:
        return START_WEAPONS[self.weapon_index % len(START_WEAPONS)][2]

    @property
    def enchantment_type(self) -> EnchantmentType:
        return EnchantmentType(START_ENCHANTS[self.enchant_index % len(START_ENCHANTS)][0])

    @property
    def enchantment_label(self) -> str:
        return START_ENCHANTS[self.enchant_index % len(START_ENCHANTS)][1]

    @property
    def starting_spell(self) -> SpellId:
        return SpellId(START_SPELLS[self.spell_index % len(START_SPELLS)][0])

    @property
    def spell_label(self) -> str:
        return START_SPELLS[self.spell_index % len(START_SPELLS)][1]

    def strip_all(self) -> None:
        """Remove all clothing, armor, hat, and cloak to show the bare base character template."""
        self.robe_index = 0
        self.armor_index = 0
        self.hat_index = 0
        self.cloak_index = 0

    def cycle(self, field_name: str, delta: int = 1) -> None:
        limits = {
            "robe_index": len(ROBE_ITEMS),
            "armor_index": len(ARMOR_ITEMS),
            "hat_index": len(HAT_ITEMS),
            "cloak_index": len(CLOAK_ITEMS),
            "weapon_index": len(START_WEAPONS),
            "enchant_index": len(START_ENCHANTS),
            "ink_index": len(INK_COLORS),
            "spell_index": len(START_SPELLS),
        }
        if field_name in limits:
            cur = int(getattr(self, field_name))
            setattr(self, field_name, (cur + delta) % limits[field_name])

    def save(self, path: Path) -> None:
        try:
            path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        except OSError:
            pass

    @classmethod
    def load(cls, path: Path) -> "CharacterCustomization":
        if not path.is_file():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            valid = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
            return cls(**valid)
        except (OSError, ValueError, TypeError):
            return cls()


class PaperDollRenderer:
    """Composites base anatomical template + layered robes, armor, hats, cloaks, and weapons."""

    def __init__(self, doll_dir: Path | None = None) -> None:
        self.doll_dir = doll_dir or _DOLL_DIR
        self._cache: dict[str, pygame.Surface] = {}

    def _load(self, filename: str) -> Optional[pygame.Surface]:
        if filename in self._cache:
            return self._cache[filename]
        p = self.doll_dir / filename
        if not p.is_file():
            return None
        try:
            img = pygame.image.load(str(p))
            if pygame.display.get_surface() is not None:
                img = img.convert_alpha()
            self._cache[filename] = img
            return img
        except (pygame.error, OSError):
            return None

    def render_character(self, custom: CharacterCustomization) -> pygame.Surface:
        """Composite all equipped layers in exact z-order onto a 320x440 RGBA canvas."""
        canvas = pygame.Surface((320, 440), pygame.SRCALPHA)
        layers: list[Optional[str]] = [
            custom.cloak_file,     # 0. Back cloak / seraph wings
            "base_body.png",       # 1. Undressed anatomical base character template
            custom.robe_file,      # 2. Robe / vestments
            custom.armor_file,     # 3. Trench Crusade iron armor
            custom.hat_file,       # 4. Hat / helm
            custom.weapon_file,    # 5. Held weapon
        ]
        for fname in layers:
            if not fname:
                continue
            surf = self._load(fname)
            if surf is not None:
                canvas.blit(surf, (0, 0))
        return canvas


class CustomizationUI:
    """Interactive Gustave Dore paper-doll character customization screen."""

    ROWS: list[tuple[str, str]] = [
        ("robe_index", "Robes / Tunic"),
        ("armor_index", "Iron Armor"),
        ("hat_index", "Hat / Helm"),
        ("cloak_index", "Back / Cloak"),
        ("weapon_index", "Relic Blade"),
        ("enchant_index", "Enchantment"),
        ("ink_index", "Sigil Ink"),
        ("spell_index", "Starting Spell"),
    ]

    def __init__(self) -> None:
        self.selected_row: int = 0
        self.doll = PaperDollRenderer()
        self._font_title: pygame.font.Font | None = None
        self._font_med: pygame.font.Font | None = None
        self._font_small: pygame.font.Font | None = None

    def _ensure_fonts(self) -> None:
        if self._font_title is None:
            pygame.font.init()
            self._font_title = pygame.font.SysFont("georgia", 36, bold=True)
            self._font_med = pygame.font.SysFont("georgia", 20, bold=True)
            self._font_small = pygame.font.SysFont("georgia", 15)

    def handle_key(self, key: int, custom: CharacterCustomization) -> str:
        if key == pygame.K_x:
            custom.strip_all()
            return ""
        if key in (pygame.K_UP, pygame.K_w):
            self.selected_row = (self.selected_row - 1) % (len(self.ROWS) + 1)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.selected_row = (self.selected_row + 1) % (len(self.ROWS) + 1)
        elif key in (pygame.K_LEFT, pygame.K_a) and self.selected_row < len(self.ROWS):
            custom.cycle(self.ROWS[self.selected_row][0], -1)
        elif key in (pygame.K_RIGHT, pygame.K_d) and self.selected_row < len(self.ROWS):
            custom.cycle(self.ROWS[self.selected_row][0], 1)
        elif key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.selected_row == len(self.ROWS):
                return "enter_arena"
            custom.cycle(self.ROWS[self.selected_row][0], 1)
        elif key == pygame.K_ESCAPE:
            return "back"
        return ""

    def handle_click(self, pos: tuple[int, int], surface_size: tuple[int, int], custom: CharacterCustomization) -> str:
        w, h = surface_size
        panel_x = int(w * 0.48)
        panel_w = int(w * 0.45)
        start_y = 148
        row_h = 46
        mx, my = pos

        # Strip All button under preview pedestal
        strip_btn = pygame.Rect(int(w * 0.11), h - 102, int(w * 0.28), 38)
        if strip_btn.collidepoint(mx, my):
            custom.strip_all()
            return ""

        for idx, (field_name, _) in enumerate(self.ROWS):
            r = pygame.Rect(panel_x, start_y + idx * row_h, panel_w, row_h - 6)
            if r.collidepoint(mx, my):
                self.selected_row = idx
                delta = -1 if mx < r.centerx else 1
                custom.cycle(field_name, delta)
                return ""
        btn = pygame.Rect(panel_x, start_y + len(self.ROWS) * row_h + 14, panel_w, 52)
        if btn.collidepoint(mx, my):
            self.selected_row = len(self.ROWS)
            return "enter_arena"
        return ""

    def draw(
        self,
        surface: pygame.Surface,
        custom: CharacterCustomization,
        atlas: Any,
        time_s: float,
    ) -> None:
        self._ensure_fonts()
        w, h = surface.get_size()

        plate = atlas.get_zone_plate("nave_of_ash") if atlas is not None else None
        if plate is not None:
            surface.blit(pygame.transform.smoothscale(plate, (w, h)), (0, 0))
            veil = pygame.Surface((w, h), pygame.SRCALPHA)
            veil.fill((*PALETTE["ink_void"], 180))
            surface.blit(veil, (0, 0))
        else:
            surface.fill(PALETTE["ink_void"])

        assert self._font_title and self._font_med and self._font_small
        title = self._font_title.render("ATELIER OF THE PILGRIM — PAPER DOLL", True, PALETTE["parchment"])
        sub = self._font_small.render(
            "Equip Robes, Iron Armor, Hats, Cloaks & Blades directly onto your base pilgrim template",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(title, (w // 2 - title.get_width() // 2, 34))
        surface.blit(sub, (w // 2 - sub.get_width() // 2, 80))
        pygame.draw.line(surface, PALETTE["solar_gold"], (w // 2 - 310, 108), (w // 2 + 310, 108), 2)

        # Left Paper-Doll Preview Pedestal
        prev_rect = pygame.Rect(int(w * 0.06), 132, int(w * 0.38), h - 190)
        pygame.draw.rect(surface, (18, 16, 20), prev_rect)
        pygame.draw.rect(surface, PALETTE["parchment"], prev_rect, 2)
        pygame.draw.rect(surface, PALETTE["solar_gold"], prev_rect.inflate(-10, -10), 1)

        cx, cy = prev_rect.centerx, prev_rect.centery - 10
        ink_col = custom.ink_color

        # Subtle arcane pedestal glow behind paper doll
        for r_glow, a_glow in ((155, 22), (115, 34), (75, 48)):
            gs = pygame.Surface((r_glow * 2, r_glow * 2), pygame.SRCALPHA)
            pygame.draw.circle(gs, (*ink_col, a_glow), (r_glow, r_glow), r_glow)
            surface.blit(gs, (cx - r_glow, cy - r_glow))

        # Composite real layered paper doll
        doll_surf = self.doll.render_character(custom)
        bob = int(math.sin(time_s * 2.4) * 3)
        scaled_doll = pygame.transform.smoothscale(doll_surf, (320, 440))
        surface.blit(scaled_doll, scaled_doll.get_rect(center=(cx, cy + bob)))

        # Strip All (Base Template) button
        strip_btn = pygame.Rect(int(w * 0.11), h - 102, int(w * 0.28), 38)
        pygame.draw.rect(surface, (36, 26, 28), strip_btn)
        pygame.draw.rect(surface, PALETTE["abyss_crimson"], strip_btn, 1)
        st_txt = self._font_small.render("STRIP TO BASE TEMPLATE  [X]", True, PALETTE["parchment"])
        surface.blit(st_txt, (strip_btn.centerx - st_txt.get_width() // 2, strip_btn.centery - st_txt.get_height() // 2))

        # Right Layered Equipment Panel
        panel_x = int(w * 0.48)
        panel_w = int(w * 0.45)
        start_y = 148
        row_h = 46
        values = [
            custom.robe_label,
            custom.armor_label,
            custom.hat_label,
            custom.cloak_label,
            custom.weapon_label,
            custom.enchantment_label,
            custom.ink_label,
            custom.spell_label,
        ]
        for idx, (_, label) in enumerate(self.ROWS):
            r = pygame.Rect(panel_x, start_y + idx * row_h, panel_w, row_h - 6)
            sel = idx == self.selected_row
            pygame.draw.rect(surface, (44, 38, 46) if sel else (24, 21, 26), r)
            pygame.draw.rect(surface, PALETTE["solar_gold"] if sel else PALETTE["slate_etch"], r, 2 if sel else 1)

            k_surf = self._font_med.render(label, True, PALETTE["vellum"] if sel else PALETTE["ash_light"])
            v_col = ink_col if idx == 6 else PALETTE["parchment"]
            v_surf = self._font_med.render(f"<  {values[idx]}  >", True, v_col)
            surface.blit(k_surf, (r.left + 14, r.centery - k_surf.get_height() // 2))
            surface.blit(v_surf, (r.right - v_surf.get_width() - 14, r.centery - v_surf.get_height() // 2))

        # Enter Arena Button
        btn = pygame.Rect(panel_x, start_y + len(self.ROWS) * row_h + 14, panel_w, 52)
        sel_btn = self.selected_row == len(self.ROWS)
        pygame.draw.rect(surface, (66, 48, 28) if sel_btn else (34, 28, 24), btn)
        pygame.draw.rect(surface, PALETTE["solar_gold"], btn, 3 if sel_btn else 2)
        b_txt = self._font_med.render("ENTER THE MAGE ARENA  [ENTER]", True, PALETTE["solar_white"])
        surface.blit(b_txt, (btn.centerx - b_txt.get_width() // 2, btn.centery - b_txt.get_height() // 2))

        hint = self._font_small.render(
            "Up/Down: Slot  |  Left/Right or Click: Equip Item  |  X: Strip to Base  |  Enter: Play",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 32))

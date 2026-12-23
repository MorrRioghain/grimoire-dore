"""Mage Arena-style pilgrim character customization & live preview UI."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
from pathlib import Path
from typing import Any
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType


HAT_STYLES: list[tuple[str, str]] = [
    ("witch_mitre", "Witch-Mitre Brim"),
    ("iron_capirote", "Iron Capirote"),
    ("thorncrown", "Thorncrown Cowl"),
    ("solar_hood", "Solar Monstrance"),
]

ROBE_PALETTES: list[tuple[str, str, tuple[int, int, int], tuple[int, int, int]]] = [
    ("ashen", "Ashen Parchment", (196, 184, 162), (76, 70, 66)),
    ("inquisitor", "Soot Inquisitor", (128, 122, 126), (34, 30, 36)),
    ("ossuary", "Blood Ossuary", (184, 96, 102), (96, 28, 38)),
    ("anchorite", "Gilded Anchorite", (218, 186, 114), (118, 86, 38)),
    ("abyssal", "Abyssal Indigo", (134, 144, 198), (48, 44, 96)),
]

INK_COLORS: list[tuple[str, str, tuple[int, int, int]]] = [
    ("silver", "Vellum Silver", PALETTE["glyph_silver"]),
    ("solar", "Solar Gold", PALETTE["solar_gold"]),
    ("crimson", "Abyss Crimson", PALETTE["abyss_crimson"]),
    ("ember", "Ember Orange", PALETTE["ember_orange"]),
    ("violet", "Void Violet", (164, 96, 196)),
]

START_WEAPONS: list[tuple[str, str]] = [
    (WeaponType.DAGGER.value, "Engraver's Dagger"),
    (WeaponType.GREATSWORD.value, "Cathedral Greatsword"),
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
    hat_index: int = 0
    robe_index: int = 0
    ink_index: int = 0
    weapon_index: int = 0
    enchant_index: int = 0
    spell_index: int = 0

    @property
    def hat_id(self) -> str:
        return HAT_STYLES[self.hat_index % len(HAT_STYLES)][0]

    @property
    def hat_label(self) -> str:
        return HAT_STYLES[self.hat_index % len(HAT_STYLES)][1]

    @property
    def robe_label(self) -> str:
        return ROBE_PALETTES[self.robe_index % len(ROBE_PALETTES)][1]

    @property
    def robe_tint(self) -> tuple[int, int, int]:
        return ROBE_PALETTES[self.robe_index % len(ROBE_PALETTES)][2]

    @property
    def sleeve_color(self) -> tuple[int, int, int]:
        return ROBE_PALETTES[self.robe_index % len(ROBE_PALETTES)][3]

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

    def cycle(self, field_name: str, delta: int = 1) -> None:
        limits = {
            "hat_index": len(HAT_STYLES),
            "robe_index": len(ROBE_PALETTES),
            "ink_index": len(INK_COLORS),
            "weapon_index": len(START_WEAPONS),
            "enchant_index": len(START_ENCHANTS),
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


class CustomizationUI:
    """Interactive Gustave Dore character customization screen with live preview."""

    ROWS: list[tuple[str, str]] = [
        ("hat_index", "Headgear"),
        ("robe_index", "Vestments"),
        ("ink_index", "Sigil Ink"),
        ("weapon_index", "Relic Blade"),
        ("enchant_index", "Enchantment"),
        ("spell_index", "Starting Spell"),
    ]

    def __init__(self) -> None:
        self.selected_row: int = 0
        self._font_title: pygame.font.Font | None = None
        self._font_med: pygame.font.Font | None = None
        self._font_small: pygame.font.Font | None = None

    def _ensure_fonts(self) -> None:
        if self._font_title is None:
            pygame.font.init()
            self._font_title = pygame.font.SysFont("georgia", 38, bold=True)
            self._font_med = pygame.font.SysFont("georgia", 22, bold=True)
            self._font_small = pygame.font.SysFont("georgia", 16)

    def handle_key(self, key: int, custom: CharacterCustomization) -> str:
        """Process navigation keys; returns 'enter_arena', 'back', or ''."""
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
        panel_x = int(w * 0.50)
        panel_w = int(w * 0.43)
        start_y = 178
        row_h = 54
        mx, my = pos
        for idx, (field_name, _) in enumerate(self.ROWS):
            r = pygame.Rect(panel_x, start_y + idx * row_h, panel_w, row_h - 8)
            if r.collidepoint(mx, my):
                self.selected_row = idx
                delta = -1 if mx < r.centerx else 1
                custom.cycle(field_name, delta)
                return ""
        btn = pygame.Rect(panel_x, start_y + len(self.ROWS) * row_h + 18, panel_w, 56)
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

        # Backdrop: Gustave Dore cathedral plate darkened for crisp UI contrast
        plate = atlas.get_zone_plate("nave_of_ash") if atlas is not None else None
        if plate is not None:
            bg = pygame.transform.smoothscale(plate, (w, h))
            surface.blit(bg, (0, 0))
            veil = pygame.Surface((w, h), pygame.SRCALPHA)
            veil.fill((*PALETTE["ink_void"], 175))
            surface.blit(veil, (0, 0))
        else:
            surface.fill(PALETTE["ink_void"])

        # Header
        assert self._font_title and self._font_med and self._font_small
        title = self._font_title.render("ATELIER OF THE PILGRIM", True, PALETTE["parchment"])
        sub = self._font_small.render(
            "Customize your Trench-Mage before entering the 3D Cathedral Arena",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(title, (w // 2 - title.get_width() // 2, 42))
        surface.blit(sub, (w // 2 - sub.get_width() // 2, 92))
        pygame.draw.line(surface, PALETTE["solar_gold"], (w // 2 - 280, 122), (w // 2 + 280, 122), 2)

        # Left Preview Pedestal
        prev_rect = pygame.Rect(int(w * 0.07), 152, int(w * 0.37), h - 220)
        pygame.draw.rect(surface, (18, 16, 20), prev_rect)
        pygame.draw.rect(surface, PALETTE["parchment"], prev_rect, 2)
        pygame.draw.rect(surface, PALETTE["solar_gold"], prev_rect.inflate(-10, -10), 1)

        cx, cy = prev_rect.centerx, prev_rect.centery + 20
        # Rotating engraved sigil circle behind character in chosen ink color
        ink_col = custom.ink_color
        pygame.draw.circle(surface, ink_col, (cx, cy - 10), 135, 2)
        pygame.draw.circle(surface, PALETTE["slate_etch"], (cx, cy - 10), 112, 1)
        for i in range(8):
            ang = time_s * 0.55 + i * (math.tau / 8.0)
            p1 = (int(cx + math.cos(ang) * 112), int(cy - 10 + math.sin(ang) * 112))
            p2 = (int(cx + math.cos(ang) * 145), int(cy - 10 + math.sin(ang) * 145))
            pygame.draw.line(surface, ink_col, p1, p2, 1)

        # Render tinted Pilgrim-Mage preview sprite
        base_spr = atlas.get_sprite("player_mage", 1) if atlas is not None else None
        if base_spr is not None:
            scale_h = 310
            aspect = base_spr.get_width() / max(1, base_spr.get_height())
            big = pygame.transform.smoothscale(base_spr, (int(scale_h * aspect), scale_h))
            tinted = big.copy()
            r, g, b = custom.robe_tint
            tinted.fill((r, g, b, 255), special_flags=pygame.BLEND_RGBA_MULT)
            bob = int(math.sin(time_s * 2.4) * 5)
            dest = tinted.get_rect(center=(cx, cy + 12 + bob))
            surface.blit(tinted, dest)

            # Hat crest overlay depending on selected headgear
            crest_y = dest.top + 38
            if custom.hat_id == "solar_hood":
                pygame.draw.circle(surface, PALETTE["solar_gold"], (cx + 4, crest_y), 46, 2)
                for i in range(12):
                    a = i * (math.tau / 12.0) + time_s * 0.4
                    pygame.draw.line(
                        surface,
                        PALETTE["solar_gold"],
                        (int(cx + 4 + math.cos(a) * 46), int(crest_y + math.sin(a) * 46)),
                        (int(cx + 4 + math.cos(a) * 62), int(crest_y + math.sin(a) * 62)),
                        2,
                    )
            elif custom.hat_id == "thorncrown":
                for dx in (-26, -12, 0, 12, 26):
                    pygame.draw.line(surface, PALETTE["abyss_crimson"], (cx + dx, crest_y + 16), (cx + dx, crest_y - 10), 2)
                pygame.draw.arc(surface, PALETTE["parchment"], (cx - 34, crest_y, 68, 22), 0.1, 3.0, 2)
            elif custom.hat_id == "iron_capirote":
                pts = [(cx - 22, crest_y + 24), (cx + 22, crest_y + 24), (cx + 2, crest_y - 64)]
                pygame.draw.polygon(surface, PALETTE["charcoal"], pts)
                pygame.draw.polygon(surface, PALETTE["parchment"], pts, 2)

            # Glowing eye in chosen ink color
            pygame.draw.circle(surface, ink_col, (cx + 20, dest.top + 80), 4)

        lbl = self._font_med.render(custom.name, True, PALETTE["vellum"])
        surface.blit(lbl, (cx - lbl.get_width() // 2, prev_rect.bottom - 44))

        # Right Options Panel
        panel_x = int(w * 0.50)
        panel_w = int(w * 0.43)
        start_y = 178
        row_h = 54
        values = [
            custom.hat_label,
            custom.robe_label,
            custom.ink_label,
            custom.weapon_label,
            custom.enchantment_label,
            custom.spell_label,
        ]
        for idx, (_, label) in enumerate(self.ROWS):
            r = pygame.Rect(panel_x, start_y + idx * row_h, panel_w, row_h - 8)
            sel = idx == self.selected_row
            bg_c = (44, 38, 46) if sel else (24, 21, 26)
            border_c = PALETTE["solar_gold"] if sel else PALETTE["slate_etch"]
            pygame.draw.rect(surface, bg_c, r)
            pygame.draw.rect(surface, border_c, r, 2 if sel else 1)

            k_surf = self._font_med.render(label, True, PALETTE["ash_light"] if not sel else PALETTE["vellum"])
            v_surf = self._font_med.render(f"<  {values[idx]}  >", True, ink_col if idx == 2 else PALETTE["parchment"])
            surface.blit(k_surf, (r.left + 16, r.centery - k_surf.get_height() // 2))
            surface.blit(v_surf, (r.right - v_surf.get_width() - 16, r.centery - v_surf.get_height() // 2))

        # Enter Arena Button
        btn = pygame.Rect(panel_x, start_y + len(self.ROWS) * row_h + 18, panel_w, 56)
        sel_btn = self.selected_row == len(self.ROWS)
        pygame.draw.rect(surface, (66, 48, 28) if sel_btn else (34, 28, 24), btn)
        pygame.draw.rect(surface, PALETTE["solar_gold"], btn, 3 if sel_btn else 2)
        b_txt = self._font_med.render("ENTER THE MAGE ARENA  [ENTER]", True, PALETTE["solar_white"])
        surface.blit(b_txt, (btn.centerx - b_txt.get_width() // 2, btn.centery - b_txt.get_height() // 2))

        hint = self._font_small.render(
            "Up/Down: Select   |   Left/Right or Click: Cycle   |   Enter: Play   |   Esc: Return",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 38))

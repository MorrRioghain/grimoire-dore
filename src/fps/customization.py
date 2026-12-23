"""Dead Cells-style full character skins with unique animations, particle auras, and effects."""

from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from functools import lru_cache
import json
import math
from pathlib import Path
import random
from typing import Any
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType


@dataclass(frozen=True)
class CharacterSkin:
    id: str
    name: str
    title: str
    sprite_key: str
    accent_color: tuple[int, int, int]
    secondary_color: tuple[int, int, int]
    particle_kind: str  # "ink_ash", "embers", "feathers", "runes", "solar", "abyss"
    anim_style: str     # "stride", "heavy", "hover", "float", "monolith", "eldritch"
    effect_desc: str
    lore: str


SKIN_CATALOG: list[CharacterSkin] = [
    CharacterSkin(
        id="occult_pilgrim",
        name="Occult Pilgrim",
        title="Apprentice of the Pointed Brim",
        sprite_key="hero_occult_pilgrim",
        accent_color=PALETTE["glyph_silver"],
        secondary_color=PALETTE["parchment"],
        particle_kind="ink_ash",
        anim_style="stride",
        effect_desc="Silver ink-ash trail & Witch Hat glyph-ring bursts",
        lore="Shrouded cathedral pilgrim armed with an iron-rimmed hat, censer, and relic dagger.",
    ),
    CharacterSkin(
        id="astral_archmage",
        name="Astral Archmage",
        title="Keeper of the Celestial Armillary",
        sprite_key="hero_astral_archmage",
        accent_color=(158, 214, 246),
        secondary_color=PALETTE["solar_white"],
        particle_kind="solar",
        anim_style="float",
        effect_desc="Orbiting starlight constellations & luminous celestial dash flares",
        lore="Veiled stargazer draped in a constellation cloak, channeling an armillary staff.",
    ),
    CharacterSkin(
        id="plague_alchemist",
        name="Plague-Mask Alchemist",
        title="Apothecary of the Ash Nave",
        sprite_key="hero_plague_alchemist",
        accent_color=(212, 198, 108),
        secondary_color=(128, 178, 134),
        particle_kind="embers",
        anim_style="heavy",
        effect_desc="Rising alchemical lantern-smoke & gilded verdigris fume trails",
        lore="Beak-masked scholar carrying smoking brass lanterns and bandoliers of arcane phials.",
    ),
    CharacterSkin(
        id="abyssal_warlock",
        name="Abyssal Warlock",
        title="Oathbreaker of the Chained Grimoire",
        sprite_key="hero_abyssal_warlock",
        accent_color=(214, 52, 68),
        secondary_color=PALETTE["abyss_crimson"],
        particle_kind="abyss",
        anim_style="eldritch",
        effect_desc="Crackling crimson rune-shards & cursed shadow-ink dash bursts",
        lore="Horn-crowned sorcerer weaving forbidden crimson sigils from a chained tome.",
    ),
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


DYES = (("Original",None),("Jade",(98,242,183)),("Glacier",(119,202,255)),
        ("Bloodrose",(255,97,118)),("Amethyst",(203,142,255)),("Amber",(255,189,75)))
LAYER = {
    "robe": ("", "pilgrim_cassock","inquisitor_trench","ossuary_shroud","anchorite_mantle"),
    "hat": ("","thorncrown","iron_capirote","solar_monstrance","witch_mitre"),
    "armor": ("","barbed_pauldrons","ribbed_cuirass","reliquary_harness"),
    "back": ("","seraph_wings","tattered_cloak"),
}

@lru_cache(32)
def layer_image(key):
    return pygame.image.load(str(Path(__file__).resolve().parents[2]/"assets"/"doll"/(key+".png")))

@dataclass
class CharacterCustomization:
    robe: int = 0
    hat: int = 0
    armor: int = 0
    back: int = 0
    dye: int = 0

    def preview(self,atlas):
        tint = DYES[self.dye][1]
        if not any(getattr(self,k) for k in LAYER):
            art = atlas.get_sprite(self.skin.sprite_key,1)
            if art is None or not tint:
                return art
            art = art.copy()
            art.fill(tint,special_flags=pygame.BLEND_RGB_MULT)
            return art
        art = pygame.Surface((320,440),pygame.SRCALPHA)
        for key in ("back","base","robe","armor","hat","weapon"):
            if key in LAYER:
                part = LAYER[key][getattr(self,key)]
                if not part:
                    continue
            else:
                part = "body" if key=="base" else self.weapon_type.value
            layer = layer_image(key+"_"+part).copy()
            if key in ("robe","back","hat","armor"):
                layer.fill(self.ink_color,special_flags=pygame.BLEND_RGB_MULT)
            art.blit(layer,(0,0))
        return art

    skin_index: int = 0
    weapon_index: int = 0
    enchant_index: int = 0
    spell_index: int = 0

    @property
    def skin(self) -> CharacterSkin:
        skin = SKIN_CATALOG[self.skin_index % len(SKIN_CATALOG)]
        return replace(skin,accent_color=DYES[self.dye][1]) if self.dye else skin

    @property
    def name(self) -> str:
        return self.skin.name

    @property
    def hat_label(self) -> str:
        return self.skin.title

    @property
    def ink_color(self) -> tuple[int, int, int]:
        return self.skin.accent_color

    @property
    def sleeve_color(self) -> tuple[int, int, int]:
        return PALETTE["charcoal"]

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
            **{k:len(v) for k,v in LAYER.items()}, "dye":len(DYES),
            "skin_index": len(SKIN_CATALOG),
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


def _regalia(surface, skin, cx, cy, time_s, front):
    """Layer orbiting accessories on either side of the mage's silhouette."""
    brass = (188, 143, 76)
    dark = (21, 16, 26)
    glow = skin.accent_color
    if not front:
        for radius in (147, 152, 176):
            pygame.draw.circle(surface, (89, 69, 49), (cx, cy), radius, 1)
        for i in range(48):
            a = math.tau*i/48 + time_s*.045
            v = pygame.Vector2(math.cos(a), math.sin(a))
            origin = pygame.Vector2(cx,cy)
            pygame.draw.line(surface, brass, origin+v*154, origin+v*(174 if i%4==0 else 160))
    for i in range(3):
        a = math.tau*i/3 + time_s*.64
        if (math.sin(a)>0) != front:
            continue
        x = round(cx+168*math.cos(a))
        y = round(cy+42+55*math.sin(a)+18*math.cos(a))
        r = round(10+2*math.sin(a))
        if skin.id == "astral_archmage":
            pygame.draw.circle(surface, dark, (x,y), r)
            pygame.draw.circle(surface, glow, (x,y), r, 1)
            pygame.draw.ellipse(surface, brass, (x-r-6,y-4,2*r+12,8), 2)
            pygame.draw.circle(surface, PALETTE["solar_white"], (x-3,y-3), 3)
        elif skin.id == "plague_alchemist":
            pygame.draw.rect(surface, brass, (x-4,y-r-6,8,9))
            pygame.draw.circle(surface, dark, (x,y), r)
            pygame.draw.circle(surface, skin.secondary_color, (x,y+2), r-3)
            pygame.draw.circle(surface, brass, (x,y), r, 2)
            pygame.draw.circle(surface, PALETTE["solar_white"], (x-4,y-3), 2)
        else:
            # Silver nibs or suspended, blood-red reliquaries.
            if skin.id == "abyssal_warlock":
                for j in range(5):
                    pygame.draw.ellipse(surface, brass, (x-2,y-r*2-6*j,5,8), 1)
            shape = [(x,y-2*r),(x+r,y-r//3),(x,y+2*r),(x-r,y-r//3)]
            pygame.draw.polygon(surface,dark,shape)
            pygame.draw.polygon(surface,brass,shape,2)
            pygame.draw.line(surface,glow,(x,y-r),(x,y+r),3)
            pygame.draw.circle(surface,glow,(x,y-3),4)


class CustomizationUI:
    """Dead Cells-inspired Outfit & Skin Selector with live animated skin auras and effects."""

    ROWS: list[tuple[str, str]] = [
        ("skin_index", "Character Skin"),
        ("weapon_index", "Relic Blade"),
        ("enchant_index", "Enchantment"),
        ("spell_index", "Starting Spell"),
        ("robe","Robe"),("hat","Headpiece"),("armor","Armor"),("back","Back"),("dye","Ink & dye"),
    ]

    def __init__(self) -> None:
        self.selected_row: int = 0
        self._font_title: pygame.font.Font | None = None
        self._font_lg: pygame.font.Font | None = None
        self._font_med: pygame.font.Font | None = None
        self._font_small: pygame.font.Font | None = None
        self._particles: list[dict[str, float]] = []
        self._rng = random.Random(77)

    def _ensure_fonts(self) -> None:
        if self._font_title is None:
            pygame.font.init()
            self._font_title = pygame.font.SysFont("georgia", 38, bold=True)
            self._font_lg = pygame.font.SysFont("georgia", 26, bold=True)
            self._font_med = pygame.font.SysFont("georgia", 20, bold=True)
            self._font_small = pygame.font.SysFont("georgia", 15)

    def handle_key(self, key: int, custom: CharacterCustomization) -> str:
        if key in (pygame.K_UP, pygame.K_w):
            self.selected_row = (self.selected_row - 1) % (len(self.ROWS) + 1)
        elif key in (pygame.K_DOWN, pygame.K_s):
            self.selected_row = (self.selected_row + 1) % (len(self.ROWS) + 1)
        elif key in (pygame.K_LEFT, pygame.K_a) and self.selected_row < len(self.ROWS):
            custom.cycle(self.ROWS[self.selected_row][0], -1)
            self._particles.clear()
        elif key in (pygame.K_RIGHT, pygame.K_d) and self.selected_row < len(self.ROWS):
            custom.cycle(self.ROWS[self.selected_row][0], 1)
            self._particles.clear()
        elif key == pygame.K_RETURN:
            return "enter_arena"
        elif key == pygame.K_SPACE:
            if self.selected_row == len(self.ROWS):
                return "enter_arena"
            custom.cycle(self.ROWS[self.selected_row][0], 1)
            self._particles.clear()
        elif key == pygame.K_ESCAPE:
            return "back"
        return ""

    def handle_click(self, pos: tuple[int, int], surface_size: tuple[int, int], custom: CharacterCustomization) -> str:
        w, h = surface_size
        panel_x = int(w * 0.49)
        panel_w = int(w * 0.45)
        start_y = 228
        row_h = 38
        mx, my = pos
        for idx, (field_name, _) in enumerate(self.ROWS):
            r = pygame.Rect(panel_x, start_y + idx * row_h, panel_w, row_h - 4)
            if r.collidepoint(mx, my):
                self.selected_row = idx
                delta = -1 if mx < r.centerx else 1
                custom.cycle(field_name, delta)
                self._particles.clear()
                return ""
        btn = pygame.Rect(panel_x, start_y + len(self.ROWS) * row_h + 22, panel_w, 58)
        if btn.collidepoint(mx, my):
            self.selected_row = len(self.ROWS)
            return "enter_arena"
        return ""

    def _update_and_draw_skin_aura(
        self,
        surface: pygame.Surface,
        skin: CharacterSkin,
        cx: int,
        cy: int,
        time_s: float,
    ) -> None:
        # Spawn skin-specific Dead Cells style ambient particles
        while len(self._particles) < 26:
            ang = self._rng.uniform(0, math.tau)
            rad = self._rng.uniform(30, 130)
            vy = -self._rng.uniform(22, 65) if skin.particle_kind in ("embers", "solar", "runes") else self._rng.uniform(12, 42)
            vx = self._rng.uniform(-24, 24)
            self._particles.append({
                "x": cx + math.cos(ang) * rad,
                "y": cy + math.sin(ang) * rad * 0.9,
                "vx": vx,
                "vy": vy,
                "life": self._rng.uniform(0.4, 1.4),
                "max_life": 1.4,
                "size": self._rng.uniform(2.5, 6.5),
            })

        dt = 1.0 / 60.0
        alive: list[dict[str, float]] = []
        for p in self._particles:
            p["life"] -= dt
            if p["life"] <= 0.0:
                continue
            p["x"] += p["vx"] * dt + math.sin(time_s * 3.0 + p["y"] * 0.05) * 0.4
            p["y"] += p["vy"] * dt
            alive.append(p)

            frac = max(0.0, min(1.0, p["life"] / p["max_life"]))
            px, py = int(p["x"]), int(p["y"])
            sz = max(2, int(p["size"] * frac))
            col = skin.accent_color if frac > 0.45 else skin.secondary_color

            if skin.particle_kind == "feathers":
                pygame.draw.ellipse(surface, col, (px - sz * 2, py - sz // 2, sz * 4, max(2, sz)))
            elif skin.particle_kind == "runes":
                pygame.draw.rect(surface, col, (px - sz, py - sz, sz * 2, sz * 2), 1)
            elif skin.particle_kind == "solar":
                pygame.draw.line(surface, col, (px - sz * 2, py), (px + sz * 2, py), 1)
                pygame.draw.line(surface, col, (px, py - sz * 2), (px, py + sz * 2), 1)
                pygame.draw.circle(surface, PALETTE["solar_white"], (px, py), max(1, sz // 2))
            elif skin.particle_kind == "abyss":
                pygame.draw.polygon(surface, col, [(px, py - sz * 2), (px + sz, py), (px, py + sz * 2), (px - sz, py)])
            else:
                pygame.draw.circle(surface, col, (px, py), sz)
        self._particles = alive

    def draw(
        self,
        surface: pygame.Surface,
        custom: CharacterCustomization,
        atlas: Any,
        time_s: float,
    ) -> None:
        self._ensure_fonts()
        w, h = surface.get_size()
        skin = custom.skin

        # Backdrop: Gustave Dore Gothic cathedral engraving plate
        plate = atlas.get_zone_plate("nave_of_ash") if atlas is not None else None
        if plate is not None:
            surface.blit(pygame.transform.smoothscale(plate, (w, h)), (0, 0))
            veil = pygame.Surface((w, h), pygame.SRCALPHA)
            veil.fill((*PALETTE["ink_void"], 178))
            surface.blit(veil, (0, 0))
        else:
            surface.fill(PALETTE["ink_void"])

        assert self._font_title and self._font_lg and self._font_med and self._font_small
        title = self._font_title.render("WARDROBE OF THE CATHEDRAL", True, PALETTE["parchment"])
        sub = self._font_small.render(
            "Select a Character Skin — each carries unique animations, particle auras, and arcane trails",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(title, (w // 2 - title.get_width() // 2, 34))
        surface.blit(sub, (w // 2 - sub.get_width() // 2, 82))
        pygame.draw.line(surface, skin.accent_color, (w // 2 - 300, 112), (w // 2 + 300, 112), 2)

        # Left Showcase Pedestal
        prev_rect = pygame.Rect(int(w * 0.06), 136, int(w * 0.39), h - 196)
        pygame.draw.rect(surface, (16, 14, 18), prev_rect)
        pygame.draw.rect(surface, PALETTE["parchment"], prev_rect, 2)
        pygame.draw.rect(surface, skin.accent_color, prev_rect.inflate(-10, -10), 1)

        cx, cy = prev_rect.centerx, prev_rect.centery - 18

        # Radial aura glow in the skin's signature color
        for r_g, a_g in ((170, 22), (125, 36), (80, 52)):
            gs = pygame.Surface((r_g * 2, r_g * 2), pygame.SRCALPHA)
            pygame.draw.circle(gs, (*skin.accent_color, a_g), (r_g, r_g), r_g)
            surface.blit(gs, (cx - r_g, cy - r_g))

        _regalia(surface, skin, cx, cy-12, time_s, False)
        # Live animated skin particles behind character
        self._update_and_draw_skin_aura(surface, skin, cx, cy, time_s)

        # Render full, cohesive Gustave Dore x Trench Crusade skin sprite with skin-specific animation!
        spr = custom.preview(atlas) if atlas is not None else None
        if spr is not None:
            # Ground shadow
            pygame.draw.ellipse(surface, PALETTE["ink_void"], (cx - 84, prev_rect.bottom - 108, 168, 22))
            # Skin-specific idle animation (stride sway, heavy breathing, floating hover, eldritch pulse)
            if skin.anim_style in ("hover", "float"):
                bob = int(math.sin(time_s * 3.4) * 12)
                sx_scale = 1.0 + math.sin(time_s * 2.2) * 0.025
                sy_scale = 1.0 - math.sin(time_s * 2.2) * 0.025
                tilt = math.sin(time_s * 2.0) * 3.5
            elif skin.anim_style == "eldritch":
                bob = int(math.sin(time_s * 4.2) * 5)
                sx_scale = 1.0 + math.sin(time_s * 5.0) * 0.04
                sy_scale = 1.0 + math.cos(time_s * 5.0) * 0.04
                tilt = math.sin(time_s * 3.0) * 2.5
            else:
                bob = int(math.sin(time_s * 2.6) * 4)
                sx_scale = 1.0 - math.sin(time_s * 2.6) * 0.015
                sy_scale = 1.0 + math.sin(time_s * 2.6) * 0.03
                tilt = math.sin(time_s * 1.6) * 1.5

            max_h = 330
            max_w = prev_rect.width - 56
            base_scale = min(max_w / max(1, spr.get_width()), max_h / max(1, spr.get_height()))
            tw = max(24, int(spr.get_width() * base_scale * sx_scale))
            th = max(24, int(spr.get_height() * base_scale * sy_scale))
            anim_spr = pygame.transform.smoothscale(spr, (tw, th))
            if abs(tilt) > 0.5:
                anim_spr = pygame.transform.rotate(anim_spr, tilt)
            dest = anim_spr.get_rect(midbottom=(cx, prev_rect.bottom - 94 + bob))
            surface.blit(anim_spr, dest)

        _regalia(surface, skin, cx, cy-12, time_s, True)
        # Skin Name & Title plate inside showcase
        name_s = self._font_lg.render(skin.name.upper(), True, PALETTE["vellum"])
        title_s = self._font_small.render(skin.title, True, skin.accent_color)
        surface.blit(name_s, (cx - name_s.get_width() // 2, prev_rect.bottom - 76))
        surface.blit(title_s, (cx - title_s.get_width() // 2, prev_rect.bottom - 42))

        # Right Skin Info + Loadout Panel
        panel_x = int(w * 0.49)
        panel_w = int(w * 0.45)

        # Skin Lore & Effect Card
        info_r = pygame.Rect(panel_x, 136, panel_w, 76)
        pygame.draw.rect(surface, (22, 19, 24), info_r)
        pygame.draw.rect(surface, skin.accent_color, info_r, 1)
        eff_s = self._font_small.render(f"Skin Effect: {skin.effect_desc}", True, skin.accent_color)
        lore_s = self._font_small.render(skin.lore, True, PALETTE["parchment"])
        for line, offset in ((eff_s, 14), (lore_s, 42)):
            if line.get_width() > info_r.width - 28:
                line = pygame.transform.smoothscale(line, (info_r.width - 28, line.get_height()))
            surface.blit(line, (info_r.left + 14, info_r.top + offset))

        start_y = 228
        row_h = 38
        values = [
            f"{skin.name}  ({(custom.skin_index % len(SKIN_CATALOG)) + 1}/{len(SKIN_CATALOG)})",
            custom.weapon_label,
            custom.enchantment_label,
            custom.spell_label,
            *[v[getattr(custom,k)].replace("_"," ").title() or "Default" for k,v in LAYER.items()],
            DYES[custom.dye][0],
        ]
        for idx, (_, label) in enumerate(self.ROWS):
            r = pygame.Rect(panel_x, start_y + idx * row_h, panel_w, row_h - 4)
            sel = idx == self.selected_row
            pygame.draw.rect(surface, (44, 38, 46) if sel else (24, 21, 26), r)
            pygame.draw.rect(surface, skin.accent_color if sel else PALETTE["slate_etch"], r, 2 if sel else 1)

            k_surf = self._font_med.render(label, True, PALETTE["vellum"] if sel else PALETTE["ash_light"])
            v_surf = self._font_med.render(f"<  {values[idx]}  >", True, skin.accent_color if idx == 0 else PALETTE["parchment"])
            surface.blit(k_surf, (r.left + 16, r.centery - k_surf.get_height() // 2))
            surface.blit(v_surf, (r.right - v_surf.get_width() - 16, r.centery - v_surf.get_height() // 2))

        # Enter Arena Button
        btn = pygame.Rect(panel_x, start_y + len(self.ROWS) * row_h + 22, panel_w, 58)
        sel_btn = self.selected_row == len(self.ROWS)
        pygame.draw.rect(surface, (66, 48, 28) if sel_btn else (34, 28, 24), btn)
        pygame.draw.rect(surface, PALETTE["solar_gold"], btn, 3 if sel_btn else 2)
        b_txt = self._font_med.render("ENTER THE MAGE ARENA  [ENTER]", True, PALETTE["solar_white"])
        surface.blit(b_txt, (btn.centerx - b_txt.get_width() // 2, btn.centery - b_txt.get_height() // 2))

        hint = self._font_small.render(
            "Up/Down: Select   |   Left/Right or Click: Switch Skin / Loadout   |   Enter: Play   |   Esc: Return",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(hint, (w // 2 - hint.get_width() // 2, h - 34))

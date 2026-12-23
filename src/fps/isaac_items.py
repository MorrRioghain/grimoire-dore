"""Binding of Isaac-inspired passive relics & stackable spell/tear synergy system."""

from __future__ import annotations

from dataclasses import dataclass
from src.config import PALETTE


@dataclass(frozen=True)
class IsaacRelic:
    id: str
    name: str
    tagline: str
    color: tuple[int, int, int]
    damage_mult: float = 1.0
    fire_rate_mult: float = 1.0
    extra_shots: int = 0
    proj_scale: float = 1.0
    homing: bool = False
    explosive: bool = False
    brimstone: bool = False
    orbiting: bool = False
    heal_amount: float = 0.0


RELIC_CATALOG: dict[str, IsaacRelic] = {
    "brimstone_chalice": IsaacRelic(
        id="brimstone_chalice",
        name="Brimstone Chalice",
        tagline="Piercing Blood-Laser Barrage",
        color=(220, 36, 52),
        damage_mult=1.35,
        brimstone=True,
    ),
    "inner_eye": IsaacRelic(
        id="inner_eye",
        name="Inner Eye Ring",
        tagline="Triple Spread Cast",
        color=PALETTE["glyph_silver"],
        fire_rate_mult=0.82,
        extra_shots=2,
    ),
    "spoon_bender": IsaacRelic(
        id="spoon_bender",
        name="Curved Locket",
        tagline="Telekinetic Homing Spells",
        color=(176, 110, 232),
        homing=True,
    ),
    "polyphemus_monocle": IsaacRelic(
        id="polyphemus_monocle",
        name="Cyclops Pendant",
        tagline="Colossal Heavy Shots",
        color=PALETTE["parchment"],
        damage_mult=1.85,
        fire_rate_mult=0.72,
        proj_scale=2.1,
    ),
    "crickets_censer": IsaacRelic(
        id="crickets_censer",
        name="Censer Chain",
        tagline="DMG Up — +50% Power",
        color=PALETTE["ember_orange"],
        damage_mult=1.5,
    ),
    "sacred_heart": IsaacRelic(
        id="sacred_heart",
        name="Heart Pendant",
        tagline="Homing DMG Up + Full Restore",
        color=PALETTE["solar_gold"],
        damage_mult=1.6,
        homing=True,
        heal_amount=100.0,
    ),
    "twenty_twenty": IsaacRelic(
        id="twenty_twenty",
        name="Twin Sight Ring",
        tagline="Twin Parallel Cast",
        color=PALETTE["solar_white"],
        extra_shots=1,
    ),
    "ipecac_phial": IsaacRelic(
        id="ipecac_phial",
        name="Ipecac Signet",
        tagline="Explosive Alchemical Blasts",
        color=(136, 206, 98),
        damage_mult=1.45,
        explosive=True,
    ),
    "tiny_planet": IsaacRelic(
        id="tiny_planet",
        name="Tiny Planet Astrolabe",
        tagline="Orbiting Celestial Shots",
        color=(142, 204, 242),
        orbiting=True,
        extra_shots=1,
    ),
    "soy_inkwell": IsaacRelic(
        id="soy_inkwell",
        name="Soy Inkwell",
        tagline="Hyper-Rapid Ink Stream",
        color=PALETTE["vellum"],
        damage_mult=0.55,
        fire_rate_mult=3.6,
    ),
}


@dataclass
class IsaacSynergyStats:
    damage_mult: float = 1.0
    fire_rate_mult: float = 1.0
    shot_count: int = 1
    proj_scale: float = 1.0
    homing: bool = False
    explosive: bool = False
    brimstone: bool = False
    orbiting: bool = False

    @classmethod
    def from_relics(cls, relics: list[IsaacRelic]) -> "IsaacSynergyStats":
        st = cls()
        for r in relics:
            st.damage_mult *= r.damage_mult
            st.fire_rate_mult *= r.fire_rate_mult
            st.shot_count += r.extra_shots
            st.proj_scale = max(st.proj_scale, r.proj_scale)
            st.homing = st.homing or r.homing
            st.explosive = st.explosive or r.explosive
            st.brimstone = st.brimstone or r.brimstone
            st.orbiting = st.orbiting or r.orbiting
        st.shot_count = min(9, st.shot_count)
        st.fire_rate_mult = max(0.35, min(6.0, st.fire_rate_mult))
        return st

# Gear identities are stable across checkpoint versions.
GEAR = {
    "crickets_censer": ("Amulet","Common"), "twenty_twenty": ("Ring","Common"),
    "soy_inkwell": ("Off hand","Common"), "spoon_bender": ("Amulet","Rare"),
    "inner_eye": ("Ring","Rare"), "tiny_planet": ("Off hand","Rare"),
    "polyphemus_monocle": ("Amulet","Epic"), "ipecac_phial": ("Ring","Epic"),
    "brimstone_chalice": ("Off hand","Legendary"), "sacred_heart": ("Amulet","Legendary"),
}
HEAVY = {"iron", "dusk", "dawn"}
for key,name,kind,tier,power,speed in [
    ("thorn","Thorn Knife","Weapon","Common",1,1),
    ("iron","Iron Greatsword","Weapon","Common",1,1),
    ("rime","Rime Dirk","Weapon","Uncommon",1.08,1.06),
    ("dusk","Dusk Cleaver","Weapon","Rare",1.24,1),
    ("viper","Viper Fang","Weapon","Epic",1.27,1.14),
    ("dawn","Dawnbringer","Weapon","Legendary",1.55,1.08),
    ("moth","Moth Locket","Amulet","Uncommon",1.12,1),
    ("jade","Jade Band","Ring","Uncommon",1,1.16),
    ("crown","Crown Signet","Ring","Legendary",1.39,1.22),
    ("wick","Wick Lantern","Off hand","Uncommon",1.08,1.09),
    ("mirror","Mirror Codex","Off hand","Epic",1.2,1.24),
]:
    GEAR[key] = (kind,tier)
    detail = ("Heavy blade" if key in HEAVY else "Quick blade") if kind=="Weapon" else kind
    RELIC_CATALOG[key] = IsaacRelic(key,name,f"{detail}   x{power:g} DMG   x{speed:g} rate",
                                    (237,195,123),damage_mult=power,fire_rate_mult=speed)

"""ULTRAKILL x Binding of Isaac 3D Cathedral Arena: multi-elevation depth, Jump Pads,
Slam/Slide/Parry, Style Meter (D..ULTRAKILL), 8 stages, and stackable Isaac Relic synergies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
from typing import Optional
import numpy as np
import pygame

from src.fps.chapters import CHAPTERS, build_map, routes
from src.fps.seals import SealMagic
from src.fps.folio import SEALS

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.fps.isaac_items import RELIC_CATALOG, IsaacRelic, IsaacSynergyStats
from src.magic.quests import QuestSystem
from src.fps.folio import SPELL_CATALOG, ArenaPage, Page, PAGES, RELIC_TIERS, draw_relics


# 4 Extended Closed Gothic Cathedral Lairs (28x28 — grand nave, relic chapels & Boss Sanctum!)
# 0=open, 1=ashlar stone, 2=fluted pillar, 3=ossuary skull wall, 4=scriptorium bookshelf, 5=stained glass, 6=boss altar wall
LAYER_LAYOUTS: list[list[str]] = [
    # Layer I: Grand Nave of Ash — Vast pillared basilica leading to the Eclipse Warden's gilded sanctum
    [
        "1111111116666666666111111111",
        "1500000016000000006100000051",
        "1002002000000000000002002001",
        "1000000000020000200000000001",
        "1500000000000000000000000051",
        "1110001160000000000611000111",
        "1300000000000000000000000031",
        "1300200002000000002000020031",
        "1000000000000000000000000001",
        "1500000000000000000000000051",
        "1002000200000000000020002001",
        "1000000000000000000000000001",
        "1110000000000000000000000111",
        "1400000200000000000020000041",
        "1400000000000000000000000041",
        "1000200000000000000000020001",
        "1500000002000000002000000051",
        "1000000000000000000000000001",
        "1110000000000000000000000111",
        "1300002000000000000002000031",
        "1300000000000000000000000031",
        "1000000002000000002000000001",
        "1500000000000000000000000051",
        "1002000000000000000000002001",
        "1000000000000000000000000001",
        "1300000000000000000000000031",
        "1330000055000000005500000331",
        "1111111111111111111111111111",
    ],
    # Layer II: Sunken Scriptorium — Vast archive cloister with chained bookshelves & Boss Library
    [
        "1111111116666666666111111111",
        "1440000060000000000600000441",
        "1400000000020000200000000041",
        "1004400000000000000000044001",
        "1004000000000000000000004001",
        "1500000440000000000440000051",
        "1000000000000000000000000001",
        "1400440000020000200000440041",
        "1400000000000000000000000041",
        "1000000440000000000440000001",
        "1500200000000000000000020051",
        "1000000000000000000000000001",
        "1440000044000000004400000441",
        "1000000000000000000000000001",
        "1000440000000000000000440001",
        "1500000000020000200000000051",
        "1000000000000000000000000001",
        "1400440004400000044000440041",
        "1400000000000000000000000041",
        "1000000000000000000000000001",
        "1500200000000000000000020051",
        "1000000440000000000440000001",
        "1004000000000000000000004001",
        "1004400000000000000000044001",
        "1400000000000000000000000041",
        "1440000055000000005500000441",
        "1440000000000000000000000441",
        "1111111111111111111111111111",
    ],
    # Layer III: Belfry of Eclipses — Concentric vaulted rings & sunlit stained-glass transepts
    [
        "1111111116666666666111111111",
        "1150000060000000000600000511",
        "1500020000000000000000200051",
        "1000000000200000020000000001",
        "1001100000000000000000011001",
        "1001000000000000000000001001",
        "1500000200000000000020000051",
        "1000000000000000000000000001",
        "1002000005500000055000002001",
        "1000000000000000000000000001",
        "1500000000002002000000000051",
        "1000011000000000000001100001",
        "1000010000000000000000100001",
        "1000000000000000000000000001",
        "1500000000000000000000000051",
        "1000010000000000000000100001",
        "1000011000000000000001100001",
        "1000000000002002000000000001",
        "1002000005500000055000002001",
        "1000000000000000000000000001",
        "1500000200000000000020000051",
        "1001000000000000000000001001",
        "1001100000000000000000011001",
        "1000000000000000000000000001",
        "1500020000000000000000200051",
        "1150000000000000000000000511",
        "1110000055000000005500000111",
        "1111111111111111111111111111",
    ],
    # Layer IV: Abyssal Ossuary — Colossal skull-lined crypts & twin-sovereign boss cathedral
    [
        "1111111116666666666111111111",
        "1333000060000000000600003331",
        "1300000000020000200000000031",
        "1300330000000000000000330031",
        "1000300000000000000000030001",
        "1500000033000000003300000051",
        "1000000000000000000000000001",
        "1300200000000000000000020031",
        "1300000000020000200000000031",
        "1000000330000000000330000001",
        "1500000000000000000000000051",
        "1330002000000000000002000331",
        "1000000000000000000000000001",
        "1000000000000000000000000001",
        "1500000000000000000000000051",
        "1330002000000000000002000331",
        "1000000000000000000000000001",
        "1000000330000000000330000001",
        "1300000000020000200000000031",
        "1300200000000000000000020031",
        "1500000000000000000000000051",
        "1000300000000000000000030001",
        "1300330000000000000000330031",
        "1300000000000000000000000031",
        "1330000055000000005500000331",
        "1333000000000000000000003331",
        "1333000000000000000000003331",
        "1111111111111111111111111111",
    ],
]
ARENA_LAYOUT = LAYER_LAYOUTS[0]

LAYERS: list[tuple[str, str]] = [
    ("nave_of_ash", "LAYER I — NAVE OF ASH"),
    ("sunken_scriptorium", "LAYER II — SUNKEN SCRIPTORIUM"),
    ("belfry_of_eclipses", "LAYER III — BELFRY OF ECLIPSES"),
    ("abyssal_ossuary", "LAYER IV — ABYSSAL OSSUARY"),
]

STYLE_RANKS: list[tuple[int, str, tuple[int, int, int]]] = [
    (0, "D", PALETTE["ash_light"]),
    (120, "C", PALETTE["glyph_silver"]),
    (280, "B", (128, 212, 134)),
    (480, "A", PALETTE["solar_gold"]),
    (720, "S", PALETTE["ember_orange"]),
    (1050, "SS", (236, 86, 62)),
    (1450, "SSS", PALETTE["abyss_crimson"]),
    (2000, "ULTRAKILL", PALETTE["solar_white"]),
]


class StyleTracker:
    """ULTRAKILL-style kinetic combo & style rank meter."""

    def __init__(self) -> None:
        self.points: float = 0.0
        self.feed: list[tuple[str, float]] = []
        self.recent_kills: int = 0
        self.kill_window: float = 0.0

    def add(self, label: str, amount: float) -> None:
        self.points = min(2800.0, self.points + amount)
        self.feed.insert(0, (label, 2.8))
        if len(self.feed) > 6:
            self.feed.pop()

    def register_kill(self, bonus_tag: str = "") -> None:
        self.recent_kills += 1
        self.kill_window = 1.6
        if bonus_tag:
            self.add(bonus_tag, 120.0)
        if self.recent_kills == 2:
            self.add("+DOUBLE KILL", 140.0)
        elif self.recent_kills >= 3:
            self.add("+MULTIKILL", 220.0)

    def update(self, dt: float) -> None:
        if self.points > 0.0:
            decay = 32.0 + self.points * 0.045
            self.points = max(0.0, self.points - decay * dt)
        if self.kill_window > 0.0:
            self.kill_window = max(0.0, self.kill_window - dt)
            if self.kill_window == 0.0:
                self.recent_kills = 0
        self.feed = [(txt, t - dt) for txt, t in self.feed if t - dt > 0.0]

    @property
    def rank_info(self) -> tuple[str, tuple[int, int, int], float]:
        cur_name, cur_col, cur_min = "D", PALETTE["ash_light"], 0
        next_min = 120
        for idx, (thr, name, col) in enumerate(STYLE_RANKS):
            if self.points >= thr:
                cur_name, cur_col, cur_min = name, col, thr
                next_min = STYLE_RANKS[idx + 1][0] if idx + 1 < len(STYLE_RANKS) else thr + 600
        frac = max(0.0, min(1.0, (self.points - cur_min) / max(1.0, next_min - cur_min)))
        return (cur_name, cur_col, frac)


@dataclass
class ArenaEnemy:
    kind: str
    x: float
    y: float
    hp: float
    max_hp: float
    speed: float
    damage: float
    z: float = 0.0
    vz: float = 0.0
    is_boss: bool = False
    boss_name: str = ""
    boss_title: str = ""
    phase: int = 1
    pattern_idx: int = 0
    hurt_timer: float = 0.0
    burn_timer: float = 0.0
    attack_cd: float = 0.8
    anim_state: str = "idle"  # "idle", "walk", "windup", "attack", "hurt"
    anim_time: float = 0.0
    windup_timer: float = 0.0
    attack_anim_timer: float = 0.0
    facing_yaw: float = 0.0
    dead: bool = False


@dataclass
class ArenaTome:
    id: str
    title: str
    x: float
    y: float
    spell_id: Optional[Page] = None
    enchantment: Optional[EnchantmentType] = None
    quest_item: Optional[str] = None
    collected: bool = False


@dataclass
class RelicPedestal:
    relic: IsaacRelic
    x: float
    y: float
    collected: bool = False


@dataclass
class ArenaProjectile:
    x: float
    y: float
    vx: float
    vy: float
    damage: float
    radius: float
    remaining: float
    source: str  # "player" or "enemy"
    color: tuple[int, int, int]
    spell_id: Optional[Page] = None
    z: float = 0.0
    vz: float = 0.0
    gravity: float = 0.0
    helix_amp: float = 0.0
    helix_phase: float = 0.0
    scale: float = 1.0
    homing: bool = False
    explosive: bool = False
    orbiting: bool = False
    orbit_angle: float = 0.0
    orbit_radius: float = 1.6
    parried: bool = False
    secondary_color: tuple[int, int, int] = (255, 224, 140)
    glow_color: tuple[int, int, int] = (140, 220, 255)
    trail: list[tuple[float, float, float]] = field(default_factory=list)


@dataclass
class ActiveBeam:
    x0: float
    y0: float
    x1: float
    y1: float
    color: tuple[int, int, int]
    remaining: float
    max_life: float


@dataclass
class ExplosionBurst:
    x: float
    y: float
    radius: float
    color: tuple[int, int, int]
    remaining: float
    max_life: float


LAYERS.extend((key,title) for key,title,_ in CHAPTERS)
LAYER_LAYOUTS.extend(build_map(i) for i in range(len(CHAPTERS)))


class ArenaWorld(SealMagic):
    """ULTRAKILL x Binding of Isaac 3D FPS arena state."""

    def __init__(self, quests: QuestSystem, *, seed: int | None = None) -> None:
        self.quests = quests
        self.grid = np.array([[int(ch) for ch in row] for row in ARENA_LAYOUT], dtype=np.int32)
        self.h, self.w = self.grid.shape
        self.floor_heights = self._build_elevation_map()
        self.layer_index: int = 0
        self.style = StyleTracker()
        self._rng = random.Random(seed)
        self.kills = 0
        self.level = 1
        self.xp = 0
        self.completed = False
        self.showcase = False
        self.stasis = 0.0
        self.arcs = []

        # Player 3D kinetic state
        self.player_x: float = 14.0
        self.player_y: float = 24.5
        self.player_z: float = 0.0
        self.player_vz: float = 0.0
        self.player_yaw: float = -math.pi * 0.5
        self.player_pitch: float = 0.0
        self.hp: float = 100.0
        self.max_hp: float = 100.0
        self.mana: float = 100.0
        self.max_mana: float = 100.0
        self.invuln_timer: float = 0.0
        self.dash_timer: float = 0.0
        self.dash_cd: float = 0.0
        self.dash_vx: float = 0.0
        self.dash_vy: float = 0.0
        self.is_moving: bool = False
        self.is_sliding: bool = False
        self.is_slamming: bool = False
        self.slam_flash_timer: float = 0.0

        # Loadout & spellbook (customizable 6-slot build hotbar!)
        self.active_weapon: WeaponType = WeaponType.DAGGER
        self.active_enchantment: EnchantmentType = EnchantmentType.EMBER
        self.unlocked_enchantments: list[EnchantmentType] = [EnchantmentType.NONE, EnchantmentType.EMBER]
        self.unlocked_spells: list[Page] = [SpellId.LUMINOUS_QUILL]
        self.spell_slots: list[Optional[Page]] = [SpellId.LUMINOUS_QUILL, None, None, None, None, None]
        self.equipped_spell_idx: int = 0
        self.spell_cooldowns: dict[Page, float] = {sid: 0.0 for sid in PAGES}

        # Isaac Passive Relics & computed Synergy Stats
        self.relics: list[IsaacRelic] = []
        self.synergy: IsaacSynergyStats = IsaacSynergyStats()
        self.item_banner: tuple[str, str, float] | None = None

        # Animation & combat feedback timers
        self.swing_anim_timer: float = 0.0
        self.cast_anim_timer: float = 0.0
        self.hit_marker_timer: float = 0.0
        self.screen_flash_timer: float = 0.0
        self.screen_flash_color: tuple[int, int, int] = PALETTE["abyss_crimson"]

        # Grand Spells, Halo, Beams & Explosions
        self.active_sun: Optional[dict] = None
        self.active_monstrosity: Optional[dict] = None
        self.active_halo_timer: float = 0.0
        self.active_beams: list[ActiveBeam] = []
        self.explosions: list[ExplosionBurst] = []

        self.descent_gate: Optional[tuple[float, float]] = None

        self.projectiles: list[ArenaProjectile] = []
        self.enemies: list[ArenaEnemy] = []
        self.tomes: list[ArenaTome] = self._spawn_tomes()
        self.pedestals: list[RelicPedestal] = []
        self.props: list[dict] = self._spawn_props()

        self._setup_layer(0)
        self.quests.start_quest("quest_archivist_tomes")
        self.quests.start_quest("quest_sol_invictus")
        self.quests.start_quest("quest_abyssus")

    @property
    def zone_id(self) -> str:
        return LAYERS[self.layer_index % len(LAYERS)][0]

    @property
    def layer_title(self) -> str:
        return LAYERS[self.layer_index % len(LAYERS)][1]

    def _build_elevation_map(self) -> np.ndarray:
        """Multi-elevation cathedral floor heights for 28x28 lairs (balconies, boss dais, central crypt)."""
        fh = np.zeros((self.h, self.w), dtype=np.float32)
        # Elevated western & eastern cloister balconies
        fh[4:24, 1:5] = 0.45
        fh[4:24, 23:27] = 0.45
        # Grand Northern Boss Sanctum dais
        fh[1:6, 9:19] = 0.40
        # Sunken central nave pit
        fh[11:17, 10:18] = -0.20
        return fh

    def floor_height_at(self, x: float, y: float) -> float:
        gx = max(0, min(self.w - 1, int(x)))
        gy = max(0, min(self.h - 1, int(y)))
        return float(self.floor_heights[gy, gx])

    def _setup_layer(self, layer_idx: int) -> None:
        self.layer_index = layer_idx
        self.reset_seals()
        self._route_cell = None
        self.explosions.clear()
        self.active_beams.clear()
        self.active_halo_timer = self.dash_timer = self.dash_cd = 0.
        self.is_slamming = self.is_sliding = False
        self.player_yaw, self.player_pitch = -math.pi/2, 0.
        self.spell_cooldowns = dict.fromkeys(PAGES, 0.)
        self.grid = np.array([[int(ch) for ch in row] for row in LAYER_LAYOUTS[self.layer_index]], dtype=np.int32)
        self.h, self.w = self.grid.shape
        self.floor_heights = self._build_elevation_map()
        self.descent_gate = None
        scale = 1.0 + layer_idx * 0.24

        # Regular gothic garrison across the expanded 28x28 cathedral nave & side chapels
        self.enemies = [
            ArenaEnemy("ink_wraith", 8.5, 19.5, 58.0 * scale, 58.0 * scale, 2.0, 10.0),
            ArenaEnemy("ink_wraith", 19.5, 19.5, 58.0 * scale, 58.0 * scale, 2.0, 10.0),
            ArenaEnemy("gargoyle", 6.5, 14.5, 72.0 * scale, 72.0 * scale, 2.7, 12.0, z=0.9),
            ArenaEnemy("gargoyle", 21.5, 14.5, 72.0 * scale, 72.0 * scale, 2.7, 12.0, z=0.9),
            ArenaEnemy("censer_knight", 10.5, 11.5, 120.0 * scale, 120.0 * scale, 1.7, 18.0),
            ArenaEnemy("censer_knight", 17.5, 11.5, 120.0 * scale, 120.0 * scale, 1.7, 18.0),
            ArenaEnemy("censer_knight", 14.0, 15.5, 120.0 * scale, 120.0 * scale, 1.7, 18.0),
        ]

        # Dedicated Multi-Phase Boss Fight per Layer in the Grand Northern Boss Sanctum!
        if self.layer_index in (0,4):
            self.enemies.append(
                ArenaEnemy(
                    "eclipse_warden", 14.0, 4.0, 420.0 * scale, 420.0 * scale, 1.9, 22.0,
                    is_boss=True, boss_name="THE ECLIPSE WARDEN", boss_title="Herald of the Black Sun",
                )
            )
        elif self.layer_index in (1,6):
            self.enemies.append(
                ArenaEnemy(
                    "hollow_engraver", 14.0, 4.0, 480.0 * scale, 480.0 * scale, 1.8, 24.0,
                    is_boss=True, boss_name="THE HOLLOW ENGRAVER", boss_title="Archivist of Cursed Copperplates",
                )
            )
        elif self.layer_index in (2,5):
            self.enemies.append(
                ArenaEnemy(
                    "censer_knight", 14.0, 4.0, 540.0 * scale, 540.0 * scale, 2.1, 26.0,
                    is_boss=True, boss_name="ARCH-CENSER INQUISITOR", boss_title="Pyre-Bearer of the Belfry",
                )
            )
        else:
            self.enemies.append(
                ArenaEnemy(
                    "eclipse_warden", 11.5, 4.0, 460.0 * scale, 460.0 * scale, 1.9, 24.0,
                    is_boss=True, boss_name="ECLIPSE SOVEREIGN", boss_title="Twin Lord of Sun & Abyss",
                )
            )
            self.enemies.append(
                ArenaEnemy(
                    "hollow_engraver", 16.5, 4.0, 460.0 * scale, 460.0 * scale, 1.8, 24.0,
                    is_boss=True, boss_name="ABYSSAL ENGRAVER", boss_title="Twin Lord of Sun & Abyss",
                )
            )

        # Spawn 4 Isaac Treasure Pedestals per layer with uncollected 3D relics
        owned_ids = {r.id for r in self.relics}
        pool = draw_relics(RELIC_CATALOG, owned_ids, self.layer_index, self._rng)
        self.active_sun = self.active_monstrosity = None
        self.stasis = 0.0
        self.arcs.clear()
        self.projectiles.clear()
        spots = [(10.5, 21.5), (17.5, 21.5), (4.5, 13.5), (23.5, 13.5)]
        self.pedestals = [RelicPedestal(pool[i % len(pool)], sx, sy) for i, (sx, sy) in enumerate(spots)]
        if layer_idx >= 4:
            boss = self.active_boss
            boss.boss_name = ("THE TIDEKEEPER","ASHEN PROVOST","THORN SCRIBE","THE LAST STAR")[layer_idx-4]
            boss.boss_title = ("Keeper of Glass","Master of Embers","Binder of Roots","Sovereign of Night")[layer_idx-4]
            for j in range(layer_idx-2):
                kind = ("gargoyle","censer_knight","ink_wraith")[(j+layer_idx)%3]
                self.enemies.append(ArenaEnemy(kind, 3.5+j*5, 8.5, 80*scale,80*scale,2.1,16))
        picked = {t.id for t in self.tomes if t.collected}
        self.tomes = self._spawn_tomes()
        self.props = self._spawn_props()
        for tome in self.tomes:
            tome.collected = tome.id in picked
        # Move obstructed spawns onto reachable tile centers, including old maps.
        cells = routes(self.grid,(14,24))
        used = {(14,24),(14,2)}
        for obj in [*self.tomes,*self.pedestals,*self.enemies,*self.props]:
            prop = isinstance(obj,dict)
            x,y = (obj["x"],obj["y"]) if prop else (obj.x,obj.y)
            cell = int(x),int(y)
            if cell not in cells or cell in used or self.is_blocked(x,y,.36):
                cell = min((c for c in cells if c not in used),
                           key=lambda c:(c[0]+.5-x)**2+(c[1]+.5-y)**2)
                x,y = cell[0]+.5,cell[1]+.5
                if prop:
                    obj.update(x=x,y=y)
                else:
                    obj.x,obj.y = x,y
            used.add(cell)
        self.player_x, self.player_y = 14.0, 24.5
        self.player_z = self.floor_height_at(self.player_x, self.player_y)
        self.player_vz = 0.0

    def _spawn_tomes(self) -> list[ArenaTome]:
        return [
            ArenaTome("tome_gale_sigil", "Tome of Gale Sigil", 6.5, 22.5, spell_id=SpellId.GALE_SIGIL),
            ArenaTome("tome_iron_bramble", "Tome of Iron Bramble", 21.5, 22.5, spell_id=SpellId.IRON_BRAMBLE),
            ArenaTome("tome_aegis_halo", "Tome of Aegis Halo", 14.0, 18.5, spell_id=SpellId.AEGIS_HALO),
            ArenaTome("item_solar_lens_1", "Eclipsed Solar Lens I", 3.5, 6.5, quest_item="solar_lens"),
            ArenaTome("item_solar_lens_2", "Eclipsed Solar Lens II", 24.5, 6.5, quest_item="solar_lens"),
            ArenaTome("item_forbidden_plate_1", "Forbidden Plate I", 3.5, 16.5, quest_item="forbidden_plate"),
            ArenaTome("item_forbidden_plate_2", "Forbidden Plate II", 24.5, 16.5, quest_item="forbidden_plate"),
        ]

    def _spawn_props(self) -> list[dict]:
        coords = [(10.5, 22.5), (17.5, 22.5), (8.5, 13.5), (19.5, 13.5), (10.5, 5.5), (17.5, 5.5)]
        return [{"kind": "candelabra", "x": x, "y": y} for x, y in coords]

    def collect_relic(self, relic: IsaacRelic) -> None:
        self.relics.append(relic)
        self.synergy = IsaacSynergyStats.from_relics(self.relics)
        if relic.heal_amount > 0.0:
            self.hp = min(self.max_hp, self.hp + relic.heal_amount)
        self.item_banner = (relic.name.upper(), RELIC_TIERS[relic.id] + "  /  " + relic.tagline, 3.8)
        self.style.add(f"+RELIC: {relic.name.upper()}", 100.0)

    def apply_customization(self, custom) -> None:
        self.active_weapon = custom.weapon_type
        ench = custom.enchantment_type
        if ench not in self.unlocked_enchantments:
            self.unlocked_enchantments.append(ench)
        self.active_enchantment = ench
        sp = custom.starting_spell
        self.unlock_spell(sp)
        self.equipped_spell_idx = self.unlocked_spells.index(sp)

    def unlock_all_showcase(self) -> None:
        self.showcase = True
        for sid in PAGES:
            self.unlock_spell(sid)
        for ench in EnchantmentType:
            if ench not in self.unlocked_enchantments:
                self.unlocked_enchantments.append(ench)
        for rid in ("brimstone_chalice", "inner_eye", "spoon_bender", "ipecac_phial"):
            if not any(r.id == rid for r in self.relics):
                self.collect_relic(RELIC_CATALOG[rid])
        self.mana = self.max_mana
        self.quests.add_notification("Showcase: All Grand Spells + Isaac Relics Unlocked!", 3.5)

    def unlock_spell(self, spell_id: Page) -> bool:
        if spell_id not in self.unlocked_spells:
            self.unlocked_spells.append(spell_id)
            if spell_id not in self.spell_slots:
                for i, cur in enumerate(self.spell_slots):
                    if cur is None:
                        self.spell_slots[i] = spell_id
                        break
            return True
        return False

    def assign_spell_to_slot(self, slot: int, spell_id: Page) -> None:
        if 0 <= slot < len(self.spell_slots) and spell_id in self.unlocked_spells:
            if spell_id in self.spell_slots:
                old = self.spell_slots.index(spell_id)
                self.spell_slots[old] = self.spell_slots[slot]
            self.spell_slots[slot] = spell_id
            self.equipped_spell_idx = self.unlocked_spells.index(spell_id)

    def select_slot(self, slot: int) -> None:
        if 0 <= slot < len(self.spell_slots):
            sid = self.spell_slots[slot]
            if sid is not None and sid in self.unlocked_spells:
                self.equipped_spell_idx = self.unlocked_spells.index(sid)

    @property
    def active_boss(self) -> Optional[ArenaEnemy]:
        """Return the closest alive boss in the lair for the Boss Health Bar HUD."""
        bosses = [e for e in self.enemies if e.is_boss and not e.dead]
        if not bosses:
            return None
        return min(bosses, key=lambda b: math.hypot(b.x - self.player_x, b.y - self.player_y))

    def unlock_enchantment(self, ench: EnchantmentType) -> None:
        if ench not in self.unlocked_enchantments:
            self.unlocked_enchantments.append(ench)

    @property
    def equipped_spell(self) -> Page:
        if not self.unlocked_spells:
            return SpellId.LUMINOUS_QUILL
        return self.unlocked_spells[self.equipped_spell_idx % len(self.unlocked_spells)]

    def is_blocked(self, x: float, y: float, radius: float = 0.28) -> bool:
        for dx, dy in ((-radius, -radius), (radius, -radius), (-radius, radius), (radius, radius)):
            gx, gy = int(x + dx), int(y + dy)
            if gx < 0 or gx >= self.w or gy < 0 or gy >= self.h or self.grid[gy, gx] > 0:
                return True
        return False

    def move_player(
        self,
        forward: float,
        strafe: float,
        jump: bool,
        dash: bool,
        dt: float,
        slide_or_slam: bool = False,
    ) -> None:
        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)
        mv_x = cos_y * forward - sin_y * strafe
        mv_y = sin_y * forward + cos_y * strafe
        mag = math.hypot(mv_x, mv_y)
        if mag > 0.001:
            mv_x /= mag
            mv_y /= mag

        ground_z = self.floor_height_at(self.player_x, self.player_y)
        grounded = self.player_z <= ground_z + 0.04

        self.is_sliding = slide_or_slam and grounded
        self.is_moving = (mag > 0.05 or self.is_sliding) and grounded

        # ULTRAKILL Slam when pressing Ctrl in mid-air
        if slide_or_slam and not grounded and not self.is_slamming:
            self.is_slamming = True
            self.player_vz = -14.5

        if dash and self.dash_cd <= 0.0:
            self.dash_timer = 0.16
            self.dash_cd = 0.60
            dx = mv_x if mag > 0.05 else cos_y
            dy = mv_y if mag > 0.05 else sin_y
            self.dash_vx = dx * 13.5
            self.dash_vy = dy * 13.5

        if self.dash_timer > 0.0:
            vx, vy = self.dash_vx, self.dash_vy
        elif self.is_sliding:
            dx = mv_x if mag > 0.05 else cos_y
            dy = mv_y if mag > 0.05 else sin_y
            vx, vy = dx * 8.6, dy * 8.6
        else:
            speed = 4.9
            vx, vy = mv_x * speed, mv_y * speed

        nx = self.player_x + vx * dt
        if not self.is_blocked(nx, self.player_y):
            self.player_x = nx
        ny = self.player_y + vy * dt
        if not self.is_blocked(self.player_x, ny):
            self.player_y = ny

        if jump and grounded:
            self.player_vz = 4.2 if self.is_sliding else 3.5

        self.player_vz -= 10.5 * dt
        self.player_z += self.player_vz * dt
        new_ground = self.floor_height_at(self.player_x, self.player_y)
        if self.player_z <= new_ground:
            if self.is_slamming:
                self._trigger_ground_slam()
            self.player_z = new_ground
            self.player_vz = 0.0
            self.is_slamming = False

    def _trigger_ground_slam(self) -> None:
        self.slam_flash_timer = 0.25
        self.explosions.append(ExplosionBurst(self.player_x, self.player_y, 3.8, PALETTE["solar_gold"], 0.35, 0.35))
        hits = 0
        for e in self.enemies:
            if not e.dead and math.hypot(e.x - self.player_x, e.y - self.player_y) <= 4.0:
                e.vz = 4.2
                self._damage_enemy(e, 34.0 * self.synergy.damage_mult, EnchantmentType.NONE, "+GROUND SLAM")
                hits += 1
        if hits > 0:
            self.style.add("+GROUND SLAM", 140.0 * hits)

    def melee_attack(self) -> None:
        if self.swing_anim_timer > 0.05:
            return
        self.swing_anim_timer = 0.22 if self.active_weapon == WeaponType.DAGGER else 0.34
        reach = 2.8 if self.active_weapon == WeaponType.DAGGER else 3.8
        dmg = (24.0 if self.active_weapon == WeaponType.DAGGER else 42.0) * self.synergy.damage_mult
        if self.active_enchantment == EnchantmentType.EMBER:
            dmg += 10.0

        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)

        # ULTRAKILL PROJECTILE PARRY! Striking near an enemy bolt reflects it at 2.6x speed & heals HP!
        for p in self.projectiles:
            if p.source == "enemy" and math.hypot(p.x - self.player_x, p.y - self.player_y) <= 2.6:
                p.source = "player"
                p.parried = True
                p.vx = cos_y * 16.5
                p.vy = sin_y * 16.5
                p.damage *= 3.0 * self.synergy.damage_mult
                p.color = PALETTE["solar_white"]
                p.explosive = True
                p.remaining = 2.0
                self.hp = min(self.max_hp, self.hp + 18.0)
                self.screen_flash_timer = 0.16
                self.screen_flash_color = PALETTE["solar_white"]
                self.style.add("+PARRY", 260.0)

        if self.active_enchantment == EnchantmentType.BLINK:
            bx = self.player_x + cos_y * 1.4
            by = self.player_y + sin_y * 1.4
            if not self.is_blocked(bx, by):
                self.player_x, self.player_y = bx, by

        if self.active_enchantment == EnchantmentType.AETHER:
            self._spawn_player_projectile(cos_y, sin_y, 11.5, 18.0 * self.synergy.damage_mult, PALETTE["solar_white"], None)

        airborne = self.player_z > self.floor_height_at(self.player_x, self.player_y) + 0.35
        for e in self.enemies:
            if e.dead:
                continue
            dx, dy = e.x - self.player_x, e.y - self.player_y
            dist = math.hypot(dx, dy)
            if dist <= reach and dist > 0.001:
                dot = (dx / dist) * cos_y + (dy / dist) * sin_y
                if dot > 0.42:
                    tag = "+AIR SLASH" if airborne else "+BLOOD SLASH"
                    self._damage_enemy(e, dmg, self.active_enchantment, tag, close_range=True)
                    if self.active_enchantment == EnchantmentType.AETHER:
                        self.mana = min(self.max_mana, self.mana + 10.0)
                    if self.active_enchantment == EnchantmentType.GRAVITY:
                        e.x -= (dx / dist) * 0.45
                        e.y -= (dy / dist) * 0.45

    def _spawn_player_projectile(
        self,
        dir_x: float,
        dir_y: float,
        speed: float,
        damage: float,
        color: tuple[int, int, int],
        spell_id: Optional[Page],
    ) -> None:
        count = self.synergy.shot_count
        spread = 0.14 if count > 1 else 0.0
        base_ang = math.atan2(dir_y, dir_x)
        # 3D pitch-aimed vertical velocity + signature trajectory per spell/synergy
        pitch_vz = math.sin(self.player_pitch) * speed * 0.75
        gravity = 0.0
        helix_amp = 0.0
        start_z = self.player_z + 0.05

        if self.synergy.explosive:
            # Ipecac ballistic mortar arc!
            pitch_vz += 3.6
            gravity = 9.8
            sec_col = (255, 198, 64)
            glow_col = (140, 255, 110)
        elif spell_id == SpellId.LUMINOUS_QUILL:
            # Corkscrew helical ink-lance!
            helix_amp = 0.28
            sec_col = (110, 232, 255)
            glow_col = (255, 224, 128)
        elif spell_id == SpellId.IRON_BRAMBLE:
            # Ground-hugging thorn eruption wave!
            start_z = self.floor_height_at(self.player_x, self.player_y) - 0.10
            pitch_vz = 0.0
            sec_col = (255, 120, 48)
            glow_col = (232, 42, 92)
        elif spell_id == SpellId.GALE_SIGIL:
            # Rising cyclone vortex!
            pitch_vz += 1.6
            helix_amp = 0.34
            sec_col = (72, 245, 200)
            glow_col = (150, 220, 255)
        else:
            sec_col = (224, 130, 255)
            glow_col = (255, 210, 110)

        for i in range(count):
            off = (i - (count - 1) * 0.5) * spread
            a = base_ang + off
            sx = self.player_x + math.cos(a) * 0.55
            sy = self.player_y + math.sin(a) * 0.55
            self.projectiles.append(
                ArenaProjectile(
                    x=sx,
                    y=sy,
                    vx=math.cos(a) * speed,
                    vy=math.sin(a) * speed,
                    damage=damage,
                    radius=0.35 * self.synergy.proj_scale,
                    remaining=2.0 if not self.synergy.orbiting else 2.8,
                    source="player",
                    color=PALETTE["solar_gold"] if self.synergy.homing else color,
                    spell_id=spell_id,
                    z=start_z,
                    vz=pitch_vz,
                    gravity=gravity,
                    helix_amp=helix_amp,
                    helix_phase=i * 2.1,
                    scale=self.synergy.proj_scale,
                    homing=self.synergy.homing,
                    explosive=self.synergy.explosive,
                    orbiting=self.synergy.orbiting,
                    orbit_angle=a,
                    orbit_radius=1.5 + i * 0.25,
                    secondary_color=sec_col,
                    glow_color=glow_col,
                    trail=[(sx, sy, start_z)],
                )
            )

    def _fire_brimstone_beam(self, cos_y: float, sin_y: float, base_dmg: float) -> None:
        """Isaac Brimstone Chalice: instant piercing crimson blood-laser across the 3D arena!"""
        max_len = 18.0
        end_x, end_y = self.player_x, self.player_y
        for step in range(1, 90):
            tx = self.player_x + cos_y * (step * 0.2)
            ty = self.player_y + sin_y * (step * 0.2)
            if self.is_blocked(tx, ty, 0.08):
                break
            end_x, end_y = tx, ty
        self.active_beams.append(ActiveBeam(self.player_x, self.player_y, end_x, end_y, (224, 34, 52), 0.28, 0.28))

        beam_len = max(0.1, math.hypot(end_x - self.player_x, end_y - self.player_y))
        hits = 0
        for e in self.enemies:
            if e.dead:
                continue
            dx, dy = e.x - self.player_x, e.y - self.player_y
            proj = dx * cos_y + dy * sin_y
            if 0.0 < proj <= beam_len + 0.5:
                perp = abs(-dx * sin_y + dy * cos_y)
                if perp < (0.95 if e.is_boss else 0.65):
                    self._damage_enemy(e, base_dmg * 1.45, EnchantmentType.EMBER, "+BRIMSTONE")
                    hits += 1
        if hits > 0:
            self.style.add("+BRIMSTONE BEAM", 130.0 * hits)

    def clear_path(self, x, y, tx, ty, radius=0.04):
        steps = max(1, math.ceil(math.hypot(tx - x, ty - y) * 10))
        return all(not self.is_blocked(x + (tx-x)*i/steps, y + (ty-y)*i/steps, radius)
                   for i in range(1, steps + 1))

    def chain_targets(self):
        x, y = self.player_x, self.player_y
        targets = []
        for hop in range(4):
            candidates = []
            for e in self.enemies:
                if e.dead or e in targets:
                    continue
                dx, dy = e.x - x, e.y - y
                d = math.hypot(dx, dy)
                if d > (5.5 if hop else 13):
                    continue
                if not hop and dx*math.cos(self.player_yaw) + dy*math.sin(self.player_yaw) < 0.92*d:
                    continue
                if self.clear_path(x, y, e.x, e.y):
                    candidates.append((d, e))
            if not candidates:
                break
            target = min(candidates, key=lambda pair: pair[0])[1]
            targets.append(target)
            x, y = target.x, target.y
        return targets

    def cast_equipped_spell(self, ink_color: tuple[int, int, int]) -> bool:
        sid = self.equipped_spell
        sdef = SPELL_CATALOG[sid]
        if self.spell_cooldowns.get(sid, 0.0) > 0.0 or self.mana < sdef.mana_cost:
            return False

        if sid == ArenaPage.CHAIN:
            targets = self.chain_targets()
            if not targets:
                self.quests.add_notification("Aim at a visible enemy", 1.0)
                return False
        if sid in (ArenaPage.STAR, ArenaPage.BLADES) and not self.visible_foes(self.player_x,self.player_y,14):
            self.quests.add_notification("No visible foes in range",1)
            return False
        self.mana -= sdef.mana_cost
        self.spell_cooldowns[sid] = sdef.cooldown / self.synergy.fire_rate_mult
        self.cast_anim_timer = 0.26
        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)
        dmg_mult = self.synergy.damage_mult

        if sid in SEALS:
            self.cast_seal(sid,cos_y,sin_y)
        elif sid == SpellId.LUMINOUS_QUILL:
            if self.synergy.brimstone:
                self._fire_brimstone_beam(cos_y, sin_y, 32.0 * dmg_mult)
            else:
                self._spawn_player_projectile(cos_y, sin_y, 13.5, 30.0 * dmg_mult, ink_color, sid)
        elif sid == ArenaPage.CHAIN:
            x, y = self.player_x, self.player_y
            for hop, target in enumerate(targets):
                self.arcs.append(ActiveBeam(x, y, target.x, target.y, sdef.accent_color, 0.32, 0.32))
                self._damage_enemy(target, 48 * dmg_mult * 0.8**hop, EnchantmentType.NONE, "+VESPER")
                x, y = target.x, target.y
        elif sid == ArenaPage.STILL:
            self.stasis = 3.0
            self.style.add("+SILENCE", 55)
        elif sid == SpellId.GALE_SIGIL:
            self.player_vz = max(self.player_vz, 5.2)
            self.style.add("+GALE VAULT", 60.0)
            self.explosions.append(ExplosionBurst(self.player_x, self.player_y, 4.8, PALETTE["glyph_silver"], 0.32, 0.32))
            for e in self.enemies:
                if not e.dead:
                    dx, dy = e.x - self.player_x, e.y - self.player_y
                    d = math.hypot(dx, dy)
                    if 0.01 < d < 4.8 and self.clear_path(self.player_x, self.player_y, e.x, e.y):
                        e.vz = 3.8
                        self._damage_enemy(e, 24.0 * dmg_mult, EnchantmentType.NONE, "+GALE BLAST")
                        nx, ny = e.x + (dx / d) * 1.6, e.y + (dy / d) * 1.6
                        if not self.is_blocked(nx, ny):
                            e.x, e.y = nx, ny
        elif sid == SpellId.IRON_BRAMBLE:
            if self.synergy.brimstone:
                self._fire_brimstone_beam(cos_y, sin_y, 38.0 * dmg_mult)
            for offset in (-0.22, 0.0, 0.22):
                a = self.player_yaw + offset
                self._spawn_player_projectile(math.cos(a), math.sin(a), 9.8, 28.0 * dmg_mult, PALETTE["parchment"], sid)
        elif sid == SpellId.AEGIS_HALO:
            self.active_halo_timer = 6.5
            self.style.add("+AEGIS WARD", 50.0)
        elif sid == SpellId.SUMMON_SUN:
            self.active_sun = {"x": self.player_x + cos_y * 5.0, "y": self.player_y + sin_y * 5.0, "timer": 6.5, "pulse": 0.0}
            self.quests.add_notification("SOL INVICTUS — The Sun Descends!", 3.2)
            self.style.add("+SOLAR APOCALYPSE", 320.0)
        elif sid == SpellId.SUMMON_MONSTROSITY:
            x, y = self.player_x, self.player_y
            for _ in range(45):
                if self.is_blocked(x + cos_y*0.1, y + sin_y*0.1, 0.35):
                    break
                x, y = x + cos_y*0.1, y + sin_y*0.1
            self.active_monstrosity = {"x": x, "y": y, "timer": 2.5}
            self.quests.add_notification("ABYSSUS — Ancient Monstrosity Rises!", 3.2)
            self.style.add("+ABYSSAL DEVOUR", 320.0)
        return True

    def _explode_at(self, x: float, y: float, damage: float, color: tuple[int, int, int]) -> None:
        self.explosions.append(ExplosionBurst(x, y, 2.8, color, 0.30, 0.30))
        for e in self.enemies:
            if not e.dead and math.hypot(e.x - x, e.y - y) <= 2.9:
                self._damage_enemy(e, damage * 0.75, EnchantmentType.EMBER, "+EXPLOSIVE")

    def _damage_enemy(
        self,
        enemy: ArenaEnemy,
        dmg: float,
        ench: EnchantmentType,
        style_tag: str = "",
        close_range: bool = False,
    ) -> None:
        if enemy.dead:
            return
        enemy.hp -= dmg * (1 + .06*(self.level-1))
        enemy.hurt_timer = 0.14
        self.hit_marker_timer = 0.16
        if ench == EnchantmentType.EMBER:
            enemy.burn_timer = 3.0
        airborne = self.player_z > self.floor_height_at(self.player_x, self.player_y) + 0.35 or enemy.z > 0.35
        # Phase 2 Boss Enrage Transition at 50% HP!
        if enemy.is_boss and enemy.phase == 1 and enemy.hp > 0.0 and enemy.hp <= enemy.max_hp * 0.5:
            enemy.phase = 2
            enemy.speed *= 1.25
            self.explosions.append(ExplosionBurst(enemy.x, enemy.y, 4.5, PALETTE["solar_gold"], 0.55, 0.55))
            self.quests.add_notification(f"{enemy.boss_name or 'BOSS'} ENTERS PHASE II!", 3.2)
            # Radial Phase-2 shockwave ring of multicolor orbs
            for i in range(10):
                ang = i * (math.tau / 10.0)
                self.projectiles.append(
                    ArenaProjectile(
                        enemy.x, enemy.y, math.cos(ang) * 5.8, math.sin(ang) * 5.8,
                        enemy.damage * 0.7, 0.30, 2.8, "enemy",
                        (255, 196, 62), secondary_color=(236, 48, 92), glow_color=(255, 240, 170),
                        trail=[(enemy.x, enemy.y, 0.2)],
                    )
                )

        if enemy.hp <= 0.0:
            enemy.dead = True
            self.kills += 1
            self.xp += 60 if enemy.is_boss else 20
            if self.xp >= 100:
                self.xp -= 100
                self.level += 1
                self.max_hp += 8
                self.max_mana += 4
                self.hp = min(self.max_hp,self.hp+28)
                self.mana = self.max_mana
                self.quests.add_notification(f"Level {self.level}  /  +8 HP   +4 ink   +6% damage", 2.8)
            for page, earned in ((ArenaPage.CHAIN, self.kills == 3), (ArenaPage.STILL, enemy.is_boss)):
                if earned and self.unlock_spell(page):
                    self.quests.add_notification(f"{PAGES[page][0]} page acquired: {SPELL_CATALOG[page].name}", 3.0)
            # ULTRAKILL Blood-Fuel: close-range kills heal HP!
            if close_range or math.hypot(enemy.x - self.player_x, enemy.y - self.player_y) < 3.4:
                self.hp = min(self.max_hp, self.hp + 15.0)
            tag = "+AIRSHOT" if airborne else (style_tag or "+KILL")
            self.style.register_kill(tag)
            self.quests.record_event("enemy_killed", enemy.kind, spell_system=self, weapon_system=self)

    def update(self, dt: float) -> None:
        self.mana = min(self.max_mana, self.mana + 11.0 * dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.dash_timer = max(0.0, self.dash_timer - dt)
        self.dash_cd = max(0.0, self.dash_cd - dt)
        self.swing_anim_timer = max(0.0, self.swing_anim_timer - dt)
        self.cast_anim_timer = max(0.0, self.cast_anim_timer - dt)
        self.hit_marker_timer = max(0.0, self.hit_marker_timer - dt)
        self.screen_flash_timer = max(0.0, self.screen_flash_timer - dt)
        self.slam_flash_timer = max(0.0, self.slam_flash_timer - dt)
        self.active_halo_timer = max(0.0, self.active_halo_timer - dt)
        self.style.update(dt)

        if self.item_banner is not None:
            t, sub, rem = self.item_banner
            self.item_banner = (t, sub, rem - dt) if rem - dt > 0.0 else None

        for sid in self.spell_cooldowns:
            if self.spell_cooldowns[sid] > 0.0:
                self.spell_cooldowns[sid] = max(0.0, self.spell_cooldowns[sid] - dt)

        self.active_beams = [b for b in self.active_beams if (setattr(b, "remaining", b.remaining - dt) or True) and b.remaining > 0.0]
        self.explosions = [ex for ex in self.explosions if (setattr(ex, "remaining", ex.remaining - dt) or True) and ex.remaining > 0.0]

        self.tick_seals(dt)
        # Grand Spells
        if self.active_sun is not None:
            self.active_sun["timer"] -= dt
            self.active_sun["pulse"] += dt
            if self.active_sun["pulse"] >= 0.65:
                self.active_sun["pulse"] = 0.0
                for e in self.enemies:
                    if not e.dead and math.hypot(e.x - self.active_sun["x"], e.y - self.active_sun["y"]) < 10.5:
                        self._damage_enemy(e, 26.0 * self.synergy.damage_mult, EnchantmentType.EMBER, "+SOLAR")
            if self.active_sun["timer"] <= 0.0:
                self.active_sun = None

        if self.active_monstrosity is not None:
            maw = self.active_monstrosity
            maw["timer"] -= dt
            for e in self.enemies:
                dx, dy = maw["x"] - e.x, maw["y"] - e.y
                d = math.hypot(dx, dy)
                if e.dead or d > 8 or not self.clear_path(e.x, e.y, maw["x"], maw["y"]):
                    continue
                if maw["timer"] <= 0:
                    if d <= 3.5:
                        self._damage_enemy(e, 190 * self.synergy.damage_mult, EnchantmentType.NONE, "+DEVOUR")
                        self.hp = min(self.max_hp, self.hp + 8)
                elif d > 0.2:
                    step = min(1, dt * (2 if e.is_boss else 6) / d)
                    nx, ny = e.x + step * dx, e.y + step * dy
                    if not self.is_blocked(nx, ny, 0.35):
                        e.x, e.y = nx, ny
            if maw["timer"] <= 0:
                self.explosions.append(ExplosionBurst(maw["x"], maw["y"], 3.5, PALETTE["abyss_crimson"], 0.5, 0.5))
                self.active_monstrosity = None

        for arc in self.arcs:
            arc.remaining -= dt
        self.arcs = [arc for arc in self.arcs if arc.remaining > 0]
        if self.active_halo_timer > 0.0:
            for e in self.enemies:
                if not e.dead and math.hypot(e.x - self.player_x, e.y - self.player_y) < 2.2:
                    self._damage_enemy(e, 20.0 * self.synergy.damage_mult * dt, EnchantmentType.NONE)

        # Isaac Relic Pedestal Pickups
        for ped in self.pedestals:
            if not ped.collected and math.hypot(ped.x - self.player_x, ped.y - self.player_y) < 1.1:
                ped.collected = True
                self.collect_relic(ped.relic)

        # Tome & Quest Item Pickups
        for t in self.tomes:
            if not t.collected and math.hypot(t.x - self.player_x, t.y - self.player_y) < 1.05:
                t.collected = True
                if t.spell_id is not None:
                    self.unlock_spell(t.spell_id)
                    self.quests.add_notification(f"{PAGES[t.spell_id][0]} page: {t.title}", 3.5)
                    self.quests.record_event("tome_collected", t.id, spell_system=self, weapon_system=self)
                if t.quest_item is not None:
                    self.quests.add_notification(f"Relic Recovered: {t.title}", 3.5)
                    self.quests.record_event("item_collected", t.quest_item, spell_system=self, weapon_system=self)

        # Projectiles (3D trajectories: corkscrew helix, ballistic mortar, 3D homing, tilted orbit, ribbon trails!)
        alive_projs: list[ArenaProjectile] = []
        for p in self.projectiles:
            if self.stasis > 0 and p.source == "enemy":
                alive_projs.append(p)
                continue
            p.remaining -= dt
            p.trail.append((p.x, p.y, p.z))
            if len(p.trail) > 9:
                p.trail.pop(0)

            if p.orbiting and p.source == "player":
                p.orbit_angle += 5.4 * dt
                p.orbit_radius += 1.5 * dt
                p.x = self.player_x + math.cos(p.orbit_angle) * p.orbit_radius
                p.y = self.player_y + math.sin(p.orbit_angle) * p.orbit_radius
                p.z = self.player_z + math.sin(p.orbit_angle * 2.0) * 0.45
            else:
                if p.homing and p.source == "player":
                    best_e, best_d = None, 10.5
                    for e in self.enemies:
                        if not e.dead:
                            d = math.hypot(e.x - p.x, e.y - p.y)
                            if d < best_d:
                                best_e, best_d = e, d
                    if best_e is not None and best_d > 0.05:
                        spd = max(6.5, math.hypot(p.vx, p.vy))
                        tx = (best_e.x - p.x) / best_d * spd
                        ty = (best_e.y - p.y) / best_d * spd
                        p.vx += (tx - p.vx) * min(1.0, 8.5 * dt)
                        p.vy += (ty - p.vy) * min(1.0, 8.5 * dt)
                        target_z = best_e.z + 0.25
                        p.vz += ((target_z - p.z) * 6.0 - p.vz) * min(1.0, 6.0 * dt)

                if p.gravity != 0.0:
                    p.vz -= p.gravity * dt

                # Helical corkscrew lateral & vertical weave for Luminous Quill
                hx, hy, hz = 0.0, 0.0, 0.0
                if p.helix_amp > 0.0:
                    p.helix_phase += 16.0 * dt
                    spd = max(0.1, math.hypot(p.vx, p.vy))
                    perp_x, perp_y = -p.vy / spd, p.vx / spd
                    hx = perp_x * math.cos(p.helix_phase) * p.helix_amp * 5.0 * dt
                    hy = perp_y * math.cos(p.helix_phase) * p.helix_amp * 5.0 * dt
                    hz = math.sin(p.helix_phase) * p.helix_amp * 3.5 * dt

                p.x += p.vx * dt + hx
                p.y += p.vy * dt + hy
                p.z += p.vz * dt + hz

                # Ground bounce / detonation for ballistic mortar shots
                fl_z = self.floor_height_at(p.x, p.y) - 0.35
                if p.gravity > 0.0 and p.z <= fl_z:
                    if p.explosive and p.source == "player":
                        self._explode_at(p.x, p.y, p.damage, p.color)
                    continue

            if p.remaining <= 0.0 or (not p.orbiting and self.is_blocked(p.x, p.y, 0.12)):
                if p.explosive and p.source == "player":
                    self._explode_at(p.x, p.y, p.damage, p.color)
                continue

            hit = False
            if p.source == "player":
                for e in self.enemies:
                    hit_r = (0.90 if e.is_boss else 0.60) * max(1.0, p.scale * 0.65)
                    if not e.dead and math.hypot(e.x - p.x, e.y - p.y) < hit_r:
                        if p.spell_id == SpellId.GALE_SIGIL:
                            e.vz = max(e.vz, 4.0)
                        tag = "+PARRY KILL" if p.parried else ("+HOMING" if p.homing else "")
                        self._damage_enemy(e, p.damage, EnchantmentType.NONE, tag)
                        if p.explosive:
                            self._explode_at(p.x, p.y, p.damage, p.color)
                        hit = True
                        break
            else:
                if math.hypot(self.player_x - p.x, self.player_y - p.y) < 0.5:
                    self._damage_player(p.damage)
                    hit = True
            if not hit:
                alive_projs.append(p)
        self.projectiles = alive_projs

        # Enemies (with readable spacing, attack windup telegraphs, and smooth animation states!)
        cell = int(self.player_x),int(self.player_y)
        if cell != self._route_cell:
            self._route_cell = cell
            self._routes = routes(self.grid,cell)
        alive_enemies = 0
        for e in self.enemies:
            if e.dead:
                continue
            alive_enemies += 1
            if self.stasis > (2.0 if e.is_boss else 0.0):
                continue
            e.anim_time += dt
            e.hurt_timer = max(0.0, e.hurt_timer - dt)
            e.attack_cd = max(0.0, e.attack_cd - dt)
            e.attack_anim_timer = max(0.0, e.attack_anim_timer - dt)
            if e.burn_timer > 0.0:
                e.burn_timer = max(0.0, e.burn_timer - dt)
                self._damage_enemy(e, 9.0 * dt, EnchantmentType.NONE)
                if e.dead:
                    continue
            if e.z > 0.0 or e.vz != 0.0:
                e.vz -= 9.5 * dt
                e.z = max(0.0, e.z + e.vz * dt)
                if e.z == 0.0:
                    e.vz = 0.0

            dx, dy = self.player_x - e.x, self.player_y - e.y
            dist = math.hypot(dx, dy)
            e.facing_yaw = math.atan2(dy, dx)

            visible = self.clear_path(e.x,e.y,self.player_x,self.player_y)
            if not visible:
                e.windup_timer = 0.
            # Telegraph windup before striking/firing so players can react & PARRY!
            if e.windup_timer > 0.0:
                e.windup_timer -= dt
                e.anim_state = "windup"
                if e.windup_timer <= 0.0:
                    e.attack_anim_timer = 0.25
                    e.anim_state = "attack"
                    if dist <= 2.3 and not e.is_boss:
                        self._damage_player(e.damage)
                        e.attack_cd = 1.25
                    elif e.is_boss:
                        self._fire_boss_pattern(e, dx, dy, dist)
                        e.attack_cd = 1.35 if e.phase >= 2 else 1.85
                    else:
                        col = (210, 72, 245) if e.kind == "ink_wraith" else PALETTE["abyss_crimson"]
                        d_safe = max(0.01, dist)
                        self.projectiles.append(
                            ArenaProjectile(
                                e.x, e.y, (dx / d_safe) * 6.8, (dy / d_safe) * 6.8,
                                e.damage * 0.75, 0.28, 2.5, "enemy", col,
                                secondary_color=(255, 148, 62), glow_color=(255, 220, 180),
                                helix_amp=0.16 if e.kind == "ink_wraith" else 0.0,
                                trail=[(e.x, e.y, 0.2)],
                            )
                        )
                        e.attack_cd = 2.3
                continue

            if e.hurt_timer > 0.0:
                e.anim_state = "hurt"
            elif e.attack_anim_timer > 0.0:
                e.anim_state = "attack"
            elif (dist > 1.85 or not visible) and dist < (19.0 if e.is_boss else 14.5):
                e.anim_state = "walk"
                if not visible or not self.clear_path(e.x, e.y, self.player_x, self.player_y, .35):
                    tx,ty = self._routes.get((int(e.x),int(e.y)),cell)
                    dx,dy = tx+.5-e.x,ty+.5-e.y
                    travel = max(.01, math.hypot(dx,dy))
                else:
                    travel = dist
                nx = e.x + (dx / travel) * e.speed * dt
                ny = e.y + (dy / travel) * e.speed * dt
                if not self.is_blocked(nx, e.y, 0.35):
                    e.x = nx
                if not self.is_blocked(e.x, ny, 0.35):
                    e.y = ny
            else:
                e.anim_state = "idle"

            if not visible:
                continue
            if dist <= 2.2 and e.attack_cd <= 0.0:
                e.windup_timer = 0.36
            elif 2.4 < dist < (16.5 if e.is_boss else 11.5) and e.attack_cd <= 0.0 and (
                e.is_boss or e.kind in ("ink_wraith", "eclipse_warden", "hollow_engraver")
            ):
                e.windup_timer = 0.42 if e.is_boss else 0.46

        self.stasis = max(0, self.stasis - dt)

        # Layer Clear -> Open Golden Descent Gate to next deeper ULTRAKILL Layer!
        if alive_enemies == 0 and self.descent_gate is None:
            if self.layer_index < len(SEALS):
                page = tuple(SEALS)[self.layer_index]
                if self.unlock_spell(page):
                    self.quests.add_notification(f"Seal earned  /  {SPELL_CATALOG[page].name}   [T] Bind",4)
            self.descent_gate = (14.0, 2.5)
            self.projectiles.clear()
            self.quests.add_notification("LAYER CLEARED! Enter the Descent Gate north to descend deeper!", 4.5)
            self.style.add("+LAYER CLEARED", 400.0)

        if self.descent_gate is not None:
            gx, gy = self.descent_gate
            if math.hypot(self.player_x - gx, self.player_y - gy) < 1.2:
                if self.layer_index == len(LAYERS)-1:
                    self.completed = True
                    return
                self.hp = min(self.max_hp, self.hp + 40.0)
                self._setup_layer(self.layer_index + 1)
                self.quests.add_notification(f"DESCENDED TO {self.layer_title}", 3.5)

        self.quests.update(dt)

    def _fire_boss_pattern(self, boss: ArenaEnemy, dx: float, dy: float, dist: float) -> None:
        """Multi-pattern telegraphed boss attacks (parryable multicolor volleys, novas, spirals)."""
        base_ang = math.atan2(dy, dx)
        pat = boss.pattern_idx % 3
        boss.pattern_idx += 1

        if pat == 0:
            # Aimed fan spread (3 orbs in Phase 1, 5 orbs in Phase 2)
            n = 5 if boss.phase >= 2 else 3
            for i in range(n):
                ang = base_ang + (i - (n - 1) * 0.5) * 0.24
                self.projectiles.append(
                    ArenaProjectile(
                        boss.x, boss.y, math.cos(ang) * 7.2, math.sin(ang) * 7.2,
                        boss.damage * 0.72, 0.32, 2.8, "enemy",
                        (255, 200, 56) if boss.kind == "eclipse_warden" else (232, 48, 128),
                        secondary_color=(255, 96, 48), glow_color=(128, 224, 255),
                        helix_amp=0.18, helix_phase=i * 1.2,
                        trail=[(boss.x, boss.y, 0.3)],
                    )
                )
        elif pat == 1:
            # Radial Nova Ring (8 orbs in Phase 1, 12 orbs in Phase 2)
            n = 12 if boss.phase >= 2 else 8
            for i in range(n):
                ang = base_ang + i * (math.tau / n)
                self.projectiles.append(
                    ArenaProjectile(
                        boss.x, boss.y, math.cos(ang) * 5.6, math.sin(ang) * 5.6,
                        boss.damage * 0.65, 0.28, 3.0, "enemy",
                        (182, 74, 255), secondary_color=(255, 190, 68), glow_color=(255, 100, 140),
                        trail=[(boss.x, boss.y, 0.25)],
                    )
                )
        else:
            # Heavy ballistic mortar / twin spiral lance
            for s in (-1, 1):
                ang = base_ang + s * 0.14
                self.projectiles.append(
                    ArenaProjectile(
                        boss.x, boss.y, math.cos(ang) * 8.2, math.sin(ang) * 8.2,
                        boss.damage * 0.85, 0.36, 2.6, "enemy",
                        (255, 86, 52), secondary_color=(255, 228, 110), glow_color=(240, 64, 160),
                        vz=2.2, gravity=4.8, scale=1.3,
                        trail=[(boss.x, boss.y, 0.5)],
                    )
                )

    def _damage_player(self, dmg: float) -> None:
        if self.invuln_timer > 0.0:
            return
        if self.oath > 0:
            self.oath = 0.
            self.invuln_timer = .55
            self.burst(ArenaPage.RIPOSTE,self.player_x,self.player_y,6,105,True)
            self.style.add("+OATH KEPT",180)
            return
        if self.active_halo_timer > 0.0:
            dmg *= 0.45
        self.hp -= dmg
        self.invuln_timer = 0.55
        self.screen_flash_timer = 0.22
        self.screen_flash_color = PALETTE["abyss_crimson"]
        self.style.points = max(0.0, self.style.points - 140.0)
        if self.hp <= 0.0:
            self.hp = self.max_hp
            self.mana = self.max_mana
            self.player_x, self.player_y = 14.0, 24.5
            self.quests.add_notification("Returned to the stage entrance", 3.0)

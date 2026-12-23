"""ULTRAKILL x Binding of Isaac 3D Cathedral Arena: multi-elevation depth, Jump Pads,
Slam/Slide/Parry, Style Meter (D..ULTRAKILL), 4 Layers, and stackable Isaac Relic synergies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import random
from typing import Optional
import numpy as np
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.fps.isaac_items import RELIC_CATALOG, IsaacRelic, IsaacSynergyStats
from src.magic.quests import QuestSystem
from src.magic.spells import SPELL_CATALOG


# 4 Distinct Closed Gothic Dungeon Layouts (real architectural variety per layer!)
# 0=open, 1=ashlar stone, 2=fluted pillar, 3=ossuary skull wall, 4=scriptorium bookshelf, 5=iron gate
LAYER_LAYOUTS: list[list[str]] = [
    # Layer I: Nave of Ash — Vaulted pillared cathedral hall with side cloister aisles & gated alcoves
    [
        "11111111111111111111",
        "13000011000011000031",
        "10000000000000000001",
        "10020000000000002001",
        "13000005000050000031",
        "13002000000000020031",
        "10000000000000000001",
        "10200020000002000201",
        "10000000000000000001",
        "11100000000000000111",
        "10000000000000000001",
        "10200020000002000201",
        "10000000000000000001",
        "13002000000000020031",
        "13000005000050000031",
        "10020000000000002001",
        "10000000000000000001",
        "10000000000000000001",
        "13000033000033000031",
        "11111111111111111111",
    ],
    # Layer II: Sunken Scriptorium — Labyrinthine chained-bookshelf stacks & archive corridors
    [
        "11111111111111111111",
        "14400004400440000441",
        "14000000000000000041",
        "10044004000040044001",
        "10040000000000004001",
        "10000020000002000001",
        "14000000044000000041",
        "14044000000000044041",
        "10000005000050000001",
        "10000000000000000001",
        "10000000000000000001",
        "10000005000050000001",
        "14044000000000044041",
        "14000000044000000041",
        "10000020000002000001",
        "10040000000000004001",
        "10044000000000044001",
        "14000000000000000041",
        "14400004400440000441",
        "11111111111111111111",
    ],
    # Layer III: Belfry Catacombs — Concentric octagonal stone rings & ambush buttresses
    [
        "11111111111111111111",
        "11100000000000000111",
        "11000200000000200011",
        "10001110000001110001",
        "10010000000000001001",
        "10010002000020001001",
        "10000000000000000001",
        "10200050000005000201",
        "10000000000000000001",
        "10000000022000000001",
        "10000000000000000001",
        "10200050000005000201",
        "10000000000000000001",
        "10010002000020001001",
        "10010000000000001001",
        "10001110000001110001",
        "11000000000000000011",
        "11000000000000000011",
        "11100000000000000111",
        "11111111111111111111",
    ],
    # Layer IV: Abyssal Ossuary — Skull-walled bone crypts & iron-barred relic cells
    [
        "11111111111111111111",
        "13330003300330003331",
        "13000000000000000031",
        "13055000000000055031",
        "10050003000030005001",
        "10000000000000000001",
        "13003000055000030031",
        "13000000000000000031",
        "13300020000002000331",
        "10000000000000000001",
        "10000000000000000001",
        "13300020000002000331",
        "13000000000000000031",
        "13003000055000030031",
        "10000000000000000001",
        "10050000000000005001",
        "13055000000000055031",
        "13000000000000000031",
        "13330003300330003331",
        "11111111111111111111",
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
    spell_id: Optional[SpellId] = None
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
    spell_id: Optional[SpellId] = None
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


class ArenaWorld:
    """ULTRAKILL x Binding of Isaac 3D FPS arena state."""

    def __init__(self, quests: QuestSystem) -> None:
        self.quests = quests
        self.grid = np.array([[int(ch) for ch in row] for row in ARENA_LAYOUT], dtype=np.int32)
        self.h, self.w = self.grid.shape
        self.floor_heights = self._build_elevation_map()
        self.layer_index: int = 0
        self.style = StyleTracker()
        self._rng = random.Random(42)

        # Player 3D kinetic state
        self.player_x: float = 10.0
        self.player_y: float = 16.5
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

        # Loadout & spellbook
        self.active_weapon: WeaponType = WeaponType.DAGGER
        self.active_enchantment: EnchantmentType = EnchantmentType.EMBER
        self.unlocked_enchantments: list[EnchantmentType] = [EnchantmentType.NONE, EnchantmentType.EMBER]
        self.unlocked_spells: list[SpellId] = [SpellId.LUMINOUS_QUILL]
        self.equipped_spell_idx: int = 0
        self.spell_cooldowns: dict[SpellId, float] = {sid: 0.0 for sid in SpellId}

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
        """Multi-elevation cathedral floor heights (sunken pit, main nave, elevated balconies)."""
        fh = np.zeros((self.h, self.w), dtype=np.float32)
        # Elevated western & eastern choir balconies
        fh[3:17, 1:4] = 0.55
        fh[3:17, 16:19] = 0.55
        # High northern altar sanctum dais
        fh[1:5, 6:14] = 0.45
        # Sunken central ossuary pit
        fh[8:12, 7:13] = -0.25
        return fh

    def floor_height_at(self, x: float, y: float) -> float:
        gx = max(0, min(self.w - 1, int(x)))
        gy = max(0, min(self.h - 1, int(y)))
        return float(self.floor_heights[gy, gx])

    def _setup_layer(self, layer_idx: int) -> None:
        self.layer_index = layer_idx % len(LAYERS)
        self.grid = np.array([[int(ch) for ch in row] for row in LAYER_LAYOUTS[self.layer_index]], dtype=np.int32)
        self.h, self.w = self.grid.shape
        self.descent_gate = None
        scale = 1.0 + layer_idx * 0.28
        self.enemies = [
            ArenaEnemy("ink_wraith", 6.5, 12.5, 55.0 * scale, 55.0 * scale, 1.9, 10.0),
            ArenaEnemy("ink_wraith", 13.5, 12.5, 55.0 * scale, 55.0 * scale, 1.9, 10.0),
            ArenaEnemy("gargoyle", 4.5, 7.5, 65.0 * scale, 65.0 * scale, 2.6, 12.0, z=0.9),
            ArenaEnemy("gargoyle", 15.5, 7.5, 65.0 * scale, 65.0 * scale, 2.6, 12.0, z=0.9),
            ArenaEnemy("censer_knight", 7.5, 5.5, 110.0 * scale, 110.0 * scale, 1.6, 18.0),
            ArenaEnemy("censer_knight", 12.5, 5.5, 110.0 * scale, 110.0 * scale, 1.6, 18.0),
            ArenaEnemy("eclipse_warden", 10.0, 3.2, 260.0 * scale, 260.0 * scale, 1.8, 22.0, is_boss=True),
            ArenaEnemy("hollow_engraver", 10.0, 9.8, 280.0 * scale, 280.0 * scale, 1.5, 24.0, is_boss=True),
        ]

        # Spawn 3 Isaac Treasure Pedestals per layer with uncollected relics
        owned_ids = {r.id for r in self.relics}
        pool = [r for r in RELIC_CATALOG.values() if r.id not in owned_ids]
        if len(pool) < 3:
            pool = list(RELIC_CATALOG.values())
        self._rng.shuffle(pool)
        spots = [(7.5, 14.5), (12.5, 14.5), (10.0, 6.0)]
        self.pedestals = [RelicPedestal(pool[i % len(pool)], sx, sy) for i, (sx, sy) in enumerate(spots)]
        self.player_x, self.player_y = 10.0, 16.5
        self.player_z = self.floor_height_at(self.player_x, self.player_y)
        self.player_vz = 0.0

    def _spawn_tomes(self) -> list[ArenaTome]:
        return [
            ArenaTome("tome_gale_sigil", "Tome of Gale Sigil", 3.5, 15.5, spell_id=SpellId.GALE_SIGIL),
            ArenaTome("tome_iron_bramble", "Tome of Iron Bramble", 16.5, 15.5, spell_id=SpellId.IRON_BRAMBLE),
            ArenaTome("tome_aegis_halo", "Tome of Aegis Halo", 10.0, 13.5, spell_id=SpellId.AEGIS_HALO),
            ArenaTome("item_solar_lens_1", "Eclipsed Solar Lens I", 2.5, 4.5, quest_item="solar_lens"),
            ArenaTome("item_solar_lens_2", "Eclipsed Solar Lens II", 17.5, 4.5, quest_item="solar_lens"),
            ArenaTome("item_forbidden_plate_1", "Forbidden Plate I", 2.5, 11.5, quest_item="forbidden_plate"),
            ArenaTome("item_forbidden_plate_2", "Forbidden Plate II", 17.5, 11.5, quest_item="forbidden_plate"),
        ]

    def _spawn_props(self) -> list[dict]:
        coords = [(7.5, 15.5), (12.5, 15.5), (5.5, 9.5), (14.5, 9.5), (7.5, 3.5), (12.5, 3.5)]
        return [{"kind": "candelabra", "x": x, "y": y} for x, y in coords]

    def collect_relic(self, relic: IsaacRelic) -> None:
        self.relics.append(relic)
        self.synergy = IsaacSynergyStats.from_relics(self.relics)
        if relic.heal_amount > 0.0:
            self.hp = min(self.max_hp, self.hp + relic.heal_amount)
        self.item_banner = (relic.name.upper(), relic.tagline, 3.8)
        self.style.add(f"+RELIC: {relic.name.upper()}", 100.0)

    def apply_customization(self, custom) -> None:
        self.active_weapon = custom.weapon_type
        ench = custom.enchantment_type
        if ench not in self.unlocked_enchantments:
            self.unlocked_enchantments.append(ench)
        self.active_enchantment = ench
        sp = custom.starting_spell
        if sp not in self.unlocked_spells:
            self.unlocked_spells.append(sp)
        self.equipped_spell_idx = self.unlocked_spells.index(sp)

    def unlock_all_showcase(self) -> None:
        for sid in SpellId:
            if sid not in self.unlocked_spells:
                self.unlocked_spells.append(sid)
        for ench in EnchantmentType:
            if ench not in self.unlocked_enchantments:
                self.unlocked_enchantments.append(ench)
        for rid in ("brimstone_chalice", "inner_eye", "spoon_bender", "ipecac_phial"):
            if not any(r.id == rid for r in self.relics):
                self.collect_relic(RELIC_CATALOG[rid])
        self.mana = self.max_mana
        self.quests.add_notification("Showcase: All Grand Spells + Isaac Relics Unlocked!", 3.5)

    def unlock_spell(self, spell_id: SpellId) -> bool:
        if spell_id not in self.unlocked_spells:
            self.unlocked_spells.append(spell_id)
            return True
        return False

    def unlock_enchantment(self, ench: EnchantmentType) -> None:
        if ench not in self.unlocked_enchantments:
            self.unlocked_enchantments.append(ench)

    @property
    def equipped_spell(self) -> SpellId:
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
        spell_id: Optional[SpellId],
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
        elif spell_id == SpellId.LUMINOUS_QUILL:
            # Corkscrew helical ink-lance!
            helix_amp = 0.24
        elif spell_id == SpellId.IRON_BRAMBLE:
            # Ground-hugging thorn eruption wave!
            start_z = self.floor_height_at(self.player_x, self.player_y) - 0.15
            pitch_vz = 0.0
        elif spell_id == SpellId.GALE_SIGIL:
            # Rising cyclone vortex!
            pitch_vz += 1.6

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
                    remaining=1.9 if not self.synergy.orbiting else 2.6,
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

    def cast_equipped_spell(self, ink_color: tuple[int, int, int]) -> bool:
        sid = self.equipped_spell
        sdef = SPELL_CATALOG[sid]
        if self.spell_cooldowns.get(sid, 0.0) > 0.0 or self.mana < sdef.mana_cost:
            return False

        self.mana -= sdef.mana_cost
        self.spell_cooldowns[sid] = sdef.cooldown / self.synergy.fire_rate_mult
        self.cast_anim_timer = 0.26
        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)
        dmg_mult = self.synergy.damage_mult

        if sid == SpellId.LUMINOUS_QUILL:
            if self.synergy.brimstone:
                self._fire_brimstone_beam(cos_y, sin_y, 32.0 * dmg_mult)
            else:
                self._spawn_player_projectile(cos_y, sin_y, 13.5, 30.0 * dmg_mult, ink_color, sid)
        elif sid == SpellId.GALE_SIGIL:
            self.player_vz = max(self.player_vz, 5.2)
            self.style.add("+GALE VAULT", 60.0)
            self._spawn_player_projectile(cos_y, sin_y, 8.8, 26.0 * dmg_mult, PALETTE["glyph_silver"], sid)
            for e in self.enemies:
                if not e.dead:
                    dx, dy = e.x - self.player_x, e.y - self.player_y
                    d = math.hypot(dx, dy)
                    if d < 4.8 and d > 0.01:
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
            self.active_monstrosity = {"x": self.player_x + cos_y * 4.5, "y": self.player_y + sin_y * 4.5, "timer": 6.5, "slam": 0.0}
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
        enemy.hp -= dmg
        enemy.hurt_timer = 0.14
        self.hit_marker_timer = 0.16
        if ench == EnchantmentType.EMBER:
            enemy.burn_timer = 3.0
        airborne = self.player_z > self.floor_height_at(self.player_x, self.player_y) + 0.35 or enemy.z > 0.35
        if enemy.hp <= 0.0:
            enemy.dead = True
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
            self.active_monstrosity["timer"] -= dt
            self.active_monstrosity["slam"] += dt
            if self.active_monstrosity["slam"] >= 0.85:
                self.active_monstrosity["slam"] = 0.0
                for e in self.enemies:
                    if not e.dead and math.hypot(e.x - self.active_monstrosity["x"], e.y - self.active_monstrosity["y"]) < 9.5:
                        self._damage_enemy(e, 38.0 * self.synergy.damage_mult, EnchantmentType.NONE, "+ABYSS")
            if self.active_monstrosity["timer"] <= 0.0:
                self.active_monstrosity = None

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
                    self.quests.add_notification(f"Tome Acquired: {t.title}", 3.5)
                    self.quests.record_event("tome_collected", t.id, spell_system=self, weapon_system=self)
                if t.quest_item is not None:
                    self.quests.add_notification(f"Relic Recovered: {t.title}", 3.5)
                    self.quests.record_event("item_collected", t.quest_item, spell_system=self, weapon_system=self)

        # Projectiles (3D trajectories: corkscrew helix, ballistic mortar, 3D homing, tilted orbit, ribbon trails!)
        alive_projs: list[ArenaProjectile] = []
        for p in self.projectiles:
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
        alive_enemies = 0
        for e in self.enemies:
            if e.dead:
                continue
            alive_enemies += 1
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

            # Telegraph windup before striking/firing so players can react & PARRY!
            if e.windup_timer > 0.0:
                e.windup_timer -= dt
                e.anim_state = "windup"
                if e.windup_timer <= 0.0:
                    e.attack_anim_timer = 0.25
                    e.anim_state = "attack"
                    if dist <= 2.1:
                        self._damage_player(e.damage)
                        e.attack_cd = 1.25
                    else:
                        col = PALETTE["solar_gold"] if e.kind == "eclipse_warden" else PALETTE["abyss_crimson"]
                        d_safe = max(0.01, dist)
                        self.projectiles.append(
                            ArenaProjectile(e.x, e.y, (dx / d_safe) * 6.4, (dy / d_safe) * 6.4, e.damage * 0.75, 0.25, 2.4, "enemy", col)
                        )
                        e.attack_cd = 1.85 if e.is_boss else 2.4
                continue

            if e.hurt_timer > 0.0:
                e.anim_state = "hurt"
            elif e.attack_anim_timer > 0.0:
                e.anim_state = "attack"
            elif 1.85 < dist < 13.5:
                e.anim_state = "walk"
                nx = e.x + (dx / dist) * e.speed * dt
                ny = e.y + (dy / dist) * e.speed * dt
                if not self.is_blocked(nx, e.y, 0.35):
                    e.x = nx
                if not self.is_blocked(e.x, ny, 0.35):
                    e.y = ny
            else:
                e.anim_state = "idle"

            if dist <= 1.95 and e.attack_cd <= 0.0:
                e.windup_timer = 0.38
            elif 3.2 < dist < 10.5 and e.attack_cd <= 0.0 and e.kind in ("ink_wraith", "eclipse_warden", "hollow_engraver"):
                e.windup_timer = 0.45

        # Layer Clear -> Open Golden Descent Gate to next deeper ULTRAKILL Layer!
        if alive_enemies == 0 and self.descent_gate is None:
            self.descent_gate = (10.0, 2.5)
            self.quests.add_notification(f"LAYER CLEARED! Enter the Descent Gate north to descend deeper!", 4.5)
            self.style.add("+LAYER CLEARED", 400.0)

        if self.descent_gate is not None:
            gx, gy = self.descent_gate
            if math.hypot(self.player_x - gx, self.player_y - gy) < 1.2:
                self.hp = min(self.max_hp, self.hp + 40.0)
                self._setup_layer(self.layer_index + 1)
                self.quests.add_notification(f"DESCENDED TO {self.layer_title}", 3.5)

        self.quests.update(dt)

    def _damage_player(self, dmg: float) -> None:
        if self.invuln_timer > 0.0:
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
            self.player_x, self.player_y = 10.0, 16.5
            self.quests.add_notification("Re-etched at the Cathedral Nave", 3.0)

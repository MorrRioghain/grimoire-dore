"""3D Cathedral Mage Arena map, enemies, bosses, tomes, quests, and 3D spell projectiles."""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from typing import Optional
import numpy as np
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.magic.quests import QuestSystem
from src.magic.spells import SPELL_CATALOG


# 20x20 Gothic Cathedral Mage Arena
# 0=open, 1=ashlar stone, 2=fluted pillar, 3=ossuary skull wall, 4=scriptorium bookshelf, 5=iron gate
ARENA_LAYOUT = [
    "11111111111111111111",
    "13000044000044000031",
    "10020000000000002001",
    "10000000200200000001",
    "14000000000000000041",
    "14002000000000020041",
    "10000005000050000001",
    "10000000000000000001",
    "10200000022000000201",
    "10000000000000000001",
    "10000000000000000001",
    "10200000022000000201",
    "10000000000000000001",
    "10000005000050000001",
    "13002000000000020031",
    "13000000000000000031",
    "10000000200200000001",
    "10020000000000002001",
    "13000033000033000031",
    "11111111111111111111",
]


@dataclass
class ArenaEnemy:
    kind: str
    x: float
    y: float
    hp: float
    max_hp: float
    speed: float
    damage: float
    is_boss: bool = False
    hurt_timer: float = 0.0
    burn_timer: float = 0.0
    attack_cd: float = 0.8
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


class ArenaWorld:
    """First-person 3D Mage Arena state, physics, combat, spells, and quest progression."""

    def __init__(self, quests: QuestSystem) -> None:
        self.quests = quests
        self.grid = np.array([[int(ch) for ch in row] for row in ARENA_LAYOUT], dtype=np.int32)
        self.h, self.w = self.grid.shape

        # Player 3D state
        self.player_x: float = 10.0
        self.player_y: float = 16.5
        self.player_z: float = 0.0
        self.player_vz: float = 0.0
        self.player_yaw: float = -math.pi * 0.5  # Facing north into the grand nave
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

        # Loadout & spellbook
        self.active_weapon: WeaponType = WeaponType.DAGGER
        self.active_enchantment: EnchantmentType = EnchantmentType.EMBER
        self.unlocked_enchantments: list[EnchantmentType] = [
            EnchantmentType.NONE,
            EnchantmentType.EMBER,
        ]
        self.unlocked_spells: list[SpellId] = [SpellId.LUMINOUS_QUILL]
        self.equipped_spell_idx: int = 0
        self.spell_cooldowns: dict[SpellId, float] = {sid: 0.0 for sid in SpellId}

        # Animation & feedback timers
        self.swing_anim_timer: float = 0.0
        self.cast_anim_timer: float = 0.0
        self.hit_marker_timer: float = 0.0
        self.screen_flash_timer: float = 0.0
        self.screen_flash_color: tuple[int, int, int] = PALETTE["abyss_crimson"]

        # Active Grand Spells & Halo
        self.active_sun: Optional[dict] = None
        self.active_monstrosity: Optional[dict] = None
        self.active_halo_timer: float = 0.0

        self.projectiles: list[ArenaProjectile] = []
        self.enemies: list[ArenaEnemy] = self._spawn_enemies()
        self.tomes: list[ArenaTome] = self._spawn_tomes()
        self.props: list[dict] = self._spawn_props()

        # Auto-start the 3 grand quests so objectives track immediately in the arena
        self.quests.start_quest("quest_archivist_tomes")
        self.quests.start_quest("quest_sol_invictus")
        self.quests.start_quest("quest_abyssus")

    def _spawn_enemies(self) -> list[ArenaEnemy]:
        return [
            ArenaEnemy("ink_wraith", 6.5, 12.5, 55.0, 55.0, 1.8, 10.0),
            ArenaEnemy("ink_wraith", 13.5, 12.5, 55.0, 55.0, 1.8, 10.0),
            ArenaEnemy("gargoyle", 4.5, 7.5, 65.0, 65.0, 2.5, 12.0),
            ArenaEnemy("gargoyle", 15.5, 7.5, 65.0, 65.0, 2.5, 12.0),
            ArenaEnemy("censer_knight", 7.5, 5.5, 110.0, 110.0, 1.5, 18.0),
            ArenaEnemy("censer_knight", 12.5, 5.5, 110.0, 110.0, 1.5, 18.0),
            ArenaEnemy("eclipse_warden", 10.0, 3.2, 260.0, 260.0, 1.7, 22.0, is_boss=True),
            ArenaEnemy("hollow_engraver", 10.0, 9.8, 280.0, 280.0, 1.4, 24.0, is_boss=True),
        ]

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
        coords = [
            (7.5, 15.5), (12.5, 15.5),
            (5.5, 9.5), (14.5, 9.5),
            (7.5, 3.5), (12.5, 3.5),
        ]
        return [{"kind": "candelabra", "x": x, "y": y} for x, y in coords]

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
        self.mana = self.max_mana
        self.quests.add_notification("Showcase: All Grand Spells & Enchantments Unlocked!", 3.5)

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

    def move_player(self, forward: float, strafe: float, jump: bool, dash: bool, dt: float) -> None:
        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)
        mv_x = cos_y * forward - sin_y * strafe
        mv_y = sin_y * forward + cos_y * strafe
        mag = math.hypot(mv_x, mv_y)
        if mag > 0.001:
            mv_x /= mag
            mv_y /= mag
        self.is_moving = mag > 0.05 and self.player_z <= 0.01

        if dash and self.dash_cd <= 0.0:
            self.dash_timer = 0.16
            self.dash_cd = 0.65
            dx = mv_x if mag > 0.05 else cos_y
            dy = mv_y if mag > 0.05 else sin_y
            self.dash_vx = dx * 12.5
            self.dash_vy = dy * 12.5

        if self.dash_timer > 0.0:
            vx, vy = self.dash_vx, self.dash_vy
        else:
            speed = 4.6
            vx, vy = mv_x * speed, mv_y * speed

        nx = self.player_x + vx * dt
        if not self.is_blocked(nx, self.player_y):
            self.player_x = nx
        ny = self.player_y + vy * dt
        if not self.is_blocked(self.player_x, ny):
            self.player_y = ny

        # Vertical jump (Witch Hat Atelier agile hop)
        if jump and self.player_z <= 0.001:
            self.player_vz = 3.2
        self.player_vz -= 9.5 * dt
        self.player_z += self.player_vz * dt
        if self.player_z < 0.0:
            self.player_z = 0.0
            self.player_vz = 0.0

    def melee_attack(self) -> None:
        if self.swing_anim_timer > 0.05:
            return
        self.swing_anim_timer = 0.24 if self.active_weapon == WeaponType.DAGGER else 0.36
        reach = 2.6 if self.active_weapon == WeaponType.DAGGER else 3.6
        dmg = 24.0 if self.active_weapon == WeaponType.DAGGER else 42.0
        if self.active_enchantment == EnchantmentType.EMBER:
            dmg += 8.0

        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)
        if self.active_enchantment == EnchantmentType.BLINK:
            bx = self.player_x + cos_y * 1.4
            by = self.player_y + sin_y * 1.4
            if not self.is_blocked(bx, by):
                self.player_x, self.player_y = bx, by

        if self.active_enchantment == EnchantmentType.AETHER:
            self.projectiles.append(
                ArenaProjectile(
                    self.player_x + cos_y * 0.5,
                    self.player_y + sin_y * 0.5,
                    cos_y * 11.0,
                    sin_y * 11.0,
                    18.0,
                    0.4,
                    0.9,
                    "player",
                    PALETTE["solar_white"],
                )
            )

        for e in self.enemies:
            if e.dead:
                continue
            dx, dy = e.x - self.player_x, e.y - self.player_y
            dist = math.hypot(dx, dy)
            if dist <= reach and dist > 0.001:
                dot = (dx / dist) * cos_y + (dy / dist) * sin_y
                if dot > 0.45:
                    self._damage_enemy(e, dmg, self.active_enchantment)
                    if self.active_enchantment == EnchantmentType.AETHER:
                        self.mana = min(self.max_mana, self.mana + 10.0)
                    if self.active_enchantment == EnchantmentType.GRAVITY:
                        e.x -= (dx / dist) * 0.4
                        e.y -= (dy / dist) * 0.4

    def cast_equipped_spell(self, ink_color: tuple[int, int, int]) -> bool:
        sid = self.equipped_spell
        sdef = SPELL_CATALOG[sid]
        if self.spell_cooldowns.get(sid, 0.0) > 0.0 or self.mana < sdef.mana_cost:
            return False

        self.mana -= sdef.mana_cost
        self.spell_cooldowns[sid] = sdef.cooldown
        self.cast_anim_timer = 0.28
        cos_y, sin_y = math.cos(self.player_yaw), math.sin(self.player_yaw)

        if sid == SpellId.LUMINOUS_QUILL:
            self.projectiles.append(
                ArenaProjectile(
                    self.player_x + cos_y * 0.5,
                    self.player_y + sin_y * 0.5,
                    cos_y * 13.0,
                    sin_y * 13.0,
                    30.0,
                    0.35,
                    1.6,
                    "player",
                    ink_color,
                    sid,
                )
            )
        elif sid == SpellId.GALE_SIGIL:
            self.player_vz = max(self.player_vz, 4.4)
            for e in self.enemies:
                if not e.dead:
                    dx, dy = e.x - self.player_x, e.y - self.player_y
                    d = math.hypot(dx, dy)
                    if d < 4.5 and d > 0.01:
                        self._damage_enemy(e, 22.0, EnchantmentType.NONE)
                        nx = e.x + (dx / d) * 1.4
                        ny = e.y + (dy / d) * 1.4
                        if not self.is_blocked(nx, ny):
                            e.x, e.y = nx, ny
        elif sid == SpellId.IRON_BRAMBLE:
            for offset in (-0.22, 0.0, 0.22):
                a = self.player_yaw + offset
                self.projectiles.append(
                    ArenaProjectile(
                        self.player_x + math.cos(a) * 0.6,
                        self.player_y + math.sin(a) * 0.6,
                        math.cos(a) * 9.5,
                        math.sin(a) * 9.5,
                        28.0,
                        0.45,
                        1.1,
                        "player",
                        PALETTE["parchment"],
                        sid,
                    )
                )
        elif sid == SpellId.AEGIS_HALO:
            self.active_halo_timer = 6.0
        elif sid == SpellId.SUMMON_SUN:
            self.active_sun = {
                "x": self.player_x + cos_y * 5.0,
                "y": self.player_y + sin_y * 5.0,
                "timer": 6.5,
                "pulse": 0.0,
            }
            self.quests.add_notification("SOL INVICTUS — The Sun Descends!", 3.2)
        elif sid == SpellId.SUMMON_MONSTROSITY:
            self.active_monstrosity = {
                "x": self.player_x + cos_y * 4.5,
                "y": self.player_y + sin_y * 4.5,
                "timer": 6.5,
                "slam": 0.0,
            }
            self.quests.add_notification("ABYSSUS — Ancient Monstrosity Rises!", 3.2)
        return True

    def _damage_enemy(self, enemy: ArenaEnemy, dmg: float, ench: EnchantmentType) -> None:
        if enemy.dead:
            return
        enemy.hp -= dmg
        enemy.hurt_timer = 0.14
        self.hit_marker_timer = 0.16
        if ench == EnchantmentType.EMBER:
            enemy.burn_timer = 3.0
        if enemy.hp <= 0.0:
            enemy.dead = True
            self.quests.record_event("enemy_killed", enemy.kind, spell_system=self, weapon_system=self)

    def update(self, dt: float) -> None:
        self.mana = min(self.max_mana, self.mana + 9.0 * dt)
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.dash_timer = max(0.0, self.dash_timer - dt)
        self.dash_cd = max(0.0, self.dash_cd - dt)
        self.swing_anim_timer = max(0.0, self.swing_anim_timer - dt)
        self.cast_anim_timer = max(0.0, self.cast_anim_timer - dt)
        self.hit_marker_timer = max(0.0, self.hit_marker_timer - dt)
        self.screen_flash_timer = max(0.0, self.screen_flash_timer - dt)
        self.active_halo_timer = max(0.0, self.active_halo_timer - dt)
        for sid in self.spell_cooldowns:
            if self.spell_cooldowns[sid] > 0.0:
                self.spell_cooldowns[sid] = max(0.0, self.spell_cooldowns[sid] - dt)

        # Grand Spells DoT / AoE pulses
        if self.active_sun is not None:
            self.active_sun["timer"] -= dt
            self.active_sun["pulse"] += dt
            if self.active_sun["pulse"] >= 0.65:
                self.active_sun["pulse"] = 0.0
                for e in self.enemies:
                    if not e.dead and math.hypot(e.x - self.active_sun["x"], e.y - self.active_sun["y"]) < 10.5:
                        self._damage_enemy(e, 26.0, EnchantmentType.EMBER)
            if self.active_sun["timer"] <= 0.0:
                self.active_sun = None

        if self.active_monstrosity is not None:
            self.active_monstrosity["timer"] -= dt
            self.active_monstrosity["slam"] += dt
            if self.active_monstrosity["slam"] >= 0.85:
                self.active_monstrosity["slam"] = 0.0
                for e in self.enemies:
                    if not e.dead and math.hypot(e.x - self.active_monstrosity["x"], e.y - self.active_monstrosity["y"]) < 9.5:
                        self._damage_enemy(e, 38.0, EnchantmentType.NONE)
            if self.active_monstrosity["timer"] <= 0.0:
                self.active_monstrosity = None

        # Aegis Halo damages nearby foes
        if self.active_halo_timer > 0.0:
            for e in self.enemies:
                if not e.dead and math.hypot(e.x - self.player_x, e.y - self.player_y) < 2.1:
                    self._damage_enemy(e, 18.0 * dt, EnchantmentType.NONE)

        # Tome & Relic pickups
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

        # Update projectiles
        alive_projs: list[ArenaProjectile] = []
        for p in self.projectiles:
            p.remaining -= dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            if p.remaining <= 0.0 or self.is_blocked(p.x, p.y, 0.12):
                continue
            hit = False
            if p.source == "player":
                for e in self.enemies:
                    if not e.dead and math.hypot(e.x - p.x, e.y - p.y) < (0.85 if e.is_boss else 0.55):
                        self._damage_enemy(e, p.damage, EnchantmentType.NONE)
                        hit = True
                        break
            else:
                if math.hypot(self.player_x - p.x, self.player_y - p.y) < 0.5:
                    self._damage_player(p.damage)
                    hit = True
            if not hit:
                alive_projs.append(p)
        self.projectiles = alive_projs

        # Update Enemies
        for e in self.enemies:
            if e.dead:
                continue
            e.hurt_timer = max(0.0, e.hurt_timer - dt)
            e.attack_cd = max(0.0, e.attack_cd - dt)
            if e.burn_timer > 0.0:
                e.burn_timer = max(0.0, e.burn_timer - dt)
                self._damage_enemy(e, 8.0 * dt, EnchantmentType.NONE)
                if e.dead:
                    continue

            dx, dy = self.player_x - e.x, self.player_y - e.y
            dist = math.hypot(dx, dy)
            if 1.15 < dist < 11.0:
                nx = e.x + (dx / dist) * e.speed * dt
                ny = e.y + (dy / dist) * e.speed * dt
                if not self.is_blocked(nx, e.y, 0.35):
                    e.x = nx
                if not self.is_blocked(e.x, ny, 0.35):
                    e.y = ny
            if dist <= 1.35 and e.attack_cd <= 0.0:
                self._damage_player(e.damage)
                e.attack_cd = 1.15
            elif 3.0 < dist < 9.5 and e.attack_cd <= 0.0 and e.kind in ("ink_wraith", "eclipse_warden", "hollow_engraver"):
                col = PALETTE["solar_gold"] if e.kind == "eclipse_warden" else PALETTE["abyss_crimson"]
                self.projectiles.append(
                    ArenaProjectile(
                        e.x, e.y, (dx / dist) * 6.0, (dy / dist) * 6.0,
                        e.damage * 0.75, 0.25, 2.2, "enemy", col,
                    )
                )
                e.attack_cd = 1.8 if e.is_boss else 2.4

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
        if self.hp <= 0.0:
            self.hp = self.max_hp
            self.mana = self.max_mana
            self.player_x, self.player_y = 10.0, 16.5
            self.quests.add_notification("Re-etched at the Cathedral Nave", 3.0)

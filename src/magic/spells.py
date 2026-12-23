"""Spellbook catalog, casting logic, and Grand Forbidden Spells for Grimoire Doré."""

from __future__ import annotations

import math
from typing import Any, Optional

import pygame

from src.config import PALETTE
from src.contracts import (
    Hitbox,
    LightSource,
    SpellDefinition,
    SpellId,
    SpellProjectile,
    SpellTier,
)

SPELL_CATALOG: dict[SpellId, SpellDefinition] = {
    SpellId.LUMINOUS_QUILL: SpellDefinition(
        id=SpellId.LUMINOUS_QUILL,
        name="Luminous Quill",
        tier=SpellTier.CANTRIP,
        mana_cost=10.0,
        cooldown=0.35,
        description=(
            "Draws a piercing lance of silvered ink that skewers foes along "
            "a razor-straight engraving line."
        ),
        lore=(
            "First stroke taught to every apprentice of the Nave: a single "
            "burin-cut of starlight drawn across the dark plate, swift as a "
            "scribe's correction."
        ),
        accent_color=PALETTE["vellum"],
        quest_required=None,
    ),
    SpellId.GALE_SIGIL: SpellDefinition(
        id=SpellId.GALE_SIGIL,
        name="Gale Sigil",
        tier=SpellTier.CANTRIP,
        mana_cost=16.0,
        cooldown=1.1,
        description=(
            "Inscribes an upward wind vortex beneath the caster, boosting "
            "aerial ascent and hurling nearby enemies skyward."
        ),
        lore=(
            "Recovered from the high clerestory of the Nave of Ash, where "
            "draughts howl through shattered lancet windows like a choir of "
            "paper wings."
        ),
        accent_color=PALETTE["glyph_silver"],
        quest_required=None,
    ),
    SpellId.IRON_BRAMBLE: SpellDefinition(
        id=SpellId.IRON_BRAMBLE,
        name="Iron Bramble",
        tier=SpellTier.ARCANE,
        mana_cost=22.0,
        cooldown=1.8,
        description=(
            "Erupts a creeping hedgerow of crosshatched iron thorns along "
            "the stone floor, impaling enemies in its path."
        ),
        lore=(
            "Pressed between damp folios of the Sunken Scriptorium, these "
            "woodcut briars still drink iron-gall ink and sprout wherever "
            "the ground is scratched."
        ),
        accent_color=PALETTE["ember_orange"],
        quest_required=None,
    ),
    SpellId.AEGIS_HALO: SpellDefinition(
        id=SpellId.AEGIS_HALO,
        name="Aegis Halo",
        tier=SpellTier.ARCANE,
        mana_cost=28.0,
        cooldown=6.0,
        description=(
            "Conjures three orbiting engraved glyph rings for 5s that ward "
            "the caster and lacerate approaching foes."
        ),
        lore=(
            "Etched in concentric brass circles atop the Belfry of Eclipses, "
            "where bell-ringers once wore halos of scripture to keep the "
            "gargoyles at bay."
        ),
        accent_color=PALETTE["solar_gold"],
        quest_required=None,
    ),
    SpellId.SUMMON_SUN: SpellDefinition(
        id=SpellId.SUMMON_SUN,
        name="Sol Invictus",
        tier=SpellTier.GRAND_FORBIDDEN,
        mana_cost=55.0,
        cooldown=12.0,
        description=(
            "Summons a blazing miniature Sun overhead for 6.5s that floods "
            "the chamber with blinding chiaroscuro light, unleashing rotating "
            "solar flares and gravity-heatwave pulses across all foes."
        ),
        lore=(
            "Sealed behind three eclipsed lenses by the Solar Anchorite. "
            "No woodblock was meant to bear so much white space: when inked "
            "in reverse, the plate burns until every shadow turns to ash."
        ),
        accent_color=PALETTE["solar_gold"],
        quest_required="quest_sol_invictus",
    ),
    SpellId.SUMMON_MONSTROSITY: SpellDefinition(
        id=SpellId.SUMMON_MONSTROSITY,
        name="Abyssus, Leviathan of the Deep Plate",
        tier=SpellTier.GRAND_FORBIDDEN,
        mana_cost=55.0,
        cooldown=12.0,
        description=(
            "Tears open an abyssal rift for 6.5s, summoning a colossal "
            "crosshatched eldritch monstrosity whose slamming tentacles and "
            "abyssal shockwaves crush enemies across the arena."
        ),
        lore=(
            "Carved too deeply into copper by the Blind Engraver until the "
            "acid bit clean through the metal into the gulf beneath. What "
            "answers the ink is older than the cathedral itself."
        ),
        accent_color=PALETTE["abyss_crimson"],
        quest_required="quest_abyssus",
    ),
}


def _normalize_aim(aim_x: float, aim_y: float, facing: int) -> tuple[float, float]:
    mag = math.hypot(aim_x, aim_y)
    if mag < 1e-4:
        return (1.0 if facing >= 0 else -1.0, 0.0)
    return (aim_x / mag, aim_y / mag)


def _spend_player_mana(player: Any, amount: float) -> bool:
    if hasattr(player, "spend_mana"):
        return bool(player.spend_mana(amount))
    if getattr(player, "mana", 0.0) < amount:
        return False
    player.mana -= amount
    return True


class SpellSystem:
    """Manages unlocked spells, cooldowns, projectiles, and Grand Forbidden summons."""

    HALO_DURATION = 5.0
    GRAND_SPELL_DURATION = 6.5

    def __init__(self) -> None:
        self.unlocked_spells: list[SpellId] = [SpellId.LUMINOUS_QUILL]
        self.equipped_index: int = 0
        self.cooldowns: dict[SpellId, float] = {sid: 0.0 for sid in SpellId}
        self.projectiles: list[SpellProjectile] = []
        self.active_sun: Optional[dict[str, Any]] = None
        self.active_monstrosity: Optional[dict[str, Any]] = None
        self.active_halo_timer: float = 0.0
        self._halo_angle: float = 0.0
        self._halo_tick_timer: float = 0.0

    def equipped_spell(self) -> SpellDefinition:
        if not self.unlocked_spells:
            self.unlocked_spells.append(SpellId.LUMINOUS_QUILL)
            self.equipped_index = 0
        idx = max(0, min(self.equipped_index, len(self.unlocked_spells) - 1))
        self.equipped_index = idx
        return SPELL_CATALOG[self.unlocked_spells[idx]]

    def select_spell(self, index: int) -> None:
        if 0 <= index < len(self.unlocked_spells):
            self.equipped_index = index

    def cycle_spell(self) -> None:
        if self.unlocked_spells:
            self.equipped_index = (self.equipped_index + 1) % len(self.unlocked_spells)

    def unlock_spell(self, spell_id: SpellId) -> bool:
        if spell_id in self.unlocked_spells:
            return False
        self.unlocked_spells.append(spell_id)
        return True

    def can_cast(self, spell_id: SpellId, player_mana: float) -> bool:
        if spell_id not in self.unlocked_spells:
            return False
        if self.cooldowns.get(spell_id, 0.0) > 0.0:
            return False
        defn = SPELL_CATALOG[spell_id]
        return player_mana >= defn.mana_cost

    def cast(
        self,
        player: Any,
        aim_x: float,
        aim_y: float,
        spell_id: Optional[SpellId] = None,
    ) -> dict[str, Any]:
        sid = spell_id if spell_id is not None else self.equipped_spell().id
        defn = SPELL_CATALOG[sid]
        player_mana = float(getattr(player, "mana", 0.0))

        if sid not in self.unlocked_spells:
            return {
                "cast": False,
                "spell_id": sid,
                "screen_shake": 0.0,
                "hitboxes": [],
                "message": f"{defn.name} is not yet inscribed in your grimoire.",
            }
        if self.cooldowns.get(sid, 0.0) > 0.0:
            return {
                "cast": False,
                "spell_id": sid,
                "screen_shake": 0.0,
                "hitboxes": [],
                "message": f"{defn.name} is still recharging.",
            }
        if player_mana < defn.mana_cost or not _spend_player_mana(player, defn.mana_cost):
            return {
                "cast": False,
                "spell_id": sid,
                "screen_shake": 0.0,
                "hitboxes": [],
                "message": f"Not enough mana for {defn.name}.",
            }

        self.cooldowns[sid] = defn.cooldown
        facing = int(getattr(player, "facing", 1)) or 1
        dx, dy = _normalize_aim(aim_x, aim_y, facing)
        cx, cy = float(player.rect.centerx), float(player.rect.centery)

        hitboxes: list[Hitbox] = []
        screen_shake = 2.0
        message = f"Cast {defn.name}"

        if sid == SpellId.LUMINOUS_QUILL:
            speed = 860.0
            self.projectiles.append(
                SpellProjectile(
                    x=cx + dx * 22.0,
                    y=cy + dy * 14.0,
                    vx=dx * speed,
                    vy=dy * speed,
                    radius=11.0,
                    damage=24.0,
                    spell_id=sid,
                    remaining=0.9,
                    max_life=0.9,
                    source="player",
                    piercing=True,
                )
            )
            screen_shake = 3.0

        elif sid == SpellId.GALE_SIGIL:
            # Upward wind vortex: boosts player jump and launches nearby enemies
            if hasattr(player, "vy"):
                player.vy = min(float(player.vy), -640.0)
            if hasattr(player, "on_ground"):
                player.on_ground = False
            vortex_rect = pygame.Rect(int(cx - 72), int(cy - 68), 144, 136)
            hitboxes.append(
                Hitbox(
                    rect=vortex_rect,
                    damage=16.0,
                    knockback_x=dx * 80.0,
                    knockback_y=-520.0,
                    source="player",
                    spell_id=sid,
                    remaining=0.18,
                    piercing=True,
                )
            )
            for offset in (-26.0, 26.0):
                self.projectiles.append(
                    SpellProjectile(
                        x=cx + offset,
                        y=float(player.rect.bottom) - 6.0,
                        vx=offset * 1.4,
                        vy=-380.0,
                        radius=16.0,
                        damage=12.0,
                        spell_id=sid,
                        remaining=0.45,
                        max_life=0.45,
                        source="player",
                        piercing=True,
                        extra={"vortex": True},
                    )
                )
            screen_shake = 5.0

        elif sid == SpellId.IRON_BRAMBLE:
            horiz = 1 if dx >= 0 else -1
            ground_y = float(player.rect.bottom)
            # Immediate first thorn burst + creeping woodcut thorns along the ground
            first_rect = pygame.Rect(int(cx + horiz * 28 - 22), int(ground_y - 54), 44, 54)
            hitboxes.append(
                Hitbox(
                    rect=first_rect,
                    damage=28.0,
                    knockback_x=horiz * 160.0,
                    knockback_y=-240.0,
                    source="player",
                    spell_id=sid,
                    remaining=0.22,
                    piercing=True,
                )
            )
            for i in range(1, 5):
                delay = i * 0.08
                self.projectiles.append(
                    SpellProjectile(
                        x=cx + horiz * (48.0 + i * 54.0),
                        y=ground_y - 24.0,
                        vx=0.0,
                        vy=0.0,
                        radius=22.0,
                        damage=26.0,
                        spell_id=sid,
                        remaining=0.42 + delay,
                        max_life=0.42 + delay,
                        source="player",
                        piercing=True,
                        extra={"delay": delay, "dir": horiz, "thorn_index": i},
                    )
                )
            screen_shake = 6.5

        elif sid == SpellId.AEGIS_HALO:
            self.active_halo_timer = self.HALO_DURATION
            self._halo_tick_timer = 0.0
            halo_rect = pygame.Rect(int(cx - 76), int(cy - 76), 152, 152)
            hitboxes.append(
                Hitbox(
                    rect=halo_rect,
                    damage=18.0,
                    knockback_x=0.0,
                    knockback_y=-140.0,
                    source="player",
                    spell_id=sid,
                    remaining=0.16,
                    piercing=True,
                )
            )
            screen_shake = 4.0

        elif sid == SpellId.SUMMON_SUN:
            sun_x = cx
            sun_y = cy - 170.0
            self.active_sun = {
                "x": sun_x,
                "y": sun_y,
                "timer": self.GRAND_SPELL_DURATION,
                "max_timer": self.GRAND_SPELL_DURATION,
                "radius": 88.0,
                "pulse_timer": 0.0,
                "angle": 0.0,
            }
            burst_rect = pygame.Rect(int(sun_x - 320), int(sun_y - 200), 640, 480)
            hitboxes.append(
                Hitbox(
                    rect=burst_rect,
                    damage=48.0,
                    knockback_x=0.0,
                    knockback_y=-220.0,
                    source="player",
                    spell_id=sid,
                    remaining=0.25,
                    piercing=True,
                    is_crit=True,
                )
            )
            screen_shake = 16.0
            message = "SOL INVICTUS — The Miniature Sun Ignites!"

        elif sid == SpellId.SUMMON_MONSTROSITY:
            mon_x = cx + facing * 120.0
            mon_y = cy - 110.0
            tentacles = [
                {
                    "offset_x": -180.0 + i * 72.0,
                    "length": 185.0 + (i % 2) * 35.0,
                    "phase": i * 1.05,
                    "angle": 0.0,
                    "slamming": False,
                }
                for i in range(6)
            ]
            self.active_monstrosity = {
                "x": mon_x,
                "y": mon_y,
                "timer": self.GRAND_SPELL_DURATION,
                "max_timer": self.GRAND_SPELL_DURATION,
                "slam_timer": 0.0,
                "tentacles": tentacles,
            }
            rift_rect = pygame.Rect(int(mon_x - 300), int(mon_y - 140), 600, 420)
            hitboxes.append(
                Hitbox(
                    rect=rift_rect,
                    damage=52.0,
                    knockback_x=facing * 260.0,
                    knockback_y=-300.0,
                    source="player",
                    spell_id=sid,
                    remaining=0.28,
                    piercing=True,
                    is_crit=True,
                )
            )
            screen_shake = 18.0
            message = "ABYSSUS — The Leviathan Tears the Deep Plate!"

        return {
            "cast": True,
            "spell_id": sid,
            "screen_shake": screen_shake,
            "hitboxes": hitboxes,
            "message": message,
        }

    def update(
        self,
        dt: float,
        player: Any,
        solid_rects: list[pygame.Rect],
        enemies: list[Any],
    ) -> list[Hitbox]:
        active_hitboxes: list[Hitbox] = []

        # 1. Tick spell cooldowns
        for sid in self.cooldowns:
            if self.cooldowns[sid] > 0.0:
                self.cooldowns[sid] = max(0.0, self.cooldowns[sid] - dt)

        # 2. Update spell projectiles
        surviving: list[SpellProjectile] = []
        for proj in self.projectiles:
            proj.remaining -= dt
            if proj.remaining <= 0.0:
                continue

            delay = float(proj.extra.get("delay", 0.0))
            if delay > 0.0:
                proj.extra["delay"] = max(0.0, delay - dt)
                surviving.append(proj)
                continue

            proj.x += proj.vx * dt
            proj.y += proj.vy * dt

            r = int(proj.radius)
            p_rect = pygame.Rect(int(proj.x - r), int(proj.y - r), r * 2, r * 2)

            # Non-piercing projectiles expire on solid tile impact
            if not proj.piercing and any(p_rect.colliderect(s) for s in solid_rects):
                continue

            kb_x = 180.0 if proj.vx >= 0 else -180.0
            if proj.spell_id == SpellId.GALE_SIGIL:
                kb_x, kb_y = 0.0, -420.0
            elif proj.spell_id == SpellId.IRON_BRAMBLE:
                kb_x = float(proj.extra.get("dir", 1)) * 140.0
                kb_y = -220.0
            else:
                kb_y = -90.0

            active_hitboxes.append(
                Hitbox(
                    rect=p_rect,
                    damage=proj.damage,
                    knockback_x=kb_x,
                    knockback_y=kb_y,
                    source=proj.source,
                    spell_id=proj.spell_id,
                    remaining=max(dt, 0.04),
                    hit_ids=proj.hit_ids,
                    piercing=proj.piercing,
                )
            )
            surviving.append(proj)
        self.projectiles = surviving

        # 3. Update Aegis Halo orbiting glyph rings
        if self.active_halo_timer > 0.0:
            self.active_halo_timer = max(0.0, self.active_halo_timer - dt)
            self._halo_angle = (self._halo_angle + dt * 4.5) % (2.0 * math.pi)
            self._halo_tick_timer += dt
            if self._halo_tick_timer >= 0.16:
                self._halo_tick_timer -= 0.16
                pcx, pcy = float(player.rect.centerx), float(player.rect.centery)
                for i in range(3):
                    ang = self._halo_angle + i * (2.0 * math.pi / 3.0)
                    ox = pcx + math.cos(ang) * 64.0
                    oy = pcy + math.sin(ang) * 64.0
                    active_hitboxes.append(
                        Hitbox(
                            rect=pygame.Rect(int(ox - 18), int(oy - 18), 36, 36),
                            damage=14.0,
                            knockback_x=math.cos(ang) * 180.0,
                            knockback_y=-140.0,
                            source="player",
                            spell_id=SpellId.AEGIS_HALO,
                            remaining=0.14,
                            piercing=True,
                        )
                    )

        # 4. Update Grand Forbidden Spell: Sol Invictus (Miniature Sun)
        if self.active_sun is not None:
            sun = self.active_sun
            sun["timer"] -= dt
            sun["pulse_timer"] += dt
            sun["angle"] = (sun.get("angle", 0.0) + dt * 1.4) % (2.0 * math.pi)

            target_x = float(player.rect.centerx)
            target_y = float(player.rect.centery) - 170.0
            lerp = min(1.0, dt * 2.5)
            sun["x"] += (target_x - sun["x"]) * lerp
            sun["y"] += (target_y - sun["y"]) * lerp

            # Gentle gravity-heatwave pull toward the miniature sun
            for enemy in enemies:
                if getattr(enemy, "dead", False):
                    continue
                if hasattr(enemy, "apply_gravity_pull"):
                    enemy.apply_gravity_pull(sun["x"], sun["y"], dt * 0.45)

            if sun["pulse_timer"] >= 0.65:
                sun["pulse_timer"] -= 0.65
                sx, sy = float(sun["x"]), float(sun["y"])
                # Massive AoE heatwave pulse
                active_hitboxes.append(
                    Hitbox(
                        rect=pygame.Rect(int(sx - 340), int(sy - 200), 680, 500),
                        damage=34.0,
                        knockback_x=0.0,
                        knockback_y=-180.0,
                        source="player",
                        spell_id=SpellId.SUMMON_SUN,
                        remaining=0.18,
                        piercing=True,
                        is_crit=True,
                    )
                )
                # Rotating solar flare projectiles
                base_angle = float(sun["angle"])
                for k in range(6):
                    ang = base_angle + k * (math.pi / 3.0)
                    self.projectiles.append(
                        SpellProjectile(
                            x=sx + math.cos(ang) * 42.0,
                            y=sy + math.sin(ang) * 42.0,
                            vx=math.cos(ang) * 460.0,
                            vy=math.sin(ang) * 460.0,
                            radius=14.0,
                            damage=22.0,
                            spell_id=SpellId.SUMMON_SUN,
                            remaining=0.85,
                            max_life=0.85,
                            source="player",
                            piercing=True,
                            extra={"solar_flare": True},
                        )
                    )

            if sun["timer"] <= 0.0:
                self.active_sun = None

        # 5. Update Grand Forbidden Spell: Abyssus (Ancient Monstrosity)
        if self.active_monstrosity is not None:
            mon = self.active_monstrosity
            mon["timer"] -= dt
            mon["slam_timer"] += dt

            for tentacle in mon["tentacles"]:
                tentacle["phase"] += dt * 4.2
                tentacle["angle"] = math.sin(tentacle["phase"]) * 0.55
                tentacle["slamming"] = False

            if mon["slam_timer"] >= 0.75:
                mon["slam_timer"] -= 0.75
                mx, my = float(mon["x"]), float(mon["y"])
                for tentacle in mon["tentacles"]:
                    tentacle["slamming"] = True

                # Targeted tentacle slams on nearby alive enemies
                alive_targets = [
                    e for e in enemies if not getattr(e, "dead", False) and hasattr(e, "rect")
                ]
                for enemy in alive_targets[:4]:
                    ex, ey = float(enemy.rect.centerx), float(enemy.rect.centery)
                    active_hitboxes.append(
                        Hitbox(
                            rect=pygame.Rect(int(ex - 48), int(ey - 64), 96, 128),
                            damage=44.0,
                            knockback_x=120.0 if ex >= mx else -120.0,
                            knockback_y=-320.0,
                            source="player",
                            spell_id=SpellId.SUMMON_MONSTROSITY,
                            remaining=0.22,
                            piercing=True,
                            is_crit=True,
                        )
                    )

                # Arena-wide abyssal shockwave beneath the Leviathan rift
                active_hitboxes.append(
                    Hitbox(
                        rect=pygame.Rect(int(mx - 320), int(my - 80), 640, 380),
                        damage=36.0,
                        knockback_x=0.0,
                        knockback_y=-260.0,
                        source="player",
                        spell_id=SpellId.SUMMON_MONSTROSITY,
                        remaining=0.2,
                        piercing=True,
                    )
                )

            if mon["timer"] <= 0.0:
                self.active_monstrosity = None

        return active_hitboxes

    def get_lights(self, player: Any) -> list[LightSource]:
        lights: list[LightSource] = []

        # Active projectile glows
        for proj in self.projectiles:
            if float(proj.extra.get("delay", 0.0)) > 0.0:
                continue
            defn = SPELL_CATALOG[proj.spell_id]
            lights.append(
                LightSource(
                    x=proj.x,
                    y=proj.y,
                    radius=max(64.0, proj.radius * 4.5),
                    color=defn.accent_color,
                    intensity=0.72,
                    flicker=0.06,
                )
            )

        # Aegis Halo light around the mage
        if self.active_halo_timer > 0.0 and hasattr(player, "rect"):
            lights.append(
                LightSource(
                    x=float(player.rect.centerx),
                    y=float(player.rect.centery),
                    radius=160.0,
                    color=PALETTE["solar_gold"],
                    intensity=0.82,
                    flicker=0.08,
                )
            )

        # Sol Invictus — blinding chiaroscuro miniature Sun
        if self.active_sun is not None:
            sx = float(self.active_sun["x"])
            sy = float(self.active_sun["y"])
            pulse = 1.0 + 0.08 * math.sin(float(self.active_sun["timer"]) * 8.0)
            lights.append(
                LightSource(
                    x=sx,
                    y=sy,
                    radius=720.0 * pulse,
                    color=PALETTE["solar_white"],
                    intensity=1.0,
                    flicker=0.1,
                )
            )
            lights.append(
                LightSource(
                    x=sx,
                    y=sy,
                    radius=440.0 * pulse,
                    color=PALETTE["solar_gold"],
                    intensity=0.95,
                    flicker=0.14,
                )
            )

        # Abyssus — crimson/violet abyssal rift glow
        if self.active_monstrosity is not None:
            mx = float(self.active_monstrosity["x"])
            my = float(self.active_monstrosity["y"])
            lights.append(
                LightSource(
                    x=mx,
                    y=my,
                    radius=460.0,
                    color=PALETTE["abyss_crimson"],
                    intensity=0.92,
                    flicker=0.18,
                )
            )
            lights.append(
                LightSource(
                    x=mx,
                    y=my + 40.0,
                    radius=340.0,
                    color=PALETTE["abyss_violet"],
                    intensity=0.82,
                    flicker=0.12,
                )
            )

        return lights

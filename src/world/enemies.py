"""Enemies and multi-phase bosses with telegraphed AI for Grimoire Doré."""

from __future__ import annotations

import math
from typing import Optional
import pygame

from src.config import GRAVITY, MAX_FALL_SPEED
from src.contracts import EnchantmentType, Hitbox


_ENEMY_STATS: dict[str, dict] = {
    "ink_wraith": {
        "name": "Ink Wraith",
        "size": (32, 42),
        "hp": 45.0,
        "speed": 125.0,
        "damage": 12.0,
        "flying": True,
        "is_boss": False,
        "aggro_range": 460.0,
        "attack_range": 320.0,
    },
    "gargoyle": {
        "name": "Ashen Gargoyle",
        "size": (40, 44),
        "hp": 65.0,
        "speed": 175.0,
        "damage": 16.0,
        "flying": True,
        "is_boss": False,
        "aggro_range": 520.0,
        "attack_range": 340.0,
    },
    "censer_knight": {
        "name": "Censer Knight",
        "size": (42, 60),
        "hp": 95.0,
        "speed": 115.0,
        "damage": 20.0,
        "flying": False,
        "is_boss": False,
        "aggro_range": 420.0,
        "attack_range": 145.0,
    },
    "eclipse_warden": {
        "name": "Eclipse Warden, Cantor of the Sun",
        "size": (64, 88),
        "hp": 340.0,
        "speed": 170.0,
        "damage": 24.0,
        "flying": True,
        "is_boss": True,
        "aggro_range": 760.0,
        "attack_range": 360.0,
    },
    "hollow_engraver": {
        "name": "The Hollow Engraver",
        "size": (66, 86),
        "hp": 380.0,
        "speed": 155.0,
        "damage": 26.0,
        "flying": False,
        "is_boss": True,
        "aggro_range": 780.0,
        "attack_range": 260.0,
    },
}


class Enemy:
    """Base and specialized enemy/boss entity with telegraphed attack states."""

    _next_id: int = 1000

    def __init__(self, kind: str, x: float, y: float, enemy_id: Optional[int] = None):
        if kind not in _ENEMY_STATS:
            raise ValueError(f"Unknown enemy kind: {kind}")
        stats = _ENEMY_STATS[kind]
        if enemy_id is None:
            Enemy._next_id += 1
            enemy_id = Enemy._next_id

        self.id: int = enemy_id
        self.kind: str = kind
        self.name: str = stats["name"]
        w, h = stats["size"]
        self.rect: pygame.Rect = pygame.Rect(int(x), int(y), w, h)
        self._x: float = float(self.rect.x)
        self._y: float = float(self.rect.y)
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.hp: float = float(stats["hp"])
        self.max_hp: float = float(stats["hp"])
        self.facing: int = -1
        self.is_boss: bool = bool(stats["is_boss"])
        self.flying: bool = bool(stats["flying"])
        self.speed: float = float(stats["speed"])
        self.base_damage: float = float(stats["damage"])
        self.aggro_range: float = float(stats["aggro_range"])
        self.attack_range: float = float(stats["attack_range"])

        self.state: str = "idle"
        self.attack_timer: float = 0.8
        self.hurt_timer: float = 0.0
        self.burn_timer: float = 0.0
        self.dead: bool = False

        # Internal AI bookkeeping
        self.home_x: float = float(x)
        self.home_y: float = float(y)
        self.anim_time: float = 0.0
        self.state_timer: float = 0.0
        self.burn_tick_timer: float = 0.0
        self.phase: int = 1
        self.pattern_index: int = 0
        self.target_x: float = float(x)
        self.target_y: float = float(y)
        self.on_ground: bool = False
        self._emitted_attack: bool = False

    def take_damage(
        self,
        amount: float,
        kx: float = 0.0,
        ky: float = 0.0,
        enchantment: EnchantmentType = EnchantmentType.NONE,
    ) -> bool:
        """Apply damage, knockback, and enchantment status. Returns True if hit landed."""
        if self.dead or amount <= 0.0:
            return False

        bonus = 1.0
        if enchantment == EnchantmentType.EMBER:
            self.burn_timer = max(self.burn_timer, 3.0)
            bonus = 1.15

        self.hp -= amount * bonus
        self.hurt_timer = 0.18

        kb_scale = 0.25 if self.is_boss else (0.55 if self.kind == "censer_knight" else 1.0)
        self.vx += kx * kb_scale
        self.vy += ky * kb_scale

        if self.is_boss and self.hp <= self.max_hp * 0.55:
            self.phase = 2

        if self.hp <= 0.0:
            self.hp = 0.0
            self.dead = True
            self.state = "dead"
            self.vx = 0.0
            self.vy = 0.0
        return True

    def apply_gravity_pull(
        self,
        cx: float,
        cy: float,
        dt: float,
        radius: float = 360.0,
        strength: Optional[float] = None,
    ) -> None:
        """Pull enemy smoothly toward a gravity well center."""
        if self.dead:
            return
        dx = cx - self.rect.centerx
        dy = cy - self.rect.centery
        dist = math.hypot(dx, dy)
        if dist < 4.0 or dist > radius:
            return
        base_strength = float(strength) if strength is not None else 360.0
        eff_strength = base_strength * (0.39 if self.is_boss else 1.0)
        nx, ny = dx / dist, dy / dist
        self.vx += nx * eff_strength * dt
        self.vy += ny * eff_strength * dt

    def update(
        self,
        dt: float,
        player,
        solid_rects: list[pygame.Rect],
    ) -> list[Hitbox]:
        """Advance AI state machine, physics, and return newly spawned enemy Hitboxes."""
        if self.dead:
            return []

        self.anim_time += dt
        if self.hurt_timer > 0.0:
            self.hurt_timer = max(0.0, self.hurt_timer - dt)
        if self.attack_timer > 0.0:
            self.attack_timer = max(0.0, self.attack_timer - dt)

        # Ember burn DoT
        if self.burn_timer > 0.0:
            self.burn_timer = max(0.0, self.burn_timer - dt)
            self.burn_tick_timer += dt
            if self.burn_tick_timer >= 0.45:
                self.burn_tick_timer -= 0.45
                self.hp -= 4.5
                if self.hp <= 0.0:
                    self.hp = 0.0
                    self.dead = True
                    self.state = "dead"
                    self.vx = 0.0
                    self.vy = 0.0
                    return []

        hitboxes: list[Hitbox] = []
        px = float(player.rect.centerx)
        py = float(player.rect.centery)
        dx = px - self.rect.centerx
        dy = py - self.rect.centery
        dist = math.hypot(dx, dy)

        if abs(dx) > 4.0 and self.state not in ("attack",):
            self.facing = 1 if dx >= 0 else -1

        if self.kind == "ink_wraith":
            hitboxes.extend(self._ai_ink_wraith(dt, px, py, dx, dy, dist))
        elif self.kind == "gargoyle":
            hitboxes.extend(self._ai_gargoyle(dt, px, py, dx, dy, dist))
        elif self.kind == "censer_knight":
            hitboxes.extend(self._ai_censer_knight(dt, dx, dy, dist))
        elif self.kind == "eclipse_warden":
            hitboxes.extend(self._ai_eclipse_warden(dt, px, py, dx, dy, dist))
        elif self.kind == "hollow_engraver":
            hitboxes.extend(self._ai_hollow_engraver(dt, px, py, dx, dy, dist))

        self._move_and_collide(dt, solid_rects)
        return hitboxes

    def _ai_ink_wraith(
        self, dt: float, px: float, py: float, dx: float, dy: float, dist: float
    ) -> list[Hitbox]:
        hitboxes: list[Hitbox] = []
        hover_y = math.sin(self.anim_time * 3.0) * 35.0
        if self.state == "idle":
            self.vx += ((self.home_x - self.rect.centerx) * 1.2 - self.vx) * min(1.0, dt * 4.0)
            self.vy += ((self.home_y + hover_y - self.rect.centery) * 1.8 - self.vy) * min(1.0, dt * 4.0)
            if dist <= self.aggro_range:
                self.state = "chase"
        elif self.state == "chase":
            desired_x = px - self.facing * 170.0
            desired_y = py - 55.0 + hover_y
            self.vx += (max(-self.speed, min(self.speed, (desired_x - self.rect.centerx) * 2.0)) - self.vx) * min(1.0, dt * 4.5)
            self.vy += (max(-self.speed, min(self.speed, (desired_y - self.rect.centery) * 2.0)) - self.vy) * min(1.0, dt * 4.5)
            if dist <= self.attack_range and self.attack_timer <= 0.0:
                self.state = "telegraph"
                self.state_timer = 0.45
                self.target_x = px
                self.target_y = py
                self._emitted_attack = False
            elif dist > self.aggro_range * 1.45:
                self.state = "idle"
        elif self.state == "telegraph":
            self.vx *= max(0.0, 1.0 - dt * 6.0)
            self.vy *= max(0.0, 1.0 - dt * 6.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "attack"
                self.state_timer = 0.25
        elif self.state == "attack":
            if not self._emitted_attack:
                self._emitted_attack = True
                # Spawn a trio of ink-bolt strike zones along the line toward the player
                adx = self.target_x - self.rect.centerx
                ady = self.target_y - self.rect.centery
                adist = max(1.0, math.hypot(adx, ady))
                nx, ny = adx / adist, ady / adist
                for step in (65.0, 140.0, 215.0):
                    bx = int(self.rect.centerx + nx * step - 16)
                    by = int(self.rect.centery + ny * step - 16)
                    hitboxes.append(
                        Hitbox(
                            rect=pygame.Rect(bx, by, 32, 32),
                            damage=self.base_damage,
                            knockback_x=nx * 220.0,
                            knockback_y=-140.0,
                            source="enemy",
                            remaining=0.22,
                        )
                    )
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "recover"
                self.state_timer = 0.4
                self.attack_timer = 1.65
        elif self.state == "recover":
            self.vx *= max(0.0, 1.0 - dt * 4.0)
            self.vy *= max(0.0, 1.0 - dt * 4.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "chase"
        return hitboxes

    def _ai_gargoyle(
        self, dt: float, px: float, py: float, dx: float, dy: float, dist: float
    ) -> list[Hitbox]:
        hitboxes: list[Hitbox] = []
        if self.state == "idle":
            bob = math.sin(self.anim_time * 2.4) * 20.0
            self.vx += ((self.home_x - self.rect.centerx) * 1.4 - self.vx) * min(1.0, dt * 4.0)
            self.vy += ((self.home_y + bob - self.rect.centery) * 1.8 - self.vy) * min(1.0, dt * 4.0)
            if dist <= self.aggro_range:
                self.state = "chase"
        elif self.state == "chase":
            perch_x = px - self.facing * 150.0
            perch_y = py - 140.0
            self.vx += (max(-self.speed, min(self.speed, (perch_x - self.rect.centerx) * 2.4)) - self.vx) * min(1.0, dt * 5.0)
            self.vy += (max(-self.speed, min(self.speed, (perch_y - self.rect.centery) * 2.4)) - self.vy) * min(1.0, dt * 5.0)
            if dist <= self.attack_range and self.attack_timer <= 0.0:
                self.state = "telegraph"
                self.state_timer = 0.42
                self.target_x = px
                self.target_y = py
                self._emitted_attack = False
            elif dist > self.aggro_range * 1.5:
                self.state = "idle"
        elif self.state == "telegraph":
            self.vx *= max(0.0, 1.0 - dt * 7.0)
            self.vy = -55.0
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                adx = self.target_x - self.rect.centerx
                ady = self.target_y - self.rect.centery
                adist = max(1.0, math.hypot(adx, ady))
                self.vx = (adx / adist) * 430.0
                self.vy = (ady / adist) * 430.0
                self.state = "attack"
                self.state_timer = 0.36
        elif self.state == "attack":
            hitboxes.append(
                Hitbox(
                    rect=self.rect.inflate(10, 8),
                    damage=self.base_damage,
                    knockback_x=self.facing * 260.0,
                    knockback_y=-190.0,
                    source="enemy",
                    remaining=0.06,
                )
            )
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "recover"
                self.state_timer = 0.55
                self.attack_timer = 1.5
        elif self.state == "recover":
            self.vx *= max(0.0, 1.0 - dt * 5.0)
            self.vy = -120.0
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "chase"
        return hitboxes

    def _ai_censer_knight(self, dt: float, dx: float, dy: float, dist: float) -> list[Hitbox]:
        hitboxes: list[Hitbox] = []
        if self.state == "idle":
            # Slow patrol around home_x
            patrol_target = self.home_x + math.sin(self.anim_time * 0.9) * 90.0
            self.vx = max(-65.0, min(65.0, (patrol_target - self.rect.centerx) * 1.5))
            if dist <= self.aggro_range and abs(dy) < 180.0:
                self.state = "chase"
        elif self.state == "chase":
            if abs(dx) > 40.0:
                self.vx = self.facing * self.speed
            else:
                self.vx = 0.0
            if dist <= self.attack_range and self.attack_timer <= 0.0:
                self.state = "telegraph"
                self.state_timer = 0.48
                self.vx = 0.0
                self._emitted_attack = False
            elif dist > self.aggro_range * 1.4:
                self.state = "idle"
        elif self.state == "telegraph":
            self.vx *= max(0.0, 1.0 - dt * 10.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "attack"
                self.state_timer = 0.28
                self.vx = self.facing * 360.0
        elif self.state == "attack":
            self.vx *= max(0.0, 1.0 - dt * 2.5)
            if not self._emitted_attack:
                self._emitted_attack = True
                strike = pygame.Rect(
                    self.rect.right - 8 if self.facing > 0 else self.rect.left - 56,
                    self.rect.top + 6,
                    64,
                    self.rect.height - 10,
                )
                hitboxes.append(
                    Hitbox(
                        rect=strike,
                        damage=self.base_damage,
                        knockback_x=self.facing * 320.0,
                        knockback_y=-210.0,
                        source="enemy",
                        remaining=0.22,
                    )
                )
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "recover"
                self.state_timer = 0.5
                self.attack_timer = 1.45
        elif self.state == "recover":
            self.vx *= max(0.0, 1.0 - dt * 8.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "chase"
        return hitboxes

    def _ai_eclipse_warden(
        self, dt: float, px: float, py: float, dx: float, dy: float, dist: float
    ) -> list[Hitbox]:
        """Multi-phase Solar-Eclipse cathedral boss."""
        hitboxes: list[Hitbox] = []
        speed_mult = 1.25 if self.phase == 2 else 1.0
        cd_mult = 0.72 if self.phase == 2 else 1.0

        if self.state == "idle":
            self.vy = math.sin(self.anim_time * 2.2) * 35.0
            if dist <= self.aggro_range:
                self.state = "chase"
        elif self.state == "chase":
            hover_x = px - self.facing * 190.0
            hover_y = py - 95.0 + math.sin(self.anim_time * 3.0) * 28.0
            max_s = self.speed * speed_mult
            self.vx += (max(-max_s, min(max_s, (hover_x - self.rect.centerx) * 2.2)) - self.vx) * min(1.0, dt * 4.5)
            self.vy += (max(-max_s, min(max_s, (hover_y - self.rect.centery) * 2.2)) - self.vy) * min(1.0, dt * 4.5)
            if self.attack_timer <= 0.0 and dist <= self.aggro_range:
                self.state = "telegraph"
                self.state_timer = 0.52 * cd_mult
                self.target_x = px
                self.target_y = py
                self._emitted_attack = False
                self.pattern_index = (self.pattern_index + 1) % (3 if self.phase == 2 else 2)
        elif self.state == "telegraph":
            self.vx *= max(0.0, 1.0 - dt * 7.0)
            self.vy *= max(0.0, 1.0 - dt * 7.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "attack"
                if self.pattern_index == 0:
                    # Solar Lance Dash
                    adx = self.target_x - self.rect.centerx
                    ady = self.target_y - self.rect.centery
                    adist = max(1.0, math.hypot(adx, ady))
                    self.vx = (adx / adist) * 520.0 * speed_mult
                    self.vy = (ady / adist) * 520.0 * speed_mult
                    self.state_timer = 0.38
                else:
                    self.vx = 0.0
                    self.vy = 0.0
                    self.state_timer = 0.34
        elif self.state == "attack":
            if self.pattern_index == 0:
                # Contact lance hitbox during dash
                hitboxes.append(
                    Hitbox(
                        rect=self.rect.inflate(18, 12),
                        damage=self.base_damage,
                        knockback_x=self.facing * 320.0,
                        knockback_y=-200.0,
                        source="enemy",
                        remaining=0.06,
                    )
                )
            elif self.pattern_index == 1 and not self._emitted_attack:
                # Radial Eclipse Corona flare burst
                self._emitted_attack = True
                flares = 6 if self.phase == 2 else 4
                for i in range(flares):
                    ang = (math.tau * i / flares) + self.anim_time * 0.5
                    fx = int(self.rect.centerx + math.cos(ang) * 110 - 22)
                    fy = int(self.rect.centery + math.sin(ang) * 110 - 22)
                    hitboxes.append(
                        Hitbox(
                            rect=pygame.Rect(fx, fy, 44, 44),
                            damage=self.base_damage * 0.9,
                            knockback_x=math.cos(ang) * 260.0,
                            knockback_y=math.sin(ang) * 180.0 - 90.0,
                            source="enemy",
                            remaining=0.28,
                        )
                    )
            elif self.pattern_index == 2 and not self._emitted_attack:
                # Phase 2 Solar Nova pillars left & right
                self._emitted_attack = True
                for offset in (-170, 0, 170):
                    hitboxes.append(
                        Hitbox(
                            rect=pygame.Rect(
                                int(self.target_x + offset - 32),
                                int(self.target_y - 120),
                                64,
                                200,
                            ),
                            damage=self.base_damage * 1.1,
                            knockback_x=(1 if offset >= 0 else -1) * 240.0,
                            knockback_y=-260.0,
                            source="enemy",
                            remaining=0.26,
                        )
                    )
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "recover"
                self.state_timer = 0.45 * cd_mult
                self.attack_timer = 1.45 * cd_mult
        elif self.state == "recover":
            self.vx *= max(0.0, 1.0 - dt * 5.0)
            self.vy *= max(0.0, 1.0 - dt * 5.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "chase"
        return hitboxes

    def _ai_hollow_engraver(
        self, dt: float, px: float, py: float, dx: float, dy: float, dist: float
    ) -> list[Hitbox]:
        """Multi-phase Abyssal Crypt boss with ground shockwaves and rifts."""
        hitboxes: list[Hitbox] = []
        speed_mult = 1.25 if self.phase == 2 else 1.0
        cd_mult = 0.72 if self.phase == 2 else 1.0

        if self.state == "idle":
            self.vx = 0.0
            if dist <= self.aggro_range:
                self.state = "chase"
        elif self.state == "chase":
            if abs(dx) > 55.0:
                self.vx = self.facing * self.speed * speed_mult
            else:
                self.vx = 0.0
            if self.attack_timer <= 0.0 and dist <= self.aggro_range:
                self.state = "telegraph"
                self.state_timer = 0.50 * cd_mult
                self.target_x = px
                self.target_y = py
                self._emitted_attack = False
                self.pattern_index = (self.pattern_index + 1) % (3 if self.phase == 2 else 2)
        elif self.state == "telegraph":
            self.vx *= max(0.0, 1.0 - dt * 9.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "attack"
                if self.pattern_index == 0:
                    self.vx = self.facing * 440.0 * speed_mult
                    self.state_timer = 0.30
                else:
                    self.vx = 0.0
                    self.state_timer = 0.34
        elif self.state == "attack":
            if self.pattern_index == 0 and not self._emitted_attack:
                # Heavy Burin Cleave lunge
                self._emitted_attack = True
                cleave = pygame.Rect(
                    self.rect.right - 12 if self.facing > 0 else self.rect.left - 84,
                    self.rect.top - 6,
                    96,
                    self.rect.height + 8,
                )
                hitboxes.append(
                    Hitbox(
                        rect=cleave,
                        damage=self.base_damage,
                        knockback_x=self.facing * 360.0,
                        knockback_y=-220.0,
                        source="enemy",
                        remaining=0.22,
                    )
                )
            elif self.pattern_index == 1 and not self._emitted_attack:
                # Abyssal Ground Shockwave propagating both ways
                self._emitted_attack = True
                for direction in (-1, 1):
                    for step in (90, 195, 300):
                        sx = int(self.rect.centerx + direction * step - 34)
                        sy = int(self.rect.bottom - 42)
                        hitboxes.append(
                            Hitbox(
                                rect=pygame.Rect(sx, sy, 68, 44),
                                damage=self.base_damage * 0.9,
                                knockback_x=direction * 280.0,
                                knockback_y=-240.0,
                                source="enemy",
                                remaining=0.25,
                            )
                        )
            elif self.pattern_index == 2 and not self._emitted_attack:
                # Phase 2 Abyssal Rift eruption around target
                self._emitted_attack = True
                for offset in (-110, 0, 110):
                    rx = int(self.target_x + offset - 28)
                    ry = int(self.target_y - 110)
                    hitboxes.append(
                        Hitbox(
                            rect=pygame.Rect(rx, ry, 56, 175),
                            damage=self.base_damage * 1.15,
                            knockback_x=(1 if offset >= 0 else -1) * 220.0,
                            knockback_y=-290.0,
                            source="enemy",
                            remaining=0.28,
                        )
                    )
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "recover"
                self.state_timer = 0.45 * cd_mult
                self.attack_timer = 1.40 * cd_mult
        elif self.state == "recover":
            self.vx *= max(0.0, 1.0 - dt * 8.0)
            self.state_timer -= dt
            if self.state_timer <= 0.0:
                self.state = "chase"
        return hitboxes

    def _move_and_collide(self, dt: float, solid_rects: list[pygame.Rect]) -> None:
        if not self.flying:
            self.vy = min(MAX_FALL_SPEED, self.vy + GRAVITY * dt)

        # Sync float accumulators if rect was externally repositioned
        if round(self._x) != self.rect.x:
            self._x = float(self.rect.x)
        if round(self._y) != self.rect.y:
            self._y = float(self.rect.y)

        # Horizontal movement
        self._x += self.vx * dt
        self.rect.x = int(round(self._x))
        for solid in solid_rects:
            if self.rect.colliderect(solid):
                if self.vx > 0:
                    self.rect.right = solid.left
                elif self.vx < 0:
                    self.rect.left = solid.right
                self._x = float(self.rect.x)
                self.vx = 0.0

        # Vertical movement
        self.on_ground = False
        self._y += self.vy * dt
        self.rect.y = int(round(self._y))
        for solid in solid_rects:
            if self.rect.colliderect(solid):
                if self.vy > 0:
                    self.rect.bottom = solid.top
                    self.on_ground = True
                elif self.vy < 0:
                    self.rect.top = solid.bottom
                self._y = float(self.rect.y)
                self.vy = 0.0

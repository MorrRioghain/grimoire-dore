"""Witch Hat Atelier-inspired high-mobility mage controller for Grimoire Doré."""

from __future__ import annotations

import math
import pygame

from src.config import (
    AIR_SIGIL_COOLDOWN,
    AIR_SIGIL_DURATION,
    AIR_SIGIL_MANA,
    COYOTE_TIME,
    DASH_COOLDOWN,
    DASH_DURATION,
    DASH_SPEED,
    GLIDE_FALL_SPEED,
    GRAVITY,
    JUMP_BUFFER_TIME,
    JUMP_VELOCITY,
    MAX_FALL_SPEED,
    PALETTE,
    PLAYER_ACCEL,
    PLAYER_FRICTION,
    PLAYER_RUN_SPEED,
    WALL_JUMP_VX,
    WALL_JUMP_VY,
    WALL_SLIDE_SPEED,
)
from src.contracts import AirSigilPlatform, EnchantmentType, Hitbox, LightSource, WeaponType
from src.gameplay.weapons import ENCHANTMENT_COLORS, WeaponSystem


class Player:
    """Agile side-scrolling mage with glyph-dash, air-sigil platforms, wall-kick, and cloak-glide."""

    WIDTH = 28
    HEIGHT = 46
    MAX_AIR_SIGILS = 3
    MANA_REGEN_PER_SEC = 6.0

    def __init__(self, x: float = 0.0, y: float = 0.0) -> None:
        self.rect: pygame.Rect = pygame.Rect(int(x), int(y), self.WIDTH, self.HEIGHT)
        self._x: float = float(self.rect.x)
        self._y: float = float(self.rect.y)

        self.vx: float = 0.0
        self.vy: float = 0.0
        self.facing: int = 1

        self.hp: float = 100.0
        self.max_hp: float = 100.0
        self.mana: float = 100.0
        self.max_mana: float = 100.0

        self.on_ground: bool = False
        self.on_wall: int = 0
        self.is_gliding: bool = False
        self.is_dashing: bool = False
        self.dash_timer: float = 0.0
        self.dash_cooldown: float = 0.0

        self.air_sigil_cooldown: float = 0.0
        self.air_sigils: list[AirSigilPlatform] = []
        self.invuln_timer: float = 0.0

        self.weapon_system: WeaponSystem = WeaponSystem()
        self.afterimages: list[tuple[float, float, float]] = []
        self.anim_time: float = 0.0

        self.last_attack_effects: dict = {}

        self._coyote_timer: float = 0.0
        self._jump_buffer_timer: float = 0.0
        self._dash_dir: tuple[float, float] = (1.0, 0.0)
        self._afterimage_timer: float = 0.0
        self._sigil_seed: int = 1

        self._keys: dict[str, bool] = {}
        self._queued_presses: dict[str, bool] = {}

    def handle_input(
        self, keys_dict: dict[str, bool], just_pressed: dict[str, bool]
    ) -> None:
        """Record held inputs and edge-triggered actions for the current frame."""
        self._keys = dict(keys_dict)

        if just_pressed.get("swap_weapon"):
            self.weapon_system.swap_weapon()
        if just_pressed.get("cycle_enchant"):
            self.weapon_system.cycle_enchantment()
        if just_pressed.get("jump"):
            self._jump_buffer_timer = JUMP_BUFFER_TIME

        for action in ("dash", "air_sigil", "attack"):
            if just_pressed.get(action):
                self._queued_presses[action] = True

    def update(
        self,
        dt: float,
        solid_rects: list[pygame.Rect],
        oneway_rects: list[pygame.Rect],
    ) -> list[Hitbox]:
        """Advance movement, platforming physics, sigils, and melee attacks."""
        if dt <= 0.0:
            return []

        # Sync float position if rect was externally teleported (e.g., room portal)
        if round(self._x) != self.rect.x:
            self._x = float(self.rect.x)
        if round(self._y) != self.rect.y:
            self._y = float(self.rect.y)

        self.anim_time += dt

        # Tick cooldowns & timers
        self.invuln_timer = max(0.0, self.invuln_timer - dt)
        self.dash_cooldown = max(0.0, self.dash_cooldown - dt)
        self.air_sigil_cooldown = max(0.0, self.air_sigil_cooldown - dt)
        self._coyote_timer = max(0.0, self._coyote_timer - dt)
        self._jump_buffer_timer = max(0.0, self._jump_buffer_timer - dt)
        self.weapon_system.update(dt)

        # Passive mana regeneration
        self.restore_mana(self.MANA_REGEN_PER_SEC * dt)

        # Tick active air-sigil platforms
        alive_sigils: list[AirSigilPlatform] = []
        for sigil in self.air_sigils:
            sigil.remaining -= dt
            if sigil.remaining > 0.0:
                alive_sigils.append(sigil)
        self.air_sigils = alive_sigils

        # Fade dash/blink afterimages
        self.afterimages = [
            (ax, ay, life - dt)
            for (ax, ay, life) in self.afterimages
            if life - dt > 0.0
        ]

        move_x = (1 if self._keys.get("right") else 0) - (
            1 if self._keys.get("left") else 0
        )
        move_y = (1 if self._keys.get("down") else 0) - (
            1 if self._keys.get("up") else 0
        )

        if move_x != 0 and not self.is_dashing:
            self.facing = move_x

        spawned_hitboxes: list[Hitbox] = []

        # Mid-air ink-sigil platform creation beneath feet
        if self._queued_presses.get("air_sigil"):
            self._try_spawn_air_sigil()

        # 8-way glyph-dash
        if self._queued_presses.get("dash"):
            self._try_start_dash(move_x, move_y)

        # Melee attack & enchantment side effects
        if self._queued_presses.get("attack"):
            hitboxes, effects = self.weapon_system.start_attack(
                self, float(move_x), float(move_y)
            )
            if hitboxes:
                spawned_hitboxes.extend(hitboxes)
                self.last_attack_effects = effects
                self._apply_attack_effects(effects, solid_rects)

        # Velocity update: dash vs standard agile platforming
        if self.is_dashing:
            self.dash_timer -= dt
            self.vx = self._dash_dir[0] * DASH_SPEED
            self.vy = self._dash_dir[1] * DASH_SPEED
            self._afterimage_timer -= dt
            if self._afterimage_timer <= 0.0:
                self.afterimages.append((self._x, self._y, 0.22))
                self._afterimage_timer = 0.03
            if self.dash_timer <= 0.0:
                self.is_dashing = False
                self.dash_timer = 0.0
                self.vx *= 0.55
                self.vy *= 0.55
        else:
            # Horizontal acceleration / friction
            accel = PLAYER_ACCEL if self.on_ground else PLAYER_ACCEL * 0.85
            friction = PLAYER_FRICTION if self.on_ground else PLAYER_FRICTION * 0.6
            if move_x != 0:
                target_vx = move_x * PLAYER_RUN_SPEED
                if self.vx < target_vx:
                    self.vx = min(target_vx, self.vx + accel * dt)
                elif self.vx > target_vx:
                    self.vx = max(target_vx, self.vx - accel * dt)
            else:
                if self.vx > 0.0:
                    self.vx = max(0.0, self.vx - friction * dt)
                elif self.vx < 0.0:
                    self.vx = min(0.0, self.vx + friction * dt)

            # Jump (ground, coyote time, or wall-kick)
            if self._jump_buffer_timer > 0.0:
                if self.on_ground or self._coyote_timer > 0.0:
                    self.vy = JUMP_VELOCITY
                    self.on_ground = False
                    self._coyote_timer = 0.0
                    self._jump_buffer_timer = 0.0
                elif self.on_wall != 0:
                    self.vx = -self.on_wall * WALL_JUMP_VX
                    self.vy = WALL_JUMP_VY
                    self.facing = -self.on_wall
                    self.on_wall = 0
                    self._jump_buffer_timer = 0.0

            # Variable jump height when releasing jump early while ascending
            if not self._keys.get("jump", False) and self.vy < -140.0:
                self.vy += GRAVITY * 1.15 * dt

            # Gravity
            self.vy += GRAVITY * dt

            # Wall-slide cap
            if (
                not self.on_ground
                and self.on_wall != 0
                and self.vy > WALL_SLIDE_SPEED
                and (move_x == self.on_wall or move_x == 0)
            ):
                self.vy = WALL_SLIDE_SPEED
                self.is_gliding = False
            # Cloak-glide while holding jump during descent
            elif (
                not self.on_ground
                and self._keys.get("jump", False)
                and self.vy > 0.0
                and self.on_wall == 0
            ):
                self.is_gliding = True
                self.vy = min(self.vy, GLIDE_FALL_SPEED)
            else:
                self.is_gliding = False
                self.vy = min(self.vy, MAX_FALL_SPEED)

        # Axis-separated collision resolution
        self._move_and_collide(dt, solid_rects, oneway_rects)

        self._queued_presses.clear()
        return spawned_hitboxes

    def _try_spawn_air_sigil(self) -> bool:
        if self.air_sigil_cooldown > 0.0:
            return False
        if not self.spend_mana(AIR_SIGIL_MANA):
            return False

        plat_w, plat_h = 72, 12
        plat_rect = pygame.Rect(
            self.rect.centerx - plat_w // 2,
            self.rect.bottom,
            plat_w,
            plat_h,
        )
        sigil = AirSigilPlatform(
            rect=plat_rect,
            remaining=AIR_SIGIL_DURATION,
            max_duration=AIR_SIGIL_DURATION,
            glyph_seed=self._sigil_seed,
        )
        self._sigil_seed += 1
        self.air_sigils.append(sigil)
        if len(self.air_sigils) > self.MAX_AIR_SIGILS:
            self.air_sigils.pop(0)

        self.air_sigil_cooldown = AIR_SIGIL_COOLDOWN
        # Arrest downward momentum so the mage lands cleanly on the conjured sigil
        if self.vy > 0.0:
            self.vy = 0.0
        return True

    def _try_start_dash(self, move_x: int, move_y: int) -> bool:
        if self.is_dashing or self.dash_cooldown > 0.0:
            return False

        dx = float(move_x)
        dy = float(move_y)
        if dx == 0.0 and dy == 0.0:
            dx = float(self.facing)
            dy = 0.0
        else:
            mag = math.hypot(dx, dy)
            dx /= mag
            dy /= mag

        self._dash_dir = (dx, dy)
        if dx > 0.0:
            self.facing = 1
        elif dx < 0.0:
            self.facing = -1

        self.is_dashing = True
        self.is_gliding = False
        self.dash_timer = DASH_DURATION
        self.dash_cooldown = DASH_COOLDOWN
        self.vx = dx * DASH_SPEED
        self.vy = dy * DASH_SPEED
        self.invuln_timer = max(self.invuln_timer, DASH_DURATION * 0.75)
        self.afterimages.append((self._x, self._y, 0.24))
        self._afterimage_timer = 0.03
        return True

    def _apply_attack_effects(
        self, effects: dict, solid_rects: list[pygame.Rect]
    ) -> None:
        if effects.get("invuln_bonus"):
            self.invuln_timer = max(self.invuln_timer, float(effects["invuln_bonus"]))

        blink_dx = float(effects.get("blink_dx", 0.0))
        blink_dy = float(effects.get("blink_dy", 0.0))
        if blink_dx != 0.0 or blink_dy != 0.0:
            self._perform_blink(blink_dx, blink_dy, solid_rects)

    def _perform_blink(
        self, dx: float, dy: float, solid_rects: list[pygame.Rect]
    ) -> None:
        steps = 4
        step_x = dx / steps
        step_y = dy / steps
        for _ in range(steps):
            self.afterimages.append((self._x, self._y, 0.22))
            self._x += step_x
            self.rect.x = round(self._x)
            for solid in solid_rects:
                if self.rect.colliderect(solid):
                    if step_x > 0.0:
                        self.rect.right = solid.left
                    elif step_x < 0.0:
                        self.rect.left = solid.right
                    self._x = float(self.rect.x)
                    step_x = 0.0
                    break

            self._y += step_y
            self.rect.y = round(self._y)
            for solid in solid_rects:
                if self.rect.colliderect(solid):
                    if step_y > 0.0:
                        self.rect.bottom = solid.top
                    elif step_y < 0.0:
                        self.rect.top = solid.bottom
                    self._y = float(self.rect.y)
                    step_y = 0.0
                    break

    def _move_and_collide(
        self,
        dt: float,
        solid_rects: list[pygame.Rect],
        oneway_rects: list[pygame.Rect],
    ) -> None:
        # Horizontal pass
        self._x += self.vx * dt
        self.rect.x = round(self._x)
        self.on_wall = 0

        for solid in solid_rects:
            if self.rect.colliderect(solid):
                if self.vx > 0.0:
                    self.rect.right = solid.left
                    self._x = float(self.rect.x)
                    self.vx = 0.0
                    self.on_wall = 1
                elif self.vx < 0.0:
                    self.rect.left = solid.right
                    self._x = float(self.rect.x)
                    self.vx = 0.0
                    self.on_wall = -1

        # Vertical pass
        prev_bottom = self.rect.bottom
        was_on_ground = self.on_ground
        self._y += self.vy * dt
        self.rect.y = round(self._y)
        self.on_ground = False

        for solid in solid_rects:
            if self.rect.colliderect(solid):
                if self.vy >= 0.0:
                    self.rect.bottom = solid.top
                    self._y = float(self.rect.y)
                    self.vy = 0.0
                    self.on_ground = True
                elif self.vy < 0.0:
                    self.rect.top = solid.bottom
                    self._y = float(self.rect.y)
                    self.vy = 0.0

        # One-way ledges and active ink-sigil platforms (iterate sequentially without list allocation)
        if self.vy >= 0.0 and not self.is_dashing:
            landed_oneway = False
            for plat in oneway_rects:
                if (
                    self.rect.right > plat.left
                    and self.rect.left < plat.right
                    and prev_bottom <= plat.top + 4
                    and self.rect.bottom >= plat.top
                ):
                    self.rect.bottom = plat.top
                    self._y = float(self.rect.y)
                    self.vy = 0.0
                    self.on_ground = True
                    landed_oneway = True
                    break
            if not landed_oneway:
                for sigil in self.air_sigils:
                    plat = sigil.rect
                    if (
                        self.rect.right > plat.left
                        and self.rect.left < plat.right
                        and prev_bottom <= plat.top + 4
                        and self.rect.bottom >= plat.top
                    ):
                        self.rect.bottom = plat.top
                        self._y = float(self.rect.y)
                        self.vy = 0.0
                        self.on_ground = True
                        break

        # 1px downward ground probe when vy >= 0 so on_ground never flickers between frames
        if not self.on_ground and self.vy >= 0.0 and not self.is_dashing:
            down_probe = self.rect.move(0, 1)
            for solid in solid_rects:
                if down_probe.colliderect(solid):
                    self.on_ground = True
                    break
            if not self.on_ground:
                for plat in oneway_rects:
                    if (
                        self.rect.right > plat.left
                        and self.rect.left < plat.right
                        and self.rect.bottom == plat.top
                    ):
                        self.on_ground = True
                        break
            if not self.on_ground:
                for sigil in self.air_sigils:
                    plat = sigil.rect
                    if (
                        self.rect.right > plat.left
                        and self.rect.left < plat.right
                        and self.rect.bottom == plat.top
                    ):
                        self.on_ground = True
                        break

        # Wall contact probe when airborne and flush against a solid wall
        if not self.on_ground and self.on_wall == 0:
            right_probe = self.rect.move(1, 0)
            left_probe = self.rect.move(-1, 0)
            for solid in solid_rects:
                if right_probe.colliderect(solid):
                    self.on_wall = 1
                    break
                if left_probe.colliderect(solid):
                    self.on_wall = -1
                    break

        # Coyote time & grounded state cleanup
        if self.on_ground:
            self._coyote_timer = COYOTE_TIME
            self.on_wall = 0
            self.is_gliding = False
        elif was_on_ground and self.vy >= 0.0:
            self._coyote_timer = COYOTE_TIME

    def on_attack_hit(self, hitbox: Hitbox) -> None:
        """Apply on-hit player rewards (AETHER mana gain, aerial pogo bounce)."""
        if hitbox.enchantment == EnchantmentType.AETHER:
            default_gain = (
                8.0
                if self.weapon_system.active_weapon == WeaponType.DAGGER
                else 13.0
            )
            gain = float(self.last_attack_effects.get("mana_gain", default_gain))
            self.restore_mana(gain)
        if (
            self.weapon_system.last_attack_is_pogo
            and not self.on_ground
            and not self.weapon_system.pogo_bounced
        ):
            bounce_vy = float(self.last_attack_effects.get("pogo_bounce_vy", -470.0))
            self.vy = min(self.vy, bounce_vy)
            self.weapon_system.pogo_bounced = True

    def take_damage(
        self, amount: float, knockback_x: float = 0.0, knockback_y: float = -180.0
    ) -> bool:
        """Apply damage and knockback unless currently invulnerable."""
        if self.invuln_timer > 0.0 or amount <= 0.0:
            return False
        self.hp = max(0.0, self.hp - amount)
        self.invuln_timer = 0.75
        self.vx = knockback_x
        self.vy = knockback_y
        self.is_dashing = False
        self.dash_timer = 0.0
        self.is_gliding = False
        return True

    def heal(self, amount: float) -> None:
        """Restore HP up to max_hp."""
        if amount > 0.0:
            self.hp = min(self.max_hp, self.hp + amount)

    def spend_mana(self, amount: float) -> bool:
        """Spend mana if sufficient; return True on success."""
        if amount <= 0.0:
            return True
        if self.mana < amount:
            return False
        self.mana -= amount
        return True

    def restore_mana(self, amount: float) -> None:
        """Restore mana up to max_mana."""
        if amount > 0.0:
            self.mana = min(self.max_mana, self.mana + amount)

    def get_lights(self) -> list[LightSource]:
        """Return dynamic light sources emitted by the mage, weapon, and air sigils."""
        ench = self.weapon_system.active_enchantment
        base_color = (
            PALETTE["solar_white"]
            if ench == EnchantmentType.NONE
            else ENCHANTMENT_COLORS.get(ench, PALETTE["solar_white"])
        )
        lights: list[LightSource] = [
            LightSource(
                x=float(self.rect.centerx),
                y=float(self.rect.centery),
                radius=175.0,
                color=base_color,
                intensity=0.88,
                flicker=0.06,
            )
        ]

        if self.weapon_system.swing_arc_timer > 0.0 and ench != EnchantmentType.NONE:
            lights.append(
                LightSource(
                    x=float(self.rect.centerx + self.weapon_system.swing_dir * 38),
                    y=float(self.rect.centery),
                    radius=120.0,
                    color=ENCHANTMENT_COLORS.get(ench, PALETTE["solar_gold"]),
                    intensity=0.95,
                    flicker=0.12,
                )
            )

        for sigil in self.air_sigils:
            fade = max(0.2, sigil.remaining / max(0.01, sigil.max_duration))
            lights.append(
                LightSource(
                    x=float(sigil.rect.centerx),
                    y=float(sigil.rect.centery),
                    radius=95.0,
                    color=PALETTE["glyph_silver"],
                    intensity=0.7 * fade,
                    flicker=0.04,
                )
            )

        return lights

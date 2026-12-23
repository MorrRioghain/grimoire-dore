"""Enchanted melee weapons and combo system for Grimoire Doré."""

from __future__ import annotations

import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, Hitbox, Particle, WeaponType


ENCHANTMENT_COLORS: dict[EnchantmentType, tuple[int, int, int]] = {
    EnchantmentType.NONE: PALETTE["vellum"],
    EnchantmentType.EMBER: PALETTE["ember_orange"],
    EnchantmentType.BLINK: PALETTE["abyss_violet"],
    EnchantmentType.GRAVITY: PALETTE["gravity_indigo"],
    EnchantmentType.AETHER: PALETTE["glyph_silver"],
}


class WeaponSystem:
    """Manages active melee weapon, combos, and arcane blade enchantments."""

    def __init__(self) -> None:
        self.active_weapon: WeaponType = WeaponType.DAGGER
        self.active_enchantment: EnchantmentType = EnchantmentType.NONE
        self.unlocked_enchantments: list[EnchantmentType] = [
            EnchantmentType.NONE,
            EnchantmentType.EMBER,
        ]
        self.attack_timer: float = 0.0
        self.combo_step: int = 0
        self.swing_arc_timer: float = 0.0
        self.swing_dir: int = 1
        self.swing_arc_duration: float = 0.14
        self.last_attack_is_pogo: bool = False
        self.pogo_bounced: bool = False
        self._combo_reset_timer: float = 0.0

    def swap_weapon(self) -> WeaponType:
        """Toggle between Ritual Dagger and Engraved Greatsword."""
        if self.active_weapon == WeaponType.DAGGER:
            self.active_weapon = WeaponType.GREATSWORD
        else:
            self.active_weapon = WeaponType.DAGGER
        self.combo_step = 0
        self._combo_reset_timer = 0.0
        return self.active_weapon

    def cycle_enchantment(self) -> EnchantmentType:
        """Cycle through unlocked blade enchantments."""
        if not self.unlocked_enchantments:
            self.active_enchantment = EnchantmentType.NONE
            return self.active_enchantment
        try:
            idx = self.unlocked_enchantments.index(self.active_enchantment)
            self.active_enchantment = self.unlocked_enchantments[
                (idx + 1) % len(self.unlocked_enchantments)
            ]
        except ValueError:
            self.active_enchantment = self.unlocked_enchantments[0]
        return self.active_enchantment

    def unlock_enchantment(self, ench: EnchantmentType) -> bool:
        """Unlock a new enchantment if not already unlocked."""
        if ench not in self.unlocked_enchantments:
            self.unlocked_enchantments.append(ench)
            return True
        return False

    def update(self, dt: float) -> None:
        """Advance attack cooldown, visual swing arc, and combo window timers."""
        if dt <= 0.0:
            return
        self.attack_timer = max(0.0, self.attack_timer - dt)
        self.swing_arc_timer = max(0.0, self.swing_arc_timer - dt)
        if self._combo_reset_timer > 0.0:
            self._combo_reset_timer = max(0.0, self._combo_reset_timer - dt)
            if self._combo_reset_timer == 0.0:
                self.combo_step = 0

    def start_attack(
        self, player, aim_x: float, aim_y: float
    ) -> tuple[list[Hitbox], dict]:
        """Trigger a melee attack and return spawned Hitboxes plus side effects."""
        if self.attack_timer > 0.0:
            return [], {}

        facing = getattr(player, "facing", 1)
        if aim_x > 0.1:
            dir_x = 1
        elif aim_x < -0.1:
            dir_x = -1
        else:
            dir_x = 1 if facing >= 0 else -1
        self.swing_dir = dir_x

        rect: pygame.Rect = player.rect
        on_ground: bool = getattr(player, "on_ground", True)
        ench = self.active_enchantment
        self.last_attack_is_pogo = False
        self.pogo_bounced = False

        hitboxes: list[Hitbox] = []
        side_effects: dict = {
            "enchantment": ench,
            "weapon": self.active_weapon,
            "particles": [],
        }

        if self.active_weapon == WeaponType.DAGGER:
            if not on_ground and aim_y > 0.4:
                # Aerial pogo / down-slash
                self.last_attack_is_pogo = True
                hb_rect = pygame.Rect(rect.centerx - 22, rect.bottom - 4, 44, 46)
                damage = 16.0
                kb_x = 0.0
                kb_y = 220.0
                duration = 0.13
                cooldown = 0.22
                arc_time = 0.15
                is_crit = False
                piercing = False
                side_effects["pogo"] = True
                side_effects["pogo_bounce_vy"] = -470.0
            else:
                step = self.combo_step % 3
                if step == 0:
                    reach, height = 48, 34
                    damage, kb_x, kb_y = 14.0, 140.0 * dir_x, -70.0
                    duration, cooldown, arc_time, is_crit = 0.10, 0.18, 0.12, False
                elif step == 1:
                    reach, height = 54, 40
                    damage, kb_x, kb_y = 16.0, 175.0 * dir_x, -95.0
                    duration, cooldown, arc_time, is_crit = 0.11, 0.19, 0.13, False
                else:
                    reach, height = 64, 42
                    damage, kb_x, kb_y = 24.0, 265.0 * dir_x, -155.0
                    duration, cooldown, arc_time, is_crit = 0.13, 0.28, 0.16, True

                hb_x = rect.right - 4 if dir_x > 0 else rect.left - reach + 4
                hb_rect = pygame.Rect(hb_x, rect.centery - height // 2, reach, height)
                piercing = False
                self.combo_step = (step + 1) % 3
                self._combo_reset_timer = 0.65
        else:
            # Greatsword: heavy wide cleaving arc, high knockback & poise damage
            step = self.combo_step % 2
            reach, height = 94, 68
            damage = 38.0 if step == 0 else 44.0
            kb_x = (410.0 if step == 0 else 460.0) * dir_x
            kb_y = -210.0 if step == 0 else -160.0
            duration, cooldown, arc_time = 0.18, 0.50, 0.26
            is_crit = step == 1
            piercing = True
            hb_x = rect.right - 10 if dir_x > 0 else rect.left - reach + 10
            hb_rect = pygame.Rect(hb_x, rect.centery - height // 2 - 4, reach, height)
            self.combo_step = (step + 1) % 2
            self._combo_reset_timer = 0.95

        self.attack_timer = cooldown
        self.swing_arc_timer = arc_time
        self.swing_arc_duration = arc_time

        # Apply active enchantment modifications
        if ench == EnchantmentType.EMBER:
            burn_bonus = 8.0 if self.active_weapon == WeaponType.DAGGER else 14.0
            damage += burn_bonus
            if self.last_attack_is_pogo:
                hb_rect = hb_rect.inflate(14, 18)
                hb_rect.y += 9
            else:
                ext = 24
                if dir_x > 0:
                    hb_rect = pygame.Rect(
                        hb_rect.x, hb_rect.y - 6, hb_rect.width + ext, hb_rect.height + 12
                    )
                else:
                    hb_rect = pygame.Rect(
                        hb_rect.x - ext,
                        hb_rect.y - 6,
                        hb_rect.width + ext,
                        hb_rect.height + 12,
                    )
            side_effects["burn_damage"] = burn_bonus
            side_effects["particles"].extend(
                self._make_particles(hb_rect.centerx, hb_rect.centery, dir_x, "ember", 6)
            )

        elif ench == EnchantmentType.BLINK:
            blink_dist = 112.0 if self.active_weapon == WeaponType.DAGGER else 86.0
            blink_dx = dir_x * blink_dist
            blink_dy = aim_y * 42.0 if (not on_ground and abs(aim_y) > 0.4) else 0.0
            piercing = True
            # Extend hitbox along the blink path so blinked-through enemies take the hit
            if dir_x > 0:
                hb_rect = pygame.Rect(
                    hb_rect.x, hb_rect.y, hb_rect.width + int(blink_dist * 0.65), hb_rect.height
                )
            else:
                ext = int(blink_dist * 0.65)
                hb_rect = pygame.Rect(
                    hb_rect.x - ext, hb_rect.y, hb_rect.width + ext, hb_rect.height
                )
            side_effects["blink_dx"] = blink_dx
            side_effects["blink_dy"] = blink_dy
            side_effects["invuln_bonus"] = 0.14
            side_effects["particles"].extend(
                self._make_particles(rect.centerx, rect.centery, dir_x, "glyph", 6)
            )

        elif ench == EnchantmentType.GRAVITY:
            # Pull nearby enemies toward impact point and apply slam knockback
            impact_x = float(hb_rect.centerx)
            impact_y = float(hb_rect.centery)
            kb_y = 260.0 if not self.last_attack_is_pogo else 320.0
            kb_x *= 0.65
            damage += 4.0 if self.active_weapon == WeaponType.DAGGER else 8.0
            side_effects["pull_center"] = (impact_x, impact_y)
            side_effects["pull_radius"] = 190.0 if self.active_weapon == WeaponType.DAGGER else 240.0
            side_effects["pull_strength"] = 520.0
            side_effects["particles"].extend(
                self._make_particles(impact_x, impact_y, dir_x, "abyss", 7)
            )

        elif ench == EnchantmentType.AETHER:
            # Ranged crescent ink-wave hitbox + mana restoration on hit
            mana_gain = 8.0 if self.active_weapon == WeaponType.DAGGER else 13.0
            wave_w = 46 if self.active_weapon == WeaponType.DAGGER else 62
            wave_h = 44 if self.active_weapon == WeaponType.DAGGER else 64
            if self.last_attack_is_pogo:
                wave_rect = pygame.Rect(
                    hb_rect.centerx - wave_w // 2, hb_rect.bottom, wave_w, wave_h
                )
            else:
                wave_x = (
                    hb_rect.right + 8
                    if dir_x > 0
                    else hb_rect.left - wave_w - 8
                )
                wave_rect = pygame.Rect(
                    wave_x, hb_rect.centery - wave_h // 2, wave_w, wave_h
                )
            wave_hitbox = Hitbox(
                rect=wave_rect,
                damage=round(damage * 0.65, 1),
                knockback_x=180.0 * dir_x,
                knockback_y=-60.0,
                source="player",
                enchantment=EnchantmentType.AETHER,
                remaining=0.26,
                piercing=True,
                is_crit=False,
            )
            side_effects["mana_gain"] = mana_gain
            side_effects["wave_velocity"] = (dir_x * 460.0, 0.0)
            side_effects["particles"].extend(
                self._make_particles(wave_rect.centerx, wave_rect.centery, dir_x, "spark", 6)
            )
            # Append primary hitbox first, then crescent wave
            primary = Hitbox(
                rect=hb_rect,
                damage=damage,
                knockback_x=kb_x,
                knockback_y=kb_y,
                source="player",
                enchantment=ench,
                remaining=duration,
                piercing=piercing,
                is_crit=is_crit,
            )
            hitboxes.append(primary)
            hitboxes.append(wave_hitbox)
            return hitboxes, side_effects

        else:
            side_effects["particles"].extend(
                self._make_particles(hb_rect.centerx, hb_rect.centery, dir_x, "ink", 4)
            )

        primary = Hitbox(
            rect=hb_rect,
            damage=damage,
            knockback_x=kb_x,
            knockback_y=kb_y,
            source="player",
            enchantment=ench,
            remaining=duration,
            piercing=piercing,
            is_crit=is_crit,
        )
        hitboxes.append(primary)
        return hitboxes, side_effects

    def _make_particles(
        self, x: float, y: float, dir_x: int, kind: str, count: int
    ) -> list[Particle]:
        color = ENCHANTMENT_COLORS.get(self.active_enchantment, PALETTE["vellum"])
        out: list[Particle] = []
        for i in range(count):
            spread = (i - (count - 1) / 2.0) * 28.0
            out.append(
                Particle(
                    x=x,
                    y=y + spread * 0.25,
                    vx=dir_x * (90.0 + i * 24.0),
                    vy=spread - 25.0,
                    life=0.28,
                    max_life=0.28,
                    size=3.5 if self.active_weapon == WeaponType.DAGGER else 5.0,
                    color=color,
                    kind=kind,
                    gravity=120.0 if kind == "ember" else 0.0,
                )
            )
        return out

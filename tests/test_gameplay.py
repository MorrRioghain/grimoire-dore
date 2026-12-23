"""Tests for agile mage movement, air-sigil platforming, and enchanted melee combat."""

from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.config import AIR_SIGIL_MANA, DASH_SPEED, GLIDE_FALL_SPEED, WALL_JUMP_VX, WALL_JUMP_VY
from src.contracts import EnchantmentType, WeaponType
from src.gameplay.player import Player
from src.gameplay.weapons import WeaponSystem


@pytest.fixture(autouse=True)
def _init_pygame():
    pygame.init()
    yield
    pygame.quit()


def _step(player: Player, frames: int, dt: float, solids, oneways, keys=None, just_pressed=None):
    keys = keys or {}
    all_hitboxes = []
    for i in range(frames):
        jp = (just_pressed or {}) if i == 0 else {}
        player.handle_input(keys, jp)
        all_hitboxes.extend(player.update(dt, solids, oneways))
    return all_hitboxes


def test_player_horizontal_movement_and_jump():
    floor = [pygame.Rect(0, 300, 1000, 48)]
    player = Player(100, 254)  # bottom = 300

    # Settle on floor
    _step(player, 2, 1 / 60, floor, [])
    assert player.on_ground is True
    start_x = player.rect.x

    # Run right
    _step(player, 20, 1 / 60, floor, [], keys={"right": True})
    assert player.rect.x > start_x + 40
    assert player.facing == 1

    # Jump
    _step(player, 1, 1 / 60, floor, [], keys={"jump": True}, just_pressed={"jump": True})
    assert player.on_ground is False
    assert player.vy < -400.0


def test_player_cloak_glide_caps_fall_speed():
    player = Player(100, 50)
    # Fall while holding jump to engage cloak-glide
    _step(player, 40, 1 / 60, [], [], keys={"jump": True})
    assert player.is_gliding is True
    assert player.vy <= GLIDE_FALL_SPEED + 1e-3


def test_player_wall_slide_and_wall_kick():
    # Vertical wall on the right at x = 200
    wall = [pygame.Rect(200, 0, 48, 600)]
    player = Player(172, 150)  # right = 200, flush with wall

    # Hold right while falling against wall
    _step(player, 10, 1 / 60, wall, [], keys={"right": True})
    assert player.on_wall == 1

    # Wall-kick away from the wall
    _step(player, 1, 1 / 60, wall, [], keys={"jump": True}, just_pressed={"jump": True})
    assert player.vx < 0.0
    assert abs(player.vx - (-WALL_JUMP_VX)) < 40.0
    assert player.vy < -400.0
    assert player.facing == -1


def test_player_eight_way_glyph_dash():
    player = Player(200, 200)
    start_x, start_y = player.rect.x, player.rect.y

    # Diagonal up-right glyph-dash
    _step(
        player,
        5,
        1 / 60,
        [],
        [],
        keys={"right": True, "up": True},
        just_pressed={"dash": True},
    )
    assert player.is_dashing is True
    assert player.rect.x > start_x + 20
    assert player.rect.y < start_y - 20
    assert len(player.afterimages) >= 1
    assert abs((player.vx**2 + player.vy**2) ** 0.5 - DASH_SPEED) < 5.0


def test_air_sigil_creation_and_standing_on_platform():
    player = Player(200, 120)
    start_mana = player.mana

    # Spawn mid-air sigil beneath feet
    _step(player, 1, 1 / 60, [], [], just_pressed={"air_sigil": True})
    assert len(player.air_sigils) == 1
    assert player.mana < start_mana
    assert start_mana - player.mana <= AIR_SIGIL_MANA + 0.5

    # Step several frames with no other floors; player should stand on the sigil
    _step(player, 20, 1 / 60, [], [])
    assert player.on_ground is True
    assert player.rect.bottom == player.air_sigils[0].rect.top
    assert player.vy == 0.0


def test_weapon_swap_and_dagger_three_hit_combo():
    player = Player(100, 200)
    player.on_ground = True
    ws = player.weapon_system

    assert ws.active_weapon == WeaponType.DAGGER

    # Perform 3-hit dagger combo
    damages = []
    crits = []
    for _ in range(3):
        ws.attack_timer = 0.0
        hbs, _ = ws.start_attack(player, 1.0, 0.0)
        assert len(hbs) == 1
        damages.append(hbs[0].damage)
        crits.append(hbs[0].is_crit)

    assert damages[2] > damages[0]
    assert crits == [False, False, True]

    # Swap to greatsword via input
    player.handle_input({}, {"swap_weapon": True})
    assert ws.active_weapon == WeaponType.GREATSWORD
    ws.attack_timer = 0.0
    gs_hbs, _ = ws.start_attack(player, 1.0, 0.0)
    assert len(gs_hbs) == 1
    assert gs_hbs[0].damage >= 35.0
    assert gs_hbs[0].piercing is True


def test_all_four_enchantments_distinct_behaviors():
    player = Player(150, 200)
    player.on_ground = True
    ws = player.weapon_system

    # Baseline NONE hitbox
    base_hbs, _ = ws.start_attack(player, 1.0, 0.0)
    base_w = base_hbs[0].rect.width
    base_dmg = base_hbs[0].damage

    # Unlock remaining enchantments
    ws.unlock_enchantment(EnchantmentType.BLINK)
    ws.unlock_enchantment(EnchantmentType.GRAVITY)
    ws.unlock_enchantment(EnchantmentType.AETHER)
    assert set(ws.unlocked_enchantments) == {
        EnchantmentType.NONE,
        EnchantmentType.EMBER,
        EnchantmentType.BLINK,
        EnchantmentType.GRAVITY,
        EnchantmentType.AETHER,
    }

    # 1. EMBER: extra burn damage + extended hitbox
    ws.cycle_enchantment()
    assert ws.active_enchantment == EnchantmentType.EMBER
    ws.attack_timer = 0.0
    ws.combo_step = 0
    ember_hbs, ember_fx = ws.start_attack(player, 1.0, 0.0)
    assert ember_hbs[0].enchantment == EnchantmentType.EMBER
    assert ember_hbs[0].damage > base_dmg
    assert ember_hbs[0].rect.width > base_w
    assert ember_fx.get("burn_damage", 0) > 0

    # 2. BLINK: blinks player forward through targets on strike
    ws.cycle_enchantment()
    assert ws.active_enchantment == EnchantmentType.BLINK
    ws.attack_timer = 0.0
    start_x = player.rect.x
    blink_hbs = _step(
        player, 1, 1 / 60, [], [], keys={"right": True}, just_pressed={"attack": True}
    )
    assert len(blink_hbs) == 1
    assert blink_hbs[0].enchantment == EnchantmentType.BLINK
    assert player.last_attack_effects.get("blink_dx", 0) > 0
    assert player.rect.x > start_x + 50

    # 3. GRAVITY: pulls nearby enemies toward impact point & slams
    ws.cycle_enchantment()
    assert ws.active_enchantment == EnchantmentType.GRAVITY
    ws.attack_timer = 0.0
    grav_hbs, grav_fx = ws.start_attack(player, 1.0, 0.0)
    assert grav_hbs[0].enchantment == EnchantmentType.GRAVITY
    assert "pull_center" in grav_fx
    assert grav_hbs[0].knockback_y > 0

    # 4. AETHER: fires ranged crescent ink-wave hitbox and restores mana on hit
    ws.cycle_enchantment()
    assert ws.active_enchantment == EnchantmentType.AETHER
    ws.attack_timer = 0.0
    aether_hbs, aether_fx = ws.start_attack(player, 1.0, 0.0)
    assert len(aether_hbs) == 2  # melee + ranged crescent wave
    assert aether_hbs[1].enchantment == EnchantmentType.AETHER
    assert aether_fx.get("mana_gain", 0) > 0

    player.mana = 50.0
    player.last_attack_effects = aether_fx
    player.on_attack_hit(aether_hbs[1])
    assert player.mana > 50.0


def test_player_damage_heal_mana_and_lights():
    player = Player(120, 120)
    assert player.take_damage(25.0, knockback_x=-120.0, knockback_y=-180.0) is True
    assert player.hp == 75.0
    # Invulnerability prevents immediate repeat hit
    assert player.take_damage(25.0) is False
    assert player.hp == 75.0

    player.heal(50.0)
    assert player.hp == 100.0

    assert player.spend_mana(30.0) is True
    assert player.mana == 70.0
    assert player.spend_mana(999.0) is False
    player.restore_mana(50.0)
    assert player.mana == 100.0

    lights = player.get_lights()
    assert len(lights) >= 1
    assert lights[0].radius > 0


def test_steady_on_ground_across_consecutive_frames():
    floor = [pygame.Rect(0, 300, 1000, 48)]
    player = Player(100, 254)
    # Settle and verify on_ground never flickers across 30 frames (idle and running)
    _step(player, 2, 1 / 60, floor, [])
    for i in range(30):
        keys = {"right": True} if i >= 15 else {}
        player.handle_input(keys, {})
        player.update(1 / 60, floor, [])
        assert player.on_ground is True


def test_coyote_time_allows_late_ledge_jump():
    # Short ledge ending at x = 200
    ledge = [pygame.Rect(0, 300, 200, 48)]
    player = Player(170, 254)
    _step(player, 2, 1 / 60, ledge, [])
    assert player.on_ground is True

    # Run right until just off the ledge (3 frames after leaving ground < COYOTE_TIME)
    while player.on_ground:
        _step(player, 1, 1 / 60, ledge, [], keys={"right": True})
    assert player.on_ground is False
    _step(player, 2, 1 / 60, ledge, [], keys={"right": True})

    # Jump within coyote window should still launch upward
    _step(player, 1, 1 / 60, ledge, [], keys={"jump": True}, just_pressed={"jump": True})
    assert player.vy < -400.0


def test_jump_buffer_executes_upon_landing():
    floor = [pygame.Rect(0, 300, 1000, 48)]
    # Start 10px above the floor and falling (within JUMP_BUFFER_TIME even while gliding)
    player = Player(100, 244)
    player.vy = 200.0

    # Press jump just before touching the floor
    _step(player, 1, 1 / 60, floor, [], keys={"jump": True}, just_pressed={"jump": True})
    assert player.on_ground is False

    # Step a few frames so player lands and buffered jump fires immediately
    jumped = False
    for _ in range(10):
        player.handle_input({"jump": True}, {})
        player.update(1 / 60, floor, [])
        if player.vy < -400.0:
            jumped = True
            break
    assert jumped is True


def test_greatsword_two_hit_combo():
    player = Player(100, 200)
    player.on_ground = True
    ws = player.weapon_system
    ws.swap_weapon()
    assert ws.active_weapon == WeaponType.GREATSWORD

    hbs0, _ = ws.start_attack(player, 1.0, 0.0)
    assert len(hbs0) == 1
    assert hbs0[0].is_crit is False
    assert ws.combo_step == 1

    ws.attack_timer = 0.0
    hbs1, _ = ws.start_attack(player, 1.0, 0.0)
    assert len(hbs1) == 1
    assert hbs1[0].damage > hbs0[0].damage
    assert hbs1[0].is_crit is True
    assert ws.combo_step == 0


def test_on_attack_hit_pogo_bounce_once_and_aether_mana_per_weapon():
    player = Player(100, 100)
    player.on_ground = False
    ws = player.weapon_system
    ws.unlock_enchantment(EnchantmentType.AETHER)

    # Aerial dagger pogo bounce should trigger at most once per swing
    pogo_hbs, pogo_fx = ws.start_attack(player, 0.0, 1.0)
    assert ws.last_attack_is_pogo is True
    player.last_attack_effects = pogo_fx
    player.vy = 250.0
    player.on_attack_hit(pogo_hbs[0])
    assert player.vy <= -450.0

    # Simulate second hit from the same swing; should NOT re-bounce
    player.vy = 100.0
    player.on_attack_hit(pogo_hbs[0])
    assert player.vy == 100.0

    # Aether mana restore accurate per weapon (8.0 dagger, 13.0 greatsword)
    ws.active_enchantment = EnchantmentType.AETHER
    ws.attack_timer = 0.0
    player.on_ground = True
    dag_hbs, dag_fx = ws.start_attack(player, 1.0, 0.0)
    player.last_attack_effects = dag_fx
    player.mana = 50.0
    player.on_attack_hit(dag_hbs[0])
    assert player.mana == pytest.approx(58.0)

    ws.swap_weapon()
    ws.attack_timer = 0.0
    gs_hbs, gs_fx = ws.start_attack(player, 1.0, 0.0)
    player.last_attack_effects = gs_fx
    player.mana = 50.0
    player.on_attack_hit(gs_hbs[0])
    assert player.mana == pytest.approx(63.0)


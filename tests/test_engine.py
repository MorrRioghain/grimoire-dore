"""Unit tests for Camera, ParticleSystem, and DoreRenderer."""

from __future__ import annotations

import os
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.config import PALETTE, SCREEN_HEIGHT, SCREEN_WIDTH
from src.contracts import (
    AirSigilPlatform,
    EnchantmentType,
    LightSource,
    NPCData,
    SpellId,
    SpellProjectile,
    TomePickup,
    WeaponType,
)
from src.engine.camera import Camera
from src.engine.dore_renderer import DoreRenderer
from src.engine.particles import ParticleSystem


@pytest.fixture(scope="module", autouse=True)
def init_pygame():
    pygame.init()
    pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
    yield
    pygame.quit()


# ------------------------------------------------------------------
# Camera Tests
# ------------------------------------------------------------------
def test_camera_follow_and_bounds_clamping():
    cam = Camera(400, 300)
    bounds = pygame.Rect(0, 0, 1000, 800)

    # Immediate snap when dt == 0, clamped to top-left
    cam.follow(50, 40, 0.0, bounds)
    assert cam.x == 0.0
    assert cam.y == 0.0

    # Smooth follow toward bottom-right, clamped to bounds
    for _ in range(60):
        cam.follow(980, 780, 0.05, bounds)
    assert cam.x == pytest.approx(600.0, abs=1.0)
    assert cam.y == pytest.approx(500.0, abs=1.0)

    # Small room smaller than viewport centers cleanly
    small = pygame.Rect(0, 0, 200, 150)
    cam.follow(100, 75, 0.0, small)
    assert cam.x == pytest.approx(-100.0)
    assert cam.y == pytest.approx(-75.0)


def test_camera_shake_hitstop_and_projection():
    cam = Camera(640, 360)
    cam.x = 100.0
    cam.y = 50.0

    assert cam.world_to_screen(150.0, 90.0) == (50, 40)
    rect = cam.apply_rect(pygame.Rect(150, 90, 30, 40))
    assert rect == pygame.Rect(50, 40, 30, 40)

    cam.add_shake(10.0)
    assert cam.shake == pytest.approx(10.0)

    cam.trigger_hitstop(0.12)
    assert cam.update(0.05) == 0.0
    assert cam.update(0.08) == 0.0  # consumes remaining 0.07s
    assert cam.update(0.016) == pytest.approx(0.016)
    assert cam.shake < 10.0


# ------------------------------------------------------------------
# ParticleSystem Tests
# ------------------------------------------------------------------
def test_particle_system_emit_update_and_draw():
    ps = ParticleSystem()
    cam = Camera(SCREEN_WIDTH, SCREEN_HEIGHT)
    surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))

    for kind in ("ink", "spark", "glyph", "ember", "ash", "solar", "abyss"):
        ps.emit(200, 200, 6, kind=kind, life_range=(0.2, 0.4), gravity=100.0)
    ps.emit_glyph_ring(300, 300, 40.0, PALETTE["solar_gold"])

    initial_count = len(ps.particles)
    assert initial_count >= 50

    ps.update(0.1)
    ps.draw(surf, cam)
    assert len(ps.particles) == initial_count

    # Advance past max lifetime -> all expire
    ps.update(1.5)
    assert len(ps.particles) == 0


# ------------------------------------------------------------------
# DoreRenderer Tests
# ------------------------------------------------------------------
def test_dore_renderer_patterns_and_parallax():
    renderer = DoreRenderer(640, 360)
    cam = Camera(640, 360)
    surf = pygame.Surface((640, 360))

    assert set(renderer.patterns.keys()) >= {"horizontal", "diagonal", "cross", "stipple"}

    for zone in ("nave_of_ash", "sunken_scriptorium", "belfry_of_eclipses", "abyssal_ossuary", "unknown_zone"):
        renderer.draw_parallax_bg(surf, cam, zone, 1.25)

    # Confirm genuinely non-uniform parallax artwork rendered across the frame
    sampled = {
        surf.get_at((x, y))[:3]
        for x in range(20, 620, 40)
        for y in range(20, 340, 40)
    }
    assert len(sampled) > 3


def test_dore_renderer_tiles_sigil_mage_enemies_npc_tome():
    renderer = DoreRenderer(640, 360)
    cam = Camera(640, 360)
    surf = pygame.Surface((640, 360))
    surf.fill(PALETTE["ink_void"])

    # Tiles
    for i, kind in enumerate(("stone", "pillar", "platform", "altar")):
        renderer.draw_tile(surf, pygame.Rect(40 + i * 110, 280, 96, 48), kind, cam)

    # Air sigil
    sigil = AirSigilPlatform(rect=pygame.Rect(160, 200, 72, 10), remaining=2.5, max_duration=3.2, glyph_seed=7)
    renderer.draw_air_sigil(surf, sigil, cam, 0.5)

    # Mage with weapon swing & afterimages
    ws = SimpleNamespace(
        active_weapon=WeaponType.GREATSWORD,
        active_enchantment=EnchantmentType.EMBER,
        swing_arc_timer=0.1,
        swing_dir=1,
    )
    player = SimpleNamespace(
        rect=pygame.Rect(120, 180, 28, 46),
        vx=220.0,
        vy=-40.0,
        facing=1,
        is_gliding=True,
        invuln_timer=0.0,
        afterimages=[(100.0, 180.0, 0.5), (110.0, 180.0, 0.8)],
        weapon_system=ws,
    )
    renderer.draw_mage(surf, player, cam, 1.0)

    # All 5 enemy archetypes
    for i, ekind in enumerate(("ink_wraith", "gargoyle", "censer_knight", "eclipse_warden", "hollow_engraver")):
        enemy = SimpleNamespace(
            rect=pygame.Rect(60 + i * 110, 120, 44, 56),
            kind=ekind,
            facing=-1,
            hp=40.0,
            max_hp=100.0,
            is_boss=ekind in ("eclipse_warden", "hollow_engraver"),
            hurt_timer=0.1 if i == 0 else 0.0,
            burn_timer=0.5 if i == 1 else 0.0,
            dead=False,
        )
        renderer.draw_enemy(surf, enemy, cam, 1.5)

    # NPC & Tome
    npc = NPCData(
        id="vael",
        name="Archivist Vael",
        title="Keeper",
        room_id="nave_of_ash",
        x=320.0,
        y=280.0,
        dialogue_intro=["Welcome."],
        dialogue_active=["Seek the tomes."],
        dialogue_complete=["Well done."],
    )
    renderer.draw_npc(surf, npc, cam, 1.5)

    tome = TomePickup(
        id="tome_gale",
        title="Gale Sigil",
        spell_id=SpellId.GALE_SIGIL,
        enchantment=None,
        quest_item=None,
        room_id="nave_of_ash",
        x=420.0,
        y=240.0,
        lore_snippet="Wind etched in ink.",
    )
    renderer.draw_tome(surf, tome, cam, 1.5)


def test_dore_renderer_grand_spells_chiaroscuro_and_frame():
    renderer = DoreRenderer(640, 360)
    cam = Camera(640, 360)
    surf = pygame.Surface((640, 360))
    surf.fill(PALETTE["stone_mid"])

    spell_sys = SimpleNamespace(
        projectiles=[
            SpellProjectile(100, 180, 300, 0, 10, 20, SpellId.LUMINOUS_QUILL, 0.5, 1.0),
            SpellProjectile(220, 200, 0, -80, 22, 15, SpellId.GALE_SIGIL, 0.5, 1.0),
            SpellProjectile(320, 260, 0, 0, 24, 30, SpellId.IRON_BRAMBLE, 0.5, 1.0),
        ],
        active_halo_timer=3.0,
        _halo_angle=0.5,
        active_sun={
            "x": 200.0,
            "y": 110.0,
            "timer": 4.0,
            "max_timer": 6.5,
            "radius": 60.0,
            "pulse_timer": 0.4,
        },
        active_monstrosity={
            "x": 460.0,
            "y": 170.0,
            "timer": 4.2,
            "max_timer": 6.5,
            "slam_timer": 0.15,
            "tentacles": [
                {"offset_x": -140.0, "length": 180.0, "phase": 0.0, "angle": -0.2, "slamming": True},
                {"offset_x": 140.0, "length": 180.0, "phase": 1.0, "angle": 0.2, "slamming": False},
            ],
        },
    )
    renderer.draw_spell_effects(surf, spell_sys, cam, 2.0)

    # Chiaroscuro lighting: lit center should be brighter than unlit corner
    lit_surf = pygame.Surface((640, 360))
    lit_surf.fill(PALETTE["parchment"])
    lights = [
        LightSource(x=320.0, y=180.0, radius=160.0, color=PALETTE["solar_gold"], intensity=1.0, flicker=0.2),
    ]
    renderer.apply_chiaroscuro(lit_surf, lights, cam, ambient_darkness=200)
    center_lum = sum(lit_surf.get_at((320, 180))[:3])
    corner_lum = sum(lit_surf.get_at((20, 20))[:3])
    assert center_lum > corner_lum

    # Engraved frame overlay
    renderer.draw_engraving_frame(lit_surf)


def test_dore_renderer_monstrosity_spell_system_tentacle_shape():
    """Verify SUMMON_MONSTROSITY renders SpellSystem's offset_x/length/phase/angle/slamming tentacles."""
    renderer = DoreRenderer(640, 360)
    cam = Camera(640, 360)
    surf = pygame.Surface((640, 360))
    bg = PALETTE["stone_mid"]
    surf.fill(bg)

    spell_sys = SimpleNamespace(
        projectiles=[],
        active_sun=None,
        active_monstrosity={
            "x": 320.0,
            "y": 100.0,
            "timer": 4.0,
            "max_timer": 6.5,
            "slam_timer": 0.4,
            "tentacles": [
                {"offset_x": -180.0, "length": 190.0, "phase": 0.0, "angle": -0.3, "slamming": True},
                {"offset_x": 180.0, "length": 190.0, "phase": 1.2, "angle": 0.3, "slamming": False},
            ],
        },
    )
    renderer.draw_spell_effects(surf, spell_sys, cam, 1.0)

    # Confirm pixels far below/outward from monstrosity head were drawn by extended tentacles
    extended_pixels = [
        surf.get_at((x, y))[:3]
        for x in range(100, 540, 10)
        for y in range(240, 330, 10)
    ]
    assert any(px != bg for px in extended_pixels)


def test_dore_renderer_active_halo_timer_direct():
    """Verify Aegis Halo orbiting glyph rings render directly from active_halo_timer without fake projectiles."""
    renderer = DoreRenderer(640, 360)
    cam = Camera(640, 360)
    surf = pygame.Surface((640, 360))
    bg = PALETTE["ink_void"]
    surf.fill(bg)

    player = SimpleNamespace(
        rect=pygame.Rect(306, 157, 28, 46),
        vx=0.0,
        vy=0.0,
        facing=1,
        is_gliding=False,
        invuln_timer=0.0,
        afterimages=[],
        weapon_system=None,
    )
    renderer.draw_mage(surf, player, cam, 0.0)
    surf.fill(bg)  # Clear mage so only Aegis Halo pixels remain

    spell_sys = SimpleNamespace(
        projectiles=[],
        active_sun=None,
        active_monstrosity=None,
        active_halo_timer=4.0,
        _halo_angle=0.0,
    )
    renderer.draw_spell_effects(surf, spell_sys, cam, 1.0)

    # Orb 0 at angle 0.0 is at (cx + 64, cy) = (384, 180)
    ring_pixels = [
        surf.get_at((x, y))[:3]
        for x in range(372, 396, 2)
        for y in range(168, 192, 2)
    ]
    assert any(px != bg for px in ring_pixels)


def test_character_animator_states_and_squash_stretch():
    from src.engine.animator import CharacterAnimator

    anim = CharacterAnimator()
    ws = SimpleNamespace(swing_arc_timer=0.0, combo_step=0)
    p = SimpleNamespace(
        vx=0.0,
        vy=0.0,
        facing=1,
        on_ground=True,
        on_wall=0,
        is_gliding=False,
        is_dashing=False,
        weapon_system=ws,
    )

    # Idle
    pose = anim.update(p, 0.0)
    assert pose.state == "idle"
    assert pose.sprite_key == "player_mage"

    # Run cycle + footstep trigger
    p.vx = 280.0
    footsteps = 0
    saw_run_pose = False
    for i in range(1, 30):
        pose = anim.update(p, i * (1.0 / 60.0))
        assert pose.state == "run"
        if pose.sprite_key == "player_mage_run":
            saw_run_pose = True
        if pose.footstep_triggered:
            footsteps += 1
    assert saw_run_pose
    assert footsteps >= 1

    # Takeoff jump stretch
    p.on_ground = False
    p.vy = -520.0
    pose = anim.update(p, 0.6)
    assert pose.state == "jump_rise"
    assert pose.sprite_key == "player_mage_jump"
    assert pose.scale_y > 1.05

    # Cloak glide
    p.vy = 110.0
    p.is_gliding = True
    pose = anim.update(p, 0.65)
    assert pose.state == "glide"

    # Wall slide
    p.is_gliding = False
    p.on_wall = 1
    pose = anim.update(p, 0.7)
    assert pose.state == "wall_slide"

    # Landing squash
    p.on_wall = 0
    p.vy = 450.0
    anim.update(p, 0.72)
    p.on_ground = True
    p.vy = 0.0
    p.vx = 0.0
    pose = anim.update(p, 0.74)
    assert pose.landed_triggered
    assert pose.scale_x > 1.08

    # Glyph-dash & melee attack
    p.is_dashing = True
    pose = anim.update(p, 0.76)
    assert pose.state == "dash"
    p.is_dashing = False
    ws.swing_arc_timer = 0.14
    pose = anim.update(p, 0.78)
    assert pose.state == "attack"
    assert pose.sprite_key == "player_mage_attack"

"""Headless tests for 3D Mage Arena FPS mode, character customization, raycaster, and Grand Spells."""

from __future__ import annotations

import os
from pathlib import Path
import pygame

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from src.contracts import EnchantmentType, SpellId, WeaponType
from src.fps.arena_world import ArenaWorld
from src.fps.customization import CharacterCustomization, CustomizationUI
from src.fps.game import FPSGame
from src.magic.quests import QuestSystem


def test_character_customization_cycle_and_persistence(tmp_path: Path):
    from src.fps.customization import SKIN_CATALOG

    c = CharacterCustomization()
    assert len(SKIN_CATALOG) == 4
    orig_id = c.skin.id
    c.cycle("skin_index", 1)
    assert c.skin.id != orig_id
    c.cycle("weapon_index", 1)
    assert c.weapon_type == WeaponType.GREATSWORD

    profile = tmp_path / "profile.json"
    c.save(profile)
    loaded = CharacterCustomization.load(profile)
    assert loaded.skin_index == c.skin_index
    assert loaded.skin.id == c.skin.id
    assert loaded.weapon_type == WeaponType.GREATSWORD


def test_arena_world_movement_combat_and_grand_spells():
    quests = QuestSystem()
    world = ArenaWorld(quests)
    start_y = world.player_y
    world.move_player(forward=1.0, strafe=0.0, jump=True, dash=False, dt=0.1)
    assert world.player_y < start_y
    assert world.player_z > 0.0

    # Unlock all showcase spells and cast Sol Invictus & Abyssus
    world.unlock_all_showcase()
    world.equipped_spell_idx = world.unlocked_spells.index(SpellId.SUMMON_SUN)
    assert world.cast_equipped_spell((236, 172, 58))
    assert world.active_sun is not None

    world.mana = 100.0
    world.equipped_spell_idx = world.unlocked_spells.index(SpellId.SUMMON_MONSTROSITY)
    assert world.cast_equipped_spell((156, 36, 56))
    assert world.active_monstrosity is not None

    # Melee attack & update loop
    world.melee_attack()
    for _ in range(15):
        world.update(1.0 / 60.0)


def test_fps_game_headless_render_and_customization_screen():
    game = FPSGame(headless=True, debug=True)
    # Render customization screen
    game.mode = "customize"
    game.render()
    assert game.screen.get_size() == (1280, 720)

    # Enter 3D arena, cast Sun, and render
    game.enter_arena()
    game.world.unlock_all_showcase()
    game.world.equipped_spell_idx = game.world.unlocked_spells.index(SpellId.SUMMON_SUN)
    game.world.cast_equipped_spell(game.custom.ink_color)
    for _ in range(10):
        game.step(1.0 / 60.0)
        game.render()
    pygame.quit()


def test_ultrakill_mechanics_and_isaac_synergies():
    from src.fps.arena_world import ArenaProjectile
    from src.fps.isaac_items import RELIC_CATALOG

    quests = QuestSystem()
    world = ArenaWorld(quests)

    # Isaac Relics stack cleanly
    world.collect_relic(RELIC_CATALOG["inner_eye"])
    world.collect_relic(RELIC_CATALOG["spoon_bender"])
    world.collect_relic(RELIC_CATALOG["ipecac_phial"])
    assert world.synergy.shot_count == 3
    assert world.synergy.homing is True
    assert world.synergy.explosive is True
    assert world.item_banner is not None

    # Cast triple homing explosive shot
    assert world.cast_equipped_spell((180, 210, 220))
    assert len(world.projectiles) >= 3
    assert all(p.homing and p.explosive for p in world.projectiles)

    # Brimstone Chalice fires instant piercing crimson blood-laser
    world.collect_relic(RELIC_CATALOG["brimstone_chalice"])
    world.spell_cooldowns[SpellId.LUMINOUS_QUILL] = 0.0
    world.mana = 100.0
    assert world.cast_equipped_spell((220, 40, 50))
    assert len(world.active_beams) >= 1

    # ULTRAKILL Projectile Parry reflects enemy bolt, heals HP, and boosts Style Meter!
    world.hp = 60.0
    bolt = ArenaProjectile(world.player_x, world.player_y - 1.0, 0.0, 5.0, 15.0, 0.25, 2.0, "enemy", (200, 30, 40))
    world.projectiles.append(bolt)
    world.melee_attack()
    assert bolt.source == "player"
    assert bolt.parried is True
    assert world.hp > 60.0
    assert world.style.points >= 250.0

    # ULTRAKILL Airborne Ground-Slam triggers shockwave explosion
    world.player_z = 2.0
    world.move_player(0.0, 0.0, jump=False, dash=False, dt=0.05, slide_or_slam=True)
    assert world.is_slamming is True
    for _ in range(12):
        world.move_player(0.0, 0.0, jump=False, dash=False, dt=0.05, slide_or_slam=False)
    assert not world.is_slamming
    assert len(world.explosions) >= 1


def test_3d_spell_trajectories_helix_mortar_and_trails():
    from src.fps.isaac_items import RELIC_CATALOG

    quests = QuestSystem()
    world = ArenaWorld(quests)
    world.player_pitch = 0.25

    # Luminous Quill corkscrew helix + 3D trail
    assert world.cast_equipped_spell((180, 210, 220))
    p = world.projectiles[0]
    assert p.helix_amp > 0.0
    assert p.vz > 0.0
    for _ in range(6):
        world.update(1.0 / 60.0)
    assert len(p.trail) >= 5

    # Ipecac ballistic mortar arc (gravity > 0, positive launch vz)
    world.collect_relic(RELIC_CATALOG["ipecac_phial"])
    world.spell_cooldowns[SpellId.LUMINOUS_QUILL] = 0.0
    world.mana = 100.0
    world.projectiles.clear()
    assert world.cast_equipped_spell((136, 206, 98))
    mortar = world.projectiles[0]
    assert mortar.gravity > 0.0
    assert mortar.vz > 3.0

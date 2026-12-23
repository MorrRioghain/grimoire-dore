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
    c = CharacterCustomization()
    c.strip_all()
    assert c.robe_id == "none"
    assert c.armor_id == "none"
    assert c.hat_id == "none"
    assert c.cloak_id == "none"
    assert not c.has_armor

    c.cycle("robe_index", 2)
    c.cycle("armor_index", 1)
    c.cycle("hat_index", 2)
    c.cycle("cloak_index", 2)
    c.cycle("ink_index", 1)
    c.cycle("weapon_index", 1)
    assert c.has_armor
    assert c.weapon_type == WeaponType.GREATSWORD

    profile = tmp_path / "profile.json"
    c.save(profile)
    loaded = CharacterCustomization.load(profile)
    assert loaded.robe_index == c.robe_index
    assert loaded.armor_index == c.armor_index
    assert loaded.hat_index == c.hat_index
    assert loaded.cloak_index == c.cloak_index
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

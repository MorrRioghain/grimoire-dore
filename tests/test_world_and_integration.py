"""Unit and end-to-end integration tests for world, enemies, HUD, and Game loop."""

from __future__ import annotations

import os
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.config import SCREEN_HEIGHT, SCREEN_WIDTH
from src.contracts import EnchantmentType, SpellId
from src.main import Game
from src.world.enemies import Enemy
from src.world.level import World


def test_enemy_behaviors_and_damage() -> None:
    """All 5 enemy kinds update cleanly, telegraph/attack, take damage, burn, and pull."""
    world = World()
    room = world.current_room

    class _DummyPlayer:
        rect = pygame.Rect(300, 740, 28, 46)

    dummy_player = _DummyPlayer()

    for kind in ("ink_wraith", "gargoyle", "censer_knight", "eclipse_warden", "hollow_engraver"):
        e = Enemy(kind, 380.0, 740.0)
        assert not e.dead
        assert e.hp == e.max_hp
        # Step enough ticks for AI to transition out of idle and generate hitboxes
        produced_hb = False
        for _ in range(90):
            hbs = e.update(1.0 / 60.0, dummy_player, room.solid_rects)
            if hbs:
                produced_hb = True
        assert produced_hb or e.state != "idle", f"{kind} did not activate AI"

        # Gravity pull
        prev_vx = e.vx
        e.apply_gravity_pull(200.0, 740.0, 0.1)
        assert e.vx < prev_vx

        # Ember damage applies burn
        assert e.take_damage(20.0, 50.0, -40.0, EnchantmentType.EMBER)
        assert e.burn_timer > 0.0

        # Lethal damage marks dead
        assert e.take_damage(9999.0, 0.0, 0.0, EnchantmentType.NONE)
        assert e.dead
        assert e.hp == 0.0
        assert not e.take_damage(10.0, 0.0, 0.0, EnchantmentType.NONE)


def test_world_rooms_tomes_npcs_and_bosses() -> None:
    """World contains all 4 interconnected rooms, NPCs, tomes, quest items, and both bosses."""
    world = World()
    expected_rooms = {
        "nave_of_ash",
        "sunken_scriptorium",
        "belfry_of_eclipses",
        "abyssal_ossuary",
    }
    assert set(world.rooms.keys()) == expected_rooms

    # Verify every portal points to a valid room
    for room in world.rooms.values():
        assert len(room.solid_rects) > 0
        assert len(room.portals) >= 1
        for portal in room.portals:
            assert portal.target_room in world.rooms

    # Verify tomes & quest items
    all_tomes = world.all_tomes()
    spell_ids = {t.spell_id for t in all_tomes if t.spell_id is not None}
    assert {SpellId.GALE_SIGIL, SpellId.IRON_BRAMBLE, SpellId.AEGIS_HALO}.issubset(spell_ids)
    solar_lenses = [t for t in all_tomes if t.quest_item == "solar_lens"]
    forbidden_plates = [t for t in all_tomes if t.quest_item == "forbidden_plate"]
    assert len(solar_lenses) == 2
    assert len(forbidden_plates) == 2

    # Verify bosses
    boss_kinds = {b.kind for b in world.all_bosses()}
    assert boss_kinds == {"eclipse_warden", "hollow_engraver"}

    # Verify room transitions
    sx, sy = world.change_room("belfry_of_eclipses")
    assert world.current_room_id == "belfry_of_eclipses"
    assert sx > 0 and sy > 0


def test_game_headless_integration_and_grand_spells() -> None:
    """Full Game steps, renders HUD/overlays, collects tomes, and casts both Grand Spells."""
    game = Game(headless=True)
    assert game.screen.get_size() == (SCREEN_WIDTH, SCREEN_HEIGHT)

    # Run 12 gameplay ticks with movement & render
    for i in range(12):
        game.step(1.0 / 60.0, keys_dict={"right": True}, just_pressed={"air_sigil": i == 5})
        game.render()

    # Unlock all via showcase helper and verify both Grand Spells cast cleanly
    game.unlock_all_showcase()
    assert SpellId.SUMMON_SUN in game.spells.unlocked_spells
    assert SpellId.SUMMON_MONSTROSITY in game.spells.unlocked_spells

    # Cast Sol Invictus (SUMMON_SUN)
    game.spells.select_spell(game.spells.unlocked_spells.index(SpellId.SUMMON_SUN))
    game.player.mana = game.player.max_mana
    game.step(1.0 / 60.0, cast_requested=True)
    assert game.spells.active_sun is not None
    game.render()

    # Cast Abyssus (SUMMON_MONSTROSITY)
    game.spells.select_spell(game.spells.unlocked_spells.index(SpellId.SUMMON_MONSTROSITY))
    game.player.mana = game.player.max_mana
    game.step(1.0 / 60.0, cast_requested=True)
    assert game.spells.active_monstrosity is not None
    game.render()

    # Render all UI overlays cleanly
    game.mode = "grimoire"
    game.render()
    game.mode = "paused"
    game.render()
    game.mode = "title"
    game.render()

    # Dialogue overlay
    vael = game.world.get_room("nave_of_ash").npcs[0]
    game._begin_dialogue(vael)
    assert game.mode == "dialogue"
    game.render()

    pygame.quit()

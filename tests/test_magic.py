"""Unit tests for SpellSystem, SPELL_CATALOG, and QuestSystem."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.contracts import EnchantmentType, SpellId, SpellTier
from src.magic.quests import QuestSystem
from src.magic.spells import SPELL_CATALOG, SpellSystem


@dataclass
class DummyPlayer:
    rect: pygame.Rect = field(default_factory=lambda: pygame.Rect(400, 300, 28, 46))
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1
    mana: float = 100.0
    max_mana: float = 100.0
    on_ground: bool = True

    def spend_mana(self, amount: float) -> bool:
        if self.mana < amount:
            return False
        self.mana -= amount
        return True


@dataclass
class DummyEnemy:
    rect: pygame.Rect
    dead: bool = False
    pulled_count: int = 0

    def apply_gravity_pull(self, cx: float, cy: float, dt: float) -> None:
        self.pulled_count += 1


class DummyWeaponSystem:
    def __init__(self) -> None:
        self.unlocked_enchantments: list[EnchantmentType] = [
            EnchantmentType.NONE,
            EnchantmentType.EMBER,
        ]

    def unlock_enchantment(self, ench: EnchantmentType) -> None:
        if ench not in self.unlocked_enchantments:
            self.unlocked_enchantments.append(ench)


def test_spell_catalog_completeness() -> None:
    assert set(SPELL_CATALOG.keys()) == set(SpellId)
    for sid, defn in SPELL_CATALOG.items():
        assert defn.id == sid
        assert len(defn.name) > 0
        assert len(defn.description) > 10
        assert len(defn.lore) > 20
        assert defn.mana_cost > 0
        assert defn.cooldown > 0

    assert SPELL_CATALOG[SpellId.LUMINOUS_QUILL].tier == SpellTier.CANTRIP
    assert SPELL_CATALOG[SpellId.GALE_SIGIL].tier == SpellTier.CANTRIP
    assert SPELL_CATALOG[SpellId.IRON_BRAMBLE].tier == SpellTier.ARCANE
    assert SPELL_CATALOG[SpellId.AEGIS_HALO].tier == SpellTier.ARCANE
    assert SPELL_CATALOG[SpellId.SUMMON_SUN].tier == SpellTier.GRAND_FORBIDDEN
    assert SPELL_CATALOG[SpellId.SUMMON_SUN].quest_required == "quest_sol_invictus"
    assert SPELL_CATALOG[SpellId.SUMMON_MONSTROSITY].tier == SpellTier.GRAND_FORBIDDEN
    assert SPELL_CATALOG[SpellId.SUMMON_MONSTROSITY].quest_required == "quest_abyssus"


def test_spell_system_selection_unlock_and_guards() -> None:
    ss = SpellSystem()
    assert ss.unlocked_spells == [SpellId.LUMINOUS_QUILL]
    assert ss.equipped_spell().id == SpellId.LUMINOUS_QUILL
    assert ss.can_cast(SpellId.LUMINOUS_QUILL, 100.0)
    assert not ss.can_cast(SpellId.GALE_SIGIL, 100.0)
    assert not ss.can_cast(SpellId.LUMINOUS_QUILL, 2.0)

    assert ss.unlock_spell(SpellId.GALE_SIGIL) is True
    assert ss.unlock_spell(SpellId.GALE_SIGIL) is False
    ss.cycle_spell()
    assert ss.equipped_spell().id == SpellId.GALE_SIGIL
    ss.select_spell(0)
    assert ss.equipped_spell().id == SpellId.LUMINOUS_QUILL


def test_cast_standard_spells_luminous_gale_bramble_halo() -> None:
    ss = SpellSystem()
    for sid in (SpellId.GALE_SIGIL, SpellId.IRON_BRAMBLE, SpellId.AEGIS_HALO):
        ss.unlock_spell(sid)

    # 1. Luminous Quill
    player = DummyPlayer(mana=100.0)
    res = ss.cast(player, 1.0, 0.0)
    assert res["cast"] is True
    assert res["spell_id"] == SpellId.LUMINOUS_QUILL
    assert len(ss.projectiles) == 1
    assert ss.projectiles[0].piercing is True
    hitboxes = ss.update(0.016, player, [], [])
    quill_hbs = [hb for hb in hitboxes if hb.spell_id == SpellId.LUMINOUS_QUILL]
    assert len(quill_hbs) == 1
    assert quill_hbs[0].remaining == pytest.approx(0.016)
    # Cooldown prevents immediate recast
    assert ss.can_cast(SpellId.LUMINOUS_QUILL, 100.0) is False

    # 2. Gale Sigil boosts upward velocity and launches foes
    ss.select_spell(1)
    player.mana = 100.0
    player.vy = 120.0
    res_gale = ss.cast(player, 0.0, -1.0)
    assert res_gale["cast"] is True
    assert player.vy < -500.0
    assert any(hb.knockback_y < -400.0 for hb in res_gale["hitboxes"])

    # 3. Iron Bramble erupts immediate + delayed ground thorns
    ss.select_spell(2)
    player.mana = 100.0
    res_bramble = ss.cast(player, 1.0, 0.0)
    assert res_bramble["cast"] is True
    assert len(res_bramble["hitboxes"]) >= 1
    bramble_hits = []
    for _ in range(10):
        bramble_hits.extend(ss.update(0.05, player, [], []))
    assert any(hb.spell_id == SpellId.IRON_BRAMBLE for hb in bramble_hits)

    # 4. Aegis Halo activates orbiting rings + light
    ss.select_spell(3)
    player.mana = 100.0
    res_halo = ss.cast(player, 1.0, 0.0)
    assert res_halo["cast"] is True
    assert ss.active_halo_timer == pytest.approx(5.0)
    halo_hits = ss.update(0.2, player, [], [])
    assert any(hb.spell_id == SpellId.AEGIS_HALO for hb in halo_hits)
    assert len(ss.get_lights(player)) >= 1


def test_grand_forbidden_summon_sun() -> None:
    ss = SpellSystem()
    ss.unlock_spell(SpellId.SUMMON_SUN)
    ss.select_spell(1)
    player = DummyPlayer(mana=100.0)
    enemy = DummyEnemy(rect=pygame.Rect(520, 300, 36, 48))

    res = ss.cast(player, 1.0, 0.0)
    assert res["cast"] is True
    assert res["spell_id"] == SpellId.SUMMON_SUN
    assert res["screen_shake"] >= 10.0
    assert len(res["hitboxes"]) >= 1
    assert ss.active_sun is not None
    assert ss.active_sun["timer"] == pytest.approx(6.5)

    lights = ss.get_lights(player)
    assert any(light.radius >= 600.0 for light in lights)

    # Step past one solar pulse (0.65s)
    pulse_hits = []
    for _ in range(8):
        pulse_hits.extend(ss.update(0.1, player, [], [enemy]))
    assert any(hb.spell_id == SpellId.SUMMON_SUN for hb in pulse_hits)
    assert enemy.pulled_count > 0
    assert any(p.spell_id == SpellId.SUMMON_SUN for p in ss.projectiles)

    # Step until miniature Sun expires
    for _ in range(70):
        ss.update(0.1, player, [], [enemy])
    assert ss.active_sun is None


def test_grand_forbidden_summon_monstrosity() -> None:
    ss = SpellSystem()
    ss.unlock_spell(SpellId.SUMMON_MONSTROSITY)
    ss.select_spell(1)
    player = DummyPlayer(mana=100.0)
    enemy = DummyEnemy(rect=pygame.Rect(540, 310, 40, 52))

    res = ss.cast(player, 1.0, 0.0)
    assert res["cast"] is True
    assert res["spell_id"] == SpellId.SUMMON_MONSTROSITY
    assert res["screen_shake"] >= 12.0
    assert ss.active_monstrosity is not None
    assert ss.active_monstrosity["timer"] == pytest.approx(6.5)
    assert len(ss.active_monstrosity["tentacles"]) >= 4

    lights = ss.get_lights(player)
    assert any(light.radius >= 400.0 for light in lights)

    # Step past one tentacle slam cycle (0.75s)
    slam_hits = []
    for _ in range(9):
        slam_hits.extend(ss.update(0.1, player, [], [enemy]))
    assert any(hb.spell_id == SpellId.SUMMON_MONSTROSITY for hb in slam_hits)

    # Step until Leviathan expires
    for _ in range(70):
        ss.update(0.1, player, [], [enemy])
    assert ss.active_monstrosity is None


def test_quest_system_full_progression_and_rewards() -> None:
    qs = QuestSystem()
    ss = SpellSystem()
    ws = DummyWeaponSystem()

    assert set(qs.quests.keys()) == {
        "quest_archivist_tomes",
        "quest_sol_invictus",
        "quest_abyssus",
    }

    # 1. Archivist Vael's quest -> unlocks BLINK
    q1 = qs.start_quest("quest_archivist_tomes")
    assert q1 is not None and q1.active
    assert len(qs.get_active_quests()) == 1
    qs.record_event("tome_collected", "tome_gale", spell_system=ss, weapon_system=ws)
    assert not q1.completed
    notes = qs.record_event(
        "tome_collected", "tome_bramble", spell_system=ss, weapon_system=ws
    )
    assert q1.completed
    assert EnchantmentType.BLINK in ws.unlocked_enchantments
    assert any("Pages of the Ash Nave" in n for n in notes)

    # 2. Sol Invictus quest (including pre-collected lens before talking to NPC)
    qs.record_event("item_collected", "solar_lens_1", spell_system=ss, weapon_system=ws)
    qs.record_event("npc_talked", "solar_anchorite", spell_system=ss, weapon_system=ws)
    assert qs.quests["quest_sol_invictus"].active
    qs.record_event("item_collected", "solar_lens_2", spell_system=ss, weapon_system=ws)
    assert not qs.quests["quest_sol_invictus"].completed
    qs.record_event("enemy_killed", "eclipse_warden", spell_system=ss, weapon_system=ws)
    assert qs.quests["quest_sol_invictus"].completed
    assert SpellId.SUMMON_SUN in ss.unlocked_spells
    assert EnchantmentType.AETHER in ws.unlocked_enchantments

    # 3. Abyssus quest -> unlocks SUMMON_MONSTROSITY + GRAVITY
    qs.start_quest("quest_abyssus")
    qs.record_event("item_collected", "forbidden_plate", spell_system=ss, weapon_system=ws)
    qs.record_event("item_collected", "forbidden_plate", spell_system=ss, weapon_system=ws)
    qs.record_event("enemy_killed", "hollow_engraver", spell_system=ss, weapon_system=ws)
    assert qs.quests["quest_abyssus"].completed
    assert SpellId.SUMMON_MONSTROSITY in ss.unlocked_spells
    assert EnchantmentType.GRAVITY in ws.unlocked_enchantments
    assert len(qs.get_completed_quests()) == 3

    # Notifications expire over time; non-positive durations are ignored
    assert len(qs.notifications) > 0
    qs.update(10.0)
    assert len(qs.notifications) == 0
    qs.add_notification("ignored zero", duration=0.0)
    qs.add_notification("ignored negative", duration=-1.5)
    assert len(qs.notifications) == 0

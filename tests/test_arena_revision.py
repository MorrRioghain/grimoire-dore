import random
import numpy as np
import pytest

from src.contracts import EnchantmentType, SpellId
from src.fps.arena_world import ArenaWorld, ArenaProjectile
from src.fps.effigies import effigy, KINDS
from src.fps.folio import SEALS, ArenaPage, PAGES, SPELL_CATALOG, RELIC_TIERS, draw_relics
from src.fps.isaac_items import RELIC_CATALOG
from src.magic.quests import QuestSystem


def arena():
    return ArenaWorld(QuestSystem(), seed=21)


def equip(world, page):
    world.unlock_spell(page)
    world.assign_spell_to_slot(0, page)


def test_distinct_pages_from_combat_and_quests():
    w = arena()
    assert PAGES.keys() == SPELL_CATALOG.keys()
    for e in w.enemies[:3]:
        w._damage_enemy(e, 999, EnchantmentType.NONE)
    assert not w.tomes and len(w.coins) == 3
    assert ArenaPage.CHAIN not in w.unlocked_spells
    for stage in range(5):
        w._setup_layer(stage)
        w.player_x, w.player_y = w.chest.x, w.chest.y
        assert w.open_chest()
        boss = w.active_boss
        w._damage_enemy(boss, 9999, EnchantmentType.NONE)
        assert w.tomes and w.coins[-1][2] == 25
        w.player_x, w.player_y = boss.x, boss.y
        w.gather()
        assert all(t.collected for t in w.tomes)
    assert set(w.unlocked_spells) == set(PAGES)
    equip(w, SpellId.SUMMON_MONSTROSITY)
    w.assign_spell_to_slot(2, SpellId.SUMMON_MONSTROSITY)
    assert len(set(w.spell_slots)) == 6


def test_chain_has_a_cap_and_cannot_cross_walls():
    w = arena()
    equip(w, ArenaPage.CHAIN)
    w.enemies = w.enemies[:5]
    for i,e in enumerate(w.enemies):
        e.x, e.y = 14.25, 22.75-i*.45
    w.grid[23,:] = 1
    assert not w.cast_equipped_spell((0,0,0))
    assert w.mana == 100 and w.spell_cooldowns[ArenaPage.CHAIN] == 0
    w.grid[23,:] = 0
    assert w.cast_equipped_spell((0,0,0))
    assert [e.max_hp-e.hp for e in w.enemies] == pytest.approx([48,38.4,30.72,24.576,0])
    assert len(w.arcs) == 4
    assert not w.cast_equipped_spell((0,0,0))


def test_stasis_pauses_projectiles_and_boss_recovers_first():
    w = arena()
    equip(w, ArenaPage.STILL)
    p = ArenaProjectile(14,22,0,1,10,.1,4,"enemy",(230,70,50))
    w.projectiles.append(p)
    w.cast_equipped_spell((0,0,0))
    for _ in range(90):
        w.update(1/60)
    assert w.active_boss.anim_time > 0
    assert w.enemies[0].anim_time == 0 and p.remaining == 4
    for _ in range(100):
        w.update(1/60)
    assert w.enemies[0].anim_time > 0 and p.remaining < 4


def test_maw_pulls_then_bites_once():
    w = arena()
    w.hp = 50
    equip(w, SpellId.SUMMON_MONSTROSITY)
    w.cast_equipped_spell((0,0,0))
    maw = w.active_monstrosity
    e = w.enemies[0]
    w.enemies = [e]
    e.x, e.y = maw["x"], maw["y"]+2
    w.update(.1)
    assert e.y < maw["y"]+2 and e.hp == e.max_hp
    e.windup_timer = 10
    for _ in range(150):
        w.update(1/60)
    assert e.dead and w.active_monstrosity is None and w.hp == 58


def test_relic_rotation_and_deep_reward():
    assert RELIC_TIERS.keys() == RELIC_CATALOG.keys()
    rng = random.Random(17)
    owned = set(list(RELIC_CATALOG)[:8])
    for i in range(40):
        batch = draw_relics(RELIC_CATALOG, owned, 1, rng)
        assert len({r.id for r in batch}) == 4
        assert not owned.intersection(r.id for r in batch[:2])
        rare = draw_relics(RELIC_CATALOG, set(), 2, rng)[0]
        assert RELIC_TIERS[rare.id] in ("Epic","Legendary")


@pytest.mark.parametrize("kind", KINDS)
def test_sculpture_has_depth_and_valid_materials(kind):
    m = effigy(kind)
    assert m.extents[2] > .2*m.extents[1]
    assert len(m.faces) <= 14000
    assert np.isfinite(m.vertices).all()
    assert len(m.metadata["material"]) == len(m.vertices)
    assert np.all(np.ptp(m.metadata["material"][m.faces],axis=1) == 0)

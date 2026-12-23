import pytest

from src.contracts import EnchantmentType
from src.fps import checkpoint
from src.fps.arena_world import ArenaWorld, LAYERS
from src.fps.chapters import routes
from src.fps.folio import SEALS, ArenaPage
from src.magic.quests import QuestSystem


def test_eight_gates(tmp_path):
    w = ArenaWorld(QuestSystem(), seed=13)
    maps = set()
    xp = 0
    for stage in range(8):
        assert w.layer_index == stage and not w.completed
        maps.add(w.grid.tobytes())
        reachable = routes(w.grid, (14, 24))
        assert (14, 2) in reachable and not w.is_blocked(14, 2.5)
        for obj in [*w.enemies, w.chest]:
            assert (int(obj.x), int(obj.y)) in reachable
            assert not w.is_blocked(obj.x, obj.y, .35)
        assert not w.tomes and not w.coins and not w.in_camp
        assert not w.open_chest()
        w.player_x, w.player_y = w.chest.x, w.chest.y
        assert w.open_chest() and not w.open_chest()
        assert w.relics[-1] == w.chest.relic
        income = w.gold
        for enemy in w.enemies:
            income += 25 if enemy.is_boss else 5
            xp += 60 if enemy.is_boss else 20
            w._damage_enemy(enemy, 10000, EnchantmentType.NONE)
        w.update(.01)
        assert (w.level - 1, w.xp) == divmod(xp, 100)
        w.player_x, w.player_y = w.descent_gate
        w.update(.01)
        assert w.gold >= income
        assert set(w.unlocked_spells).intersection(SEALS) == set(list(SEALS)[:stage+1])
        w.assign_spell_to_slot(0, ArenaPage.LUNGE)
        if stage < 7:
            assert w.in_camp and len(w.stock) == 3
            before = w.gold
            assert any(w.buy(i) for i in range(3))
            assert w.gold < before and not w.buy(next(iter(w.sold)))
            w.leave_camp()
            assert not w.buy(0)
            path = tmp_path / 'run.json'
            checkpoint.save(w, path)
            loaded = checkpoint.resume(path)
            for key in ('level', 'xp', 'hp', 'max_hp', 'max_mana', 'mana', 'kills',
                        'unlocked_spells', 'spell_slots', 'equipped_spell', 'relics',
                        'tomes', 'gold', 'chest', 'stock', 'layer_index'):
                assert getattr(w, key) == getattr(loaded, key)
            w = loaded
    assert w.completed and len(maps) == len(LAYERS) == 8


@pytest.mark.parametrize('page', SEALS)
def test_seal(page):
    w = ArenaWorld(QuestSystem())
    e = w.enemies[0]
    w.enemies = [e]
    e.x, e.y, e.hp = 14., 22., 1000
    w.unlock_spell(page)
    w.assign_spell_to_slot(0, page)
    assert w.cast_equipped_spell((1, 2, 3))
    assert not w.cast_equipped_spell((1, 2, 3))
    if page == ArenaPage.LUNGE:
        assert w.player_y < e.y and w.invuln_timer > 0 and e.hp == 938
    elif page == ArenaPage.BLADES:
        for _ in range(40):
            w.tick_seals(.05)
        assert len(w.projectiles) == 5 and all(p.homing for p in w.projectiles)
    elif page == ArenaPage.RIPOSTE:
        hp = w.hp
        w._damage_player(10)
        assert w.hp == hp and e.hp < 1000 and w.oath == 0
    else:
        w.tick_seals(.9)
        assert e.hp == 1000
        w.tick_seals(.35)
        assert e.hp < 1000
        first = e.hp
        w.tick_seals(.6)
        assert (e.hp < first) == (page == ArenaPage.BLOOM)


def test_preview_does_not_overwrite_save(tmp_path):
    path = tmp_path / 'run.json'
    w = ArenaWorld(QuestSystem())
    w.unlock_all_showcase()
    checkpoint.save(w, path)
    assert not path.exists()


def test_no_inventory_or_gold_underflow():
    w = ArenaWorld(QuestSystem())
    w.in_camp = True
    before = list(w.relics)
    assert not w.buy(0)
    assert not w.sold and w.relics == before and w.gold == 0


def test_fire_serpent_bites_then_fires_five_times():
    w = ArenaWorld(QuestSystem())
    e = w.enemies[0]
    w.enemies = []
    w.unlock_spell(ArenaPage.SERPENT)
    w.assign_spell_to_slot(0, ArenaPage.SERPENT)
    assert not w.cast_equipped_spell((1,2,3)) and w.mana == 100
    w.enemies = [e]
    e.x, e.y, e.hp = 14., 19., 500
    assert w.cast_equipped_spell((1,2,3))
    assert e.hp == 442 and e.burn_timer and not w.projectiles
    w.tick_seals(.55)
    assert not w.projectiles
    for _ in range(60):
        w.tick_seals(.05)
    assert w.serpent is None and len(w.projectiles) == 5
    assert all(p.spell_id == ArenaPage.SERPENT for p in w.projectiles)


def test_knives_rotate_and_expire():
    w = ArenaWorld(QuestSystem())
    e = w.enemies[0]
    w.enemies = [e]
    e.x, e.y, e.hp = 14., 22.9, 1000
    w.unlock_spell(ArenaPage.DAGGERS)
    w.assign_spell_to_slot(0, ArenaPage.DAGGERS)
    assert w.cast_equipped_spell((1,2,3))
    start = list(w.knife_positions())
    w.tick_seals(.1)
    assert len(start) == 4 and list(w.knife_positions()) != start
    for _ in range(101):
        w.tick_seals(.05)
    assert e.hp < 980 and not list(w.knife_positions())

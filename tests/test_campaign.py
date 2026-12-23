import pytest

from src.contracts import EnchantmentType
from src.fps import checkpoint
from src.fps.arena_world import ArenaWorld, LAYERS
from src.fps.chapters import routes
from src.fps.folio import SEALS, ArenaPage
from src.magic.quests import QuestSystem


def test_eight_gates(tmp_path):
    w = ArenaWorld(QuestSystem(), seed=13)
    w.collect_relic(w.pedestals[0].relic)
    w.tomes[0].collected = True
    maps = set()
    xp = 0
    for stage in range(8):
        assert w.layer_index == stage and not w.completed
        maps.add(w.grid.tobytes())
        reachable = routes(w.grid, (14, 24))
        assert (14, 2) in reachable and not w.is_blocked(14, 2.5)
        for obj in [*w.enemies, *w.tomes, *w.pedestals]:
            assert (int(obj.x), int(obj.y)) in reachable
            assert not w.is_blocked(obj.x, obj.y, .35)
        for enemy in w.enemies:
            xp += 60 if enemy.is_boss else 20
            w._damage_enemy(enemy, 10000, EnchantmentType.NONE)
        w.update(.01)
        assert (w.level - 1, w.xp) == divmod(xp, 100)
        assert set(w.unlocked_spells).intersection(SEALS) == set(list(SEALS)[:stage+1])
        w.assign_spell_to_slot(0, ArenaPage.LUNGE)
        w.player_x, w.player_y = w.descent_gate
        w.update(.01)
        if stage < 7:
            path = tmp_path / 'run.json'
            checkpoint.save(w, path)
            loaded = checkpoint.resume(path)
            for key in ('level', 'xp', 'hp', 'max_hp', 'max_mana', 'mana', 'kills',
                        'unlocked_spells', 'spell_slots', 'equipped_spell', 'relics',
                        'tomes', 'pedestals', 'layer_index'):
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

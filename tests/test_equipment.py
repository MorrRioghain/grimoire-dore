import json
import pygame
import pytest
from src.fps import checkpoint
from src.fps.arena_world import ArenaWorld
from src.fps.game import FPSGame
from src.fps.illuminations import BOSSES
from src.fps.isaac_items import GEAR, RELIC_CATALOG
from src.fps.equipment import SLOTS
from src.fps.customization import CharacterCustomization
from src.magic.quests import QuestSystem


def test_slots_and_stored_effects():
    w = ArenaWorld(QuestSystem())
    for kind in SLOTS:
        assert {tier for k, tier in GEAR.values() if k == kind} == {
            "Common",
            "Uncommon",
            "Rare",
            "Epic",
            "Legendary",
        }
    for key in ("inner_eye", "jade", "ipecac_phial", "spoon_bender", "mirror", "viper"):
        w.collect_relic(RELIC_CATALOG[key])
    assert len(w.worn) == 5 and not w.synergy.explosive
    assert not w.equip(2, 2) and not w.equip(0, 2) and not w.equip(3, None)
    assert w.equip(1, 4) and w.synergy.explosive and w.synergy.shot_count == 1
    assert w.equip(3, 7)
    assert w.equip(0, None) and not w.synergy.homing


def test_upgrade_roundtrip_and_legacy(tmp_path):
    w = ArenaWorld(QuestSystem())
    w.gold = 130
    assert not w.upgrade(3)
    w.in_camp = True
    assert not w.upgrade(0)
    for _ in range(3):
        assert w.upgrade(3)
    assert w.gold == 0 and w.synergy.damage_mult == pytest.approx(1.36)
    w.gold = 1000
    assert not w.upgrade(3) and w.gold == 1000
    w.cycle_weapon()
    assert w.synergy.damage_mult == 1
    w.leave_camp()
    path = tmp_path / "save.json"
    checkpoint.save(w, path)
    v = checkpoint.resume(path)
    assert v.ranks == w.ranks and v.slots == w.slots
    v.cycle_weapon()
    assert v.synergy.damage_mult == pytest.approx(1.36)
    data = json.loads(path.read_text())
    del data["ranks"], data["slots_gear"]
    data["relics"] = ["inner_eye", "jade", "ipecac_phial"]
    path.write_text(json.dumps(data))
    v = checkpoint.resume(path)
    assert len(v.relics) == 5 and len(v.worn) == 3 and not v.synergy.explosive
    assert v.active_weapon == w.active_weapon


@pytest.mark.parametrize("stage", BOSSES)
def test_extra_boss(stage):
    w = ArenaWorld(QuestSystem())
    w._setup_layer(stage)
    bosses = [e for e in w.enemies if e.is_boss]
    assert len(bosses) == 2
    e = bosses[1]
    assert e.boss_name == BOSSES[stage][0]
    e.x, e.y = 14, 24
    w._fire_boss_pattern(e, 0, -1, 4)
    assert len(w.projectiles) >= 4
    assert all(p.color == BOSSES[stage][3] for p in w.projectiles)


def test_panels_and_swings(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    g = FPSGame(headless=True, debug=True)

    def key(k):
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=k))
        g.handle_events()
        g.render()

    g.mode = "title"
    g.render()
    key(pygame.K_RETURN)
    assert g.mode == "customize"
    g.custom.robe, g.custom.hat, g.custom.armor, g.custom.back, g.custom.dye = 1, 2, 3, 1, 5
    path = tmp_path / "wardrobe.json"
    g.custom.save(path)
    assert CharacterCustomization.load(path) == g.custom
    g.render()
    key(pygame.K_RETURN)
    key(pygame.K_m)
    assert g.mode == "chart"
    key(pygame.K_ESCAPE)
    key(pygame.K_F9)
    for i in g.world.choices(3):
        g.world.equip(3, i)
        g.world.swing_anim_timer = 0.14
        g.render()
    key(pygame.K_F7)
    key(pygame.K_i)
    assert g.mode == "gear"
    key(pygame.K_u)
    assert g.world.gold == 145
    key(pygame.K_i)
    assert g.mode == "camp"
    key(pygame.K_RETURN)
    assert g.mode == "playing" and g.world.layer_index == 1

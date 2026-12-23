"""Stage entrance saves, separate from wardrobe preferences."""
import json
from pathlib import Path
from src.contracts import EnchantmentType, WeaponType
from src.fps.arena_world import ArenaWorld, LAYERS
from src.fps.folio import PAGES
from src.fps.isaac_items import RELIC_CATALOG
from src.magic.quests import QuestSystem

SAVE = Path.home()/".grimoire-dore"/"campaign.json"


def save(w, path=SAVE):
    if w.showcase:
        return
    data = dict(stage=w.layer_index, level=w.level, xp=w.xp, kills=w.kills,
                hp=w.hp, ink=w.mana, spells=w.unlocked_spells, slots=w.spell_slots,
                selected=w.equipped_spell, relics=[r.id for r in w.relics],
                gold=w.gold, slots_gear=w.slots, ranks=w.ranks, stock=[w.chest.relic.id]+[r.id for r in w.stock],
                enchantments=w.unlocked_enchantments, enchant=w.active_enchantment,
                weapon=w.active_weapon,
                quests={k:[q.active,q.completed,[o.current_count for o in q.objectives]]
                        for k,q in w.quests.quests.items()})
    path.parent.mkdir(exist_ok=True,parents=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data),encoding="utf8")
    temp.replace(path)


def resume(path=SAVE):
    d = json.loads(path.read_text(encoding="utf8"))
    if not isinstance(d,dict) or d["stage"] not in range(len(LAYERS)):
        raise ValueError("Invalid stage")
    w = ArenaWorld(QuestSystem())
    w.level,w.xp,w.kills = d["level"],d["xp"],d["kills"]
    w.max_hp,w.max_mana = 100+8*(w.level-1),100+4*(w.level-1)
    w.hp,w.mana = d["hp"],d["ink"]
    ids = {p.value:p for p in PAGES}
    w.unlocked_spells = [ids[k] for k in d["spells"]]
    w.spell_slots = [ids[k] if k else None for k in d["slots"]]
    w.equipped_spell_idx = w.unlocked_spells.index(ids[d["selected"]])
    w.unlocked_enchantments = list(map(EnchantmentType,d["enchantments"]))
    w.active_enchantment,w.active_weapon = EnchantmentType(d["enchant"]),WeaponType(d["weapon"])
    if "slots_gear" in d:
        w.relics = [RELIC_CATALOG[k] for k in d["relics"]]
        w.slots, w.ranks = d["slots_gear"], d["ranks"]
        w.refresh()
    else:
        w.equip(3,int(w.active_weapon == WeaponType.GREATSWORD))
        for key in d["relics"]:
            w.stash(RELIC_CATALOG[key])
    w.gold = d.get("gold", 0)
    for key,q in w.quests.quests.items():
        q.active,q.completed,counts = d["quests"][key]
        for o,count in zip(q.objectives,counts,strict=True):
            o.current_count = count
    w._setup_layer(d["stage"])
    w.chest.relic, *w.stock = [RELIC_CATALOG[k] for k in d["stock"]]
    w.quests.notifications.clear()
    return w

"""Loot and trading rules for the eight gates."""
import math
from src.contracts import SpellId
from src.fps.folio import ArenaPage as Page, SEALS, SPELL_CATALOG, RELIC_TIERS

COST = {"Uncommon": 35, "Common": 28, "Rare": 42, "Epic": 62, "Legendary": 85}
EXTRA = ((Page.DAGGERS, SpellId.GALE_SIGIL), (Page.SERPENT, SpellId.IRON_BRAMBLE),
         (SpellId.AEGIS_HALO,), (Page.STILL,), (Page.CHAIN,), (), (), ())


class Pilgrimage:
    def drop_loot(self, enemy):
        from src.fps.arena_world import ArenaTome
        self.coins.append((enemy.x, enemy.y, 25 if enemy.is_boss else 5))
        if not enemy.is_boss:
            return
        # Twin bosses share their stage's rewards. Later bosses recover missed pages.
        pending = {t.spell_id for t in self.tomes}
        rewards = list(SEALS)[self.layer_index:self.layer_index+1] + list(EXTRA[self.layer_index])
        candidates = rewards + list(SEALS)[:self.layer_index] + [
            page for group in EXTRA[:self.layer_index] for page in group]
        missing = [p for p in dict.fromkeys(candidates) if p not in self.unlocked_spells and p not in pending]
        for i, page in enumerate(missing[:max(1, len(rewards))]):
            x = enemy.x + (0, -.68, .68)[i]
            if self.is_blocked(x, enemy.y):
                x = enemy.x
            self.tomes.append(ArenaTome(page.value, SPELL_CATALOG[page].name, x, enemy.y, page))
        if not missing:
            self.tomes.append(ArenaTome("codex", "Gilded Codex (+15 gold)", enemy.x, enemy.y))

    def gather(self, sweep=False):
        def close(x, y, distance):
            return sweep or (math.hypot(self.player_x-x, self.player_y-y) < distance
                             and self.clear_path(self.player_x, self.player_y, x, y))
        keep = []
        for x, y, value in self.coins:
            if close(x, y, 2.6):
                self.gold += value
            else:
                keep.append((x, y, value))
        self.coins = keep
        for t in self.tomes:
            if not t.collected and close(t.x, t.y, 1.65):
                t.collected = True
                if t.spell_id:
                    self.unlock_spell(t.spell_id)
                else:
                    self.gold += 15
                self.quests.add_notification("Tome  /  " + t.title, 3)
                self.quests.record_event("tome_collected", t.id, spell_system=self, weapon_system=self)

    def open_chest(self):
        c = self.chest
        if c.collected or math.hypot(c.x-self.player_x, c.y-self.player_y) > 1.85 or not self.clear_path(
                self.player_x, self.player_y, c.x, c.y):
            return False
        c.collected = True
        self.collect_relic(c.relic)
        for key in ("solar_lens", "forbidden_plate"):
            self.quests.record_event("item_collected", key, spell_system=self, weapon_system=self)
        return True

    def buy(self, slot):
        if not self.in_camp or slot not in range(len(self.stock)) or slot in self.sold:
            return False
        item = self.stock[slot]
        price = COST[RELIC_TIERS[item.id]]
        if self.gold < price:
            return False
        self.gold -= price
        self.sold.add(slot)
        self.collect_relic(item)
        return True

    def leave_camp(self):
        if self.in_camp:
            self.hp = min(self.max_hp, self.hp + 40)
            self._setup_layer(self.layer_index + 1)

"""Per-copy upgrades and five active equipment slots."""

from src.contracts import WeaponType
from src.fps.isaac_items import GEAR, HEAVY, RELIC_CATALOG, IsaacSynergyStats

SLOTS = ("Amulet", "Ring", "Ring", "Weapon", "Off hand")
PRICES = (20, 40, 70)


class Equipment:
    def init_gear(self):
        self.relics = [RELIC_CATALOG["thorn"], RELIC_CATALOG["iron"]]
        self.ranks = [0, 0]
        self.slots = [None, None, None, 0, None]
        self.refresh()

    @property
    def worn(self):
        return [self.relics[i] for i in self.slots if i is not None]

    def refresh(self):
        ids = [i for i in self.slots if i is not None]
        if (
            len(self.slots) != 5
            or self.slots[3] is None
            or len(set(ids)) != len(ids)
            or len(self.ranks) != len(self.relics)
            or any(r not in range(4) for r in self.ranks)
            or any(
                i not in range(len(self.relics)) or GEAR[self.relics[i].id][0] != SLOTS[s]
                for s, i in enumerate(self.slots)
                if i is not None
            )
        ):
            raise ValueError("Invalid loadout")
        self.active_weapon = (
            WeaponType.GREATSWORD if self.relics[self.slots[3]].id in HEAVY else WeaponType.DAGGER
        )
        self.synergy = IsaacSynergyStats.from_relics(self.worn)
        for slot, i in enumerate(self.slots):
            if i is None:
                continue
            if slot in (1, 2, 4):
                self.synergy.fire_rate_mult *= 1 + 0.08 * self.ranks[i]
            else:
                self.synergy.damage_mult *= 1 + 0.12 * self.ranks[i]

    def stash(self, item):
        i = len(self.relics)
        self.relics.append(item)
        self.ranks.append(0)
        for s, kind in enumerate(SLOTS):
            if kind == GEAR[item.id][0] and self.slots[s] is None:
                self.equip(s, i)
                return True
        return False

    def choices(self, slot):
        return [
            i
            for i, r in enumerate(self.relics)
            if GEAR[r.id][0] == SLOTS[slot] and (i not in self.slots or self.slots[slot] == i)
        ]

    def equip(self, slot, index):
        if slot not in range(5) or (index is None and slot == 3):
            return False
        if index is not None and index not in self.choices(slot):
            return False
        self.slots[slot] = index
        self.refresh()
        return True

    def cycle_weapon(self):
        choices = self.choices(3)
        self.equip(3, choices[(choices.index(self.slots[3]) + 1) % len(choices)])

    def upgrade(self, slot):
        if not self.in_camp or slot not in range(5):
            return False
        i = self.slots[slot]
        if i is None or self.ranks[i] >= 3 or self.gold < PRICES[self.ranks[i]]:
            return False
        self.gold -= PRICES[self.ranks[i]]
        self.ranks[i] += 1
        self.refresh()
        return True

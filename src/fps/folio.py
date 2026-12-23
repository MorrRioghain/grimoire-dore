"""Arena-only pages and loot. The platformer's quest catalogue stays independent."""
from enum import Enum
from src.contracts import SpellId, SpellDefinition, SpellTier
from src.magic.spells import SPELL_CATALOG as SHARED


class ArenaPage(str, Enum):
    CHAIN = "vesper_chain"
    STILL = "silent_hour"


Page = SpellId | ArenaPage
SPELL_CATALOG = {
    **SHARED,
    ArenaPage.CHAIN: SpellDefinition(
        ArenaPage.CHAIN, "Vesper Chain", SpellTier.ARCANE, 24, 2.2,
        "Arc between four visible foes.", "Each bell answers the last before the echo dies.",
        (107, 191, 255)),
    ArenaPage.STILL: SpellDefinition(
        ArenaPage.STILL, "Silent Hour", SpellTier.ARCANE, 34, 9,
        "Stop foes and hostile bolts for three seconds.", "The scribe left one measure of the hymn unwritten.",
        (180, 150, 255)),
}
TIERS = {"Common": (203, 196, 169), "Rare": (105, 200, 255),
         "Epic": (213, 151, 255), "Legendary": (255, 193, 74)}
# Rarity, source, effect. Order also determines keyboard navigation.
PAGES = {
    SpellId.LUMINOUS_QUILL: ("Common", "Starting page", "Rapid helix shot. Carries all shot modifiers."),
    SpellId.GALE_SIGIL: ("Common", "West aisle", "Vault upward and repel foes within 4.8 m."),
    SpellId.IRON_BRAMBLE: ("Rare", "East aisle", "Lob three thorn mortars in a fan."),
    SpellId.AEGIS_HALO: ("Rare", "Central nave", "Ward yourself and cut nearby foes for 6.5 s."),
    ArenaPage.CHAIN: ("Rare", "Slay 3 foes", "Aim at a foe. Arc to three more for fading damage."),
    ArenaPage.STILL: ("Epic", "Defeat a boss", "Freeze foes and hostile bolts for 3 s. Bosses resist after 1 s."),
    SpellId.SUMMON_SUN: ("Legendary", "Lenses + Warden", "Scorch a wide area with repeated bursts for 6.5 s."),
    SpellId.SUMMON_MONSTROSITY: ("Legendary", "Plates + Engraver", "Drag foes inward for 2.5 s, then bite and heal per victim."),
}
RELIC_TIERS = {
    "crickets_censer": "Common", "twenty_twenty": "Common", "soy_inkwell": "Common",
    "spoon_bender": "Rare", "inner_eye": "Rare", "tiny_planet": "Rare",
    "polyphemus_monocle": "Epic", "ipecac_phial": "Epic",
    "brimstone_chalice": "Legendary", "sacred_heart": "Legendary",
}


def draw_relics(catalog, owned, depth, rng):
    """Draw without replacement, exhausting unseen items before repeats."""
    weights = dict(zip(TIERS, (10, 5 + depth, 2 + 2 * depth, 1 + 2 * depth)))
    picks = []
    for _ in range(4):
        pool = [k for k in catalog if k not in owned and k not in picks]
        if not pool:
            pool = [k for k in catalog if k not in picks]
        if not picks and depth >= 2:
            pool = [k for k in pool if RELIC_TIERS[k] in ("Epic", "Legendary")] or pool
        picks.append(rng.choices(pool, weights=[weights[RELIC_TIERS[k]] for k in pool])[0])
    return [catalog[k] for k in picks]

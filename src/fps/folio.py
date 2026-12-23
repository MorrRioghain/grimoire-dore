"""Arena-only pages and loot. The platformer's quest catalogue stays independent."""
from enum import Enum
from src.contracts import SpellId, SpellDefinition, SpellTier
from src.magic.spells import SPELL_CATALOG as SHARED


class ArenaPage(str, Enum):
    CHAIN = "vesper_chain"
    STILL = "silent_hour"
    LUNGE = "gilt_lunge"
    BLADES = "widow_choir"
    RIPOSTE = "pyre_oath"
    BLOOM = "grave_blossom"
    DAGGERS = "moon_knives"
    SERPENT = "fire_serpent"
    STAR = "starfall"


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
TIERS = {"Uncommon": (102, 226, 167), "Common": (203, 196, 169), "Rare": (105, 200, 255),
         "Epic": (213, 151, 255), "Legendary": (255, 193, 74)}
# Rarity, source, effect. Order also determines keyboard navigation.
PAGES = {
    SpellId.LUMINOUS_QUILL: ("Common", "Starting page", "Rapid helix shot. Carries all shot modifiers."),
    SpellId.GALE_SIGIL: ("Common", "Boss I", "Vault upward and repel foes within 4.8 m."),
    SpellId.IRON_BRAMBLE: ("Rare", "Boss II", "Lob three thorn mortars in a fan."),
    SpellId.AEGIS_HALO: ("Rare", "Boss III", "Ward yourself and cut nearby foes for 6.5 s."),
    ArenaPage.CHAIN: ("Rare", "Boss V", "Aim at a foe. Arc to three more for fading damage."),
    ArenaPage.STILL: ("Epic", "Boss IV", "Freeze foes and hostile bolts for 3 s. Bosses resist after 1 s."),
    SpellId.SUMMON_SUN: ("Legendary", "Lenses + Warden", "Scorch a wide area with repeated bursts for 6.5 s."),
    SpellId.SUMMON_MONSTROSITY: ("Legendary", "Plates + Engraver", "Drag foes inward for 2.5 s, then bite and heal per victim."),
}
# Each seal is earned at a gate. Index is the cleared stage, zero based.
SEALS = {
    ArenaPage.LUNGE: ("Gilt Lunge", "Rare", 18, 2.4, (255,202,92), "Dash through foes for 62 damage. Briefly evade attacks."),
    ArenaPage.BLADES: ("Widow Choir", "Epic", 29, 4, (127,216,255), "Five spectral blades fire in sequence at nearby foes."),
    ArenaPage.RIPOSTE: ("Pyre Oath", "Epic", 20, 5, (255,103,52), "Block one hit within 1.5 s and unleash a fiery counter."),
    ArenaPage.BLOOM: ("Grave Blossom", "Legendary", 38, 7, (235,107,164), "Plant a flower that erupts after 1 s and pulses six more times."),
    ArenaPage.STAR: ("Starfall", "Legendary", 44, 8, (187,145,255), "Mark visible foes. After 1.2 s, meteors hit their old positions."),
}
for stage, (sid, (name, tier, cost, cd, color, desc)) in enumerate(SEALS.items(), 1):
    PAGES[sid] = (tier, f"Boss {stage}", desc)
    SPELL_CATALOG[sid] = SpellDefinition(sid, name, SpellTier.ARCANE, cost, cd, desc,
        f"A seal recovered beyond the gate of stage {stage}.", color)


SUMMONS = {
    ArenaPage.DAGGERS: ("Moon Knives", "Uncommon", 16, 7, (104,245,197), "Four orbiting daggers cut through nearby enemies for 5 s."),
    ArenaPage.SERPENT: ("Fire Serpent", "Epic", 32, 8, (255,98,42), "Bite a visible foe, then spit five burning bolts from the coil."),
}
for stage, (sid, (name, tier, cost, cd, color, desc)) in enumerate(SUMMONS.items(), 1):
    PAGES[sid] = (tier, f"Boss {stage}", desc)
    SPELL_CATALOG[sid] = SpellDefinition(sid, name, SpellTier.ARCANE, cost, cd, desc, name, color)

RELIC_TIERS = {
    "crickets_censer": "Common", "twenty_twenty": "Common", "soy_inkwell": "Common",
    "spoon_bender": "Rare", "inner_eye": "Rare", "tiny_planet": "Rare",
    "polyphemus_monocle": "Epic", "ipecac_phial": "Epic",
    "brimstone_chalice": "Legendary", "sacred_heart": "Legendary",
}


def draw_relics(catalog, owned, depth, rng):
    """Draw without replacement, exhausting unseen items before repeats."""
    weights = dict(zip(("Common","Rare","Epic","Legendary"), (10, 5 + depth, 2 + 2 * depth, 1 + 2 * depth)))
    picks = []
    for _ in range(4):
        pool = [k for k in catalog if k not in owned and k not in picks]
        if not pool:
            pool = [k for k in catalog if k not in picks]
        if not picks and depth >= 2:
            pool = [k for k in pool if RELIC_TIERS[k] in ("Epic", "Legendary")] or pool
        picks.append(rng.choices(pool, weights=[weights[RELIC_TIERS[k]] for k in pool])[0])
    return [catalog[k] for k in picks]

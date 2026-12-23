# Grimoire Doré

## Eight Gates campaign

The default game is the first-person arena. Run from this folder with Python 3.12.

```sh
python -m pip install -r requirements.txt
python -m src.main
```

Choose New campaign to open the wardrobe, or Continue to load your last stage checkpoint. The wardrobe lets you keep an illustrated skin or build a layered outfit with a robe, headpiece, armor, back piece and dye. Starting equipment, enchantment and spell choices apply at the start of a new run. Press Enter in the wardrobe. Move with WASD, aim with the mouse, strike or parry with left click, and cast with right click. Open the grimoire with T or Tab. Select a page and press 1–6 to bind it. Binding a page already in the hotbar swaps the two slots. R and the wheel cycle through all learned spells. Press Page Down or click the page counter for the seals and summons.

### Campaign chart and equipment

Press M in the arena or at camp to inspect the eight gates. Use the arrow keys or click a gate to see its bosses. Triangles show merchant camps. The Veil Matron fires crossing waves at gate 2, Saltwing casts two spirals at gate 5 and the Briar Marshal leaves a moving gap in a wall of thorns at gate 7. Each fights alongside the existing boss.

Press I to manage one amulet, two rings, one weapon and one off-hand focus. Only equipped pieces grant ongoing bonuses. Pickups fill empty slots first. Spare items stay in the pack. Older checkpoints keep their items and automatically fill compatible slots.

| Control | Action |
|---|---|
| Up / Down | Select a slot |
| Left / Right | Browse compatible items |
| Enter / X | Equip / remove (one weapon must remain equipped) |
| U in the camp equipment screen | Upgrade the selected equipped piece |
| Q in combat | Cycle owned blades |
| Esc | Close a panel or pause combat |
| H while paused | Return to title and discard progress since the checkpoint |

Each item type has Common, Uncommon, Rare, Epic and Legendary pieces. Upgrades cost 20, 40 and 70 gold for ranks +1 through +3. Each rank adds 12% damage on weapons and amulets or 8% cast rate on rings and off-hand gear. Ranks stay with individual items when swapped. The equipped weapon appears in your right hand and the off-hand focus sits on your spellbook.

Clear every enemy and enter the gold gate on the north side. After the first four cathedral stages, cross the parallel lanes of Tideglass Causeway, weave through the Furnace of Saints, flank the reading rooms in Thornbound Archive and face the twin bosses in the Court of the Last Star. The eighth gate ends the campaign.

Each enemy earns 20 XP and each boss earns 60 XP. Every 100 XP grants +8 maximum health, +4 maximum ink and another 6% of base damage. The HUD shows your level, XP, stage and remaining enemies.

The game saves one checkpoint at each new stage after the first in `~/.grimoire-dore/campaign.json`. Press F5 in the wardrobe to resume from that stage entrance. Victory keeps the last stage available for replay. Starting over replaces the checkpoint when you reach stage two.

For a preview, launch with `python -m src.main --debug`. In the arena, F6 skips to the next stage, F7 previews camp with 165 gold before the final stage, and F9 grants every spell and gear item. Using any of these shortcuts disables saving for that run.

| Page | Rarity | How to learn | Combat role |
|---|---|---|---|
| Luminous Quill | Common | Starting spell | Rapid ranged attacks with relic modifiers |
| Gale Sigil | Common | Boss 1 or wardrobe | Vault and repel nearby foes |
| Iron Bramble | Rare | Boss 2 or wardrobe | Fan of arcing mortars |
| Aegis Halo | Rare | Boss 3 | Ward and contact damage |
| Vesper Chain | Rare | Boss 5 | Chain lightning, up to four targets |
| Silent Hour | Epic | Boss 4 | Stop enemies and bolts for 3 seconds, bosses for 1 |
| Sol Invictus | Legendary | Two lenses and the Warden | Sustained area damage |
| Abyssus | Legendary | Two plates and the Engraver | Pull, delayed bite and healing |
| Gilt Lunge | Rare | Boss 1 | Dash through enemies with brief invulnerability |
| Widow Choir | Epic | Boss 2 | Launch five staggered homing blades |
| Pyre Oath | Epic | Boss 3 | Counter one hit within 1.5 seconds with a ring of fire |
| Grave Blossom | Legendary | Boss 4 | Plant a delayed bloom that pulses seven times |
| Starfall | Legendary | Boss 5 | Strike marked positions after 1.2 seconds |
| Moon Knives | Uncommon | Boss 1 | Four blades orbit you for five seconds |
| Fire Serpent | Epic | Boss 2 | Aim at a visible foe within 14 m for an initial bite and five fire shots |

### The Lantern Market

Follow the central aisle to the northern gate. Check the side chapels for the hollow gold square on your map. Press F near the stage chest to claim one relic and quest materials. Unopened chests stay behind. Bosses drop tomes, with a Gilded Codex worth 15 gold when no new page is due. Walk over drops to collect them. The gate gathers remaining coins and tomes.

Regular kills drop 5 gold and bosses drop 25. After each of the first seven stages, shop at the fire with 1–3 or click a card. Common, Uncommon, Rare, Epic and Legendary gear costs 28, 35, 42, 62 and 85 gold. Each offer is available once. Enter restores up to 40 HP and continues to the next stage. Your gold and purchases carry forward.

The chest and three shop offers draw four different relics, prioritizing unowned ones. From stage three onward the chest favors Epic or Legendary items when eligible. OpenGL adds ribbed vaults, hanging lamps, a rose window and three-dimensional summoned creatures. Software mode uses simpler scenery and sprite effects.

The new sculptures are generated in `src/fps/effigies.py`. OpenGL uses the meshes directly. The software renderer uses front views baked at startup. The wardrobe retains the original illustrated characters with animated accessories. No extra asset downloads are required. Run `python -m pytest -q` for the test suite.

## Side-scroller (python -m src.main --mode 2d)

A 2D side-scrolling action-platformer / Metroidvania mage game in **Python + Pygame**, rendered in a procedural **Gustave Doré woodcut & engraving** aesthetic with **Witch Hat Atelier**-inspired aerial glyph mobility, enchanted daggers & swords, tome collection, storyline quests, and cataclysmic Grand Spells (*Summon the Sun*, *Summon Ancient Monstrosity*).



## Controls

- **Move**: `A` / `D` or `Left` / `Right`
- **Jump / Wall-Kick / Hold to Glide**: `Space` or `W`
- **Glyph-Dash (8-way)**: `Shift` or `K`
- **Air-Sigil Platform**: `S` + `Space` or `L`
- **Melee Attack (Dagger / Greatsword)**: `J` or `Left Click`
- **Swap Weapon**: `Q`
- **Cycle Weapon Enchantment**: `E`
- **Cast Equipped Spell**: `U` / `Right Click`
- **Cycle Spell**: `1`-`6` or `R`
- **Interact (Tomes / NPCs / Shrines)**: `F`
- **Grimoire & Quests Overlay**: `Tab`
- **Pause**: `Esc`

## Project Structure

- `src/config.py` — Shared constants, Doré chiaroscuro palette, physics & tuning parameters.
- `src/contracts.py` — Shared dataclasses & protocols connecting all modules.
- `src/engine/` — Procedural Gustave Doré engraving renderer, crosshatching, lighting, camera, VFX.
- `src/gameplay/` — Agile glyph-mage controller, enchanted daggers & swords, combat hitboxes.
- `src/magic/` — Spellbook, tome pickups, storyline quest engine, Grand Spells (*Sol Invictus*, *Abyssus*).
- `src/world/` — Interconnected Metroidvania zones, enemies, bosses, NPCs, shrines.
- `src/ui/` — Engraved parchment HUD, Grimoire/Quest codex, dialogue & title screen.
- `src/main.py` — Entry point & main game loop.
- `tests/` — Headless automated test suite (`pytest`).

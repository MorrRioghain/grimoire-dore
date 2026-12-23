# Grimoire Doré

## Eight Gates campaign

The default game is the first-person arena. Run from this folder with Python 3.12.

```sh
python -m pip install -r requirements.txt
python -m src.main
```

Press Enter in the wardrobe. Move with WASD, aim with the mouse, strike or parry with left click, and cast with right click. Open the grimoire with T or Tab. Select a page and press 1–6 to bind it. Binding a page already in the hotbar swaps the two slots. R and the wheel cycle through all learned spells. Press Page Down or click the page counter for the five seals.

Clear every enemy and enter the gold gate on the north side. After the first four cathedral stages, cross the parallel lanes of Tideglass Causeway, weave through the Furnace of Saints, flank the reading rooms in Thornbound Archive and face the twin bosses in the Court of the Last Star. The eighth gate ends the campaign.

Each enemy earns 20 XP and each boss earns 60 XP. Every 100 XP grants +8 maximum health, +4 maximum ink and another 6% of base damage. The HUD shows your level, XP, stage and remaining enemies.

The game saves one checkpoint at each new stage after the first in `~/.grimoire-dore/campaign.json`. Press F5 in the wardrobe to resume from that stage entrance. Victory keeps the last stage available for replay. Starting over replaces the checkpoint when you reach stage two.

For a preview, launch with `python -m src.main --debug`. In the arena, F6 skips to the next stage and F9 grants every spell and a relic build. Using either shortcut disables saving for that run.

| Page | Rarity | How to learn | Combat role |
|---|---|---|---|
| Luminous Quill | Common | Starting spell | Rapid ranged attacks with relic modifiers |
| Gale Sigil | Common | West aisle or wardrobe | Vault and repel nearby foes |
| Iron Bramble | Rare | East aisle or wardrobe | Fan of arcing mortars |
| Aegis Halo | Rare | Central nave | Ward and contact damage |
| Vesper Chain | Rare | Third kill | Chain lightning, up to four targets |
| Silent Hour | Epic | First boss kill | Stop enemies and bolts for 3 seconds, bosses for 1 |
| Sol Invictus | Legendary | Two lenses and the Warden | Sustained area damage |
| Abyssus | Legendary | Two plates and the Engraver | Pull, delayed bite and healing |
| Gilt Lunge | Rare | Clear stage 1 | Dash through enemies with brief invulnerability |
| Widow Choir | Epic | Clear stage 2 | Launch five staggered homing blades |
| Pyre Oath | Epic | Clear stage 3 | Counter one hit within 1.5 seconds with a ring of fire |
| Grave Blossom | Legendary | Clear stage 4 | Plant a delayed bloom that pulses seven times |
| Starfall | Legendary | Clear stage 5 | Strike marked positions after 1.2 seconds |

Pedestals draw four different relics per layer. Unowned items come first. Each item has a relative weight of 10, 5+d, 2+2d or 1+2d in ascending rarity order, where d is the zero-based layer index. Stages three through eight reserve the first pedestal for an Epic or Legendary when eligible. Spell unlocks are deterministic.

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

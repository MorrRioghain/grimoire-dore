# Grimoire Doré

## Cathedral arena update

The default game is the first-person arena. Run from this folder with Python 3.12.

```sh
python -m pip install -r requirements.txt
python -m src.main
```

Press Enter in the wardrobe. Move with WASD, aim with the mouse, strike or parry with left click, and cast with right click. Open the grimoire with T or Tab. Select a page and press 1–6 to bind it. Binding a page already in the hotbar swaps the two slots. R and the wheel cycle through all learned spells. For a sandbox preview, launch with `python -m src.main --debug` and press F9 in the arena.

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

Pedestals draw four different relics per layer. Unowned items come first. Each item has a relative weight of 10, 5+d, 2+2d or 1+2d in ascending rarity order, where d is the zero-based layer index. Layers three and four reserve the first pedestal for an Epic or Legendary when eligible. The four-layer cycle resets these weights. Spell unlocks are deterministic.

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

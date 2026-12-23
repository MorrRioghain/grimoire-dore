# Grimoire Doré

A 2D side-scrolling action-platformer / Metroidvania mage game in **Python + Pygame**, rendered in a procedural **Gustave Doré woodcut & engraving** aesthetic with **Witch Hat Atelier**-inspired aerial glyph mobility, enchanted daggers & swords, tome collection, storyline quests, and cataclysmic Grand Spells (*Summon the Sun*, *Summon Ancient Monstrosity*).

## Quick Start

```bash
pip install -r requirements.txt
python -m src.main
```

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

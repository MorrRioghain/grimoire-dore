"""Interactive Illuminated Grimoire Build Tome UI ([T] or [TAB]).

Shows all collected spells (and locked silhouettes with quest hints), lets the player
assign spells into hotbar slots 1-6, inspect live Isaac Relic synergies, and view Quests.
"""

from __future__ import annotations

from typing import Optional
import pygame

from src.config import PALETTE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.magic.spells import SPELL_CATALOG


SPELL_META: dict[SpellId, tuple[str, str, tuple[int, int, int]]] = {
    SpellId.LUMINOUS_QUILL: ("Helix Lance", "Twin-color corkscrew plasma lance", (110, 232, 255)),
    SpellId.GALE_SIGIL: ("Rising Vortex", "Emerald-cyan cyclone vault & knockback", (88, 240, 190)),
    SpellId.IRON_BRAMBLE: ("Thorn Volley", "Molten crimson-amber 3-way ground wave", (255, 118, 62)),
    SpellId.AEGIS_HALO: ("Astral Ward", "Orbiting golden-violet protective rings", (212, 146, 255)),
    SpellId.SUMMON_SUN: ("Grand Solar", "Calls down the radiant Sun over the lair", (255, 206, 74)),
    SpellId.SUMMON_MONSTROSITY: ("Grand Abyss", "Summons an Ancient Rift Monstrosity", (236, 62, 138)),
}


class GrimoireTomeUI:
    """Two-page Illuminated Grimoire for crafting spell builds & inspecting synergies."""

    def __init__(self) -> None:
        self.selected_spell: SpellId = SpellId.LUMINOUS_QUILL
        self.selected_slot: int = 0
        self.active_tab: str = "build"  # "build" or "quests"
        self._font_title = pygame.font.SysFont("georgia", 24, bold=True)
        self._font_hd = pygame.font.SysFont("georgia", 18, bold=True)
        self._font_md = pygame.font.SysFont("georgia", 15, bold=True)
        self._font_sm = pygame.font.SysFont("georgia", 13)
        self._spell_rects: dict[SpellId, pygame.Rect] = {}
        self._slot_rects: list[pygame.Rect] = []
        self._tab_rects: dict[str, pygame.Rect] = {}
        self._ench_rect: Optional[pygame.Rect] = None
        self._weap_rect: Optional[pygame.Rect] = None

    def handle_key(self, key: int, world) -> Optional[str]:
        all_spells = list(SpellId)
        if key in (pygame.K_ESCAPE, pygame.K_TAB, pygame.K_t):
            return "close"
        if key in (pygame.K_LEFT, pygame.K_a):
            idx = (all_spells.index(self.selected_spell) - 1) % len(all_spells)
            self.selected_spell = all_spells[idx]
        elif key in (pygame.K_RIGHT, pygame.K_d):
            idx = (all_spells.index(self.selected_spell) + 1) % len(all_spells)
            self.selected_spell = all_spells[idx]
        elif key in (pygame.K_UP, pygame.K_w):
            idx = (all_spells.index(self.selected_spell) - 2) % len(all_spells)
            self.selected_spell = all_spells[idx]
        elif key in (pygame.K_DOWN, pygame.K_s):
            idx = (all_spells.index(self.selected_spell) + 2) % len(all_spells)
            self.selected_spell = all_spells[idx]
        elif key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
            slot = key - pygame.K_1
            self.selected_slot = slot
            if self.selected_spell in world.unlocked_spells:
                world.assign_spell_to_slot(slot, self.selected_spell)
        elif key == pygame.K_q:
            self.active_tab = "quests" if self.active_tab == "build" else "build"
        return None

    def handle_click(self, pos: tuple[int, int], world) -> Optional[str]:
        for tab_name, rect in self._tab_rects.items():
            if rect.collidepoint(pos):
                self.active_tab = tab_name
                return None

        for sid, rect in self._spell_rects.items():
            if rect.collidepoint(pos):
                self.selected_spell = sid
                if sid in world.unlocked_spells:
                    world.assign_spell_to_slot(self.selected_slot, sid)
                return None

        for idx, rect in enumerate(self._slot_rects):
            if rect.collidepoint(pos):
                self.selected_slot = idx
                if self.selected_spell in world.unlocked_spells:
                    world.assign_spell_to_slot(idx, self.selected_spell)
                return None

        if self._weap_rect and self._weap_rect.collidepoint(pos):
            world.active_weapon = (
                WeaponType.GREATSWORD if world.active_weapon == WeaponType.DAGGER else WeaponType.DAGGER
            )
        elif self._ench_rect and self._ench_rect.collidepoint(pos):
            enchs = world.unlocked_enchantments
            if enchs:
                world.active_enchantment = enchs[(enchs.index(world.active_enchantment) + 1) % len(enchs)]
        return None

    def draw(self, surface: pygame.Surface, world, quests, item_sprites: dict[str, pygame.Surface]) -> None:
        w, h = surface.get_size()
        veil = pygame.Surface((w, h), pygame.SRCALPHA)
        veil.fill((8, 6, 12, 210))
        surface.blit(veil, (0, 0))

        # Open Illuminated Book Frame
        book_w, book_h = 1040, 580
        bx, by = (w - book_w) // 2, (h - book_h) // 2
        book_r = pygame.Rect(bx, by, book_w, book_h)
        pygame.draw.rect(surface, (26, 20, 24), book_r)
        pygame.draw.rect(surface, PALETTE["solar_gold"], book_r, 3)

        # Center spine divider
        mid_x = bx + book_w // 2
        pygame.draw.line(surface, (90, 72, 46), (mid_x, by + 12), (mid_x, by + book_h - 12), 4)

        # Top Tabs
        self._tab_rects.clear()
        for idx, (tid, label) in enumerate((("build", "GRIMOIRE BUILD"), ("quests", "QUESTS & PROPHECIES"))):
            tr = pygame.Rect(bx + 24 + idx * 230, by - 34, 220, 34)
            self._tab_rects[tid] = tr
            active = self.active_tab == tid
            pygame.draw.rect(surface, (42, 32, 26) if active else (20, 16, 22), tr)
            pygame.draw.rect(surface, PALETTE["solar_gold"] if active else PALETTE["slate_etch"], tr, 2)
            ts = self._font_md.render(label, True, PALETTE["solar_gold"] if active else PALETTE["ash_light"])
            surface.blit(ts, (tr.centerx - ts.get_width() // 2, tr.centery - ts.get_height() // 2))

        close_hint = self._font_sm.render("[T / TAB / ESC] Close Tome   |   Click Spell or press [1-6] to equip to Slot", True, PALETTE["parchment"])
        surface.blit(close_hint, (bx + book_w - close_hint.get_width() - 12, by - 24))

        if self.active_tab == "quests":
            self._draw_quests_pages(surface, book_r, quests)
            return

        # ---------------- LEFT PAGE: COLLECTED SPELLS ----------------
        lp = pygame.Rect(bx + 22, by + 20, book_w // 2 - 36, book_h - 40)
        hdr = self._font_title.render("COLLECTED SPELLS", True, PALETTE["solar_gold"])
        surface.blit(hdr, (lp.left, lp.top))
        sub = self._font_sm.render(
            f"Unlocked: {len(world.unlocked_spells)}/{len(list(SpellId))}  —  Select a spell, then press [1-6] to bind",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(sub, (lp.left, lp.top + 30))

        self._spell_rects.clear()
        card_w, card_h = 228, 92
        for idx, sid in enumerate(SpellId):
            col_i = idx % 2
            row_i = idx // 2
            cx = lp.left + col_i * (card_w + 14)
            cy = lp.top + 62 + row_i * (card_h + 12)
            cr = pygame.Rect(cx, cy, card_w, card_h)
            self._spell_rects[sid] = cr

            unlocked = sid in world.unlocked_spells
            is_sel = sid == self.selected_spell
            sdef = SPELL_CATALOG[sid]
            traj_tag, desc, accent = SPELL_META[sid]

            bg = (42, 34, 40) if is_sel else ((24, 20, 28) if unlocked else (16, 14, 18))
            pygame.draw.rect(surface, bg, cr)
            border_c = accent if is_sel else (PALETTE["solar_gold"] if unlocked else PALETTE["slate_etch"])
            pygame.draw.rect(surface, border_c, cr, 2 if is_sel else 1)

            # Multicolor glowing orb emblem (smooth circles, zero triangles)
            em_pos = (cr.left + 26, cr.top + 30)
            if unlocked:
                pygame.draw.circle(surface, accent, em_pos, 14)
                pygame.draw.circle(surface, PALETTE["solar_white"], em_pos, 6)
                pygame.draw.circle(surface, PALETTE["solar_gold"], em_pos, 17, 1)
            else:
                pygame.draw.circle(surface, (46, 42, 52), em_pos, 14, 2)

            short_name = sdef.name.split(",")[0]
            title = short_name if unlocked else "Locked Grimoire Page"
            surface.blit(self._font_md.render(title, True, PALETTE["vellum"] if unlocked else PALETTE["slate_etch"]), (cr.left + 48, cr.top + 10))
            surface.blit(self._font_sm.render(traj_tag if unlocked else "Find Tome / Quest", True, accent if unlocked else PALETTE["ash_light"]), (cr.left + 48, cr.top + 32))
            if unlocked:
                stats_txt = f"INK {int(sdef.mana_cost)} | CD {sdef.cooldown:.1f}s"
                surface.blit(self._font_sm.render(stats_txt, True, PALETTE["parchment"]), (cr.left + 12, cr.top + 62))
            else:
                surface.blit(self._font_sm.render("Explore Lair / Slay Bosses", True, (110, 102, 118)), (cr.left + 12, cr.top + 62))

        # Active Hotbar Slots [1-6] at bottom of Left Page
        sb_y = lp.bottom - 94
        surface.blit(self._font_hd.render("ACTIVE SPELL BUILD HOTBAR (Click slot or press 1-6):", True, PALETTE["parchment"]), (lp.left, sb_y))
        self._slot_rects.clear()
        sw, sh = 74, 58
        for i in range(6):
            sr = pygame.Rect(lp.left + i * (sw + 6), sb_y + 28, sw, sh)
            self._slot_rects.append(sr)
            sid = world.spell_slots[i] if i < len(world.spell_slots) else None
            sel = i == self.selected_slot
            pygame.draw.rect(surface, (46, 38, 32) if sel else (20, 18, 24), sr)
            pygame.draw.rect(surface, PALETTE["solar_gold"] if sel else PALETTE["slate_etch"], sr, 2 if sel else 1)
            surface.blit(self._font_sm.render(f"[{i + 1}]", True, PALETTE["solar_gold"]), (sr.left + 4, sr.top + 3))
            if sid is not None:
                _, _, acc = SPELL_META[sid]
                pygame.draw.circle(surface, acc, (sr.right - 14, sr.top + 14), 6)
                lbl = SPELL_CATALOG[sid].name.split(",")[0].split()[0]
                ls = self._font_sm.render(lbl, True, PALETTE["vellum"])
                surface.blit(ls, (sr.centerx - ls.get_width() // 2, sr.bottom - 22))
            else:
                ls = self._font_sm.render("Empty", True, PALETTE["slate_etch"])
                surface.blit(ls, (sr.centerx - ls.get_width() // 2, sr.bottom - 22))

        # ---------------- RIGHT PAGE: BUILD SYNERGY & RELICS ----------------
        rp = pygame.Rect(mid_x + 22, by + 20, book_w // 2 - 36, book_h - 40)
        rhdr = self._font_title.render("ARCANE BUILD & SYNERGIES", True, PALETTE["solar_gold"])
        surface.blit(rhdr, (rp.left, rp.top))

        # Selected Spell Detail Box
        sdef = SPELL_CATALOG[self.selected_spell]
        traj_tag, desc, accent = SPELL_META[self.selected_spell]
        unlocked = self.selected_spell in world.unlocked_spells
        det_r = pygame.Rect(rp.left, rp.top + 38, rp.width, 108)
        pygame.draw.rect(surface, (20, 16, 24), det_r)
        pygame.draw.rect(surface, accent if unlocked else PALETTE["slate_etch"], det_r, 1)
        surface.blit(self._font_hd.render(sdef.name if unlocked else "???", True, accent if unlocked else PALETTE["slate_etch"]), (det_r.left + 12, det_r.top + 8))
        surface.blit(self._font_sm.render(f"Trajectory: {traj_tag} — {desc}", True, PALETTE["vellum"]), (det_r.left + 12, det_r.top + 34))
        syn = world.synergy
        eff_cd = sdef.cooldown / max(0.2, syn.fire_rate_mult)
        surface.blit(
            self._font_sm.render(
                f"Effective Shots: {syn.shot_count}  |  Damage Mult: x{syn.damage_mult:.2f}  |  Cooldown: {eff_cd:.2f}s",
                True,
                PALETTE["solar_gold"],
            ),
            (det_r.left + 12, det_r.top + 58),
        )
        mod_tags = []
        if syn.brimstone:
            mod_tags.append("Brimstone Laser")
        if syn.homing:
            mod_tags.append("3D Homing")
        if syn.explosive:
            mod_tags.append("Ballistic Meteor")
        if syn.orbiting:
            mod_tags.append("Planetary Orbit")
        surface.blit(
            self._font_sm.render("Active Modifiers: " + (", ".join(mod_tags) if mod_tags else "None yet — collect Relics!"), True, PALETTE["parchment"]),
            (det_r.left + 12, det_r.top + 80),
        )

        # Weapon & Enchantment Build Toggles
        wy = det_r.bottom + 14
        self._weap_rect = pygame.Rect(rp.left, wy, rp.width // 2 - 8, 42)
        self._ench_rect = pygame.Rect(rp.left + rp.width // 2 + 8, wy, rp.width // 2 - 8, 42)
        pygame.draw.rect(surface, (30, 24, 30), self._weap_rect)
        pygame.draw.rect(surface, PALETTE["parchment"], self._weap_rect, 1)
        wt = self._font_md.render(f"Blade: {world.active_weapon.value.upper()}", True, PALETTE["vellum"])
        surface.blit(wt, (self._weap_rect.centerx - wt.get_width() // 2, self._weap_rect.centery - wt.get_height() // 2))

        pygame.draw.rect(surface, (30, 24, 30), self._ench_rect)
        pygame.draw.rect(surface, PALETTE["solar_gold"], self._ench_rect, 1)
        et = self._font_md.render(f"Enchant: {world.active_enchantment.value.upper()}", True, PALETTE["solar_gold"])
        surface.blit(et, (self._ench_rect.centerx - et.get_width() // 2, self._ench_rect.centery - et.get_height() // 2))

        # Collected Relics List
        ry = wy + 58
        surface.blit(self._font_hd.render(f"COLLECTED RELICS ({len(world.relics)}):", True, PALETTE["parchment"]), (rp.left, ry))
        ry += 28
        if not world.relics:
            surface.blit(self._font_sm.render("No relics claimed yet. Gather 3D artifacts from cathedral pedestals.", True, PALETTE["ash_light"]), (rp.left, ry))
        else:
            for r_idx, rel in enumerate(world.relics[:8]):
                row_y = ry + r_idx * 34
                box = pygame.Rect(rp.left, row_y, 28, 28)
                pygame.draw.rect(surface, (18, 16, 22), box)
                pygame.draw.rect(surface, rel.color, box, 1)
                ispr = item_sprites.get(rel.id)
                if ispr is not None:
                    surface.blit(pygame.transform.smoothscale(ispr, (24, 24)), (box.left + 2, box.top + 2))
                else:
                    pygame.draw.circle(surface, rel.color, box.center, 8)
                surface.blit(self._font_md.render(rel.name, True, rel.color), (rp.left + 38, row_y + 2))
                surface.blit(self._font_sm.render(f"— {rel.tagline}", True, PALETTE["ash_light"]), (rp.left + 200, row_y + 4))

    def _draw_quests_pages(self, surface: pygame.Surface, book_r: pygame.Rect, quests) -> None:
        y = book_r.top + 28
        surface.blit(self._font_title.render("ACTIVE QUESTS & FORBIDDEN PROPHECIES", True, PALETTE["solar_gold"]), (book_r.left + 34, y))
        y += 48
        for q in quests.quests.values():
            st = "COMPLETED" if q.completed else "ACTIVE"
            col = (128, 232, 144) if q.completed else PALETTE["parchment"]
            surface.blit(self._font_hd.render(f"[{st}] {q.title} — {q.summary}", True, col), (book_r.left + 36, y))
            y += 28
            for obj in q.objectives:
                surface.blit(
                    self._font_sm.render(f"   • {obj.description} ({obj.current_count}/{obj.required_count})", True, PALETTE["ash_light"]),
                    (book_r.left + 52, y),
                )
                y += 22
            y += 14

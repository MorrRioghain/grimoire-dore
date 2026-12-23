"""Engraved parchment & chiaroscuro HUD, Grimoire journal, dialogue, and menus."""

from __future__ import annotations

import math
from typing import Optional
import pygame

from src.config import PALETTE, SCREEN_HEIGHT, SCREEN_WIDTH, TITLE
from src.contracts import EnchantmentType, NPCData, SpellId, WeaponType
from src.magic.spells import SPELL_CATALOG


_ENCHANT_COLORS: dict[EnchantmentType, tuple[int, int, int]] = {
    EnchantmentType.NONE: PALETTE["parchment"],
    EnchantmentType.EMBER: PALETTE["ember_orange"],
    EnchantmentType.BLINK: PALETTE["glyph_silver"],
    EnchantmentType.GRAVITY: PALETTE["gravity_indigo"],
    EnchantmentType.AETHER: PALETTE["solar_gold"],
}

_SPELL_ORDER: list[SpellId] = [
    SpellId.LUMINOUS_QUILL,
    SpellId.GALE_SIGIL,
    SpellId.IRON_BRAMBLE,
    SpellId.AEGIS_HALO,
    SpellId.SUMMON_SUN,
    SpellId.SUMMON_MONSTROSITY,
]

_SPELL_SHORT: dict[SpellId, str] = {
    SpellId.LUMINOUS_QUILL: "Quill",
    SpellId.GALE_SIGIL: "Gale",
    SpellId.IRON_BRAMBLE: "Bramble",
    SpellId.AEGIS_HALO: "Halo",
    SpellId.SUMMON_SUN: "Sun",
    SpellId.SUMMON_MONSTROSITY: "Abyss",
}


def _load_font(size: int, bold: bool = False) -> pygame.font.Font:
    try:
        font = pygame.font.SysFont("georgia,palatino,timesnewroman,serif", size, bold=bold)
        if font is not None:
            return font
    except Exception:
        pass
    return pygame.font.Font(None, size)


def _wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if font.size(trial)[0] <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


class DoreUI:
    """Engraved parchment & ink UI suite for Grimoire Doré."""

    def __init__(self, width: int = SCREEN_WIDTH, height: int = SCREEN_HEIGHT) -> None:
        self.width = width
        self.height = height
        if not pygame.font.get_init():
            pygame.font.init()
        self.font_title = _load_font(44, bold=True)
        self.font_heading = _load_font(22, bold=True)
        self.font_body = _load_font(16)
        self.font_small = _load_font(13)
        self.font_micro = _load_font(11)

    def _draw_engraved_box(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        fill: tuple[int, int, int] = PALETTE["ink_deep"],
        border: tuple[int, int, int] = PALETTE["parchment"],
        alpha: int = 225,
    ) -> None:
        alpha = max(0, min(255, int(alpha)))
        panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
        panel.fill((*fill, alpha))
        surface.blit(panel, rect.topleft)
        pygame.draw.rect(surface, border, rect, 2)
        inner = rect.inflate(-6, -6)
        if inner.width > 4 and inner.height > 4:
            pygame.draw.rect(surface, PALETTE["slate_etch"], inner, 1)
        # Corner filigree ticks
        c = 5
        for cx, cy in (rect.topleft, rect.topright, rect.bottomleft, rect.bottomright):
            pygame.draw.rect(surface, PALETTE["solar_gold"], (cx - 2, cy - 2, c, c))

    def draw_hud(
        self,
        surface: pygame.Surface,
        player,
        spell_system,
        quest_system,
        room,
        time_s: float,
        nearby_npc: Optional[NPCData] = None,
        nearby_portal_label: str = "",
    ) -> None:
        """Render in-game engraved HUD: vitals, weapon/enchant, spell bar, boss bar, notifications."""
        # 1. Top-left Vitals & Armament Plate
        vitals_rect = pygame.Rect(22, 18, 290, 102)
        self._draw_engraved_box(surface, vitals_rect)

        # HP Bar
        hp_ratio = max(0.0, min(1.0, player.hp / max(1.0, player.max_hp)))
        hp_bg = pygame.Rect(38, 32, 224, 16)
        pygame.draw.rect(surface, PALETTE["charcoal"], hp_bg)
        pygame.draw.rect(
            surface,
            PALETTE["abyss_crimson"],
            (hp_bg.x, hp_bg.y, int(hp_bg.width * hp_ratio), hp_bg.height),
        )
        pygame.draw.rect(surface, PALETTE["parchment"], hp_bg, 1)
        hp_txt = self.font_small.render(f"HP {int(player.hp)}/{int(player.max_hp)}", True, PALETTE["vellum"])
        surface.blit(hp_txt, (hp_bg.x + 6, hp_bg.y - 1))

        # Mana Bar
        mp_ratio = max(0.0, min(1.0, player.mana / max(1.0, player.max_mana)))
        mp_bg = pygame.Rect(38, 54, 224, 14)
        pygame.draw.rect(surface, PALETTE["charcoal"], mp_bg)
        pygame.draw.rect(
            surface,
            PALETTE["gravity_indigo"],
            (mp_bg.x, mp_bg.y, int(mp_bg.width * mp_ratio), mp_bg.height),
        )
        pygame.draw.rect(surface, PALETTE["glyph_silver"], mp_bg, 1)
        mp_txt = self.font_micro.render(f"INK {int(player.mana)}/{int(player.max_mana)}", True, PALETTE["vellum"])
        surface.blit(mp_txt, (mp_bg.x + 6, mp_bg.y))

        # Weapon + Enchantment indicator
        ws = player.weapon_system
        w_label = "DAGGER" if ws.active_weapon == WeaponType.DAGGER else "GREATSWORD"
        e_label = ws.active_enchantment.value.upper()
        e_col = _ENCHANT_COLORS.get(ws.active_enchantment, PALETTE["parchment"])
        arm_txt = self.font_small.render(f"[Q] {w_label}  |  [R] {e_label}", True, e_col)
        surface.blit(arm_txt, (38, 78))

        # Dash & Air-Sigil micro-indicators
        sigil_ready = player.air_sigil_cooldown <= 0.0
        sig_col = PALETTE["glyph_silver"] if sigil_ready else PALETTE["slate_etch"]
        sig_txt = self.font_micro.render("[C] Sigil" if sigil_ready else "[C] ...", True, sig_col)
        surface.blit(sig_txt, (38, 98))

        # 2. Top-center Room Title Plate
        title_w = 340
        title_rect = pygame.Rect((self.width - title_w) // 2, 16, title_w, 46)
        self._draw_engraved_box(surface, title_rect, alpha=205)
        rt = self.font_heading.render(room.title, True, PALETTE["vellum"])
        sub = self.font_micro.render(room.subtitle, True, PALETTE["ash_light"])
        surface.blit(rt, (title_rect.centerx - rt.get_width() // 2, title_rect.y + 4))
        surface.blit(sub, (title_rect.centerx - sub.get_width() // 2, title_rect.y + 28))

        # 3. Active Boss HP Bar (below Room Title)
        boss = room.active_boss()
        if boss is not None:
            bw = 520
            bx = (self.width - bw) // 2
            by = 72
            boss_box = pygame.Rect(bx - 10, by - 6, bw + 20, 44)
            self._draw_engraved_box(surface, boss_box, border=PALETTE["solar_gold"], alpha=220)
            b_name = self.font_small.render(boss.name, True, PALETTE["solar_white"])
            surface.blit(b_name, (bx, by - 2))
            bar = pygame.Rect(bx, by + 18, bw, 12)
            pygame.draw.rect(surface, PALETTE["ink_void"], bar)
            bratio = max(0.0, min(1.0, boss.hp / max(1.0, boss.max_hp)))
            fill_col = PALETTE["solar_gold"] if boss.kind == "eclipse_warden" else PALETTE["abyss_crimson"]
            pygame.draw.rect(surface, fill_col, (bar.x, bar.y, int(bar.width * bratio), bar.height))
            pygame.draw.rect(surface, PALETTE["parchment"], bar, 1)

        # 4. Top-right Compact Quest Tracker & Notifications
        active_quests = quest_system.get_active_quests()
        if active_quests:
            q = active_quests[0]
            q_rect = pygame.Rect(self.width - 312, 18, 290, 76)
            self._draw_engraved_box(surface, q_rect, alpha=200)
            qt = self.font_small.render(q.title, True, PALETTE["solar_gold"])
            surface.blit(qt, (q_rect.x + 12, q_rect.y + 8))
            oy = q_rect.y + 28
            for obj in q.objectives[:2]:
                mark = "[x]" if obj.completed else "[ ]"
                col = PALETTE["glyph_silver"] if obj.completed else PALETTE["parchment"]
                ot = self.font_micro.render(
                    f"{mark} {obj.description} ({obj.current_count}/{obj.required_count})",
                    True,
                    col,
                )
                surface.blit(ot, (q_rect.x + 12, oy))
                oy += 18

        # Floating notifications (banners)
        ny = 104
        for text, remaining in quest_system.notifications[-3:]:
            alpha = max(0, min(255, int(min(1.0, max(0.0, remaining) / 0.6) * 230)))
            nt = self.font_small.render(text, True, PALETTE["solar_white"])
            nw = min(460, nt.get_width() + 28)
            nrect = pygame.Rect(self.width - nw - 22, ny, nw, 28)
            self._draw_engraved_box(surface, nrect, border=PALETTE["solar_gold"], alpha=alpha)
            surface.blit(nt, (nrect.x + 14, nrect.y + 6))
            ny += 34

        # 5. Bottom-center Spell Bar (1-6) with cooldown arcs
        slot_w, slot_h, gap = 64, 58, 8
        total_w = len(_SPELL_ORDER) * slot_w + (len(_SPELL_ORDER) - 1) * gap
        start_x = (self.width - total_w) // 2
        base_y = self.height - slot_h - 18

        equipped = spell_system.equipped_spell()
        for idx, sid in enumerate(_SPELL_ORDER):
            sx = start_x + idx * (slot_w + gap)
            srect = pygame.Rect(sx, base_y, slot_w, slot_h)
            unlocked = sid in spell_system.unlocked_spells
            is_sel = unlocked and equipped is not None and equipped.id == sid

            border_col = (
                PALETTE["solar_gold"]
                if is_sel
                else (PALETTE["parchment"] if unlocked else PALETTE["slate_etch"])
            )
            self._draw_engraved_box(surface, srect, border=border_col, alpha=220 if unlocked else 145)

            key_txt = self.font_micro.render(str(idx + 1), True, PALETTE["ash_light"])
            surface.blit(key_txt, (srect.x + 5, srect.y + 4))

            label = _SPELL_SHORT[sid] if unlocked else "???"
            lcol = PALETTE["vellum"] if unlocked else PALETTE["slate_etch"]
            lbl = self.font_small.render(label, True, lcol)
            surface.blit(lbl, (srect.centerx - lbl.get_width() // 2, srect.y + 22))

            # Cooldown arc / overlay
            cd = spell_system.cooldowns.get(sid, 0.0)
            if unlocked and cd > 0.0:
                overlay = pygame.Surface((slot_w - 4, slot_h - 4), pygame.SRCALPHA)
                overlay.fill((*PALETTE["ink_void"], 160))
                surface.blit(overlay, (srect.x + 2, srect.y + 2))
                arc_rect = srect.inflate(-16, -14)
                span = min(math.tau, max(0.2, (cd / 6.0) * math.tau))
                pygame.draw.arc(surface, PALETTE["solar_gold"], arc_rect, 0.0, span, 3)
                cd_txt = self.font_micro.render(f"{cd:.1f}s", True, PALETTE["solar_white"])
                surface.blit(cd_txt, (srect.centerx - cd_txt.get_width() // 2, srect.y + 40))

        # Controls hint bottom-left
        hint = self.font_micro.render("[Tab] Grimoire  [Esc] Pause  [E] Cast  [J/Click] Strike", True, PALETTE["ash_light"])
        surface.blit(hint, (22, self.height - 22))

        # Nearby NPC / Portal prompt
        if nearby_npc is not None:
            prompt = f"[F] Speak to {nearby_npc.name}"
            pt = self.font_body.render(prompt, True, PALETTE["solar_white"])
            prect = pygame.Rect((self.width - pt.get_width() - 32) // 2, base_y - 42, pt.get_width() + 32, 30)
            self._draw_engraved_box(surface, prect, border=PALETTE["solar_gold"])
            surface.blit(pt, (prect.x + 16, prect.y + 5))
        elif nearby_portal_label:
            pt = self.font_small.render(nearby_portal_label, True, PALETTE["glyph_silver"])
            prect = pygame.Rect((self.width - pt.get_width() - 26) // 2, base_y - 38, pt.get_width() + 26, 26)
            self._draw_engraved_box(surface, prect, border=PALETTE["glyph_silver"])
            surface.blit(pt, (prect.x + 13, prect.y + 5))

    def draw_dialogue(
        self,
        surface: pygame.Surface,
        npc: NPCData,
        lines: list[str],
        line_index: int,
    ) -> None:
        """Render engraved parchment NPC dialogue box."""
        box_w = 780
        box_h = 156
        rect = pygame.Rect((self.width - box_w) // 2, self.height - box_h - 32, box_w, box_h)
        self._draw_engraved_box(surface, rect, fill=PALETTE["ink_deep"], border=PALETTE["solar_gold"], alpha=242)

        header = self.font_heading.render(f"{npc.name} — {npc.title}", True, PALETTE["solar_gold"])
        surface.blit(header, (rect.x + 22, rect.y + 14))
        pygame.draw.line(
            surface,
            PALETTE["slate_etch"],
            (rect.x + 20, rect.y + 44),
            (rect.right - 20, rect.y + 44),
            1,
        )

        text = lines[min(line_index, len(lines) - 1)] if lines else "..."
        wrapped = _wrap_text(text, self.font_body, box_w - 48)
        ty = rect.y + 54
        for wline in wrapped[:3]:
            lt = self.font_body.render(wline, True, PALETTE["vellum"])
            surface.blit(lt, (rect.x + 24, ty))
            ty += 24

        foot = self.font_small.render(
            f"[F / Space] {'Continue' if line_index + 1 < len(lines) else 'Close'}",
            True,
            PALETTE["ash_light"],
        )
        surface.blit(foot, (rect.right - foot.get_width() - 22, rect.bottom - 26))

    def draw_grimoire_overlay(
        self,
        surface: pygame.Surface,
        player,
        spell_system,
        quest_system,
        world,
    ) -> None:
        """Dual-page Grimoire & Quest Journal overlay (Tab)."""
        veil = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        veil.fill((*PALETTE["ink_void"], 185))
        surface.blit(veil, (0, 0))

        book = pygame.Rect(110, 64, self.width - 220, self.height - 128)
        self._draw_engraved_box(surface, book, fill=PALETTE["ink_deep"], border=PALETTE["parchment"], alpha=248)
        mid_x = book.centerx
        pygame.draw.line(surface, PALETTE["slate_etch"], (mid_x, book.y + 18), (mid_x, book.bottom - 18), 2)

        # Left page: Spells & Enchantments
        lh = self.font_heading.render("GRIMOIRE — SPELLS & GLYPHS", True, PALETTE["solar_gold"])
        surface.blit(lh, (book.x + 28, book.y + 22))
        sy = book.y + 60

        for sid in _SPELL_ORDER:
            sdef = SPELL_CATALOG.get(sid)
            unlocked = sid in spell_system.unlocked_spells
            if sdef is None:
                continue
            title_col = PALETTE["vellum"] if unlocked else PALETTE["slate_etch"]
            name_str = f"{sdef.name} ({sdef.tier.value.replace('_', ' ').title()})" if unlocked else "Locked Folio"
            surface.blit(self.font_body.render(name_str, True, title_col), (book.x + 28, sy))
            desc = sdef.description if unlocked else "Discover its tome or complete a Grand Quest."
            surface.blit(self.font_micro.render(desc[:76], True, PALETTE["ash_light"]), (book.x + 36, sy + 20))
            sy += 48

        # Unlocked enchantments footer on left page
        enchs = ", ".join(e.value.title() for e in player.weapon_system.unlocked_enchantments)
        surface.blit(
            self.font_small.render(f"Weapon Enchantments: {enchs}", True, PALETTE["glyph_silver"]),
            (book.x + 28, book.bottom - 48),
        )

        # Right page: Quests & World Map
        rh = self.font_heading.render("CHRONICLE — QUESTS & REALMS", True, PALETTE["solar_gold"])
        surface.blit(rh, (mid_x + 28, book.y + 22))
        qy = book.y + 60
        for q in quest_system.quests.values():
            status = "COMPLETED" if q.completed else ("ACTIVE" if q.active else "UNDISCOVERED")
            qcol = (
                PALETTE["solar_gold"]
                if q.completed
                else (PALETTE["vellum"] if q.active else PALETTE["slate_etch"])
            )
            surface.blit(self.font_body.render(f"{q.title} [{status}]", True, qcol), (mid_x + 28, qy))
            qy += 22
            if q.active or q.completed:
                for obj in q.objectives:
                    mark = "[x]" if obj.completed else "[ ]"
                    ot = self.font_micro.render(
                        f"  {mark} {obj.description} ({obj.current_count}/{obj.required_count})",
                        True,
                        PALETTE["ash_light"],
                    )
                    surface.blit(ot, (mid_x + 32, qy))
                    qy += 17
            qy += 14

        visited = ", ".join(world.rooms[rid].title for rid in world.visited_rooms if rid in world.rooms)
        surface.blit(
            self.font_small.render(f"Visited: {visited}", True, PALETTE["parchment"]),
            (mid_x + 28, book.bottom - 48),
        )

        close_hint = self.font_small.render("[Tab / Esc] Close Grimoire", True, PALETTE["ash_light"])
        surface.blit(close_hint, (book.centerx - close_hint.get_width() // 2, book.bottom + 10))

    def draw_title_screen(self, surface: pygame.Surface, time_s: float) -> None:
        """Gustave Doré woodcut title plate."""
        surface.fill(PALETTE["ink_void"])
        # Radiant sun-eclipse engraving behind title
        cx, cy = self.width // 2, self.height // 2 - 55
        for i in range(24):
            ang = (math.tau * i / 24) + time_s * 0.12
            r_out = 210 + math.sin(time_s * 2.0 + i) * 16
            x2 = cx + math.cos(ang) * r_out
            y2 = cy + math.sin(ang) * r_out
            pygame.draw.line(surface, PALETTE["charcoal"], (cx, cy), (int(x2), int(y2)), 2)
        pygame.draw.circle(surface, PALETTE["solar_gold"], (cx, cy), 86, 2)
        pygame.draw.circle(surface, PALETTE["ink_deep"], (cx, cy), 80)
        pygame.draw.circle(surface, PALETTE["parchment"], (cx, cy), 98, 1)

        title_surf = self.font_title.render("GRIMOIRE DORÉ", True, PALETTE["vellum"])
        sub_surf = self.font_heading.render("Etchings of Sun & Abyss", True, PALETTE["solar_gold"])
        surface.blit(title_surf, (cx - title_surf.get_width() // 2, cy - 28))
        surface.blit(sub_surf, (cx - sub_surf.get_width() // 2, cy + 28))

        pulse = 0.55 + 0.45 * math.sin(time_s * 3.5)
        prompt_col = tuple(int(c * pulse) for c in PALETTE["solar_white"])
        prompt = self.font_heading.render("Press ENTER or SPACE to Begin", True, prompt_col)
        surface.blit(prompt, (cx - prompt.get_width() // 2, self.height - 175))

        controls = [
            "A/D Move  |  W/Space Jump & Glide  |  Shift Glyph-Dash  |  C Air Sigil",
            "J / Click Strike  |  Q Swap Weapon  |  R Enchant  |  E Cast  |  1-6 Spells  |  F Talk  |  Tab Grimoire",
        ]
        cy_txt = self.height - 110
        for line in controls:
            lt = self.font_small.render(line, True, PALETTE["ash_light"])
            surface.blit(lt, (cx - lt.get_width() // 2, cy_txt))
            cy_txt += 22

    def draw_pause_overlay(self, surface: pygame.Surface) -> None:
        """Engraved Pause & Controls overlay."""
        veil = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        veil.fill((*PALETTE["ink_void"], 180))
        surface.blit(veil, (0, 0))

        rect = pygame.Rect((self.width - 560) // 2, (self.height - 370) // 2, 560, 370)
        self._draw_engraved_box(surface, rect, border=PALETTE["solar_gold"], alpha=245)

        h = self.font_title.render("PAUSED", True, PALETTE["vellum"])
        surface.blit(h, (rect.centerx - h.get_width() // 2, rect.y + 20))

        lines = [
            "Move: A / D or Arrow Keys",
            "Jump / Wall-Kick / Hold to Glide: Space or W",
            "8-Way Glyph-Dash: Shift",
            "Conjure Mid-Air Ink Sigil Platform: C",
            "Melee Strike: J or Left Click",
            "Swap Dagger / Greatsword: Q   |   Cycle Enchantment: R",
            "Cast Equipped Spell: E or Right Click   |   Select Spell: 1 - 6",
            "Talk to NPC: F   |   Grimoire & Quests: Tab",
            "Showcase Unlock All (Debug): F9   |   Resume: Esc",
        ]
        y = rect.y + 88
        for line in lines:
            lt = self.font_body.render(line, True, PALETTE["parchment"])
            surface.blit(lt, (rect.x + 34, y))
            y += 28

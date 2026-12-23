"""First-person 3D Mage Arena game loop, HUD, minimap, and customization flow."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional
import pygame

from src.config import FPS, PALETTE, SCREEN_HEIGHT, SCREEN_WIDTH, TITLE
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.engine.art_loader import DoreArtAtlas
from src.fps.arena_world import ArenaWorld, LAYERS
from src.fps import checkpoint, camp, screens
from src.fps.customization import CharacterCustomization, CustomizationUI
from src.fps.raycaster import FPSRenderer
from src.fps.tome_ui import GrimoireTomeUI, SPELL_META
try:
    from src.fps.gl_renderer import ModernGL3DRenderer
except Exception:
    ModernGL3DRenderer = None  # type: ignore
from src.magic.quests import QuestSystem
from src.fps.folio import SPELL_CATALOG


_PROFILE_PATH = Path(__file__).resolve().parents[2] / "player_profile.json"

class FPSGame:
    """Mage Arena style 3D first-person Gustave Dore mage game with character customization."""

    def __init__(self, headless: bool = False, debug: bool = False) -> None:
        self.headless = headless
        self.save_error = False
        self.debug = debug
        if not pygame.get_init():
            pygame.init()
        if not pygame.font.get_init():
            pygame.font.init()

        if headless:
            self.screen = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        else:
            self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
            pygame.display.set_caption(f"{TITLE} — Mage Arena FPS")

        self.clock = pygame.time.Clock()
        self.running = True
        self.time_s = 0.0
        # Start on Customization screen when interactive, or directly in playing mode when headless
        self.mode = "playing" if headless else "title"
        self.cursor = 0
        self.notice = ""
        self.previous = "title"
        self.fresh = not headless

        self.atlas = DoreArtAtlas()
        self.custom = CharacterCustomization.load(_PROFILE_PATH)
        self.custom_ui = CustomizationUI()
        self.tome_ui = GrimoireTomeUI()
        self.quests = QuestSystem()
        self.world = ArenaWorld(self.quests)
        if headless:
            self.world.apply_customization(self.custom)
        if ModernGL3DRenderer is not None:
            try:
                self.renderer = ModernGL3DRenderer(SCREEN_WIDTH, SCREEN_HEIGHT, self.atlas)
            except Exception:
                self.renderer = FPSRenderer(SCREEN_WIDTH, SCREEN_HEIGHT, self.atlas)
        else:
            self.renderer = FPSRenderer(SCREEN_WIDTH, SCREEN_HEIGHT, self.atlas)

        self._font_lg = pygame.font.SysFont("georgia", 24, bold=True)
        self._font_md = pygame.font.SysFont("georgia", 18, bold=True)
        self._font_sm = pygame.font.SysFont("georgia", 14)

        self._mouse_captured = False

    def _set_mouse_capture(self, captured: bool) -> None:
        if self.headless:
            return
        self._mouse_captured = captured
        pygame.mouse.set_visible(not captured)
        pygame.event.set_grab(captured)
        if captured:
            pygame.mouse.get_rel()

    def enter_arena(self) -> None:
        if not self.headless:
            self.custom.save(_PROFILE_PATH)
        if self.fresh:
            self.world.apply_customization(self.custom)
        self.fresh = False
        self.mode = "playing"
        self._set_mouse_capture(True)

    def new_run(self):
        self.quests = QuestSystem()
        self.world = ArenaWorld(self.quests)
        self.mode = "customize"
        self.fresh = True
        self.notice = ""

    def resume_run(self):
        try:
            self.world = checkpoint.resume()
        except (OSError, ValueError, TypeError, KeyError, IndexError):
            return False
        self.quests = self.world.quests
        self.mode = "playing"
        self.fresh = False
        self._set_mouse_capture(True)
        return True

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                return

            if self.mode in ("title","gear","chart"):
                screens.handle(self,event)
                continue
            if event.type == pygame.KEYDOWN and self.mode in ("playing","camp","paused"):
                if event.key in (pygame.K_m, pygame.K_i):
                    self.previous = self.mode
                    self.notice = ""
                    self.mode = "gear" if event.key == pygame.K_i else "chart"
                    self.cursor = self.world.layer_index
                    if self.mode == "gear":
                        screens.select(self,3)
                    self._set_mouse_capture(False)
                    continue
                if event.key == pygame.K_h and self.mode == "paused":
                    self.mode, self.cursor, self.notice = "title",0,""
                    continue
            if self.mode == "camp":
                choice = None
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_RETURN:
                        choice = 3
                    elif pygame.K_1 <= event.key <= pygame.K_3:
                        choice = event.key - pygame.K_1
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    choice = next((i for i,r in enumerate([*camp.CARDS,camp.NEXT])
                                   if r.collidepoint(event.pos)),None)
                if choice == 3:
                    self.world.leave_camp()
                    self.mode = "playing"
                    self._set_mouse_capture(True)
                    self._save_stage()
                elif choice is not None:
                    if self.world.buy(choice):
                        self.market_msg = "Purchased " + self.world.stock[choice].name
                    else:
                        self.market_msg = "Already sold" if choice in self.world.sold else "Not enough gold"
                continue

            if self.mode == "victory":
                if event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN:
                    self.mode,self.cursor,self.notice = "title",0,""
                continue

            if self.mode == "customize":
                if event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_F5 and checkpoint.SAVE.is_file():
                        self.save_error = not self.resume_run()
                        continue
                    action = self.custom_ui.handle_key(event.key, self.custom)
                    if action == "enter_arena":
                        self.enter_arena()
                    elif action == "back":
                        self.mode = "title" if self.fresh else "playing"
                        self._set_mouse_capture(not self.fresh)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    action = self.custom_ui.handle_click(event.pos, (SCREEN_WIDTH, SCREEN_HEIGHT), self.custom)
                    if action == "enter_arena":
                        self.enter_arena()
                continue

            if self.mode == "grimoire":
                if event.type == pygame.KEYDOWN:
                    act = self.tome_ui.handle_key(event.key, self.world)
                    if act == "close":
                        self.mode = "playing"
                        self._set_mouse_capture(True)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    self.tome_ui.handle_click(event.pos, self.world)
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    if self.mode == "playing":
                        self.mode = "paused"
                        self._set_mouse_capture(False)
                    elif self.mode == "paused":
                        self.mode = "playing"
                        self._set_mouse_capture(True)
                elif event.key == pygame.K_c:
                    self.mode = "customize"
                    self._set_mouse_capture(False)
                elif event.key in (pygame.K_TAB, pygame.K_t):
                    self.mode = "grimoire"
                    self._set_mouse_capture(False)
                elif self.mode == "playing":
                    if event.key == pygame.K_f:
                        self.world.open_chest()
                    elif event.key == pygame.K_F7 and self.debug and self.world.layer_index < len(LAYERS)-1:
                        self.world.showcase = True
                        self.world.gold = 165
                        self.world.in_camp = True
                        self._enter_camp()
                    elif event.key == pygame.K_q:
                        self.world.cycle_weapon()
                    elif event.key == pygame.K_e:
                        enchs = self.world.unlocked_enchantments
                        if enchs:
                            idx = (enchs.index(self.world.active_enchantment) + 1) % len(enchs)
                            self.world.active_enchantment = enchs[idx]
                    elif event.key == pygame.K_r:
                        if self.world.unlocked_spells:
                            self.world.equipped_spell_idx = (self.world.equipped_spell_idx + 1) % len(
                                self.world.unlocked_spells
                            )
                    elif event.key in (pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6):
                        self.world.select_slot(event.key - pygame.K_1)
                    elif event.key == pygame.K_u:
                        self.world.cast_equipped_spell(self.custom.ink_color)
                    elif event.key == pygame.K_j:
                        self.world.melee_attack()
                    elif event.key == pygame.K_F6 and self.debug:
                        self.world.showcase = True
                        self.world._setup_layer((self.world.layer_index + 1) % len(LAYERS))
                    elif event.key == pygame.K_F9 and self.debug:
                        self.world.unlock_all_showcase()

            elif self.mode == "playing" and event.type == pygame.MOUSEBUTTONDOWN:
                if not self._mouse_captured and not self.headless:
                    self._set_mouse_capture(True)
                if event.button == 1:
                    self.world.melee_attack()
                elif event.button == 3:
                    self.world.cast_equipped_spell(self.custom.ink_color)
                elif event.button in (4, 5) and self.world.unlocked_spells:
                    delta = -1 if event.button == 4 else 1
                    self.world.equipped_spell_idx = (self.world.equipped_spell_idx + delta) % len(
                        self.world.unlocked_spells
                    )

    def step(self, dt: float) -> None:
        dt = min(0.05, max(0.0, dt))
        self.time_s += dt
        if self.mode != "playing":
            return

        keys = pygame.key.get_pressed()
        forward = (1.0 if keys[pygame.K_w] else 0.0) - (1.0 if keys[pygame.K_s] else 0.0)
        strafe = (1.0 if keys[pygame.K_d] else 0.0) - (1.0 if keys[pygame.K_a] else 0.0)
        jump = bool(keys[pygame.K_SPACE])
        dash = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        slide_or_slam = bool(keys[pygame.K_LCTRL] or keys[pygame.K_RCTRL])

        # Keyboard turn fallback (Left/Right arrows) + smooth mouse look
        turn = (1.0 if keys[pygame.K_RIGHT] else 0.0) - (1.0 if keys[pygame.K_LEFT] else 0.0)
        self.world.player_yaw += turn * 2.2 * dt
        if self._mouse_captured and not self.headless:
            mx, my = pygame.mouse.get_rel()
            self.world.player_yaw += mx * 0.0028
            self.world.player_pitch = max(-0.45, min(0.45, self.world.player_pitch - my * 0.0022))

        self.world.move_player(forward, strafe, jump, dash, dt, slide_or_slam=slide_or_slam)
        self.world.update(dt)
        if self.world.completed:
            self.mode = "victory"
            self._set_mouse_capture(False)
        elif self.world.in_camp:
            self._enter_camp()

    def _enter_camp(self):
        self.mode = "camp"
        self.market_msg = "Choose an offer with 1 - 3 or click to buy"
        self._set_mouse_capture(False)

    def _save_stage(self):
        if not self.headless and not self.world.showcase:
            try:
                checkpoint.save(self.world)
                self.quests.add_notification("Checkpoint saved   /   F5 in wardrobe to resume",3)
            except OSError:
                self.quests.add_notification("Could not save checkpoint",4)

    def _draw_hud(self) -> None:
        w, h = SCREEN_WIDTH, SCREEN_HEIGHT
        ink = self.custom.ink_color

        # Crosshair + hit-marker + Off-screen Enemy Directional Tracking Chevrons
        cx, cy = w // 2, h // 2
        ch_col = PALETTE["solar_gold"] if self.world.hit_marker_timer > 0 else PALETTE["parchment"]
        pygame.draw.line(self.screen, ch_col, (cx - 10, cy), (cx - 3, cy), 2)
        pygame.draw.line(self.screen, ch_col, (cx + 3, cy), (cx + 10, cy), 2)
        pygame.draw.line(self.screen, ch_col, (cx, cy - 10), (cx, cy - 3), 2)
        pygame.draw.line(self.screen, ch_col, (cx, cy + 3), (cx, cy + 10), 2)
        if self.world.hit_marker_timer > 0:
            for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                pygame.draw.line(self.screen, PALETTE["abyss_crimson"], (cx + dx * 5, cy + dy * 5), (cx + dx * 13, cy + dy * 13), 2)

        # Off-screen enemy radar glowing orbs around crosshair (smooth rings, zero basic triangles!)
        for e in self.world.enemies:
            if e.dead:
                continue
            dx, dy = e.x - self.world.player_x, e.y - self.world.player_y
            dist = math.hypot(dx, dy)
            if dist > 16.0:
                continue
            rel = (math.atan2(dy, dx) - self.world.player_yaw + math.pi) % math.tau - math.pi
            if abs(rel) > 0.65:
                rad = 58.0
                screen_ang = rel - math.pi * 0.5
                ix = int(cx + math.cos(screen_ang) * rad)
                iy = int(cy + math.sin(screen_ang) * rad)
                col = PALETTE["solar_gold"] if (e.is_boss or e.anim_state == "windup") else PALETTE["abyss_crimson"]
                pygame.draw.circle(self.screen, col, (ix, iy), 6 if e.is_boss else 4)
                pygame.draw.circle(self.screen, PALETTE["solar_white"], (ix, iy), 2)

        # Top-Left: Pilgrim status + Dead Cells-style live Skin Portrait Badge
        panel = pygame.Rect(18, 18, 344, 108)
        pygame.draw.rect(self.screen, (18, 16, 20), panel)
        pygame.draw.rect(self.screen, self.custom.skin.accent_color, panel, 2)

        # Mini skin portrait framed on the left of HUD
        port_r = pygame.Rect(24, 24, 68, 96)
        pygame.draw.rect(self.screen, (12, 10, 14), port_r)
        style = tuple(vars(self.custom).values())
        if getattr(self,"portrait_style",None)!=style:
            self.portrait_style = style
            self.portrait = self.custom.preview(self.atlas)
        spr = self.portrait
        if spr is not None:
            bounds = spr.get_bounding_rect(min_alpha=80)
            bounds.height = max(1, int(bounds.height*.54))
            bounds.width = max(1, min(bounds.width, int(bounds.height*.72)))
            bounds.centerx = spr.get_bounding_rect(min_alpha=80).centerx
            spr = spr.subsurface(bounds)
            sc = min(64 / spr.get_width(), 92 / spr.get_height())
            mini = pygame.transform.smoothscale(spr, (max(12, int(spr.get_width() * sc)), max(12, int(spr.get_height() * sc))))
            self.screen.blit(mini, mini.get_rect(center=port_r.center))
        pygame.draw.rect(self.screen, self.custom.skin.accent_color, port_r, 1)

        tx = 100
        name_s = self._font_sm.render(self.custom.name, True, self.custom.skin.accent_color)
        self.screen.blit(name_s, (tx, 24))

        # HP bar
        hp_r = pygame.Rect(tx, 46, 250, 16)
        pygame.draw.rect(self.screen, PALETTE["ink_void"], hp_r)
        pygame.draw.rect(self.screen, PALETTE["abyss_crimson"], (tx, 46, int(250 * max(0.0, self.world.hp / self.world.max_hp)), 16))
        pygame.draw.rect(self.screen, PALETTE["parchment"], hp_r, 1)
        self.screen.blit(self._font_sm.render(f"HP {int(self.world.hp)}/{int(self.world.max_hp)}", True, PALETTE["vellum"]), (tx + 6, 46))

        # Mana bar
        mp_r = pygame.Rect(tx, 68, 250, 16)
        pygame.draw.rect(self.screen, PALETTE["ink_void"], mp_r)
        pygame.draw.rect(self.screen, ink, (tx, 68, int(250 * max(0.0, self.world.mana / self.world.max_mana)), 16))
        pygame.draw.rect(self.screen, PALETTE["parchment"], mp_r, 1)
        self.screen.blit(self._font_sm.render(f"INK {int(self.world.mana)}/{int(self.world.max_mana)}", True, PALETTE["ink_void"] if sum(ink) > 450 else PALETTE["vellum"]), (tx + 6, 68))

        loadout = self._font_sm.render(
            f"[Q] {self.world.relics[self.world.slots[3]].name}  |  [E] {self.world.active_enchantment.value.upper()}",
            True,
            PALETTE["parchment"],
        )
        self.screen.blit(loadout, (tx, 92))

        # Isaac Relic Inventory Strip + Live Synergy Stats under top-left HUD
        syn = self.world.synergy
        tags = [f"DMG x{syn.damage_mult * (1 + .06 * (self.world.level - 1)):.1f}", f"SHOTS {syn.shot_count}"]
        if syn.brimstone:
            tags.append("BRIMSTONE")
        if syn.homing:
            tags.append("HOMING")
        if syn.explosive:
            tags.append("EXPLOSIVE")
        if syn.orbiting:
            tags.append("ORBIT")
        syn_surf = self._font_sm.render(" | ".join(tags), True, PALETTE["solar_gold"])
        pygame.draw.rect(self.screen, (16, 14, 18), (18, 132, max(220, syn_surf.get_width() + 18), 24))
        pygame.draw.rect(self.screen, PALETTE["slate_etch"], (18, 132, max(220, syn_surf.get_width() + 18), 24), 1)
        self.screen.blit(syn_surf, (26, 136))

        for r_idx, rel in enumerate(self.world.worn):
            rx_i = 20 + r_idx * 34
            box = pygame.Rect(rx_i, 160, 30, 30)
            pygame.draw.rect(self.screen, (18, 16, 20), box)
            pygame.draw.rect(self.screen, rel.color, box, 1)
            ispr = self.renderer._item_sprites.get(rel.id)
            if ispr is not None:
                self.screen.blit(pygame.transform.smoothscale(ispr, (26, 26)), (rx_i + 2, 162))
            else:
                pygame.draw.circle(self.screen, rel.color, box.center, 8)

        world = self.world
        c = world.chest
        near = math.hypot(world.player_x-c.x,world.player_y-c.y) <= 1.85
        hint = "Chest opened" if c.collected else "Chest  /  gold square"
        if not c.collected and near and world.clear_path(world.player_x, world.player_y, c.x, c.y):
            hint = "[F] Open chest"
        gold = self._font_sm.render(f"{world.gold} gold    /    {hint}", True, PALETTE["solar_gold"], PALETTE["ink_void"])
        self.screen.blit(gold,(26,248))
        enemies = sum(not e.dead for e in world.enemies)
        task = f"{enemies} foes" if enemies else "North gate open"
        stage = world.layer_index+1
        pygame.draw.rect(self.screen,(16,14,20),(18,195,344,52))
        progress = f"LV {world.level}   {world.xp}/100 XP    /    Stage {stage}/{len(LAYERS)}    /    {task}"
        self.screen.blit(self._font_sm.render(progress,True,PALETTE["parchment"]),(26,201))
        for i in range(len(LAYERS)):
            color = PALETTE["solar_gold"] if i<stage-1 or (i==stage-1 and not enemies) else (ink if i==stage-1 else (69,64,73))
            pygame.draw.rect(self.screen,color,(26+40*i+8*(i//4),228,36,7))
        # Top-Center Layer Title + Dedicated Multi-Phase Boss Health Bar!
        layer_s = self._font_sm.render(self.world.layer_title, True, PALETTE["parchment"])
        self.screen.blit(layer_s, (w // 2 - layer_s.get_width() // 2, 10))

        boss = self.world.active_boss
        if boss is not None:
            bw_bar = 480
            bx_bar = w // 2 - bw_bar // 2
            by_bar = 34
            b_title = boss.boss_name or boss.kind.replace("_", " ").upper()
            phase_tag = "PHASE II — ENRAGED" if boss.phase >= 2 else (boss.boss_title or "SANCTUM GUARDIAN")
            b_col = (255, 198, 64) if boss.phase >= 2 else (228, 44, 72)
            bt_s = self._font_md.render(f"{b_title}   —   {phase_tag}", True, PALETTE["solar_gold"])
            self.screen.blit(bt_s, (w // 2 - bt_s.get_width() // 2, by_bar))
            bar_r = pygame.Rect(bx_bar, by_bar + 24, bw_bar, 18)
            pygame.draw.rect(self.screen, (18, 12, 18), bar_r)
            hp_frac = max(0.0, min(1.0, boss.hp / max(1.0, boss.max_hp)))
            pygame.draw.rect(self.screen, b_col, (bx_bar + 2, by_bar + 26, int((bw_bar - 4) * hp_frac), 14))
            # 50% Phase II notch
            pygame.draw.line(self.screen, PALETTE["solar_white"], (bx_bar + bw_bar // 2, by_bar + 24), (bx_bar + bw_bar // 2, by_bar + 42), 2)
            pygame.draw.rect(self.screen, PALETTE["solar_gold"], bar_r, 2)
            hp_txt = self._font_sm.render(f"{int(boss.hp)} / {int(boss.max_hp)}", True, PALETTE["vellum"])
            self.screen.blit(hp_txt, (w // 2 - hp_txt.get_width() // 2, by_bar + 25))

        if self.world.item_banner is not None:
            b_title, b_sub, _ = self.world.item_banner
            bt = self._font_lg.render(b_title, True, PALETTE["solar_gold"])
            bs = self._font_sm.render(b_sub, True, PALETTE["vellum"])
            bw = max(bt.get_width(), bs.get_width()) + 48
            br = pygame.Rect(w // 2 - bw // 2, 118, bw, 62)
            pygame.draw.rect(self.screen, (16, 14, 18), br)
            pygame.draw.rect(self.screen, PALETTE["solar_gold"], br, 2)
            self.screen.blit(bt, (br.centerx - bt.get_width() // 2, br.top + 8))
            self.screen.blit(bs, (br.centerx - bs.get_width() // 2, br.top + 38))

        # Top-Right: 3D Arena Minimap (auto-scaled for extended 28x28 lairs!) + ULTRAKILL Style Meter
        cell = 6 if self.world.w >= 24 else 8
        mw = self.world.w * cell
        mh = self.world.h * cell
        mx0 = w - mw - 20
        my0 = 20
        pygame.draw.rect(self.screen, (14, 12, 16), (mx0 - 4, my0 - 4, mw + 8, mh + 8))
        pygame.draw.rect(self.screen, PALETTE["parchment"], (mx0 - 4, my0 - 4, mw + 8, mh + 8), 2)
        for gy in range(self.world.h):
            for gx in range(self.world.w):
                if self.world.grid[gy, gx] > 0:
                    pygame.draw.rect(self.screen, PALETTE["slate_etch"], (mx0 + gx * cell, my0 + gy * cell, cell, cell))
        if not c.collected:
            pygame.draw.rect(self.screen, PALETTE["solar_gold"], (mx0 + int(c.x * cell) - 3, my0 + int(c.y * cell) - 3, 7, 7),2)
        for t in self.world.tomes:
            if not t.collected:
                pygame.draw.circle(self.screen, PALETTE["solar_gold"], (mx0 + int(t.x * cell), my0 + int(t.y * cell)), 3)
        for e in self.world.enemies:
            if not e.dead:
                col = PALETTE["solar_white"] if e.is_boss else PALETTE["abyss_crimson"]
                pygame.draw.circle(self.screen, col, (mx0 + int(e.x * cell), my0 + int(e.y * cell)), 4 if e.is_boss else 2)
        if world.descent_gate:
            gx,gy = world.descent_gate
            pygame.draw.circle(self.screen,PALETTE["solar_gold"],(mx0+int(gx*cell),my0+int(gy*cell)),6,2)
        px_m = mx0 + int(self.world.player_x * cell)
        py_m = my0 + int(self.world.player_y * cell)
        pygame.draw.circle(self.screen, ink, (px_m, py_m), 4)
        pygame.draw.line(
            self.screen,
            PALETTE["vellum"],
            (px_m, py_m),
            (px_m + int(math.cos(self.world.player_yaw) * 10), py_m + int(math.sin(self.world.player_yaw) * 10)),
            2,
        )

        # ULTRAKILL Style Meter Panel right below the minimap
        rank_name, rank_col, rank_frac = self.world.style.rank_info
        st_r = pygame.Rect(mx0 - 4, my0 + mh + 12, mw + 8, 128)
        pygame.draw.rect(self.screen, (16, 14, 18), st_r)
        pygame.draw.rect(self.screen, rank_col, st_r, 2)
        rk_s = self._font_lg.render(rank_name, True, rank_col)
        self.screen.blit(rk_s, (st_r.centerx - rk_s.get_width() // 2, st_r.top + 6))
        pygame.draw.rect(self.screen, PALETTE["ink_void"], (st_r.left + 8, st_r.top + 38, st_r.width - 16, 8))
        pygame.draw.rect(self.screen, rank_col, (st_r.left + 8, st_r.top + 38, int((st_r.width - 16) * rank_frac), 8))
        for f_idx, (ftxt, _) in enumerate(self.world.style.feed[:4]):
            fs = self._font_sm.render(ftxt, True, PALETTE["parchment"])
            self.screen.blit(fs, (st_r.left + 8, st_r.top + 52 + f_idx * 18))

        # Bottom-Center: Customizable Spell Build Hotbar (1-6)
        slot_w, slot_h, gap = 86, 56, 8
        total_w = 6 * slot_w + 5 * gap
        sx0 = w // 2 - total_w // 2
        sy0 = h - slot_h - 24
        eq = self.world.equipped_spell
        for i in range(6):
            sid = self.world.spell_slots[i] if i < len(self.world.spell_slots) else None
            sr = pygame.Rect(sx0 + i * (slot_w + gap), sy0, slot_w, slot_h)
            unlocked = sid is not None and sid in self.world.unlocked_spells
            is_eq = unlocked and sid == eq
            accent = SPELL_META[sid][2] if (sid is not None and sid in SPELL_META) else PALETTE["slate_etch"]
            pygame.draw.rect(self.screen, (36, 30, 32) if is_eq else (18, 16, 20), sr)
            pygame.draw.rect(self.screen, accent if is_eq else PALETTE["slate_etch"], sr, 2 if is_eq else 1)
            self.screen.blit(self._font_sm.render(str(i + 1), True, PALETTE["ash_light"]), (sr.left + 5, sr.top + 3))
            if unlocked and sid is not None:
                pygame.draw.circle(self.screen, accent, (sr.right - 12, sr.top + 12), 5)
                label = SPELL_CATALOG[sid].name.split(",")[0].split()[0]
                cd = self.world.spell_cooldowns[sid]
                if cd > 0 or self.world.mana < SPELL_CATALOG[sid].mana_cost:
                    status = f"{cd:.1f}s" if cd > 0 else "INK"
                    timer = self._font_sm.render(status, True, accent)
                    self.screen.blit(timer, (sr.centerx-timer.get_width()//2, sr.top+4))
            else:
                label = "Empty"
            lbl_s = self._font_sm.render(label, True, PALETTE["vellum"] if unlocked else PALETTE["slate_etch"])
            self.screen.blit(lbl_s, (sr.centerx - lbl_s.get_width() // 2, sr.centery + 2))

        if eq not in self.world.spell_slots:
            page = SPELL_CATALOG[eq]
            name = page.name.split(",")[0]
            cd = self.world.spell_cooldowns[eq]
            text = f"{name}   /   {cd:.1f}s" if cd else f"{name}   /   {page.mana_cost:g} ink"
            badge = self._font_md.render(text, True, SPELL_META[eq][2], PALETTE["ink_void"])
            self.screen.blit(badge, badge.get_rect(midbottom=(w//2,sy0-5)))

        # Active notifications (shifted below Boss Health Bar when boss is active)
        notif_y0 = 84 if boss is not None else 28
        for idx, (msg, _) in enumerate(self.quests.notifications[:3]):
            ns = self._font_md.render(msg, True, PALETTE["solar_gold"])
            bx = w // 2 - ns.get_width() // 2 - 14
            by = notif_y0 + idx * 34
            pygame.draw.rect(self.screen, (18, 16, 20), (bx, by, ns.get_width() + 28, 28))
            pygame.draw.rect(self.screen, PALETTE["solar_gold"], (bx, by, ns.get_width() + 28, 28), 1)
            self.screen.blit(ns, (bx + 14, by + 4))

        # Bottom controls hint
        hint = self._font_sm.render(
            "WASD Move | Ctrl Slide/Slam | LMB Strike/Parry | RMB Cast | 1-6 Spells | T Grimoire | I Gear | M Map | C Wardrobe",
            True,
            PALETTE["ash_light"],
        )
        self.screen.blit(hint, (w // 2 - hint.get_width() // 2, h - 18))

        # Hurt / Abyss screen edge flash
        if self.world.screen_flash_timer > 0.0:
            fl = pygame.Surface((w, h), pygame.SRCALPHA)
            fl.fill((*self.world.screen_flash_color, int(110 * (self.world.screen_flash_timer / 0.22))))
            self.screen.blit(fl, (0, 0))

    def render(self) -> None:
        if self.mode in ("title","gear","chart"):
            screens.render(self)
            return
        if self.mode == "customize":
            self.custom_ui.draw(self.screen, self.custom, self.atlas, self.time_s)
            if checkpoint.SAVE.is_file():
                label = "Checkpoint unreadable" if self.save_error else "[F5] Resume last stage checkpoint"
                hint = self._font_md.render(label,True,PALETTE["solar_gold"])
                self.screen.blit(hint,hint.get_rect(center=(927,652)))
            return

        if self.mode == "camp":
            camp.draw_camp(self)
            return

        self.renderer.render_world(self.screen, self.world, self.custom, self.time_s)
        self._draw_hud()
        if self.world.stasis > 0:
            color = (183, 181, 255)
            pygame.draw.rect(self.screen, color, self.screen.get_rect(), 4)
            label = self._font_md.render(f"SILENT HOUR   {self.world.stasis:.1f}", True, color)
            self.screen.blit(label, label.get_rect(center=(SCREEN_WIDTH//2, SCREEN_HEIGHT//2+52)))

        if self.mode == "victory":
            veil = pygame.Surface(self.screen.get_size(),pygame.SRCALPHA)
            veil.fill((9,7,14,221))
            self.screen.blit(veil,(0,0))
            w = self.world
            for i,line in enumerate(("THE LAST STAR FALLS", "Campaign complete   /   Eight gates sealed",
                                     f"Level {w.level}    /    {w.kills} foes slain    /    {len(w.unlocked_spells)} pages",
                                     "[Enter] Return to title")):
                label = (self._font_lg if not i else self._font_md).render(line,True,PALETTE["solar_gold"] if not i else PALETTE["parchment"])
                self.screen.blit(label,label.get_rect(center=(640,276+i*52)))
        elif self.mode == "paused":
            veil = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            veil.fill((*PALETTE["ink_void"], 170))
            self.screen.blit(veil, (0, 0))
            t = self._font_lg.render("PAUSED — [ESC] Resume  |  [C] Wardrobe   |   [H] Title (unsaved progress lost)", True, PALETTE["parchment"])
            self.screen.blit(t, (SCREEN_WIDTH // 2 - t.get_width() // 2, SCREEN_HEIGHT // 2 - 16))
        elif self.mode == "grimoire":
            self.tome_ui.draw(self.screen, self.world, self.quests, self.renderer._item_sprites)

    def run(self, headless_frames: Optional[int] = None, screenshot_path: Optional[str] = None) -> None:
        frames = 0
        while self.running:
            dt = 1.0 / FPS if self.headless else (self.clock.tick(FPS) / 1000.0)
            self.handle_events()
            self.step(dt)
            self.render()
            if not self.headless:
                pygame.display.flip()
            frames += 1
            if headless_frames is not None and frames >= headless_frames:
                break

        if screenshot_path:
            out = Path(screenshot_path)
            if out.suffix.lower() == ".png":
                out.parent.mkdir(parents=True, exist_ok=True)
                pygame.image.save(self.screen, str(out))
        self._set_mouse_capture(False)
        pygame.quit()

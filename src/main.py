"""Main game loop and CLI entry point for Grimoire Doré."""

from __future__ import annotations

import argparse
import os
import sys
from typing import Optional
import pygame

from src.config import FPS, PALETTE, SCREEN_HEIGHT, SCREEN_WIDTH, TITLE
from src.contracts import EnchantmentType, Hitbox, LightSource, NPCData, SpellId
from src.engine.camera import Camera
from src.engine.dore_renderer import DoreRenderer
from src.engine.particles import ParticleSystem
from src.gameplay.player import Player
from src.magic.quests import QuestSystem
from src.magic.spells import SpellSystem
from src.ui.hud import DoreUI
from src.world.level import World


class Game:
    """Orchestrates engine, gameplay, magic, world, and engraved UI."""

    def __init__(self, headless: bool = False, debug: bool = False) -> None:
        self.headless = headless
        self.debug = debug
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        if not pygame.get_init():
            pygame.init()

        flags = 0
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), flags)
        if not headless:
            pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.renderer = DoreRenderer(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.camera = Camera(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.particles = ParticleSystem()
        self.world = World()
        spawn_x, spawn_y = self.world.current_room.spawn_point
        self.player = Player(spawn_x, spawn_y)
        self.spells = SpellSystem()
        self.quests = QuestSystem()
        self.ui = DoreUI(SCREEN_WIDTH, SCREEN_HEIGHT)

        # Snap camera to initial player position
        self.camera.follow(
            self.player.rect.centerx,
            self.player.rect.centery,
            0.0,
            self.world.current_room.bounds,
        )

        self.mode: str = "playing" if headless else "title"
        self.running: bool = True
        self.time_s: float = 0.0
        self.active_hitboxes: list[Hitbox] = []
        self._hitbox_velocities: dict[int, tuple[float, float]] = {}
        self._buffered_cast: bool = False

        # Dialogue state
        self.dialogue_npc: Optional[NPCData] = None
        self.dialogue_lines: list[str] = []
        self.dialogue_index: int = 0

        # Auto-start initial quest notification on first frame
        self.quests.add_notification("Speak with Archivist Vael ahead [F]", duration=4.5)

    def unlock_all_showcase(self) -> None:
        """Developer/showcase unlock (F9): unlock all spells, enchantments, and full vitals."""
        for sid in SpellId:
            self.spells.unlock_spell(sid)
        for ench in (
            EnchantmentType.EMBER,
            EnchantmentType.BLINK,
            EnchantmentType.GRAVITY,
            EnchantmentType.AETHER,
        ):
            self.player.weapon_system.unlock_enchantment(ench)
        self.player.hp = self.player.max_hp
        self.player.mana = self.player.max_mana
        self.quests.add_notification("Showcase Mode: All Spells & Enchantments Unlocked!", duration=4.0)

    def _begin_dialogue(self, npc: NPCData) -> None:
        quest = self.quests.quests.get(npc.quest_id) if npc.quest_id else None
        notes = self.quests.record_event(
            "npc_talked",
            npc.id,
            spell_system=self.spells,
            weapon_system=self.player.weapon_system,
        )
        if quest is not None and quest.completed:
            lines = npc.dialogue_complete
        elif npc.talked and quest is not None and quest.active:
            lines = npc.dialogue_active
        else:
            lines = npc.dialogue_intro
        npc.talked = True
        self.dialogue_npc = npc
        self.dialogue_lines = list(lines) if lines else ["..."]
        self.dialogue_index = 0
        self.mode = "dialogue"
        if notes:
            self.particles.emit_glyph_ring(npc.x, npc.y - 20, 42.0, PALETTE["solar_gold"])

    def _advance_dialogue(self) -> None:
        self.dialogue_index += 1
        if self.dialogue_index >= len(self.dialogue_lines):
            self.dialogue_npc = None
            self.dialogue_lines = []
            self.dialogue_index = 0
            self.mode = "playing"

    def _change_room_with_transition(self, target_room: str, sx: float, sy: float) -> None:
        nx, ny = self.world.change_room(target_room, sx, sy)
        self.player.rect.x = int(nx)
        self.player.rect.y = int(ny)
        self.player.vx = 0.0
        self.player.vy = 0.0
        self.player.air_sigils.clear()
        self.active_hitboxes.clear()
        self._hitbox_velocities.clear()
        self.spells.projectiles.clear()
        self.spells.active_sun = None
        self.spells.active_monstrosity = None
        self.particles.particles.clear()
        self.camera.follow(
            self.player.rect.centerx,
            self.player.rect.centery,
            0.0,
            self.world.current_room.bounds,
        )
        self.particles.emit_glyph_ring(
            self.player.rect.centerx,
            self.player.rect.centery,
            38.0,
            PALETTE["glyph_silver"],
        )

    def handle_events(self) -> tuple[dict[str, bool], dict[str, bool], bool]:
        """Process pygame events and return (keys_dict, just_pressed, cast_requested)."""
        just_pressed: dict[str, bool] = {}
        cast_requested = False

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                k = event.key
                if self.mode == "title":
                    if k in (pygame.K_RETURN, pygame.K_SPACE):
                        self.mode = "playing"
                    elif k == pygame.K_ESCAPE:
                        self.running = False
                    continue

                if self.mode == "dialogue":
                    if k in (pygame.K_f, pygame.K_SPACE, pygame.K_RETURN, pygame.K_ESCAPE):
                        self._advance_dialogue()
                    continue

                if self.mode == "grimoire":
                    if k in (pygame.K_TAB, pygame.K_ESCAPE):
                        self.mode = "playing"
                    continue

                if self.mode == "paused":
                    if k == pygame.K_ESCAPE:
                        self.mode = "playing"
                    elif k == pygame.K_F9 and self.debug:
                        self.unlock_all_showcase()
                    continue

                # Playing mode keydowns
                if k == pygame.K_ESCAPE:
                    self.mode = "paused"
                elif k == pygame.K_TAB:
                    self.mode = "grimoire"
                elif k == pygame.K_F9 and self.debug:
                    self.unlock_all_showcase()
                elif k in (pygame.K_SPACE, pygame.K_w, pygame.K_UP):
                    just_pressed["jump"] = True
                elif k in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                    just_pressed["dash"] = True
                elif k == pygame.K_c:
                    just_pressed["air_sigil"] = True
                elif k == pygame.K_j:
                    just_pressed["attack"] = True
                elif k == pygame.K_q:
                    just_pressed["swap_weapon"] = True
                elif k == pygame.K_r:
                    just_pressed["cycle_enchant"] = True
                elif k == pygame.K_e:
                    cast_requested = True
                elif k == pygame.K_f:
                    npc = self.world.find_nearby_npc(self.player.rect)
                    if npc is not None:
                        self._begin_dialogue(npc)
                elif pygame.K_1 <= k <= pygame.K_6:
                    slot_idx = k - pygame.K_1
                    all_ids = list(SpellId)
                    if slot_idx < len(all_ids) and all_ids[slot_idx] in self.spells.unlocked_spells:
                        self.spells.select_spell(self.spells.unlocked_spells.index(all_ids[slot_idx]))
            elif event.type == pygame.MOUSEBUTTONDOWN and self.mode == "playing":
                if event.button == 1:
                    just_pressed["attack"] = True
                elif event.button == 3:
                    cast_requested = True

        pressed = pygame.key.get_pressed()
        keys_dict = {
            "left": bool(pressed[pygame.K_a] or pressed[pygame.K_LEFT]),
            "right": bool(pressed[pygame.K_d] or pressed[pygame.K_RIGHT]),
            "up": bool(pressed[pygame.K_w] or pressed[pygame.K_UP]),
            "down": bool(pressed[pygame.K_s] or pressed[pygame.K_DOWN]),
            "jump": bool(pressed[pygame.K_SPACE] or pressed[pygame.K_w] or pressed[pygame.K_UP]),
            "dash": bool(pressed[pygame.K_LSHIFT] or pressed[pygame.K_RSHIFT]),
            "air_sigil": bool(pressed[pygame.K_c]),
            "attack": bool(pressed[pygame.K_j]),
        }
        return keys_dict, just_pressed, cast_requested

    def step(
        self,
        dt: float,
        keys_dict: Optional[dict[str, bool]] = None,
        just_pressed: Optional[dict[str, bool]] = None,
        cast_requested: bool = False,
    ) -> None:
        """Advance one simulation tick (supports both interactive and headless testing)."""
        dt = min(0.05, max(0.0, dt))
        self.time_s += dt
        if self.mode != "playing":
            return

        if keys_dict is not None or just_pressed is not None:
            self.player.handle_input(keys_dict or {}, just_pressed or {})
        if cast_requested:
            self._buffered_cast = True

        eff_dt = self.camera.update(dt)
        self.quests.update(dt)
        self.world.update(dt)

        if eff_dt <= 0.0:
            return

        room = self.world.current_room

        # 1. Player update + movement animation VFX (footsteps, landing dust, jump/glide/wall sparks)
        prev_on_ground = self.player.on_ground
        prev_vy = self.player.vy
        prev_dashing = self.player.is_dashing
        player_hbs = self.player.update(eff_dt, room.solid_rects, room.oneway_rects)
        self.active_hitboxes.extend(player_hbs)

        # Takeoff, landing, dash, wall-slide, and glide tactile particles
        px, py_bot = float(self.player.rect.centerx), float(self.player.rect.bottom)
        if prev_on_ground and not self.player.on_ground and self.player.vy < -100.0:
            self.particles.emit(px, py_bot, 7, kind="ash", color=PALETTE["parchment"], speed_range=(35, 110), life_range=(0.2, 0.42), size_range=(2, 4))
        elif not prev_on_ground and self.player.on_ground and prev_vy > 120.0:
            self.particles.emit(px, py_bot, 10, kind="ash", color=PALETTE["ash_light"], speed_range=(40, 140), life_range=(0.22, 0.45), size_range=(2, 5))
        if self.player.is_dashing and not prev_dashing:
            self.particles.emit_glyph_ring(px, float(self.player.rect.centery), 26.0, PALETTE["glyph_silver"])
        if self.player.on_wall != 0 and not self.player.on_ground and self.player.vy > 20.0:
            if int(self.time_s * 30) % 3 == 0:
                wx = float(self.player.rect.right if self.player.on_wall > 0 else self.player.rect.left)
                self.particles.emit(wx, float(self.player.rect.centery), 2, kind="spark", color=PALETTE["parchment"], speed_range=(25, 70), life_range=(0.15, 0.3), size_range=(1, 3))
        elif self.player.is_gliding and int(self.time_s * 30) % 4 == 0:
            self.particles.emit(px - self.player.facing * 12, float(self.player.rect.centery), 1, kind="glyph", color=PALETTE["glyph_silver"], speed_range=(15, 45), life_range=(0.35, 0.65), size_range=(2, 4))
        elif self.player.on_ground and abs(self.player.vx) > 120.0:
            pose = self.renderer.last_pose
            if pose is not None and pose.footstep_triggered:
                self.particles.emit(px - self.player.facing * 8, py_bot, 4, kind="ash", color=PALETTE["stone_mid"], speed_range=(20, 65), life_range=(0.18, 0.36), size_range=(2, 4))

        # Handle side effects from melee attack (particles, gravity pull, Aether wave velocity)
        effects = getattr(self.player, "last_attack_effects", None) or {}
        weapon_particles = effects.pop("particles", None)
        if weapon_particles:
            self.particles.particles.extend(weapon_particles)
            if len(self.particles.particles) > ParticleSystem.MAX_PARTICLES:
                overflow = len(self.particles.particles) - ParticleSystem.MAX_PARTICLES
                del self.particles.particles[:overflow]

        wave_vel = effects.pop("wave_velocity", None)
        if wave_vel is not None and len(player_hbs) >= 2:
            self._hitbox_velocities[id(player_hbs[-1])] = (float(wave_vel[0]), float(wave_vel[1]))

        pull_center = effects.pop("pull_center", None)
        if pull_center is not None:
            cx, cy = pull_center
            pull_radius = float(effects.pop("pull_radius", 360.0))
            pull_strength = effects.pop("pull_strength", None)
            for enemy in room.enemies:
                if not enemy.dead:
                    enemy.apply_gravity_pull(
                        cx, cy, eff_dt * 8.0, radius=pull_radius, strength=pull_strength
                    )
            self.particles.emit_glyph_ring(cx, cy, 48.0, PALETTE["gravity_indigo"])

        # 2. Spell casting & updates
        if self._buffered_cast:
            self._buffered_cast = False
            aim_x = float(self.player.facing)
            aim_y = -0.25 if (keys_dict and keys_dict.get("up")) else 0.0
            res = self.spells.cast(self.player, aim_x, aim_y)
            if res.get("cast"):
                shake = float(res.get("screen_shake", 0.0))
                if shake > 0.0:
                    self.camera.add_shake(shake)
                self.active_hitboxes.extend(res.get("hitboxes", []))
                self.particles.emit_glyph_ring(
                    self.player.rect.centerx,
                    self.player.rect.centery,
                    34.0,
                    PALETTE["solar_gold"],
                )
            elif res.get("message"):
                self.quests.add_notification(res["message"], duration=1.8)

        spell_hbs = self.spells.update(eff_dt, self.player, room.solid_rects, room.enemies)
        self.active_hitboxes.extend(spell_hbs)

        # 3. Enemies update (including Burn DoT death detection)
        for enemy in room.enemies:
            was_alive = not enemy.dead
            if was_alive:
                enemy_hbs = enemy.update(eff_dt, self.player, room.solid_rects)
                self.active_hitboxes.extend(enemy_hbs)
                if enemy.dead:
                    self._on_enemy_killed(enemy)

        # 4. Hitbox collision resolution
        remaining_hbs: list[Hitbox] = []
        for hb in self.active_hitboxes:
            vel = self._hitbox_velocities.get(id(hb))
            if vel is not None:
                hb.rect.x += int(round(vel[0] * eff_dt))
                hb.rect.y += int(round(vel[1] * eff_dt))

            if hb.source == "player":
                for enemy in room.enemies:
                    if enemy.dead or enemy.id in hb.hit_ids:
                        continue
                    if hb.rect.colliderect(enemy.rect):
                        hb.hit_ids.add(enemy.id)
                        was_alive = not enemy.dead
                        hit = enemy.take_damage(
                            hb.damage, hb.knockback_x, hb.knockback_y, hb.enchantment
                        )
                        if hit:
                            self.camera.add_shake(5.5 if hb.damage >= 24 else 2.5)
                            if hb.damage >= 28:
                                self.camera.trigger_hitstop(0.035)
                            if hb.spell_id is None:
                                self.player.on_attack_hit(hb)
                            p_kind = "ember" if hb.enchantment == EnchantmentType.EMBER else "spark"
                            self.particles.emit(
                                enemy.rect.centerx,
                                enemy.rect.centery,
                                10,
                                kind=p_kind,
                            )
                            if was_alive and enemy.dead:
                                self._on_enemy_killed(enemy)
            elif hb.source == "enemy":
                if 0 not in hb.hit_ids and hb.rect.colliderect(self.player.rect):
                    hb.hit_ids.add(0)
                    if self.player.take_damage(hb.damage, hb.knockback_x, hb.knockback_y):
                        self.camera.add_shake(7.0)
                        self.particles.emit(
                            self.player.rect.centerx,
                            self.player.rect.centery,
                            12,
                            kind="abyss",
                        )

            hb.remaining -= eff_dt
            if hb.remaining > 0.0:
                remaining_hbs.append(hb)
            else:
                self._hitbox_velocities.pop(id(hb), None)
        self.active_hitboxes = remaining_hbs

        # Respawn player in Nave of Ash if HP reaches 0
        if self.player.hp <= 0.0:
            self.player.hp = self.player.max_hp
            self.player.mana = self.player.max_mana
            self.player.is_dashing = False
            self.player.dash_timer = 0.0
            self.player.is_gliding = False
            self.player.afterimages.clear()
            self.player.invuln_timer = 0.0
            sx, sy = self.world.get_room("nave_of_ash").spawn_point
            self._change_room_with_transition("nave_of_ash", sx, sy)
            self.quests.add_notification("Re-etched at the Nave of Ash", duration=3.0)
            return

        # 5. Tome & Quest Item collection
        for tome in self.world.collect_nearby_tomes(self.player.rect):
            self.particles.emit_glyph_ring(tome.x, tome.y, 44.0, PALETTE["solar_gold"])
            if tome.spell_id is not None:
                self.spells.unlock_spell(tome.spell_id)
                self.quests.add_notification(f"Tome Acquired: {tome.title}", duration=3.8)
                self.quests.record_event(
                    "tome_collected",
                    tome.id,
                    spell_system=self.spells,
                    weapon_system=self.player.weapon_system,
                )
            if tome.enchantment is not None:
                self.player.weapon_system.unlock_enchantment(tome.enchantment)
            if tome.quest_item is not None:
                self.quests.add_notification(f"Relic Recovered: {tome.title}", duration=3.8)
                self.quests.record_event(
                    "item_collected",
                    tome.quest_item,
                    spell_system=self.spells,
                    weapon_system=self.player.weapon_system,
                )

        # 6. Portal check
        portal = self.world.check_portals(self.player.rect)
        if portal is not None:
            self._change_room_with_transition(portal.target_room, portal.spawn_x, portal.spawn_y)
            room = self.world.current_room

        # 7. Particles & Camera
        self.particles.update(eff_dt)
        self.camera.follow(
            self.player.rect.centerx,
            self.player.rect.centery,
            eff_dt,
            room.bounds,
        )

    def _on_enemy_killed(self, enemy) -> None:
        self.particles.emit_glyph_ring(
            enemy.rect.centerx,
            enemy.rect.centery,
            46.0,
            PALETTE["abyss_crimson"] if enemy.is_boss else PALETTE["ash_light"],
        )
        self.quests.record_event(
            "enemy_killed",
            enemy.kind,
            spell_system=self.spells,
            weapon_system=self.player.weapon_system,
        )

    def render(self) -> None:
        """Draw full Gustave Doré scene, lighting, and engraved UI."""
        if self.mode == "title":
            self.ui.draw_title_screen(self.screen, self.time_s)
            self.renderer.draw_engraving_frame(self.screen)
            return

        room = self.world.current_room
        self.renderer.draw_parallax_bg(self.screen, self.camera, room.id, self.time_s)

        for rect, tile_kind in room.tile_visuals:
            self.renderer.draw_tile(self.screen, rect, tile_kind, self.camera)

        # Environmental Gothic props (background layer: alcoves, bookshelves, banners, candelabras, bells, iron gates)
        for prop in room.props:
            if prop.get("layer", "bg") == "bg":
                self.renderer.draw_map_prop(self.screen, prop, self.camera, self.time_s)

        # Pointed Gothic portal archways
        for portal in room.portals:
            self.renderer.draw_portal_arch(self.screen, portal, self.camera, self.time_s)

        for sigil in self.player.air_sigils:
            self.renderer.draw_air_sigil(self.screen, sigil, self.camera, self.time_s)

        for npc in room.npcs:
            self.renderer.draw_npc(self.screen, npc, self.camera, self.time_s)

        for tome in room.tomes:
            if not tome.collected:
                self.renderer.draw_tome(self.screen, tome, self.camera, self.time_s)

        for enemy in room.enemies:
            if not enemy.dead:
                self.renderer.draw_enemy(self.screen, enemy, self.camera, self.time_s)

        self.renderer.draw_mage(self.screen, self.player, self.camera, self.time_s)
        self.renderer.draw_spell_effects(self.screen, self.spells, self.camera, self.time_s)
        self.particles.draw(self.screen, self.camera)

        # Subtle diagonal Gustave Dore volumetric god-rays
        self.renderer.draw_atmosphere_overlay(self.screen, self.camera, room.id, self.time_s)

        # Dynamic Chiaroscuro Lighting
        lights: list[LightSource] = []
        lights.extend(room.lights)
        lights.extend(self.player.get_lights())
        lights.extend(self.spells.get_lights(self.player))
        self.renderer.apply_chiaroscuro(
            self.screen, lights, self.camera, ambient_darkness=room.ambient_darkness
        )
        self.renderer.draw_engraving_frame(self.screen)

        # UI Layer
        nearby_npc = self.world.find_nearby_npc(self.player.rect)
        nearby_portal_label = ""
        for p in room.portals:
            if self.player.rect.inflate(48, 48).colliderect(p.rect):
                nearby_portal_label = p.label
                break

        self.ui.draw_hud(
            self.screen,
            self.player,
            self.spells,
            self.quests,
            room,
            self.time_s,
            nearby_npc=nearby_npc,
            nearby_portal_label=nearby_portal_label,
        )

        if self.mode == "dialogue" and self.dialogue_npc is not None:
            self.ui.draw_dialogue(
                self.screen, self.dialogue_npc, self.dialogue_lines, self.dialogue_index
            )
        elif self.mode == "grimoire":
            self.ui.draw_grimoire_overlay(
                self.screen, self.player, self.spells, self.quests, self.world
            )
        elif self.mode == "paused":
            self.ui.draw_pause_overlay(self.screen)

    def run(self, headless_frames: int = 0, screenshot_path: Optional[str] = None) -> None:
        if headless_frames > 0:
            dt = 1.0 / FPS
            for i in range(headless_frames):
                # Subtle movement on first few frames so mage pose & particles show life
                keys = {"right": i < 12}
                just = {"air_sigil": i == 15}
                self.step(dt, keys_dict=keys, just_pressed=just)
                self.render()
            if screenshot_path:
                try:
                    os.makedirs(os.path.dirname(os.path.abspath(screenshot_path)), exist_ok=True)
                    pygame.image.save(self.screen, screenshot_path)
                except (OSError, pygame.error) as exc:
                    pygame.quit()
                    raise RuntimeError(f"Failed to save screenshot to {screenshot_path}: {exc}") from exc
            pygame.quit()
            return

        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            keys, just_pressed, cast_req = self.handle_events()
            self.step(dt, keys_dict=keys, just_pressed=just_pressed, cast_requested=cast_req)
            self.render()
            pygame.display.flip()
        pygame.quit()


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Grimoire Doré — Etchings of Sun & Abyss")
    parser.add_argument(
        "--mode",
        choices=("fps", "2d"),
        default="fps",
        help="Launch mode: 'fps' (3D Mage Arena FPS + character customization, default) or '2d' (Metroidvania).",
    )
    parser.add_argument(
        "--headless-frames",
        type=int,
        default=0,
        help="Run N frames headlessly with SDL_VIDEODRIVER=dummy and exit (0..10000).",
    )
    parser.add_argument(
        "--screenshot",
        type=str,
        default=None,
        help="Optional .png output path when running with --headless-frames.",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable developer showcase hotkey (F9).",
    )
    args = parser.parse_args(argv)
    if not (0 <= args.headless_frames <= 10000):
        parser.error("--headless-frames must be between 0 and 10000")
    if args.screenshot is not None and not args.screenshot.lower().endswith(".png"):
        parser.error("--screenshot path must end with .png")

    if args.mode == "fps":
        from src.fps.game import FPSGame

        fps_game = FPSGame(headless=args.headless_frames > 0, debug=args.debug)
        try:
            fps_game.run(
                headless_frames=args.headless_frames if args.headless_frames > 0 else None,
                screenshot_path=args.screenshot,
            )
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        return 0

    game = Game(headless=args.headless_frames > 0, debug=args.debug)
    try:
        game.run(headless_frames=args.headless_frames, screenshot_path=args.screenshot)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

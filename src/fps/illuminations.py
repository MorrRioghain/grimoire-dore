"""Shared first-person weapon art, spell glyphs and hit effects."""

import math
from functools import lru_cache
import pygame as pg
from src.fps.folio import SPELL_CATALOG, RELIC_TIERS, TIERS, PAGES
from src.fps.isaac_items import HEAVY

BOSSES = {
    1: ("VEIL MATRON", "Keeper of Echoes", "ink_wraith", (210, 127, 255)),
    4: ("SALTWING", "Herald of the Deep", "gargoyle", (103, 228, 255)),
    6: ("BRIAR MARSHAL", "Knight of the Thorn", "censer_knight", (161, 255, 112)),
}
BRASS = (227, 171, 79)
DARK = (33, 21, 30)


@lru_cache(64)
def blade(key, rank, dye):
    s = pg.Surface((210, 450), pg.SRCALPHA)
    heavy = key in HEAVY
    tip = 14 if heavy else 98
    radius = dict(iron=17, dusk=32, dawn=24, rime=13, viper=19, thorn=10)[key]
    col = TIERS[RELIC_TIERS[key]]

    def poly(color, *pts):
        pg.draw.polygon(s, color, pts)

    for side in (-1, 1):
        x = 105 + radius * side
        points = [(105, tip), (x, tip + 58), (x, 277), (105 + side * 9, 313), (105, 308)]
        if key == "viper":
            points[1:3] = [(83, 151), (x - 10, 193), (x + 16, 238), (x, 280)]
        elif key == "dusk":
            points[1:3] = [(x + side * 12, 52), (x, 187), (x + side * 9, 202), (x - 6 * side, 271)]
        poly((202, 220, 227) if side < 0 else (65, 75, 100), *points)
        pg.draw.lines(s, col, False, points, 3)
        if key in ("dawn", "rime"):
            for y in (189, 225, 261):
                poly(col, (x, y), (x + side * 13, y - 33), (x, y + 25))
        poly(DARK, (105, 314), (105 + side * 69, 286), (105 + side * 48, 322), (105, 340))
        pg.draw.lines(
            s, BRASS, False, [(105, 314), (105 + side * 69, 286), (105 + side * 48, 322), (105, 340)], 4
        )
    pg.draw.line(s, dye, (105, tip + 47), (105, 295), 3)
    for i in range(rank + 1):
        y = 276 - i * 26
        poly(col, (105, y - 10), (112, y), (105, y + 10), (98, y))
    pg.draw.rect(s, DARK, (93, 322, 24, 121))
    for y in range(334, 440, 11):
        pg.draw.line(s, BRASS, (93, y), (117, y - 7), 3)
    pg.draw.circle(s, BRASS, (105, 317), 20)
    pg.draw.circle(s, DARK, (105, 317), 16)
    poly(dye, (105, 302), (116, 317), (105, 332), (94, 317))
    # Gloved fingers close over the leather wrap.
    poly((49, 36, 42), (107, 374), (156, 366), (185, 450), (89, 450))
    for i in range(4):
        rect = pg.Rect(81 + i * 2, 351 + i * 17, 64 - i * 4, 19)
        pg.draw.rect(s, (60, 48, 57), rect, border_radius=7)
        pg.draw.rect(s, (159, 123, 85), rect, 2, border_radius=7)
    return s


def weapon(s, w, custom, t, bx, by, swing):
    i = w.slots[3]
    key = w.relics[i].id
    art = blade(key, w.ranks[i], custom.ink_color)
    angle = 16 + math.sin(t * 2) * 1.6 + swing * 58
    rot = pg.transform.rotozoom(art, angle, 1.0)
    grip = pg.Vector2(0, 155).rotate(-angle)
    center = pg.Vector2(1120 + bx - 244 * swing, 705 + by - 74 * swing) - grip
    s.blit(rot, rot.get_rect(center=center))


def glyph(s, x, y, r, a, col, n):
    def pt(j, scale=1):
        b = a + math.tau * j / n
        return x + r * scale * math.cos(b), y + r * scale * math.sin(b)

    pg.draw.circle(s, col, (x, y), int(r), 2)
    pg.draw.circle(s, col, (x, y), int(0.87 * r), 1)
    for j in range(n):
        pg.draw.lines(s, col, False, [pt(j), pt(j + 0.5, 0.47), pt(j + 1)], 2)
        pg.draw.line(s, col, pt(j + 0.5), pt(j + 0.5, 1.13), 2)
        pg.draw.circle(s, (255, 242, 192), pt(j), 2)


def effects(s, w, t, project):
    for e in w.enemies:
        if e.dead or not e.is_boss or w.layer_index not in BOSSES:
            continue
        name, _, _, col = BOSSES[w.layer_index]
        if e.boss_name != name or not w.clear_path(w.player_x, w.player_y, e.x, e.y):
            continue
        pt = project(e.x, e.y)
        if pt:
            r = min(125, 420 / max(1, math.dist((e.x, e.y), (w.player_x, w.player_y))))
            glyph(
                s,
                pt[0],
                pt[1] - r * 1.48,
                r * (1.1 if e.windup_timer else 0.65),
                t,
                col,
                5 + w.layer_index,
            )
    for ex in w.explosions[-18:]:
        pt = project(ex.x, ex.y)
        if not pt or not w.clear_path(w.player_x, w.player_y, ex.x, ex.y):
            continue
        x, y = pt
        u = 1 - ex.remaining / ex.max_life
        r = min(185, ex.radius * 360 / max(1, math.dist((ex.x, ex.y), (w.player_x, w.player_y))))
        for j in range(18):
            a = j * 2.39996
            d = (0.54 + 0.46 * math.sin(j * 17) ** 2) * r

            def at(f):
                return (x + math.cos(a) * d * f, y + math.sin(a) * d * f + r * 0.43 * f * f)

            pg.draw.line(s, ex.color, at(u**0.55), at(u**0.55 + 0.13 * (1 - u)), max(1, int(4 * (1 - u))))
            pg.draw.circle(s, (255, 226, 162), at(u**0.55), max(1, int(3 * (1 - u))))
    if w.cast_anim_timer:
        p = 1 - w.cast_anim_timer / 0.26
        page = w.last_cast
        color = SPELL_CATALOG[page].accent_color
        x, y = 270 + 170 * p, 463 - 92 * p
        glyph(s, x, y, 36 + p * 62, t * 3, color, 4 + list(PAGES).index(page) % 6)
        for j in range(12):
            a = j * 2.4 + t
            pg.draw.circle(
                s, color, (x + math.sin(a) * (50 + p * 92), y + math.cos(a) * (50 + p * 92)), 3
            )
    if w.stasis:
        # A stopped dial loses tick marks as the time lock runs out.
        for j in range(math.ceil(w.stasis * 20)):
            a = math.tau * j / 60 - math.pi / 2
            lengths = (110, 128) if j % 5 == 0 else (115, 120)
            start, end = [(640 + math.cos(a) * r, 360 + math.sin(a) * r) for r in lengths]
            pg.draw.line(s, (201, 174, 255), start, end, 2)
    if w.oath:
        for j in range(8):
            a = j * math.pi / 4 + t
            glyph(s, 640 + 75 * math.cos(a), 360 + 75 * math.sin(a), 8, t, (255, 147, 61), 3)
    if w.active_halo_timer:
        for side in (-1, 1):
            for i in range(7):
                x = 32 + 15 * math.sin(i + t * 3)
                glyph(s, x if side < 0 else 1280 - x, 104 + i * 86, 20, t, (92, 204, 236), 6)


def focus(s, w, sprites, x, y, t):
    """Mount the off-hand focus in a brass setting on the grimoire."""
    i = w.slots[4]
    if i is None:
        return
    key = w.relics[i].id
    color = TIERS[RELIC_TIERS[key]]
    pg.draw.circle(s, DARK, (x, y), 29)
    pg.draw.circle(s, BRASS, (x, y), 29, 2)
    pg.draw.circle(s, color, (x, y), 25, 1)
    if key in sprites:
        icon = pg.transform.smoothscale(sprites[key], (44, 44))
        s.blit(icon, icon.get_rect(center=(x, y)))
    elif key == "mirror":
        pg.draw.ellipse(s, (182, 146, 234), (x - 12, y - 19, 24, 38))
        pg.draw.ellipse(s, (233, 238, 255), (x - 10, y - 12, 8, 16))
    else:
        pg.draw.polygon(s, color, [(x, y - 20), (x + 14, y), (x, y + 19), (x - 14, y)], 3)
        pg.draw.circle(s, (254, 181, 79), (x, y), int(6 + 2 * math.sin(10 * t)))
    for j in range(w.ranks[i]):
        a = t + j * math.tau / 3
        pg.draw.circle(s, color, (x + 34 * math.cos(a), y + 34 * math.sin(a)), 4)

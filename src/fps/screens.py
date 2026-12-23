"""Title, campaign chart and field inventory. Game time pauses on all three."""

import math
from functools import lru_cache
import pygame as pg
from src.fps import checkpoint
from src.fps.equipment import SLOTS, PRICES
from src.fps.folio import TIERS, RELIC_TIERS

GOLD = (237, 185, 97)
PAPER = (244, 224, 188)
MUTED = (171, 157, 152)
INK = (19, 16, 25)
TEAL = (116, 221, 203)
NAMES = (
    "Nave of Ash",
    "Sunken Scriptorium",
    "Belfry of Eclipses",
    "Abyssal Ossuary",
    "Tideglass Causeway",
    "Furnace of Saints",
    "Thornbound Archive",
    "Court of the Last Star",
)
BOSSES = (
    "Eclipse Warden",
    "Hollow Engraver + Veil Matron",
    "Arch-Censer Inquisitor",
    "Eclipse Sovereign + Abyssal Engraver",
    "Tidekeeper + Saltwing",
    "Ashen Provost",
    "Thorn Scribe + Briar Marshal",
    "Last Star + Abyssal Engraver",
)
MARKS = ((165, 235), (480, 176), (794, 225), (1110, 175), (1090, 397), (773, 362), (471, 417), (160, 363))
OPTIONS = ("New campaign", "Continue", "Campaign map", "Quit")
MENU = [pg.Rect(100, 318 + i * 68, 375, 55) for i in range(4)]
ROWS = [pg.Rect(86, 154 + 84 * i, 472, 74) for i in range(5)]
ACTIONS = [pg.Rect(623 + i * 189, 458, 176, 54) for i in range(3)]


@lru_cache(None)
def font(size):
    return pg.font.SysFont("georgia,dejavuserif", size, bold=True)


def label(s, msg, x, y, size=18, color=PAPER, center=False, width=1100):
    a = font(size).render(str(msg), True, color)
    if a.get_width() > width:
        a = pg.transform.smoothscale(a, (width, a.get_height()))
    s.blit(a, a.get_rect(center=(x, y)) if center else a.get_rect(midleft=(x, y)))


def panel(s, r, active=False):
    pg.draw.rect(s, (56, 35, 34) if active else INK, r, border_radius=4)
    pg.draw.rect(s, GOLD if active else (95, 72, 57), r, 2 if active else 1, border_radius=4)


def background(g):
    if not hasattr(g, "plate"):
        g.plate = pg.Surface((1280, 720))
        p = g.atlas.get_zone_plate("nave_of_ash")
        if p:
            g.plate.blit(pg.transform.smoothscale(p, (1280, 720)), (0, 0))
        g.plate.fill((88, 73, 95), special_flags=pg.BLEND_RGB_MULT)
    g.screen.blit(g.plate, (0, 0))
    for i in range(65):
        x = (i * 367 + 18 * math.sin(i + g.time_s)) % 1280
        y = (i * 149 - g.time_s * (9 + i % 17)) % 720
        pg.draw.circle(g.screen, (159, 111, 61), (x, y), 1 + i % 2)
    pg.draw.rect(g.screen, (136, 98, 59), (24, 24, 1232, 672), 1)


def wheel(s, x, y, r, t, color):
    for d in (r, r - 7, r * 0.67):
        pg.draw.circle(s, color, (x, y), int(d), 1)
    for i in range(12):
        a = i * math.pi / 6 + t

        def point(angle, d):
            return x + d * math.cos(angle), y + d * math.sin(angle)

        pg.draw.lines(
            s, color, True, [point(a, r), point(a + 0.61, r * 0.63), point(a - 0.61, r * 0.63)], 1
        )
        pg.draw.circle(s, color, point(a, r), 3)


def render(g):
    s, w = g.screen, g.world
    background(g)
    if g.mode == "title":
        wheel(s, 901, 345, 254, g.time_s * 0.06, GOLD)
        spr = g.custom.preview(g.atlas)
        if spr:
            spr = pg.transform.rotozoom(spr, 0, 440 / spr.get_height())
            s.blit(spr, spr.get_rect(center=(901, 355 + 6 * math.sin(g.time_s))))
        label(s, "T H E   E I G H T   G A T E S", 100, 123, 17, GOLD)
        label(s, "Grimoire", 95, 186, 72)
        label(s, "Doré", 95, 259, 72, GOLD)
        for i, r in enumerate(MENU):
            panel(s, r, i == g.cursor)
            disabled = i == 1 and not checkpoint.SAVE.exists()
            label(s, OPTIONS[i], r.x + 26, r.centery, 21, MUTED if disabled else PAPER)
            if i == g.cursor:
                label(s, "◆", r.right - 40, r.centery, 18, GOLD)
        label(s, g.notice or "↑ ↓   Choose      Enter   Select", 100, 633, 16, GOLD)
        return
    if g.mode == "chart":
        label(s, "The Eight Gates", 72, 78, 36)
        label(s, "ACT I     /     THE DESCENT", 1192 - 305, 79, 16, GOLD)
        stage = getattr(g, "chart_stage", 0) if g.previous == "title" else w.layer_index
        for i, ((x, y), (u, v)) in enumerate(zip(MARKS, MARKS[1:])):
            pg.draw.line(s, GOLD if i < stage else MUTED, (x, y), (u, v), 2)
            a, b = (x + u) // 2, (y + v) // 2
            pg.draw.polygon(s, GOLD, [(a - 7, b + 6), (a, b - 10), (a + 7, b + 6)])
        for i, (x, y) in enumerate(MARKS):
            col = TEAL if i < stage or w.completed else GOLD if i == stage else MUTED
            if i == g.cursor:
                wheel(s, x, y, 49, g.time_s * 0.22, col)
            pg.draw.circle(s, INK, (x, y), 30)
            pg.draw.circle(s, col, (x, y), 30, 2)
            label(s, i + 1, x, y, 21, col, True)
            label(s, NAMES[i], x, y + 65, 16, col, True, 262)
        label(s, "ACT II     /     THE LAST STAR", 70, 520, 15, GOLD)
        panel(s, pg.Rect(69, 545, 1140, 92))
        i = g.cursor
        label(s, f"{i+1}   /   {NAMES[i]}", 92, 572, 21)
        label(s, BOSSES[i], 92, 609, 17, GOLD)
        state = (
            "Cleared"
            if i < stage or w.completed or (i == stage and w.in_camp)
            else "Current" if i == stage else "Ahead"
        )
        label(s, state, 1050, 590, 20, TEAL)
        label(s, "← →   Inspect gate       ▲   Merchant camp       Esc   Back", 640, 665, 15, PAPER, True)
        return
    label(s, "Equipment", 85, 84, 38)
    label(s, f"{w.gold} gold     /     {len(w.worn)} of 5 equipped", 796, 88, 19, GOLD)
    for j, r in enumerate(ROWS):
        panel(s, r, j == g.cursor)
        idx = w.slots[j]
        label(s, ("Amulet", "Ring I", "Ring II", "Weapon", "Off hand")[j], r.x + 18, r.centery, 16, GOLD)
        text = "Empty" if idx is None else f"{w.relics[idx].name}  +{w.ranks[idx]}"
        label(s, text, r.x + 146, r.centery, 18, PAPER, False, 305)
    panel(s, pg.Rect(597, 154, 599, 409))
    i = g.choice
    choices = w.choices(g.cursor)
    label(
        s,
        f"PACK    /    {SLOTS[g.cursor].upper()}    /    {choices.index(i)+1 if i is not None else 0} OF {len(choices)}",
        630,
        193,
        15,
        GOLD,
    )
    if i is not None:
        item = w.relics[i]
        tier = RELIC_TIERS[item.id]
        label(s, f"{item.name}  +{w.ranks[i]}", 630, 255, 26, TIERS[tier], False, 525)
        label(s, tier + ("    /    Equipped" if i in w.slots else "    /    Stored"), 630, 300, 17)
        label(s, item.tagline, 630, 347, 18, PAPER, False, 520)
        boost = "12% damage" if g.cursor in (0, 3) else "8% cast rate"
        cost = "Max rank" if w.ranks[i] == 3 else f"+{boost} for {PRICES[w.ranks[i]]} gold"
        label(s, cost, 630, 402, 17, TEAL)
    else:
        label(s, "No spare gear for this slot", 630, 275, 22)
    for r, title in zip(ACTIONS, ("← Previous", "Equip   Enter", "Next →")):
        panel(s, r)
        label(s, title, *r.center, 16, GOLD, True)
    label(
        s,
        g.notice
        or f"Damage x{w.synergy.damage_mult:.2f}     Cast rate x{w.synergy.fire_rate_mult:.2f}     Shots {w.synergy.shot_count}",
        85,
        607,
        18,
        TEAL,
    )
    label(
        s,
        "↑ ↓   Slot      ← →   Browse      Enter   Equip      X   Remove      U   Upgrade worn gear at camp      Esc   Back",
        640,
        661,
        15,
        PAPER,
        True,
    )


def select(g, slot):
    g.cursor = slot
    options = g.world.choices(slot)
    g.choice = g.world.slots[slot]
    if g.choice is None and options:
        g.choice = options[0]
    g.notice = ""


def handle(g, event):
    w = g.world
    key = event.key if event.type == pg.KEYDOWN else None
    click = event.pos if event.type == pg.MOUSEBUTTONDOWN and event.button == 1 else None
    if (
        key == pg.K_ESCAPE
        or (g.mode == "gear" and key == pg.K_i)
        or (g.mode == "chart" and key == pg.K_m)
    ):
        if g.mode != "title":
            g.mode = g.previous
            g.cursor = 0
            g.notice = ""
            g._set_mouse_capture(g.mode == "playing")
        return
    delta = int(key in (pg.K_DOWN, pg.K_s)) - int(key in (pg.K_UP, pg.K_w))
    side = int(key in (pg.K_RIGHT, pg.K_d)) - int(key in (pg.K_LEFT, pg.K_a))
    if g.mode == "chart":
        g.cursor = (g.cursor + delta + side) % 8
        for i, p in enumerate(MARKS):
            if click and math.dist(p, click) < 52:
                g.cursor = i
    elif g.mode == "title":
        g.cursor = (g.cursor + delta) % 4
        for j, r in enumerate(MENU):
            if click and r.collidepoint(click):
                g.cursor, key = j, pg.K_RETURN
        if key != pg.K_RETURN:
            return
        if g.cursor == 0:
            g.new_run()
        elif g.cursor == 1:
            if not g.resume_run():
                g.notice = "No readable checkpoint yet"
        elif g.cursor == 2:
            try:
                g.chart_stage = checkpoint.resume().layer_index
            except (OSError, ValueError, TypeError, KeyError, IndexError):
                g.chart_stage = 0
            g.previous, g.mode, g.cursor = "title", "chart", g.chart_stage
        else:
            g.running = False
    else:
        if delta:
            select(g, (g.cursor + delta) % 5)
        for j, r in enumerate(ROWS):
            if click and r.collidepoint(click):
                select(g, j)
        for j, r in enumerate(ACTIONS):
            if click and r.collidepoint(click):
                side = j - 1
                if j == 1:
                    key = pg.K_RETURN
        choices = w.choices(g.cursor)
        if side and choices:
            g.choice = choices[(choices.index(g.choice) + side) % len(choices)]
            g.notice = ""
        if key == pg.K_RETURN and g.choice is not None:
            w.equip(g.cursor, g.choice)
            g.notice = "Equipped " + w.relics[g.choice].name
        if key == pg.K_x:
            g.notice = "Removed" if w.equip(g.cursor, None) else "Keep one weapon equipped"
        if key == pg.K_u:
            if not w.in_camp:
                g.notice = "Visit the Lantern Market to upgrade"
            elif g.choice is None or g.choice != w.slots[g.cursor]:
                g.notice = "Equip this item first"
            else:
                g.notice = "Upgraded" if w.upgrade(g.cursor) else "Max rank or insufficient gold"

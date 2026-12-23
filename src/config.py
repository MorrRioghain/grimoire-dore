"""Shared configuration, physics constants, and Gustave Dore chiaroscuro palette."""

SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
TITLE = "Grimoire Doré — Etchings of Sun & Abyss"

TILE_SIZE = 48

# Gustave Dore Woodcut / Engraving Chiaroscuro Palette
PALETTE = {
    "ink_void": (10, 9, 12),
    "ink_deep": (22, 19, 24),
    "charcoal": (42, 38, 44),
    "slate_etch": (74, 68, 72),
    "stone_mid": (118, 110, 106),
    "ash_light": (166, 156, 144),
    "parchment": (216, 205, 184),
    "vellum": (242, 234, 216),
    # Selective arcane highlights
    "solar_gold": (236, 172, 58),
    "solar_white": (255, 242, 198),
    "abyss_crimson": (156, 36, 56),
    "abyss_violet": (96, 48, 108),
    "glyph_silver": (172, 204, 214),
    "ember_orange": (224, 104, 42),
    "gravity_indigo": (82, 76, 154),
}

# Physics & Mobility (Witch Hat Atelier inspired agile mage)
GRAVITY = 1580.0
MAX_FALL_SPEED = 780.0
GLIDE_FALL_SPEED = 145.0
PLAYER_RUN_SPEED = 320.0
PLAYER_ACCEL = 2400.0
PLAYER_FRICTION = 2100.0
JUMP_VELOCITY = -610.0
WALL_SLIDE_SPEED = 150.0
WALL_JUMP_VX = 360.0
WALL_JUMP_VY = -570.0
DASH_SPEED = 740.0
DASH_DURATION = 0.16
DASH_COOLDOWN = 0.42
COYOTE_TIME = 0.11
JUMP_BUFFER_TIME = 0.12
AIR_SIGIL_DURATION = 3.2
AIR_SIGIL_COOLDOWN = 1.4
AIR_SIGIL_MANA = 12.0

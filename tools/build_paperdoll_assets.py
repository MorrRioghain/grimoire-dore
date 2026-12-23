"""Generate layered Gustave Dore paper-doll character assets & engraved spell VFX sprites.

Canvas for all paper-doll pieces: 320x440 RGBA (aligned to exact shared anatomical anchors):
- Head center: (160, 102), radius ~26
- Neck: y=126..140
- Shoulders: y=144, x=116..204
- Torso: y=144..248, waist x=134..186
- Pelvis/hips: y=248..276
- Arms: left (116,150)->(96,216)->(90,268), right (204,150)->(224,216)->(232,268)
- Legs: left (142,272)->(136,348)->(130,418), right (178,272)->(184,348)->(190,418)
"""

from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASSETS_DIR = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets")
DOLL_DIR = ASSETS_DIR / "doll"
VFX_DIR = ASSETS_DIR / "vfx"

W, H = 320, 440

# Gustave Dore Engraving Palette
INK = (12, 10, 14, 255)
INK_MID = (32, 28, 34, 255)
CHARCOAL = (54, 49, 54, 255)
STONE = (104, 96, 90, 255)
SKIN_LIGHT = (218, 206, 188, 255)
SKIN_MID = (174, 162, 146, 255)
SKIN_SHADE = (118, 108, 98, 255)
PARCHMENT = (224, 212, 190, 255)
IRON_HI = (168, 162, 156, 255)
IRON_MID = (92, 88, 86, 255)
IRON_DARK = (42, 40, 44, 255)
BRASS = (196, 154, 78, 255)
GOLD_HI = (244, 208, 122, 255)
CRIMSON = (128, 30, 42, 255)
CRIMSON_DARK = (68, 18, 26, 255)
SOOT = (28, 25, 30, 255)


def apply_dore_engraving(img: Image.Image, hatch_spacing: int = 4, cross: bool = True, rim_shade: bool = True) -> Image.Image:
    """Apply authentic 19th-century woodcut crosshatching & directional chiaroscuro to opaque pixels."""
    arr = np.array(img, dtype=np.float32)
    h, w, _ = arr.shape
    alpha = arr[:, :, 3]
    opaque = alpha > 24

    yy, xx = np.mgrid[0:h, 0:w]
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    # Directional chiaroscuro shading (light from upper-left, deeper shadow toward right)
    if rim_shade:
        light_grad = np.clip(1.08 - ((xx - w * 0.35) / (w * 0.95)) * 0.36, 0.68, 1.12)
        for c in range(3):
            arr[:, :, c] = np.where(opaque, np.clip(arr[:, :, c] * light_grad, 0, 255), arr[:, :, c])

    # Primary diagonal burin hatching in midtones & shadows
    diag1 = ((xx + yy) % hatch_spacing == 0) & opaque & (lum < 195)
    for c in range(3):
        arr[:, :, c] = np.where(diag1, arr[:, :, c] * 0.52, arr[:, :, c])

    # Secondary crosshatching in deep shadows
    if cross:
        diag2 = ((xx - yy) % (hatch_spacing + 1) == 0) & opaque & (lum < 120)
        for c in range(3):
            arr[:, :, c] = np.where(diag2, arr[:, :, c] * 0.45, arr[:, :, c])

    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA")


def _capsule(draw: ImageDraw.ImageDraw, p0: tuple[int, int], p1: tuple[int, int], r0: int, r1: int, fill, outline=INK) -> None:
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / dist, dx / dist
    poly = [
        (x0 + nx * r0, y0 + ny * r0),
        (x1 + nx * r1, y1 + ny * r1),
        (x1 - nx * r1, y1 - ny * r1),
        (x0 - nx * r0, y0 - ny * r0),
    ]
    draw.polygon(poly, fill=fill)
    draw.ellipse([x0 - r0, y0 - r0, x0 + r0, y0 + r0], fill=fill)
    draw.ellipse([x1 - r1, y1 - r1, x1 + r1, y1 + r1], fill=fill)
    draw.line([poly[0], poly[1]], fill=outline, width=2)
    draw.line([poly[2], poly[3]], fill=outline, width=2)


def build_base_body() -> None:
    """Layer 0: Undressed bare anatomical engraved mannequin template (no clothes/armor/hat)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Legs (bare anatomical thighs, calves, feet)
    _capsule(d, (143, 266), (138, 344), 15, 11, SKIN_MID)
    _capsule(d, (138, 344), (132, 408), 11, 8, SKIN_MID)
    d.polygon([(122, 406), (144, 406), (146, 422), (114, 422)], fill=SKIN_SHADE, outline=INK, width=2)

    _capsule(d, (177, 266), (182, 344), 15, 11, SKIN_MID)
    _capsule(d, (182, 344), (188, 408), 11, 8, SKIN_MID)
    d.polygon([(176, 406), (198, 406), (206, 422), (174, 422)], fill=SKIN_SHADE, outline=INK, width=2)

    # Arms (bare shoulders, biceps, forearms, hands)
    _capsule(d, (122, 152), (102, 212), 12, 9, SKIN_LIGHT)
    _capsule(d, (102, 212), (94, 268), 9, 7, SKIN_MID)
    d.ellipse([85, 264, 102, 284], fill=SKIN_LIGHT, outline=INK, width=2)

    _capsule(d, (198, 152), (218, 212), 12, 9, SKIN_MID)
    _capsule(d, (218, 212), (226, 268), 9, 7, SKIN_SHADE)
    d.ellipse([218, 264, 235, 284], fill=SKIN_MID, outline=INK, width=2)

    # Torso (anatomical ribcage, sternum, waist, pelvis)
    torso = [
        (124, 146), (144, 138), (176, 138), (196, 146),
        (192, 198), (182, 234), (190, 268), (160, 282),
        (130, 268), (138, 234), (128, 198),
    ]
    d.polygon(torso, fill=SKIN_LIGHT, outline=INK)
    d.line(torso + [torso[0]], fill=INK, width=2)
    # Anatomical engraved musculature lines (clavicle, ribs, sternum, knees)
    d.line([(134, 154), (160, 160), (186, 154)], fill=SKIN_SHADE, width=2)
    d.line([(160, 160), (160, 232)], fill=SKIN_SHADE, width=1)
    d.arc([136, 164, 160, 190], 10, 170, fill=SKIN_SHADE, width=2)
    d.arc([160, 164, 184, 190], 10, 170, fill=SKIN_SHADE, width=2)
    for ry in (198, 210, 222):
        d.line([(142, ry), (154, ry + 3)], fill=SKIN_SHADE, width=1)
        d.line([(178, ry), (166, ry + 3)], fill=SKIN_SHADE, width=1)
    # Modest linen loincloth wrap so the bare template reads as a classic Renaissance anatomical figure
    d.polygon([(130, 250), (190, 250), (186, 276), (160, 286), (134, 276)], fill=(142, 132, 118, 255), outline=INK)
    d.line([(130, 250), (190, 250)], fill=INK, width=2)

    # Neck & Bare Head (pale engraved figure with hollow shadowed brow)
    d.rectangle([150, 122, 170, 144], fill=SKIN_MID, outline=INK, width=2)
    d.ellipse([136, 72, 184, 128], fill=SKIN_LIGHT, outline=INK, width=2)
    # Subtle classical nose/brow/cheekbone etching
    d.arc([142, 88, 158, 100], 190, 350, fill=INK, width=2)
    d.arc([162, 88, 178, 100], 190, 350, fill=INK, width=2)
    d.ellipse([146, 95, 154, 100], fill=INK)
    d.ellipse([166, 95, 174, 100], fill=INK)
    d.line([(160, 96), (158, 108), (162, 108)], fill=SKIN_SHADE, width=1)
    d.line([(152, 116), (168, 116)], fill=SKIN_SHADE, width=1)

    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "base_body.png")


def build_robes() -> None:
    """Layer 1: Independent Robes / Vestments fitted to the base body."""
    # 1. Tattered Pilgrim Cassock
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Sleeves
    _capsule(d, (122, 150), (96, 248), 18, 15, CHARCOAL)
    _capsule(d, (198, 150), (224, 248), 18, 15, CHARCOAL)
    # Long frayed cassock body
    body = [
        (124, 142), (196, 142), (198, 236), (218, 396),
        (196, 384), (182, 404), (162, 388), (144, 406), (124, 386), (104, 398),
        (122, 236),
    ]
    d.polygon(body, fill=(68, 62, 58, 255), outline=INK)
    d.line(body + [body[0]], fill=INK, width=2)
    # Rope cincture belt & hanging parchment scripture strip
    d.rectangle([124, 224, 196, 234], fill=PARCHMENT, outline=INK, width=2)
    d.polygon([(152, 234), (168, 234), (172, 344), (160, 334), (148, 348)], fill=PARCHMENT, outline=INK)
    for gy in range(246, 326, 12):
        d.line([(154, gy), (166, gy)], fill=INK_MID, width=1)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "robe_pilgrim_cassock.png")

    # 2. Inquisitor Trench-Coat Vestments
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _capsule(d, (120, 148), (94, 252), 19, 14, SOOT)
    _capsule(d, (200, 148), (226, 252), 19, 14, SOOT)
    coat = [
        (118, 140), (202, 140), (196, 236), (226, 386),
        (174, 382), (164, 268), (156, 268), (146, 382), (94, 386),
        (124, 236),
    ]
    d.polygon(coat, fill=(42, 38, 44, 255), outline=INK)
    d.line(coat + [coat[0]], fill=INK, width=2)
    # Layered shoulder capelet & cross-straps
    capelet = [(110, 144), (210, 144), (224, 188), (192, 198), (160, 186), (128, 198), (96, 188)]
    d.polygon(capelet, fill=(58, 52, 56, 255), outline=INK)
    d.line([(126, 150), (190, 230)], fill=BRASS, width=5)
    d.line([(194, 150), (130, 230)], fill=BRASS, width=5)
    d.rectangle([122, 224, 198, 236], fill=INK_MID, outline=BRASS, width=2)
    d.rectangle([152, 222, 168, 238], fill=GOLD_HI, outline=INK, width=2)
    # Tall buckled trench boots
    d.polygon([(124, 344), (150, 344), (148, 422), (112, 422)], fill=SOOT, outline=INK)
    d.polygon([(170, 344), (196, 344), (208, 422), (172, 422)], fill=SOOT, outline=INK)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "robe_inquisitor_trench.png")

    # 3. Blood Ossuary Shroud
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _capsule(d, (122, 150), (96, 250), 17, 15, CRIMSON_DARK)
    _capsule(d, (198, 150), (224, 250), 17, 15, CRIMSON_DARK)
    shroud = [
        (120, 140), (200, 140), (206, 240), (220, 402),
        (194, 386), (174, 410), (160, 390), (144, 412), (124, 386), (100, 404),
        (114, 240),
    ]
    d.polygon(shroud, fill=CRIMSON, outline=INK)
    d.line(shroud + [shroud[0]], fill=INK, width=2)
    # Bone-white liturgical cross stole
    d.rectangle([152, 144, 168, 376], fill=PARCHMENT, outline=INK, width=2)
    d.rectangle([126, 178, 194, 192], fill=PARCHMENT, outline=INK, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "robe_ossuary_shroud.png")

    # 4. Gilded Solar Anchorite Mantle
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _capsule(d, (122, 150), (94, 248), 18, 16, PARCHMENT)
    _capsule(d, (198, 150), (226, 248), 18, 16, PARCHMENT)
    mantle = [(122, 140), (198, 140), (204, 242), (218, 402), (102, 402), (116, 242)]
    d.polygon(mantle, fill=(198, 184, 152, 255), outline=INK)
    d.line(mantle + [mantle[0]], fill=INK, width=2)
    # Ornate gold solar chasuble trim
    d.polygon([(136, 142), (184, 142), (192, 398), (128, 398)], fill=(122, 92, 42, 255), outline=GOLD_HI)
    d.ellipse([142, 178, 178, 214], fill=GOLD_HI, outline=INK, width=2)
    d.ellipse([150, 186, 170, 206], fill=INK_MID, outline=GOLD_HI, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "robe_anchorite_mantle.png")


def build_armor() -> None:
    """Layer 2: Trench Crusade Iron Armor pieces (stack on bare body OR robes!)."""
    # 1. Barbed-Wire Trench Pauldrons & Vambraces
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for side in (-1, 1):
        cx = 160 + side * 46
        # Layered gothic iron pauldrons
        d.ellipse([cx - 26, 134, cx + 26, 176], fill=IRON_MID, outline=INK, width=2)
        d.arc([cx - 22, 138, cx + 22, 172], 180, 360, fill=IRON_HI, width=2)
        d.ellipse([cx - 22, 156, cx + 22, 188], fill=IRON_DARK, outline=INK, width=2)
        # Barbed wire wraps & spikes
        for wy in (148, 160):
            d.line([(cx - 24, wy), (cx + 24, wy + 6)], fill=INK, width=3)
            for bx in range(cx - 18, cx + 20, 10):
                d.line([(bx - 4, wy - 4), (bx + 4, wy + 8)], fill=IRON_HI, width=1)
        # Iron gauntlets
        gx = 96 if side < 0 else 224
        d.rectangle([gx - 11, 232, gx + 11, 274], fill=IRON_MID, outline=INK, width=2)
        d.line([(gx - 9, 244), (gx + 9, 244)], fill=IRON_HI, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "armor_barbed_pauldrons.png")

    # 2. Gothic Ribbed Cathedral Plate Cuirass + Greaves
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cuirass = [(124, 144), (196, 144), (190, 224), (160, 244), (130, 224)]
    d.polygon(cuirass, fill=IRON_MID, outline=INK)
    d.line(cuirass + [cuirass[0]], fill=INK, width=2)
    # Fluted gothic ribs & central ridge
    d.line([(160, 146), (160, 240)], fill=IRON_HI, width=3)
    for ry in (166, 186, 206):
        d.line([(134, ry), (160, ry + 10), (186, ry)], fill=IRON_HI, width=2)
    # Pauldrons
    for side in (-1, 1):
        cx = 160 + side * 44
        d.polygon([(cx - 22, 142), (cx + 22, 142), (cx + side * 26, 178), (cx - side * 16, 172)], fill=IRON_DARK, outline=INK)
        d.line([(cx - 18, 148), (cx + 18, 148)], fill=IRON_HI, width=2)
    # Armored greaves & knee-cops
    for lx in (136, 184):
        d.polygon([(lx - 13, 336), (lx + 13, 336), (lx + 10, 412), (lx - 10, 412)], fill=IRON_MID, outline=INK)
        d.ellipse([lx - 13, 328, lx + 13, 352], fill=IRON_HI, outline=INK, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "armor_ribbed_cuirass.png")

    # 3. Reliquary Cage Harness & Swinging Censer
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Iron penitent harness & spiked gorget
    d.polygon([(130, 134), (190, 134), (202, 158), (160, 170), (118, 158)], fill=IRON_DARK, outline=INK)
    for sx in range(126, 198, 12):
        d.polygon([(sx - 3, 136), (sx + 3, 136), (sx, 122)], fill=IRON_HI, outline=INK)
    # Diagonal heavy iron chains
    for step in range(0, 88, 10):
        d.ellipse([124 + step - 4, 158 + step - 4, 124 + step + 5, 158 + step + 5], outline=IRON_HI, width=2)
        d.ellipse([196 - step - 4, 158 + step - 4, 196 - step + 5, 158 + step + 5], outline=IRON_HI, width=2)
    # Hanging brass censer at hip
    d.line([(122, 232), (108, 304)], fill=IRON_HI, width=2)
    d.ellipse([96, 300, 122, 326], fill=BRASS, outline=INK, width=2)
    d.line([(100, 312), (118, 312)], fill=GOLD_HI, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "armor_reliquary_harness.png")


def build_hats() -> None:
    """Layer 3: Headgear (Witch Hat Atelier & Trench Crusade helms)."""
    # 1. Iron-Rimmed Witch-Mitre Brim
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Shadowed face veil beneath brim
    d.ellipse([136, 78, 184, 130], fill=INK, outline=INK_MID, width=2)
    # Wide bent brim
    d.ellipse([96, 76, 224, 106], fill=SOOT, outline=INK, width=2)
    d.arc([100, 80, 220, 102], 0, 180, fill=PARCHMENT, width=2)
    # Towering pointed spire crown with iron band & buckle
    crown = [(126, 88), (194, 88), (180, 44), (144, 12), (138, 42)]
    d.polygon(crown, fill=(44, 40, 46, 255), outline=INK)
    d.line(crown + [crown[0]], fill=PARCHMENT, width=2)
    d.rectangle([130, 74, 190, 86], fill=IRON_MID, outline=INK, width=2)
    d.rectangle([152, 71, 168, 89], fill=GOLD_HI, outline=INK, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "hat_witch_mitre.png")

    # 2. Towering Trench Capirote Iron Helm
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    helm = [(130, 128), (190, 128), (188, 92), (160, 8), (132, 92)]
    d.polygon(helm, fill=IRON_MID, outline=INK)
    d.line(helm + [helm[0]], fill=INK, width=2)
    d.line([(160, 12), (160, 126)], fill=IRON_HI, width=2)
    # Narrow cruciform eye-slit
    d.rectangle([140, 96, 180, 102], fill=INK)
    d.rectangle([157, 86, 163, 114], fill=INK)
    # Rivets
    for rx in (138, 148, 172, 182):
        d.ellipse([rx - 2, 118, rx + 2, 122], fill=IRON_HI)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "hat_iron_capirote.png")

    # 3. Crown of Iron Nails over Hollow Cowl
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cowl = [(126, 134), (194, 134), (192, 86), (160, 62), (128, 86)]
    d.polygon(cowl, fill=SOOT, outline=INK)
    d.ellipse([140, 84, 180, 126], fill=INK)
    # Spiked iron crown
    d.rectangle([130, 66, 190, 80], fill=IRON_MID, outline=INK, width=2)
    for sx in (134, 146, 160, 174, 186):
        h_spike = 36 if sx == 160 else 26
        d.polygon([(sx - 4, 68), (sx + 4, 68), (sx, 68 - h_spike)], fill=IRON_HI, outline=INK)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "hat_thorncrown.png")

    # 4. Eclipsed Solar Monstrance Halo & Iron Mask
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Massive golden-iron solar monstrance halo behind head
    cx, cy = 160, 98
    for i in range(16):
        a = i * (math.tau / 16.0)
        r_out = 72 if i % 2 == 0 else 54
        p1 = (cx + math.cos(a - 0.08) * 34, cy + math.sin(a - 0.08) * 34)
        p2 = (cx + math.cos(a) * r_out, cy + math.sin(a) * r_out)
        p3 = (cx + math.cos(a + 0.08) * 34, cy + math.sin(a + 0.08) * 34)
        d.polygon([p1, p2, p3], fill=BRASS, outline=INK)
    d.ellipse([cx - 42, cy - 42, cx + 42, cy + 42], outline=GOLD_HI, width=4)
    # Blindfolded funerary iron mask
    d.ellipse([136, 74, 184, 126], fill=IRON_MID, outline=INK, width=2)
    d.rectangle([134, 90, 186, 104], fill=PARCHMENT, outline=INK, width=2)
    d.line([(136, 97), (184, 97)], fill=CRIMSON, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "hat_solar_monstrance.png")


def build_cloaks_and_weapons() -> None:
    """Layer 4: Back Cloaks/Wings & Held Weapons."""
    # Back 1: Frayed Ink Cloak
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cloak = [
        (114, 140), (206, 140), (244, 372), (218, 356), (202, 392),
        (178, 368), (160, 396), (138, 368), (112, 394), (96, 358), (74, 376),
    ]
    d.polygon(cloak, fill=(30, 27, 32, 255), outline=INK)
    d.line(cloak + [cloak[0]], fill=PARCHMENT, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "back_tattered_cloak.png")

    # Back 2: Tattered Iron-Bone Seraph Wings
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for side in (-1, 1):
        w_poly = [
            (160 + side * 20, 158),
            (160 + side * 124, 96),
            (160 + side * 144, 174),
            (160 + side * 116, 254),
            (160 + side * 74, 294),
            (160 + side * 24, 212),
        ]
        d.polygon(w_poly, fill=(66, 62, 60, 255), outline=INK)
        d.line(w_poly + [w_poly[0]], fill=PARCHMENT, width=2)
        # Skeletal feather ribs
        for fy in (140, 180, 220, 256):
            d.line([(160 + side * 24, 176), (160 + side * 118, fy)], fill=IRON_HI, width=2)
    apply_dore_engraving(img, hatch_spacing=4).save(DOLL_DIR / "back_seraph_wings.png")

    # Weapon 1: Engraved Relic Dagger (in right hand)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([(216, 270), (242, 276)], fill=GOLD_HI, width=5)
    d.polygon([(228, 274), (240, 272), (288, 324)], fill=IRON_HI, outline=INK)
    d.line([(234, 274), (286, 322)], fill=PARCHMENT, width=2)
    apply_dore_engraving(img, hatch_spacing=5, rim_shade=False).save(DOLL_DIR / "weapon_dagger.png")

    # Weapon 2: Cathedral Executioner Greatsword
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([(210, 266), (252, 282)], fill=GOLD_HI, width=7)
    d.polygon([(226, 272), (244, 266), (298, 128), (278, 122)], fill=IRON_MID, outline=INK)
    d.line([(235, 268), (288, 126)], fill=PARCHMENT, width=2)
    apply_dore_engraving(img, hatch_spacing=4, rim_shade=False).save(DOLL_DIR / "weapon_greatsword.png")


def build_spell_vfx_sprites() -> None:
    """Create detailed Gustave Dore engraved spell VFX textures (no plain circles/lines!)."""
    # 1. Luminous Quill Ink-Lance (128x128)
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Radiant cross-flare core
    for i in range(12):
        a = i * (math.tau / 12.0)
        r = 58 if i % 2 == 0 else 32
        p1 = (64 + math.cos(a - 0.14) * 14, 64 + math.sin(a - 0.14) * 14)
        p2 = (64 + math.cos(a) * r, 64 + math.sin(a) * r)
        p3 = (64 + math.cos(a + 0.14) * 14, 64 + math.sin(a + 0.14) * 14)
        d.polygon([p1, p2, p3], fill=(190, 224, 238, 225), outline=INK)
    d.ellipse([44, 44, 84, 84], fill=(246, 242, 226, 255), outline=(140, 192, 212, 255), width=3)
    img.filter(ImageFilter.GaussianBlur(radius=0.6)).save(VFX_DIR / "vfx_quill.png")

    # 2. Iron Bramble Barbed Thorn Cluster (144x144)
    img = Image.new("RGBA", (144, 144), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for ang_deg in range(-75, 80, 22):
        rad = math.radians(ang_deg - 90)
        tip = (72 + math.cos(rad) * 66, 134 + math.sin(rad) * 116)
        base_l = (72 + math.cos(rad - 0.3) * 16, 136)
        base_r = (72 + math.cos(rad + 0.3) * 16, 136)
        d.polygon([base_l, tip, base_r], fill=IRON_DARK, outline=PARCHMENT)
        # Side thorns along each spire
        mx, my = (72 + tip[0]) * 0.5, (134 + tip[1]) * 0.5
        d.polygon([(mx, my), (mx - 14, my - 10), (mx + 2, my + 8)], fill=CRIMSON, outline=INK)
        d.polygon([(mx, my), (mx + 14, my - 10), (mx - 2, my + 8)], fill=CRIMSON, outline=INK)
    apply_dore_engraving(img, hatch_spacing=4, rim_shade=False).save(VFX_DIR / "vfx_bramble.png")

    # 3. Gale Tempest Vortex (144x144)
    img = Image.new("RGBA", (144, 144), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for arm in range(5):
        pts = []
        for s in range(18):
            t = s / 17.0
            a = arm * (math.tau / 5.0) + t * 3.8
            r = 8 + t * 58
            pts.append((72 + math.cos(a) * r, 72 + math.sin(a) * r))
        d.line(pts, fill=(184, 218, 226, 215), width=5)
        d.line(pts, fill=(248, 244, 232, 240), width=2)
    img.save(VFX_DIR / "vfx_gale.png")

    # 4. Ember Fireball / Flame Burst (128x128)
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(14):
        a = i * (math.tau / 14.0)
        r = 56 if i % 2 == 0 else 40
        p1 = (64 + math.cos(a - 0.22) * 20, 64 + math.sin(a - 0.22) * 20)
        p2 = (64 + math.cos(a + 0.12) * r, 64 + math.sin(a + 0.12) * r)
        p3 = (64 + math.cos(a + 0.22) * 20, 64 + math.sin(a + 0.22) * 20)
        d.polygon([p1, p2, p3], fill=(228, 96, 36, 230), outline=INK)
    d.ellipse([36, 36, 92, 92], fill=(246, 178, 62, 245))
    d.ellipse([48, 48, 80, 80], fill=(255, 246, 206, 255))
    img.save(VFX_DIR / "vfx_ember.png")

    # 5. Abyssal Rift / Enemy Bolt (128x128)
    img = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(10):
        a = i * (math.tau / 10.0)
        r = 56 if i % 2 == 0 else 30
        p1 = (64 + math.cos(a - 0.18) * 16, 64 + math.sin(a - 0.18) * 16)
        p2 = (64 + math.cos(a) * r, 64 + math.sin(a) * r)
        p3 = (64 + math.cos(a + 0.18) * 16, 64 + math.sin(a + 0.18) * 16)
        d.polygon([p1, p2, p3], fill=(146, 28, 52, 235), outline=INK)
    d.ellipse([44, 44, 84, 84], fill=(24, 10, 22, 255), outline=(228, 72, 96, 255), width=3)
    d.ellipse([54, 54, 74, 74], fill=(255, 226, 210, 255))
    img.save(VFX_DIR / "vfx_abyss.png")


def main() -> None:
    DOLL_DIR.mkdir(parents=True, exist_ok=True)
    VFX_DIR.mkdir(parents=True, exist_ok=True)
    build_base_body()
    build_robes()
    build_armor()
    build_hats()
    build_cloaks_and_weapons()
    build_spell_vfx_sprites()
    print(f"Built {len(list(DOLL_DIR.glob('*.png')))} paper-doll layers and {len(list(VFX_DIR.glob('*.png')))} spell VFX sprites!")


if __name__ == "__main__":
    main()

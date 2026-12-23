"""Build a cohesive, strictly FRONT-FACING Gustave Dore & Trench Crusade paper-doll system.

Every layer uses 3D bevel/cylindrical normal shading + real Dore paper/etching grain +
luminance-driven woodcut crosshatching, strictly centered on x=160 (320x440 canvas) so
every robe, armor, hat, cloak, and weapon aligns cleanly on the bare front-facing template.
"""

from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ASSETS = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets")
DOLL_DIR = ASSETS / "doll"
FPS_DIR = ASSETS / "fps"
BRAIN = Path(r"C:\Users\mbora\.gemini\antigravity\brain\054ff0a4-9ae9-4070-a323-5933b4f32041")

W, H = 320, 440
CX = 160


def sculpt_dore_layer(
    mask_img: Image.Image,
    base_rgb: tuple[int, int, int],
    metallic: float = 0.0,
    fold_freq: float = 0.0,
    outline_w: int = 2,
    hatch_density: int = 4,
) -> Image.Image:
    """Turn a crisp front-facing silhouette mask into a 3D-shaded Gustave Dore woodcut engraving."""
    m = np.array(mask_img.convert("L"), dtype=np.float32) / 255.0
    opaque = m > 0.35

    # Compute smooth 3D height field from distance-like Gaussian blur of silhouette
    blur1 = np.array(mask_img.filter(ImageFilter.GaussianBlur(radius=9)), dtype=np.float32) / 255.0
    blur2 = np.array(mask_img.filter(ImageFilter.GaussianBlur(radius=3)), dtype=np.float32) / 255.0
    height = np.clip(blur1 * 0.72 + blur2 * 0.28, 0.0, 1.0)

    # Surface normals from height gradient
    gy, gx = np.gradient(height)
    # Directional key light from top-left (-0.55, -0.55, 0.62) + rim light
    nx = -gx * 16.0
    ny = -gy * 16.0
    nz = np.ones_like(nx)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    nx, ny, nz = nx / norm, ny / norm, nz / norm

    dot = np.clip(nx * (-0.55) + ny * (-0.48) + nz * 0.68, 0.0, 1.0)
    # Add sculpted vertical drapery folds if requested
    yy, xx = np.mgrid[0:H, 0:W]
    if fold_freq > 0.0:
        folds = np.sin((xx - CX) * fold_freq + np.sin(yy * 0.03) * 1.1) * 0.14
        dot = np.clip(dot + folds, 0.05, 1.0)

    # Metallic specular sheen for iron armor & helms
    spec = np.power(np.clip(dot, 0.0, 1.0), 7.0) * (0.55 * metallic)
    shade = np.clip(0.28 + dot * 0.88 + spec, 0.12, 1.38)

    # Subtle engraved paper grain
    rng = np.random.default_rng(1337)
    grain = (rng.normal(0.0, 0.035, (H, W))).astype(np.float32)
    shade = np.clip(shade + grain, 0.08, 1.4)

    rgb = np.zeros((H, W, 3), dtype=np.float32)
    for c in range(3):
        rgb[:, :, c] = np.clip(base_rgb[c] * shade, 0, 255)

    # Luminance-driven Gustave Dore woodcut crosshatching
    lum = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    h1 = ((xx + yy) % hatch_density == 0) & opaque & (lum < 155)
    h2 = ((xx - yy) % (hatch_density + 1) == 0) & opaque & (lum < 95)
    h3 = (yy % (hatch_density + 2) == 0) & opaque & (lum < 65)
    for c in range(3):
        rgb[:, :, c] = np.where(h1, rgb[:, :, c] * 0.42, rgb[:, :, c])
        rgb[:, :, c] = np.where(h2, rgb[:, :, c] * 0.48, rgb[:, :, c])
        rgb[:, :, c] = np.where(h3, rgb[:, :, c] * 0.55, rgb[:, :, c])

    # Crisp black ink contour around outer edge
    edge_dil = np.array(mask_img.filter(ImageFilter.MaxFilter(outline_w * 2 + 1)), dtype=np.float32) / 255.0
    edge_ero = np.array(mask_img.filter(ImageFilter.MinFilter(3)), dtype=np.float32) / 255.0
    outline = (edge_dil > 0.35) & (edge_ero < 0.65)

    final_alpha = np.where(opaque | outline, 255, 0).astype(np.uint8)
    for c, ink_c in enumerate((12, 10, 14)):
        rgb[:, :, c] = np.where(outline, ink_c, rgb[:, :, c])

    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), final_alpha]), "RGBA")


def _limb(draw: ImageDraw.ImageDraw, p0: tuple[int, int], p1: tuple[int, int], r0: int, r1: int) -> None:
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / dist, dx / dist
    draw.polygon(
        [(x0 + nx * r0, y0 + ny * r0), (x1 + nx * r1, y1 + ny * r1), (x1 - nx * r1, y1 - ny * r1), (x0 - nx * r0, y0 - ny * r0)],
        fill=255,
    )
    draw.ellipse([x0 - r0, y0 - r0, x0 + r0, y0 + r0], fill=255)
    draw.ellipse([x1 - r1, y1 - r1, x1 + r1, y1 + r1], fill=255)


def build_front_base_body() -> None:
    """Strictly front-facing sculpted classical anatomical mannequin (bare, unclad template)."""
    mask = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(mask)

    # Head & neck (front-facing classical proportions)
    d.ellipse([CX - 22, 68, CX + 22, 122], fill=255)
    d.rectangle([CX - 9, 118, CX + 9, 142], fill=255)

    # Torso (broad shoulders tapering to waist, natural hips)
    d.polygon(
        [
            (CX - 38, 140), (CX - 14, 134), (CX + 14, 134), (CX + 38, 140),
            (CX + 35, 188), (CX + 26, 232), (CX + 30, 266), (CX, 278),
            (CX - 30, 266), (CX - 26, 232), (CX - 35, 188),
        ],
        fill=255,
    )
    # Symmetrical arms (natural relaxed front stance)
    for s in (-1, 1):
        _limb(d, (CX + s * 38, 148), (CX + s * 52, 210), 11, 8)
        _limb(d, (CX + s * 52, 210), (CX + s * 58, 268), 8, 6)
        d.ellipse([CX + s * 58 - 7, 265, CX + s * 58 + 7, 283], fill=255)
    # Symmetrical legs & feet
    for s in (-1, 1):
        _limb(d, (CX + s * 17, 266), (CX + s * 20, 344), 14, 10)
        _limb(d, (CX + s * 20, 344), (CX + s * 22, 408), 10, 7)
        d.polygon([(CX + s * 11, 406), (CX + s * 31, 406), (CX + s * 35, 422), (CX + s * 9, 422)], fill=255)

    body = sculpt_dore_layer(mask, (198, 186, 168), metallic=0.05, hatch_density=4)
    bd = ImageDraw.Draw(body)
    # Subtle engraved classical facial & anatomical linework
    ink = (26, 22, 26, 210)
    bd.arc([CX - 16, 86, CX - 3, 98], 195, 345, fill=ink, width=2)
    bd.arc([CX + 3, 86, CX + 16, 98], 195, 345, fill=ink, width=2)
    bd.ellipse([CX - 12, 92, CX - 6, 97], fill=ink)
    bd.ellipse([CX + 6, 92, CX + 12, 97], fill=ink)
    bd.line([(CX, 92), (CX - 2, 105), (CX + 2, 105)], fill=ink, width=1)
    bd.line([(CX - 6, 112), (CX + 6, 112)], fill=ink, width=1)
    # Clavicle, pecs, sternum
    bd.line([(CX - 28, 148), (CX, 154), (CX + 28, 148)], fill=(96, 86, 78, 175), width=2)
    bd.arc([CX - 28, 158, CX, 184], 15, 165, fill=(96, 86, 78, 165), width=2)
    bd.arc([CX, 158, CX + 28, 184], 15, 165, fill=(96, 86, 78, 165), width=2)
    bd.line([(CX, 154), (CX, 228)], fill=(96, 86, 78, 145), width=1)

    # Modest sculpted dark linen loincloth wrap
    cloth_m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(cloth_m).polygon([(CX - 31, 248), (CX + 31, 248), (CX + 28, 276), (CX, 286), (CX - 28, 276)], fill=255)
    cloth = sculpt_dore_layer(cloth_m, (92, 84, 76), fold_freq=0.22, hatch_density=4)
    body.alpha_composite(cloth)
    body.save(DOLL_DIR / "base_body.png")


def build_front_robes() -> None:
    """4 strictly front-facing symmetrical vestments with sculpted vertical folds."""
    # 1. Pilgrim Cassock
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for s in (-1, 1):
        _limb(d, (CX + s * 38, 148), (CX + s * 56, 252), 16, 13)
    d.polygon([
        (CX - 38, 138), (CX + 38, 138), (CX + 36, 234), (CX + 56, 396),
        (CX + 34, 386), (CX + 18, 404), (CX, 388), (CX - 18, 404), (CX - 34, 386), (CX - 56, 396),
        (CX - 36, 234),
    ], fill=255)
    robe = sculpt_dore_layer(m, (88, 80, 74), fold_freq=0.19, hatch_density=4)
    # Rope belt + hanging inscribed parchment stole
    stole_m = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(stole_m)
    sd.rectangle([CX - 35, 224, CX + 35, 234], fill=255)
    sd.polygon([(CX - 9, 234), (CX + 9, 234), (CX + 12, 352), (CX, 342), (CX - 12, 352)], fill=255)
    stole = sculpt_dore_layer(stole_m, (212, 198, 174), hatch_density=5)
    robe.alpha_composite(stole)
    robe.save(DOLL_DIR / "robe_pilgrim_cassock.png")

    # 2. Inquisitor Trench-Coat Vestments
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for s in (-1, 1):
        _limb(d, (CX + s * 39, 148), (CX + s * 58, 254), 17, 13)
        # Tall buckled trench boots
        d.polygon([(CX + s * 10, 344), (CX + s * 32, 344), (CX + s * 36, 422), (CX + s * 8, 422)], fill=255)
    d.polygon([
        (CX - 40, 136), (CX + 40, 136), (CX + 34, 232), (CX + 62, 388),
        (CX + 12, 382), (CX + 3, 266), (CX - 3, 266), (CX - 12, 382), (CX - 62, 388),
        (CX - 34, 232),
    ], fill=255)
    coat = sculpt_dore_layer(m, (58, 54, 60), fold_freq=0.16, hatch_density=4)
    # Shoulder mantle capelet + brass cross-straps + belt buckle
    cap_m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(cap_m).polygon([(CX - 46, 140), (CX + 46, 140), (CX + 58, 186), (CX, 196), (CX - 58, 186)], fill=255)
    coat.alpha_composite(sculpt_dore_layer(cap_m, (76, 70, 74), fold_freq=0.18, hatch_density=4))
    cd = ImageDraw.Draw(coat)
    cd.line([(CX - 32, 144), (CX + 28, 228)], fill=(196, 156, 82, 255), width=5)
    cd.line([(CX + 32, 144), (CX - 28, 228)], fill=(196, 156, 82, 255), width=5)
    cd.rectangle([CX - 36, 224, CX + 36, 236], fill=(32, 28, 32, 255), outline=(196, 156, 82, 255), width=2)
    cd.rectangle([CX - 9, 221, CX + 9, 239], fill=(238, 200, 114, 255), outline=(16, 12, 14, 255), width=2)
    coat.save(DOLL_DIR / "robe_inquisitor_trench.png")

    # 3. Blood Ossuary Shroud
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for s in (-1, 1):
        _limb(d, (CX + s * 38, 148), (CX + s * 56, 254), 17, 14)
    d.polygon([
        (CX - 40, 138), (CX + 40, 138), (CX + 38, 238), (CX + 58, 402),
        (CX + 34, 386), (CX + 14, 410), (CX, 390), (CX - 14, 410), (CX - 34, 386), (CX - 58, 402),
        (CX - 38, 238),
    ], fill=255)
    shroud = sculpt_dore_layer(m, (132, 34, 46), fold_freq=0.22, hatch_density=4)
    cross_m = Image.new("L", (W, H), 0)
    crd = ImageDraw.Draw(cross_m)
    crd.rectangle([CX - 8, 142, CX + 8, 378], fill=255)
    crd.rectangle([CX - 34, 174, CX + 34, 188], fill=255)
    shroud.alpha_composite(sculpt_dore_layer(cross_m, (220, 206, 184), hatch_density=5))
    shroud.save(DOLL_DIR / "robe_ossuary_shroud.png")

    # 4. Gilded Solar Anchorite Mantle
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for s in (-1, 1):
        _limb(d, (CX + s * 38, 148), (CX + s * 56, 252), 17, 15)
    d.polygon([(CX - 40, 138), (CX + 40, 138), (CX + 42, 240), (CX + 58, 404), (CX - 58, 404), (CX - 42, 240)], fill=255)
    mantle = sculpt_dore_layer(m, (206, 192, 162), fold_freq=0.17, hatch_density=4)
    trim_m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(trim_m).polygon([(CX - 22, 140), (CX + 22, 140), (CX + 28, 400), (CX - 28, 400)], fill=255)
    mantle.alpha_composite(sculpt_dore_layer(trim_m, (168, 128, 56), metallic=0.4, fold_freq=0.12, hatch_density=4))
    mantle.save(DOLL_DIR / "robe_anchorite_mantle.png")


def build_front_armor() -> None:
    """3 strictly front-facing symmetrical Trench Crusade metallic armor sets."""
    # 1. Barbed-Wire Trench Pauldrons & Iron Gauntlets
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    for s in (-1, 1):
        px = CX + s * 44
        d.ellipse([px - 24, 132, px + 24, 174], fill=255)
        d.ellipse([px - 20, 152, px + 20, 186], fill=255)
        gx = CX + s * 56
        d.polygon([(gx - 11, 224), (gx + 11, 224), (gx + 10, 276), (gx - 10, 276)], fill=255)
    arm = sculpt_dore_layer(m, (124, 120, 118), metallic=0.85, hatch_density=4)
    ad = ImageDraw.Draw(arm)
    for s in (-1, 1):
        px = CX + s * 44
        for wy in (148, 162):
            ad.line([(px - 22, wy), (px + 22, wy + 5)], fill=(18, 16, 20, 255), width=3)
            for bx in range(px - 16, px + 18, 9):
                ad.line([(bx - 4, wy - 4), (bx + 4, wy + 7)], fill=(216, 210, 200, 255), width=1)
    arm.save(DOLL_DIR / "armor_barbed_pauldrons.png")

    # 2. Gothic Ribbed Plate Cuirass + Pauldrons + Greaves
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    d.polygon([(CX - 38, 140), (CX + 38, 140), (CX + 32, 226), (CX, 248), (CX - 32, 226)], fill=255)
    for s in (-1, 1):
        px = CX + s * 44
        d.ellipse([px - 22, 134, px + 22, 176], fill=255)
        lx = CX + s * 21
        d.polygon([(lx - 13, 330), (lx + 13, 330), (lx + 11, 412), (lx - 11, 412)], fill=255)
    plate = sculpt_dore_layer(m, (138, 134, 130), metallic=0.95, hatch_density=4)
    pd = ImageDraw.Draw(plate)
    pd.line([(CX, 144), (CX, 244)], fill=(232, 226, 214, 220), width=2)
    for ry in (164, 184, 204):
        pd.line([(CX - 28, ry), (CX, ry + 11), (CX + 28, ry)], fill=(226, 220, 208, 200), width=2)
    plate.save(DOLL_DIR / "armor_ribbed_cuirass.png")

    # 3. Reliquary Cage Harness & Spiked Gorget + Chains
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    d.polygon([(CX - 32, 132), (CX + 32, 132), (CX + 44, 160), (CX, 176), (CX - 44, 160)], fill=255)
    for sx in range(CX - 32, CX + 34, 11):
        d.polygon([(sx - 3, 134), (sx + 3, 134), (sx, 118)], fill=255)
    # Hip brass censer
    d.ellipse([CX - 54, 294, CX - 26, 324], fill=255)
    rel = sculpt_dore_layer(m, (112, 106, 102), metallic=0.85, hatch_density=4)
    rd = ImageDraw.Draw(rel)
    for step in range(0, 74, 9):
        rd.ellipse([CX - 32 + step - 4, 160 + step - 4, CX - 32 + step + 5, 160 + step + 5], outline=(196, 188, 174, 240), width=2)
        rd.ellipse([CX + 32 - step - 4, 160 + step - 4, CX + 32 - step + 5, 160 + step + 5], outline=(196, 188, 174, 240), width=2)
    rd.line([(CX - 36, 232), (CX - 40, 296)], fill=(196, 188, 174, 240), width=2)
    rd.ellipse([CX - 52, 296, CX - 28, 322], outline=(232, 192, 104, 255), width=2)
    rel.save(DOLL_DIR / "armor_reliquary_harness.png")


def build_front_hats() -> None:
    """4 strictly front-facing symmetrical Witch Hat Atelier & Trench Crusade helms."""
    # 1. Iron-Rimmed Witch-Mitre Brim
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    d.ellipse([CX - 25, 76, CX + 25, 126], fill=255)  # shadowed cowl
    d.ellipse([CX - 68, 72, CX + 68, 102], fill=255)  # wide brim
    d.polygon([(CX - 34, 84), (CX + 34, 84), (CX + 22, 42), (CX - 14, 10), (CX - 24, 44)], fill=255)
    hat = sculpt_dore_layer(m, (54, 50, 56), fold_freq=0.12, hatch_density=4)
    hd = ImageDraw.Draw(hat)
    # Shadowed face void + twin glowing pinprick eyes
    hd.ellipse([CX - 18, 92, CX + 18, 124], fill=(10, 9, 12, 255))
    hd.ellipse([CX - 9, 102, CX - 5, 106], fill=(248, 240, 222, 255))
    hd.ellipse([CX + 5, 102, CX + 9, 106], fill=(248, 240, 222, 255))
    hd.rectangle([CX - 30, 72, CX + 30, 82], fill=(116, 112, 108, 255), outline=(14, 12, 16, 255), width=2)
    hd.rectangle([CX - 8, 69, CX + 8, 85], fill=(228, 188, 102, 255), outline=(14, 12, 16, 255), width=2)
    hat.save(DOLL_DIR / "hat_witch_mitre.png")

    # 2. Towering Symmetrical Iron Capirote Helm
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(CX - 28, 128), (CX + 28, 128), (CX + 26, 90), (CX, 8), (CX - 26, 90)], fill=255)
    helm = sculpt_dore_layer(m, (132, 128, 126), metallic=0.95, hatch_density=4)
    hd = ImageDraw.Draw(helm)
    hd.line([(CX, 12), (CX, 126)], fill=(232, 226, 214, 215), width=2)
    hd.rectangle([CX - 18, 95, CX + 18, 101], fill=(10, 9, 12, 255))
    hd.rectangle([CX - 3, 86, CX + 3, 114], fill=(10, 9, 12, 255))
    helm.save(DOLL_DIR / "hat_iron_capirote.png")

    # 3. Crown of Iron Nails over Hollow Cowl
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    d.polygon([(CX - 32, 134), (CX + 32, 134), (CX + 30, 82), (CX, 58), (CX - 30, 82)], fill=255)
    for sx, sh in ((CX - 26, 26), (CX - 14, 32), (CX, 40), (CX + 14, 32), (CX + 26, 26)):
        d.polygon([(sx - 4, 68), (sx + 4, 68), (sx, 68 - sh)], fill=255)
    cowl = sculpt_dore_layer(m, (68, 64, 68), metallic=0.55, hatch_density=4)
    cd = ImageDraw.Draw(cowl)
    cd.ellipse([CX - 19, 82, CX + 19, 124], fill=(10, 9, 12, 255))
    cd.rectangle([CX - 28, 62, CX + 28, 74], fill=(138, 132, 128, 255), outline=(14, 12, 16, 255), width=2)
    cowl.save(DOLL_DIR / "hat_thorncrown.png")

    # 4. Symmetrical Solar Monstrance Halo & Blindfolded Iron Mask
    halo_m = Image.new("L", (W, H), 0)
    hd = ImageDraw.Draw(halo_m)
    cy = 96
    for i in range(16):
        a = i * (math.tau / 16.0)
        ro = 76 if i % 2 == 0 else 56
        hd.polygon([
            (CX + math.cos(a - 0.08) * 32, cy + math.sin(a - 0.08) * 32),
            (CX + math.cos(a) * ro, cy + math.sin(a) * ro),
            (CX + math.cos(a + 0.08) * 32, cy + math.sin(a + 0.08) * 32),
        ], fill=255)
    hd.ellipse([CX - 44, cy - 44, CX + 44, cy + 44], fill=255)
    hd.ellipse([CX - 34, cy - 34, CX + 34, cy + 34], fill=0)
    halo = sculpt_dore_layer(halo_m, (214, 174, 88), metallic=0.9, hatch_density=4)

    mask_m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask_m).ellipse([CX - 23, 72, CX + 23, 124], fill=255)
    fmask = sculpt_dore_layer(mask_m, (132, 128, 124), metallic=0.9, hatch_density=4)
    fmd = ImageDraw.Draw(fmask)
    fmd.rectangle([CX - 23, 89, CX + 23, 103], fill=(216, 204, 182, 255), outline=(16, 12, 14, 255), width=2)
    fmd.line([(CX - 22, 96), (CX + 22, 96)], fill=(138, 28, 40, 255), width=3)
    halo.alpha_composite(fmask)
    halo.save(DOLL_DIR / "hat_solar_monstrance.png")


def build_front_cloak_and_weapons() -> None:
    """Symmetrical front-facing tattered ink cloak + upright real engraved weapons."""
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([
        (CX - 44, 138), (CX + 44, 138), (CX + 86, 376), (CX + 60, 358), (CX + 44, 396),
        (CX + 18, 372), (CX, 400), (CX - 18, 372), (CX - 44, 396), (CX - 60, 358), (CX - 86, 376),
    ], fill=255)
    sculpt_dore_layer(m, (42, 38, 44), fold_freq=0.14, hatch_density=4).save(DOLL_DIR / "back_tattered_cloak.png")

    # Weapons: place our real extracted engraved Greatsword & Dagger cleanly upright at right hand (CX+64, 272)
    gs_path = FPS_DIR / "vm_greatsword.png"
    if gs_path.is_file():
        gs = Image.open(gs_path).convert("RGBA").rotate(-36, resample=Image.Resampling.BICUBIC, expand=True)
        gb = gs.getbbox()
        if gb:
            gs = gs.crop(gb)
        ga = gs.width / max(1, gs.height)
        gs = gs.resize((max(20, int(235 * ga)), 235), Image.Resampling.LANCZOS)
        c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        c.paste(gs, (CX + 62 - gs.width // 2, 205 - gs.height // 2), gs)
        c.save(DOLL_DIR / "weapon_greatsword.png")

    dg_path = FPS_DIR / "vm_dagger.png"
    if dg_path.is_file():
        dg = Image.open(dg_path).convert("RGBA").rotate(-128, resample=Image.Resampling.BICUBIC, expand=True)
        db = dg.getbbox()
        if db:
            dg = dg.crop(db)
        da = dg.width / max(1, dg.height)
        dg = dg.resize((max(16, int(112 * da)), 112), Image.Resampling.LANCZOS)
        c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        c.paste(dg, (CX + 64 - dg.width // 2, 294 - dg.height // 2), dg)
        c.save(DOLL_DIR / "weapon_dagger.png")


def main() -> None:
    DOLL_DIR.mkdir(parents=True, exist_ok=True)
    build_front_base_body()
    build_front_robes()
    build_front_armor()
    build_front_hats()
    build_front_cloak_and_weapons()
    print("Built cohesive, strictly front-facing Gustave Dore sculpted paper-doll set!")


if __name__ == "__main__":
    main()

"""Build game-ready Gustave Dore & Trench Crusade PNG assets from generated plates.

Generates:
- Character, enemy, and boss sprites (border flood-fill alpha extraction)
- Grand spell plates (luminance-to-alpha compositing)
- 4 zone-graded Gustave Dore background plates
- Engraved Gothic masonry tileset (stone, platform cornice, fluted pillar, altar)
- Environmental storytelling props (ossuary alcoves, wrought-iron gates, tattered
  banners, standing candelabras, chained bookshelves, weeping statue, eclipse bell,
  rubble pedestals, Gothic doorway portal arches)
"""

from __future__ import annotations

from collections import deque
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

BRAIN_DIR = Path(r"C:\Users\mbora\.gemini\antigravity\brain\054ff0a4-9ae9-4070-a323-5933b4f32041")
OUT_DIR = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets")

WHITE_BG_SPRITES = {
    "player_mage.png": ("occult_pilgrim_mage_engraving_1798038229951.jpg", 112, False),
    "player_mage_run.png": ("occult_pilgrim_mage_sprint_right_1798039160903.jpg", 112, False),
    "enemy_censer_knight.png": ("censer_knight_sprite_1798038228056.jpg", 136, True),
    "enemy_gargoyle.png": ("iron_cherubim_gargoyle_1798038224631.jpg", 122, True),
    "enemy_ink_wraith.png": ("penitent_ink_wraith_1798038221176.jpg", 116, True),
    "boss_eclipse_warden.png": ("eclipse_warden_boss_1798038227327.jpg", 220, True),
    "boss_hollow_engraver.png": ("hollow_engraver_boss_1798038226338.jpg", 224, True),
}

BLACK_BG_SPELLS = {
    "spell_sun.png": ("sol_invictus_spell_1798038228188.jpg", 420),
    "spell_leviathan.png": ("abyssal_leviathan_spell_1798038223508.jpg", 540),
}

BG_SOURCE = "gothic_cathedral_ossuary_bg_1798038218676.jpg"

# Ink / engraving colors for crafted Gothic props
INK = (14, 12, 16, 255)
INK_DARK = (26, 23, 28, 255)
CHARCOAL = (46, 42, 46, 255)
STONE_MID = (94, 86, 80, 255)
STONE_HI = (158, 146, 132, 255)
PARCHMENT = (212, 198, 174, 255)
BRASS = (182, 142, 74, 255)
GOLD_HI = (238, 198, 114, 255)
CRIMSON = (118, 34, 44, 255)


def extract_white_bg_sprite(src_path: Path, target_height: int, flip_to_face_right: bool) -> Image.Image:
    """Remove exterior white background via border flood-fill while keeping interior white highlights."""
    img = Image.open(src_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)
    h, w, _ = arr.shape

    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    thresh = 232.0

    for x in range(w):
        if lum[0, x] >= thresh:
            bg[0, x] = True
            q.append((0, x))
        if lum[h - 1, x] >= thresh:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if lum[y, 0] >= thresh and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if lum[y, w - 1] >= thresh and not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and lum[ny, nx] >= thresh:
                bg[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(bg, 0, 255).astype(np.uint8)
    bg_dilated = bg.copy()
    bg_dilated[1:, :] |= bg[:-1, :]
    bg_dilated[:-1, :] |= bg[1:, :]
    bg_dilated[:, 1:] |= bg[:, :-1]
    bg_dilated[:, :-1] |= bg[:, 1:]
    fringe = bg_dilated & (~bg)
    fringe_alpha = np.clip((250.0 - lum) * 3.2, 0.0, 255.0).astype(np.uint8)
    alpha[fringe] = np.minimum(alpha[fringe], fringe_alpha[fringe])

    rgb = arr[:, :, :3].astype(np.float32)
    rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 0.98 + 4.0, 0, 255)
    rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.94 + 2.0, 0, 255)
    rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.85, 0, 255)

    out_img = Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")
    bbox = out_img.getbbox()
    if bbox:
        out_img = out_img.crop(bbox)
    if flip_to_face_right:
        out_img = out_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    aspect = out_img.width / max(1, out_img.height)
    new_w = max(16, int(round(target_height * aspect)))
    out_img = out_img.resize((new_w, target_height), Image.Resampling.LANCZOS)

    r, g, b, a = out_img.split()
    rgb_img = Image.merge("RGB", (r, g, b))
    rgb_img = ImageEnhance.Contrast(rgb_img).enhance(1.18)
    rgb_img = ImageEnhance.Sharpness(rgb_img).enhance(1.35)
    r, g, b = rgb_img.split()
    return Image.merge("RGBA", (r, g, b, a))


def extract_black_bg_spell(src_path: Path, target_size: int) -> Image.Image:
    img = Image.open(src_path).convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    alpha = np.clip((lum - 14.0) * 2.1, 0.0, 255.0).astype(np.uint8)
    pil = Image.fromarray(np.dstack([arr[:, :, :3].astype(np.uint8), alpha]), "RGBA")
    bbox = pil.getbbox()
    if bbox:
        pil = pil.crop(bbox)
    aspect = pil.width / max(1, pil.height)
    if aspect >= 1.0:
        new_w, new_h = target_size, max(16, int(round(target_size / aspect)))
    else:
        new_w, new_h = max(16, int(round(target_size * aspect))), target_size
    return pil.resize((new_w, new_h), Image.Resampling.LANCZOS)


def _apply_woodcut_hatch(img: Image.Image, spacing: int = 4, alpha_strength: int = 80) -> None:
    """Overlay crisp diagonal burin engraving strokes inside opaque pixels."""
    arr = np.array(img, dtype=np.uint8)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    lines = ((xx + yy) % spacing == 0) & (arr[:, :, 3] > 20)
    factor = 1.0 - (alpha_strength / 255.0)
    for c in range(3):
        arr[:, :, c] = np.where(lines, (arr[:, :, c] * factor).astype(np.uint8), arr[:, :, c])
    img.paste(Image.fromarray(arr, "RGBA"))


def build_backgrounds_tiles_and_props(src_path: Path) -> None:
    """Build 4 zone Dore plates, Gothic architectural tileset, and environmental props."""
    raw_hi = Image.open(src_path).convert("RGB")
    rw, rh = raw_hi.size
    base = raw_hi.resize((1280, 720), Image.Resampling.LANCZOS)
    base = ImageEnhance.Contrast(base).enhance(1.12)

    zones = {
        "bg_nave_of_ash.png": (0.84, 0.80, 0.72, 0.58),
        "bg_sunken_scriptorium.png": (0.70, 0.78, 0.86, 0.52),
        "bg_belfry_of_eclipses.png": (0.94, 0.80, 0.58, 0.56),
        "bg_abyssal_ossuary.png": (0.86, 0.66, 0.68, 0.48),
    }
    base_arr = np.array(base, dtype=np.float32)
    for fname, (rm, gm, bm, bright) in zones.items():
        graded = base_arr.copy()
        graded[:, :, 0] = np.clip(graded[:, :, 0] * rm * bright, 0, 255)
        graded[:, :, 1] = np.clip(graded[:, :, 1] * gm * bright, 0, 255)
        graded[:, :, 2] = np.clip(graded[:, :, 2] * bm * bright, 0, 255)
        Image.fromarray(graded.astype(np.uint8), "RGB").save(OUT_DIR / fname)

    # 1. Engraved ashlar stone tile (96x96) with rich carved joints & dark shadows
    stone_crop = raw_hi.crop((int(rw * 0.34), int(rh * 0.78), int(rw * 0.52), int(rh * 0.96)))
    stone_crop = stone_crop.resize((96, 96), Image.Resampling.LANCZOS)
    stone_crop = ImageEnhance.Contrast(stone_crop).enhance(1.42)
    stone_crop = ImageEnhance.Brightness(stone_crop).enhance(0.56)
    s_img = stone_crop.convert("RGBA")
    sd = ImageDraw.Draw(s_img)
    for y in (0, 32, 64, 95):
        sd.line([(0, y), (96, y)], fill=INK, width=2)
        if y < 95:
            sd.line([(0, y + 2), (96, y + 2)], fill=(155, 144, 128, 120), width=1)
    for row_i, y0 in enumerate((0, 32, 64)):
        ox = 24 if row_i % 2 else 0
        for x in range(ox, 96, 48):
            sd.line([(x, y0), (x, y0 + 32)], fill=INK, width=2)
    _apply_woodcut_hatch(s_img, spacing=5, alpha_strength=55)
    s_img.convert("RGB").save(OUT_DIR / "tile_stone.png")

    # 2. Carved Gothic stone cornice platform tile (96x28) with trefoil frieze & corbels
    plat = Image.new("RGBA", (96, 28), (0, 0, 0, 0))
    pd = ImageDraw.Draw(plat)
    pd.rectangle([0, 0, 95, 16], fill=CHARCOAL, outline=INK, width=1)
    pd.paste_box = stone_crop.crop((0, 0, 96, 15)).convert("RGBA")
    plat.paste(pd.paste_box, (0, 1))
    pd = ImageDraw.Draw(plat)
    pd.line([(0, 0), (95, 0)], fill=PARCHMENT, width=2)
    pd.line([(0, 2), (95, 2)], fill=STONE_HI, width=1)
    pd.line([(0, 16), (95, 16)], fill=INK, width=2)
    # Carved pointed Gothic corbel arches along underside
    for cx in range(12, 96, 24):
        pd.polygon([(cx - 9, 16), (cx + 9, 16), (cx, 27)], fill=INK_DARK, outline=INK)
        pd.polygon([(cx - 5, 17), (cx + 5, 17), (cx, 24)], fill=STONE_MID, outline=INK)
        pd.line([(cx - 10, 8), (cx + 10, 8)], fill=INK, width=1)
    plat.save(OUT_DIR / "tile_platform.png")

    # 3. Carved Gothic fluted column tile (48x96) harvested from cathedral pillar
    pil_crop = raw_hi.crop((int(rw * 0.43), int(rh * 0.25), int(rw * 0.50), int(rh * 0.68)))
    pil_crop = pil_crop.resize((48, 96), Image.Resampling.LANCZOS)
    pil_crop = ImageEnhance.Contrast(pil_crop).enhance(1.35)
    pil_crop = ImageEnhance.Brightness(pil_crop).enhance(0.62).convert("RGBA")
    pld = ImageDraw.Draw(pil_crop)
    for fx in (2, 10, 18, 28, 36, 44):
        pld.line([(fx, 0), (fx, 96)], fill=INK, width=1)
        pld.line([(fx + 2, 0), (fx + 2, 96)], fill=(175, 165, 148, 95), width=1)
    pil_crop.convert("RGB").save(OUT_DIR / "tile_pillar.png")

    # 4. Ossuary skull-and-bone stone alcove prop (harvested directly from Doré plate bottom-left!)
    oss_crop = raw_hi.crop((int(rw * 0.015), int(rh * 0.62), int(rw * 0.175), int(rh * 0.90)))
    oss_crop = oss_crop.resize((138, 122), Image.Resampling.LANCZOS)
    oss_crop = ImageEnhance.Contrast(oss_crop).enhance(1.22).convert("RGBA")
    # Frame with arched stone vignette mask so it sits cleanly on cathedral floors
    od = ImageDraw.Draw(oss_crop)
    od.rectangle([0, 0, 137, 121], outline=INK, width=3)
    od.rectangle([3, 3, 134, 118], outline=STONE_HI, width=1)
    oss_crop.save(OUT_DIR / "prop_ossuary_alcove.png")

    # 5. Tall wrought-iron Gothic standing candelabra (64x148)
    cand = Image.new("RGBA", (64, 148), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cand)
    # Clawed tripod base
    cd.polygon([(32, 124), (10, 147), (18, 147), (32, 134), (46, 147), (54, 147)], fill=INK_DARK, outline=INK)
    cd.line([(16, 144), (32, 128), (48, 144)], fill=STONE_HI, width=1)
    # Central iron shaft with collars
    cd.rectangle([29, 38, 35, 132], fill=INK_DARK, outline=INK)
    cd.line([(31, 38), (31, 132)], fill=STONE_HI, width=1)
    for cy in (58, 86, 114):
        cd.ellipse([24, cy - 4, 40, cy + 4], fill=CHARCOAL, outline=INK)
        cd.line([(26, cy - 2), (38, cy - 2)], fill=BRASS, width=1)
    # Curved Gothic candelabrum arms & spikes
    cd.arc([8, 22, 56, 62], 10, 170, fill=INK, width=5)
    cd.arc([8, 22, 56, 62], 10, 170, fill=STONE_HI, width=2)
    # Three wax candles + brass drip dishes
    for cx, cy in ((12, 34), (32, 24), (52, 34)):
        cd.rectangle([cx - 6, cy + 8, cx + 6, cy + 12], fill=BRASS, outline=INK)
        cd.rectangle([cx - 3, cy - 8, cx + 3, cy + 8], fill=PARCHMENT, outline=INK)
        cd.polygon([(cx, cy - 19), (cx - 4, cy - 9), (cx + 4, cy - 9)], fill=GOLD_HI)
        cd.polygon([(cx, cy - 15), (cx - 2, cy - 9), (cx + 2, cy - 9)], fill=(255, 250, 225, 255))
    cand.save(OUT_DIR / "prop_candelabra.png")

    # 6. Tattered engraved cathedral war-banner (56x168)
    ban = Image.new("RGBA", (56, 168), (0, 0, 0, 0))
    bd = ImageDraw.Draw(ban)
    # Iron crossbar & chains
    bd.line([(14, 0), (14, 14)], fill=STONE_HI, width=2)
    bd.line([(42, 0), (42, 14)], fill=STONE_HI, width=2)
    bd.rectangle([2, 12, 54, 18], fill=CHARCOAL, outline=INK)
    bd.line([(4, 14), (52, 14)], fill=BRASS, width=1)
    # Tattered cloth body
    cloth = [(8, 18), (48, 18), (49, 134), (42, 162), (34, 138), (28, 166), (21, 142), (13, 158), (7, 130)]
    bd.polygon(cloth, fill=(44, 24, 28, 245), outline=INK)
    bd.polygon([(12, 22), (44, 22), (44, 128), (12, 128)], outline=BRASS, width=1)
    # Engraved solar/cross crest on banner
    bd.ellipse([18, 42, 38, 62], outline=GOLD_HI, width=2)
    bd.line([(28, 30), (28, 92)], fill=GOLD_HI, width=2)
    bd.line([(15, 52), (41, 52)], fill=GOLD_HI, width=2)
    _apply_woodcut_hatch(ban, spacing=4, alpha_strength=65)
    ban.save(OUT_DIR / "prop_banner.png")

    # 7. Spiked Trench Crusade wrought-iron crypt gate (104x116)
    gate = Image.new("RGBA", (104, 116), (0, 0, 0, 0))
    gd = ImageDraw.Draw(gate)
    # Stone gate posts
    gd.rectangle([0, 14, 12, 115], fill=CHARCOAL, outline=INK)
    gd.polygon([(0, 14), (6, 2), (12, 14)], fill=STONE_MID, outline=INK)
    gd.rectangle([92, 14, 103, 115], fill=CHARCOAL, outline=INK)
    gd.polygon([(92, 14), (98, 2), (103, 14)], fill=STONE_MID, outline=INK)
    # Horizontal bars
    for by in (34, 72, 106):
        gd.rectangle([10, by, 94, by + 5], fill=INK_DARK, outline=INK)
        gd.line([(12, by + 1), (92, by + 1)], fill=STONE_HI, width=1)
    # Vertical spear-tipped iron bars
    for bx in range(20, 92, 12):
        gd.rectangle([bx - 2, 20, bx + 2, 115], fill=INK_DARK, outline=INK)
        gd.line([(bx, 22), (bx, 114)], fill=STONE_HI, width=1)
        gd.polygon([(bx - 4, 22), (bx + 4, 22), (bx, 8)], fill=STONE_MID, outline=INK)
    gate.save(OUT_DIR / "prop_iron_gate.png")

    # 8. Chained Scriptorium grimoire bookshelf (112x168)
    shelf = Image.new("RGBA", (112, 168), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shelf)
    # Pointed Gothic wooden bookcase arch
    arch_poly = [(6, 167), (6, 38), (22, 14), (56, 2), (90, 14), (106, 38), (106, 167)]
    shd.polygon(arch_poly, fill=(28, 22, 20, 255), outline=INK)
    shd.line(arch_poly + [arch_poly[0]], fill=STONE_HI, width=2)
    # Shelves filled with leather-bound engraved tomes
    rng = np.random.default_rng(42)
    book_cols = [(72, 46, 36, 255), (56, 32, 34, 255), (58, 54, 48, 255), (96, 76, 52, 255), (42, 38, 44, 255)]
    for sy in (46, 78, 110, 142):
        shd.rectangle([12, sy, 100, sy + 5], fill=CHARCOAL, outline=INK)
        bx = 14
        while bx < 94:
            bw = int(rng.integers(7, 13))
            bh = int(rng.integers(18, 27))
            col = book_cols[int(rng.integers(0, len(book_cols)))]
            if bx + bw <= 98:
                shd.rectangle([bx, sy - bh, bx + bw, sy], fill=col, outline=INK)
                shd.line([(bx + 2, sy - bh + 4), (bx + bw - 2, sy - bh + 4)], fill=BRASS, width=1)
            bx += bw + 1
    _apply_woodcut_hatch(shelf, spacing=5, alpha_strength=50)
    shelf.save(OUT_DIR / "prop_bookshelf.png")

    # 9. Colossal cracked bronze eclipse bell (116x160)
    bell = Image.new("RGBA", (116, 160), (0, 0, 0, 0))
    bld = ImageDraw.Draw(bell)
    # Heavy iron hanging chain
    for cy in range(0, 44, 10):
        bld.ellipse([52, cy, 64, cy + 12], outline=STONE_HI, width=3)
    # Bell crown & body
    bell_poly = [(44, 42), (72, 42), (82, 74), (96, 128), (108, 144), (8, 144), (20, 128), (34, 74)]
    bld.polygon(bell_poly, fill=(68, 56, 42, 255), outline=INK)
    bld.line(bell_poly + [bell_poly[0]], fill=BRASS, width=2)
    # Carved relief bands & jagged crack
    bld.line([(32, 82), (84, 82)], fill=GOLD_HI, width=2)
    bld.line([(20, 126), (96, 126)], fill=GOLD_HI, width=2)
    bld.line([(66, 72), (60, 96), (69, 112), (62, 142)], fill=INK, width=3)
    # Clapper
    bld.ellipse([48, 140, 68, 158], fill=INK_DARK, outline=STONE_HI)
    _apply_woodcut_hatch(bell, spacing=4, alpha_strength=70)
    bell.save(OUT_DIR / "prop_bell.png")

    # 10. Fallen carved stone rubble / broken column pedestal (92x56)
    rub = Image.new("RGBA", (92, 56), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rub)
    rd.polygon([(6, 55), (14, 24), (36, 18), (52, 28), (58, 55)], fill=CHARCOAL, outline=INK)
    rd.polygon([(14, 24), (36, 18), (52, 28), (28, 32)], fill=STONE_MID, outline=INK)
    rd.polygon([(46, 55), (54, 34), (78, 30), (88, 55)], fill=INK_DARK, outline=INK)
    rd.polygon([(54, 34), (78, 30), (82, 40), (58, 42)], fill=STONE_HI, outline=INK)
    _apply_woodcut_hatch(rub, spacing=4, alpha_strength=65)
    rub.save(OUT_DIR / "prop_rubble.png")

    # 11. Pointed Gothic Cathedral Portal Archway (108x164)
    arch = Image.new("RGBA", (108, 164), (0, 0, 0, 0))
    ad = ImageDraw.Draw(arch)
    outer = [(4, 163), (4, 58), (20, 24), (54, 4), (88, 24), (104, 58), (104, 163),
             (86, 163), (86, 62), (74, 34), (54, 20), (34, 34), (22, 62), (22, 163)]
    ad.polygon(outer, fill=CHARCOAL, outline=INK)
    # Inner glowing passage void
    inner = [(22, 163), (22, 62), (34, 34), (54, 20), (74, 34), (86, 62), (86, 163)]
    ad.polygon(inner, fill=(12, 10, 14, 215), outline=GOLD_HI)
    # Outer parchment engraving rim
    ad.line(outer[:7], fill=PARCHMENT, width=2)
    ad.ellipse([42, 34, 66, 58], outline=GOLD_HI, width=2)
    _apply_woodcut_hatch(arch, spacing=4, alpha_strength=60)
    arch.save(OUT_DIR / "prop_portal_arch.png")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for out_name, (src_name, height, flip) in WHITE_BG_SPRITES.items():
        src = BRAIN_DIR / src_name
        img = extract_white_bg_sprite(src, height, flip)
        img.save(OUT_DIR / out_name)
        print(f"Built {out_name}: {img.size}")

    sprint_src = BRAIN_DIR / "occult_pilgrim_mage_sprint_right_1798039160903.jpg"
    if sprint_src.is_file():
        sprint_hi = extract_white_bg_sprite(sprint_src, 224, False)
        jump_hi = sprint_hi.rotate(11, resample=Image.Resampling.BICUBIC, expand=True)
        jb = jump_hi.getbbox()
        if jb:
            jump_hi = jump_hi.crop(jb)
        ja = jump_hi.width / max(1, jump_hi.height)
        jump_hi.resize((max(16, int(round(112 * ja))), 112), Image.Resampling.LANCZOS).save(OUT_DIR / "player_mage_jump.png")

        w, h = sprint_hi.size
        shear = 0.22
        pad_x = int(h * shear)
        lunge_hi = sprint_hi.transform(
            (w + pad_x, h),
            Image.Transform.AFFINE,
            (1.0, shear, -pad_x * 0.65, 0.0, 1.0, 0.0),
            resample=Image.Resampling.BICUBIC,
        )
        lb = lunge_hi.getbbox()
        if lb:
            lunge_hi = lunge_hi.crop(lb)
        la = lunge_hi.width / max(1, lunge_hi.height)
        lunge_hi.resize((max(16, int(round(108 * la))), 108), Image.Resampling.LANCZOS).save(OUT_DIR / "player_mage_attack.png")

    for out_name, (src_name, size) in BLACK_BG_SPELLS.items():
        src = BRAIN_DIR / src_name
        img = extract_black_bg_spell(src, size)
        img.save(OUT_DIR / out_name)
        print(f"Built {out_name}: {img.size}")

    build_backgrounds_tiles_and_props(BRAIN_DIR / BG_SOURCE)
    print("Built Dore plates, tileset, and 8 Gothic map prop assets!")


if __name__ == "__main__":
    main()

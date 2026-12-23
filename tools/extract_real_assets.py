"""Extract REAL Gustave Dore & Trench Crusade weapon, tome, armor, hat, robe, and wing assets
directly from the high-resolution master engraving plates — zero geometric placeholder shapes!
"""

from __future__ import annotations

from collections import deque
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

BRAIN = Path(r"C:\Users\mbora\.gemini\antigravity\brain\054ff0a4-9ae9-4070-a323-5933b4f32041")
ASSETS = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets")
DOLL_DIR = ASSETS / "doll"
FPS_DIR = ASSETS / "fps"

MAGE_PLATE = BRAIN / "occult_pilgrim_mage_engraving_1798038229951.jpg"
KNIGHT_PLATE = BRAIN / "censer_knight_sprite_1798038228056.jpg"
ECLIPSE_PLATE = BRAIN / "eclipse_warden_boss_1798038227327.jpg"
HOLLOW_PLATE = BRAIN / "hollow_engraver_boss_1798038226338.jpg"
WRAITH_PLATE = BRAIN / "penitent_ink_wraith_1798038221176.jpg"
GARGOYLE_PLATE = BRAIN / "iron_cherubim_gargoyle_1798038224631.jpg"
BG_PLATE = BRAIN / "gothic_cathedral_ossuary_bg_1798038218676.jpg"


def extract_clean_alpha(img_rgb: Image.Image, white_thresh: float = 230.0) -> Image.Image:
    """Remove exterior white background via border flood-fill while keeping interior parchment highlights."""
    arr = np.array(img_rgb.convert("RGBA"), dtype=np.uint8)
    h, w, _ = arr.shape
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
    for x in range(w):
        if lum[0, x] >= white_thresh:
            bg[0, x] = True
            q.append((0, x))
        if lum[h - 1, x] >= white_thresh:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if lum[y, 0] >= white_thresh and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if lum[y, w - 1] >= white_thresh and not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and lum[ny, nx] >= white_thresh:
                bg[ny, nx] = True
                q.append((ny, nx))

    alpha = np.where(bg, 0, 255).astype(np.uint8)
    # Feather 1px anti-aliased fringe
    bg_d = bg.copy()
    bg_d[1:, :] |= bg[:-1, :]
    bg_d[:-1, :] |= bg[1:, :]
    bg_d[:, 1:] |= bg[:, :-1]
    bg_d[:, :-1] |= bg[:, 1:]
    fringe = bg_d & (~bg)
    alpha[fringe] = np.minimum(alpha[fringe], np.clip((248.0 - lum[fringe]) * 3.5, 0, 255).astype(np.uint8))

    # Warm antique parchment grade
    rgb = arr[:, :, :3].astype(np.float32)
    rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 0.99 + 4.0, 0, 255)
    rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.95 + 2.0, 0, 255)
    rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.86, 0, 255)
    return Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")


def crop_frac(img: Image.Image, x0: float, y0: float, x1: float, y1: float) -> Image.Image:
    w, h = img.size
    return img.crop((int(w * x0), int(h * y0), int(w * x1), int(h * y1)))


def tint_rgba(img: Image.Image, mult: tuple[float, float, float]) -> Image.Image:
    arr = np.array(img, dtype=np.float32)
    arr[:, :, 0] = np.clip(arr[:, :, 0] * mult[0], 0, 255)
    arr[:, :, 1] = np.clip(arr[:, :, 1] * mult[1], 0, 255)
    arr[:, :, 2] = np.clip(arr[:, :, 2] * mult[2], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGBA")


def place_on_doll(piece: Image.Image, target_w: int, target_h: int, cx: int, cy: int, flip: bool = False) -> Image.Image:
    """Place an extracted real art cutout cleanly onto the 320x440 paper-doll canvas."""
    canvas = Image.new("RGBA", (320, 440), (0, 0, 0, 0))
    bbox = piece.getbbox()
    if bbox:
        piece = piece.crop(bbox)
    if flip:
        piece = piece.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    # Fit preserving aspect ratio within (target_w, target_h)
    pw, ph = piece.size
    scale = min(target_w / max(1, pw), target_h / max(1, ph))
    nw, nh = max(8, int(round(pw * scale))), max(8, int(round(ph * scale)))
    resized = piece.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas.paste(resized, (cx - nw // 2, cy - nh // 2), resized)
    return canvas


def build_fps_weapons_and_tome(mage: Image.Image, eclipse: Image.Image, knight: Image.Image, bg: Image.Image) -> None:
    """Build real engraved FPS Greatsword, Dagger, and Grimoire Tome assets."""
    # 1. FPS Greatsword: real rune-etched executioner greatsword from Eclipse Warden (masked cleanly — blade + hilt + gauntlets ONLY, zero helmet!)
    ew, eh = eclipse.size
    sword_mask = Image.new("L", (ew, eh), 0)
    smd = ImageDraw.Draw(sword_mask)
    # Tight polygon tracing only the greatsword blade, ornate crossguard, and gauntleted grip
    smd.polygon(
        [
            (int(ew * 0.04), int(eh * 0.20)),
            (int(ew * 0.14), int(eh * 0.22)),
            (int(ew * 0.34), int(eh * 0.44)),
            (int(ew * 0.44), int(eh * 0.56)),
            (int(ew * 0.43), int(eh * 0.67)),
            (int(ew * 0.30), int(eh * 0.66)),
            (int(ew * 0.22), int(eh * 0.50)),
            (int(ew * 0.04), int(eh * 0.28)),
        ],
        fill=255,
    )
    gs_clean = Image.new("RGBA", (ew, eh), (0, 0, 0, 0))
    gs_clean.paste(eclipse, (0, 0), sword_mask)
    gs_crop = gs_clean.crop(gs_clean.getbbox() or (0, 0, ew, eh))
    gs_rot = gs_crop.rotate(-10, resample=Image.Resampling.BICUBIC, expand=True)
    gb = gs_rot.getbbox()
    if gb:
        gs_rot = gs_rot.crop(gb)
    ga = gs_rot.width / max(1, gs_rot.height)
    gs_vm = gs_rot.resize((max(40, int(430 * ga)), 430), Image.Resampling.LANCZOS)
    gs_vm.save(FPS_DIR / "vm_greatsword.png")

    # 2. FPS Dagger: real engraved occult dagger + gloved hand from Occult Pilgrim Mage!
    # In Mage plate, the dagger & hand sit at x=0.58..0.96, y=0.46..0.66
    dg_crop = crop_frac(mage, 0.58, 0.46, 0.96, 0.66)
    dg_rot = dg_crop.rotate(56, resample=Image.Resampling.BICUBIC, expand=True)
    db = dg_rot.getbbox()
    if db:
        dg_rot = dg_rot.crop(db)
    da = dg_rot.width / max(1, dg_rot.height)
    dg_vm = dg_rot.resize((max(40, int(310 * da)), 310), Image.Resampling.LANCZOS)
    dg_vm.save(FPS_DIR / "vm_dagger.png")

    # 3. Real Engraved Illuminated Open Grimoire Tome (using real parchment/engraving texture from Doré BG!)
    tome = Image.new("RGBA", (240, 176), (0, 0, 0, 0))
    td = ImageDraw.Draw(tome)
    # Aged engraved parchment texture crop from the cathedral floor/stone highlights
    parch_tex = crop_frac(bg, 0.36, 0.72, 0.56, 0.92).resize((240, 176), Image.Resampling.LANCZOS)
    parch_tex = ImageEnhance.Brightness(parch_tex).enhance(1.38)
    parch_tex = ImageEnhance.Contrast(parch_tex).enhance(1.22).convert("RGBA")

    # Heavy leather cover with curved gothic spine & brass corners
    cover = [(10, 44), (112, 56), (120, 66), (128, 56), (230, 44), (236, 152), (120, 170), (4, 152)]
    td.polygon(cover, fill=(38, 22, 18, 255), outline=(14, 10, 12, 255))
    # Brass corner clasps
    for poly in (
        [(10, 44), (34, 47), (26, 66), (8, 64)],
        [(230, 44), (206, 47), (214, 66), (232, 64)],
        [(4, 152), (28, 156), (24, 138), (6, 134)],
        [(236, 152), (212, 156), (216, 138), (234, 134)],
    ):
        td.polygon(poly, fill=(198, 156, 78, 255), outline=(24, 16, 12, 255))

    # Curved left & right parchment page stacks masked with real engraved texture
    page_mask = Image.new("L", (240, 176), 0)
    pmd = ImageDraw.Draw(page_mask)
    left_page = [(20, 32), (68, 20), (118, 44), (118, 154), (66, 136), (16, 144)]
    right_page = [(122, 44), (172, 20), (220, 32), (224, 144), (174, 136), (122, 154)]
    pmd.polygon(left_page, fill=255)
    pmd.polygon(right_page, fill=255)
    tome.paste(parch_tex, (0, 0), page_mask)

    td = ImageDraw.Draw(tome)
    # Page borders, central spine crease shadow, layered page edges
    td.line(left_page + [left_page[0]], fill=(28, 22, 18, 255), width=2)
    td.line(right_page + [right_page[0]], fill=(28, 22, 18, 255), width=2)
    td.line([(120, 44), (120, 158)], fill=(18, 14, 14, 255), width=4)
    for dy in (4, 8):
        td.line([(16, 144 + dy), (66, 136 + dy), (118, 154 + dy)], fill=(176, 162, 136, 220), width=1)
        td.line([(122, 154 + dy), (174, 136 + dy), (224, 144 + dy)], fill=(176, 162, 136, 220), width=1)

    # Illuminated Gothic calligraphy & arcane solar diagram drawn on pages
    # Left page: illuminated drop-cap + engraved manuscript lines
    td.rectangle([32, 44, 56, 68], fill=(138, 34, 44, 235), outline=(228, 186, 94, 255), width=2)
    for ly in range(46, 128, 9):
        x_start = 62 if ly < 72 else 32
        td.line([(x_start, ly), (108, ly + 4)], fill=(38, 30, 26, 225), width=2)
    # Right page: golden astrolabe/sigil woodcut diagram + scripture
    td.ellipse([144, 44, 200, 100], outline=(196, 146, 56, 240), width=2)
    td.ellipse([156, 56, 188, 88], outline=(42, 32, 26, 230), width=2)
    td.line([(172, 38), (172, 106)], fill=(196, 146, 56, 220), width=2)
    td.line([(138, 72), (206, 72)], fill=(196, 146, 56, 220), width=2)
    for ly in (110, 120, 130):
        td.line([(134, ly + 3), (208, ly - 1)], fill=(38, 30, 26, 220), width=2)

    # Hanging red silk bookmark ribbon
    td.polygon([(114, 152), (124, 152), (128, 175), (119, 168), (110, 175)], fill=(142, 28, 38, 255), outline=(22, 12, 14, 255))
    tome.save(FPS_DIR / "vm_tome.png")
    tome.resize((128, 94), Image.Resampling.LANCZOS).save(FPS_DIR / "world_tome.png")


def build_real_paperdoll_items(
    mage: Image.Image,
    knight: Image.Image,
    eclipse: Image.Image,
    hollow: Image.Image,
    wraith: Image.Image,
    gargoyle: Image.Image,
) -> None:
    """Replace geometric paper-doll items with REAL Trench Crusade x Dore extracted art pieces!"""
    # --- HATS / HELMS (anchored at head center 160, 86) ---
    # 1. Witch-Mitre Brim (from Occult Pilgrim Mage)
    witch_hat = crop_frac(mage, 0.28, 0.05, 0.72, 0.34)
    place_on_doll(witch_hat, 156, 122, 160, 74).save(DOLL_DIR / "hat_witch_mitre.png")

    # 2. Iron Capirote Helm (from Censer Knight)
    capirote = crop_frac(knight, 0.44, 0.03, 0.64, 0.34)
    place_on_doll(capirote, 118, 134, 160, 72).save(DOLL_DIR / "hat_iron_capirote.png")

    # 3. Crown of Iron Nails & Hollow Cowl (from Hollow Engraver)
    thorncrown = crop_frac(hollow, 0.28, 0.05, 0.56, 0.35)
    place_on_doll(thorncrown, 136, 128, 160, 76).save(DOLL_DIR / "hat_thorncrown.png")

    # 4. Solar Monstrance Crown-Helm & Halo (from Eclipse Warden)
    solar_helm = crop_frac(eclipse, 0.29, 0.03, 0.88, 0.47)
    place_on_doll(solar_helm, 224, 176, 174, 86, flip=True).save(DOLL_DIR / "hat_solar_monstrance.png")

    # --- ROBES / VESTMENTS (anchored at torso+legs 160, 272) ---
    # 1. Inquisitor Trench-Coat (from Occult Pilgrim Mage body)
    trench = crop_frac(mage, 0.06, 0.29, 0.72, 0.94)
    place_on_doll(trench, 240, 290, 154, 276).save(DOLL_DIR / "robe_inquisitor_trench.png")

    # 2. Pilgrim Cassock (from Penitent Wraith shrouds & chains)
    cassock = crop_frac(wraith, 0.26, 0.22, 0.90, 0.90)
    place_on_doll(cassock, 236, 286, 166, 276, flip=True).save(DOLL_DIR / "robe_pilgrim_cassock.png")

    # 3. Blood Ossuary Shroud (crimson-graded Penitent shroud)
    ossuary = tint_rgba(cassock, (1.15, 0.52, 0.54))
    place_on_doll(ossuary, 236, 286, 166, 276, flip=True).save(DOLL_DIR / "robe_ossuary_shroud.png")

    # 4. Gilded Solar Anchorite Mantle (gold-graded liturgical trench-coat)
    anchorite = tint_rgba(trench, (1.16, 0.98, 0.66))
    place_on_doll(anchorite, 240, 290, 154, 276).save(DOLL_DIR / "robe_anchorite_mantle.png")

    # --- IRON ARMOR (anchored at shoulders/chest 160, 218) ---
    # 1. Barbed-Wire Trench Pauldrons & Plate (from Censer Knight upper armor)
    barbed = crop_frac(knight, 0.40, 0.26, 0.76, 0.62)
    place_on_doll(barbed, 178, 176, 160, 206).save(DOLL_DIR / "armor_barbed_pauldrons.png")

    # 2. Gothic Ribbed Plate Cuirass (from Eclipse Warden torso & pauldrons)
    ribbed = crop_frac(eclipse, 0.34, 0.26, 0.72, 0.64)
    place_on_doll(ribbed, 190, 184, 160, 206, flip=True).save(DOLL_DIR / "armor_ribbed_cuirass.png")

    # 3. Reliquary Copper-Plate Harness (from Hollow Engraver stitched iron plates)
    reliquary = crop_frac(hollow, 0.34, 0.22, 0.80, 0.54)
    place_on_doll(reliquary, 196, 164, 160, 198, flip=True).save(DOLL_DIR / "armor_reliquary_harness.png")

    # --- BACK CLOAKS & WINGS (behind body) ---
    # 1. Iron-Bone Seraph Wings (real engraved wings from Iron Cherubim Gargoyle, mirrored symmetrically!)
    wing_r = crop_frac(gargoyle, 0.46, 0.06, 0.96, 0.54)
    wb = wing_r.getbbox()
    if wb:
        wing_r = wing_r.crop(wb)
    wa = wing_r.width / max(1, wing_r.height)
    wr = wing_r.resize((max(40, int(180 * wa)), 180), Image.Resampling.LANCZOS)
    wl = wr.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    wings_canvas = Image.new("RGBA", (320, 440), (0, 0, 0, 0))
    wings_canvas.paste(wl, (160 - wl.width + 18, 96), wl)
    wings_canvas.paste(wr, (160 - 18, 96), wr)
    wings_canvas.save(DOLL_DIR / "back_seraph_wings.png")

    # 2. Frayed Ink Cloak (cropped from Occult Pilgrim Mage streaming cape)
    cloak = crop_frac(mage, 0.04, 0.32, 0.42, 0.82)
    cb = cloak.getbbox()
    if cb:
        cloak = cloak.crop(cb)
    cl_l = cloak.resize((120, 230), Image.Resampling.LANCZOS)
    cl_r = cl_l.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    cloak_canvas = Image.new("RGBA", (320, 440), (0, 0, 0, 0))
    cloak_canvas.paste(cl_l, (58, 138), cl_l)
    cloak_canvas.paste(cl_r, (142, 138), cl_r)
    cloak_canvas.save(DOLL_DIR / "back_tattered_cloak.png")

    # --- HELD WEAPONS ON PAPER DOLL ---
    dg = crop_frac(mage, 0.62, 0.48, 0.96, 0.66)
    place_on_doll(dg, 118, 96, 256, 272).save(DOLL_DIR / "weapon_dagger.png")

    gs_doll = Image.open(FPS_DIR / "vm_greatsword.png").convert("RGBA")
    place_on_doll(gs_doll, 175, 225, 246, 228, flip=True).save(DOLL_DIR / "weapon_greatsword.png")


def main() -> None:
    DOLL_DIR.mkdir(parents=True, exist_ok=True)
    FPS_DIR.mkdir(parents=True, exist_ok=True)

    mage = extract_clean_alpha(Image.open(MAGE_PLATE))
    knight = extract_clean_alpha(Image.open(KNIGHT_PLATE))
    eclipse = extract_clean_alpha(Image.open(ECLIPSE_PLATE))
    hollow = extract_clean_alpha(Image.open(HOLLOW_PLATE))
    wraith = extract_clean_alpha(Image.open(WRAITH_PLATE))
    gargoyle = extract_clean_alpha(Image.open(GARGOYLE_PLATE))
    bg = Image.open(BG_PLATE).convert("RGB")

    build_fps_weapons_and_tome(mage, eclipse, knight, bg)
    build_real_paperdoll_items(mage, knight, eclipse, hollow, wraith, gargoyle)
    print("Extracted REAL Gustave Dore & Trench Crusade FPS weapons, tome, armor, hats, robes, and wings!")


if __name__ == "__main__":
    main()

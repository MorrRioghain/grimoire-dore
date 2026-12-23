"""Build game-ready Gustave Dore & Trench Crusade PNG assets from generated plates.

Uses border flood-fill alpha extraction for white-background character engravings
so internal parchment highlights remain 100% opaque, luminance-to-alpha for
black-background Grand Spells, and engraved masonry tile synthesis.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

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


def extract_white_bg_sprite(src_path: Path, target_height: int, flip_to_face_right: bool) -> Image.Image:
    """Remove exterior white background via border flood-fill while keeping interior white highlights."""
    img = Image.open(src_path).convert("RGBA")
    arr = np.array(img, dtype=np.uint8)
    h, w, _ = arr.shape

    lum = (0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2])
    # Exterior background mask via BFS from border pixels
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

    # Soften 1-2px anti-aliased fringe adjacent to bg
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    # Dilate bg by 1px to find border fringe pixels and feather them smoothly by darkness
    bg_dilated = bg.copy()
    bg_dilated[1:, :] |= bg[:-1, :]
    bg_dilated[:-1, :] |= bg[1:, :]
    bg_dilated[:, 1:] |= bg[:, :-1]
    bg_dilated[:, :-1] |= bg[:, 1:]
    fringe = bg_dilated & (~bg)
    fringe_alpha = np.clip((250.0 - lum) * 3.2, 0.0, 255.0).astype(np.uint8)
    alpha[fringe] = np.minimum(alpha[fringe], fringe_alpha[fringe])

    # Apply warm antique parchment grade to brights and deepen soot blacks
    rgb = arr[:, :, :3].astype(np.float32)
    rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 0.98 + 4.0, 0, 255)
    rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.94 + 2.0, 0, 255)
    rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.85, 0, 255)

    out_arr = np.dstack([rgb.astype(np.uint8), alpha])
    out_img = Image.fromarray(out_arr, "RGBA")

    # Tight crop to non-transparent bounding box
    bbox = out_img.getbbox()
    if bbox:
        out_img = out_img.crop(bbox)

    if flip_to_face_right:
        out_img = out_img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

    # High-quality Lanczos resize preserving engraving crispness
    aspect = out_img.width / max(1, out_img.height)
    new_w = max(16, int(round(target_height * aspect)))
    out_img = out_img.resize((new_w, target_height), Image.Resampling.LANCZOS)

    # Subtle contrast/sharpness boost so crosshatching stays razor-sharp at game scale
    r, g, b, a = out_img.split()
    rgb_img = Image.merge("RGB", (r, g, b))
    rgb_img = ImageEnhance.Contrast(rgb_img).enhance(1.18)
    rgb_img = ImageEnhance.Sharpness(rgb_img).enhance(1.35)
    r, g, b = rgb_img.split()
    return Image.merge("RGBA", (r, g, b, a))


def extract_black_bg_spell(src_path: Path, target_size: int) -> Image.Image:
    """Convert pure-black background spell engraving to clean RGBA via luminance alpha."""
    img = Image.open(src_path).convert("RGBA")
    arr = np.array(img, dtype=np.float32)
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    # Smoothly map dark background (lum < 18) to 0 alpha and bright ink to full opacity
    alpha = np.clip((lum - 14.0) * 2.1, 0.0, 255.0).astype(np.uint8)
    out = np.dstack([arr[:, :, :3].astype(np.uint8), alpha])
    pil = Image.fromarray(out, "RGBA")
    bbox = pil.getbbox()
    if bbox:
        pil = pil.crop(bbox)
    aspect = pil.width / max(1, pil.height)
    if aspect >= 1.0:
        new_w, new_h = target_size, max(16, int(round(target_size / aspect)))
    else:
        new_w, new_h = max(16, int(round(target_size * aspect))), target_size
    pil = pil.resize((new_w, new_h), Image.Resampling.LANCZOS)
    return pil


def build_backgrounds_and_tiles(src_path: Path) -> None:
    """Build 4 atmospheric Gustave Dore zone plates and engraved stone tiles."""
    base = Image.open(src_path).convert("RGB").resize((1280, 720), Image.Resampling.LANCZOS)
    base = ImageEnhance.Contrast(base).enhance(1.12)

    zones = {
        "bg_nave_of_ash.png": (0.86, 0.82, 0.74, 0.62),        # Classic warm sepia Dore engraving
        "bg_sunken_scriptorium.png": (0.72, 0.78, 0.84, 0.56), # Cold slate-ink flooded archive
        "bg_belfry_of_eclipses.png": (0.94, 0.82, 0.62, 0.60), # Amber-eclipse gilded spire
        "bg_abyssal_ossuary.png": (0.84, 0.68, 0.70, 0.50),    # Blood-ash crypt chiaroscuro
    }
    base_arr = np.array(base, dtype=np.float32)
    for fname, (rm, gm, bm, bright) in zones.items():
        graded = base_arr.copy()
        graded[:, :, 0] = np.clip(graded[:, :, 0] * rm * bright, 0, 255)
        graded[:, :, 1] = np.clip(graded[:, :, 1] * gm * bright, 0, 255)
        graded[:, :, 2] = np.clip(graded[:, :, 2] * bm * bright, 0, 255)
        Image.fromarray(graded.astype(np.uint8), "RGB").save(OUT_DIR / fname)

    # Synthesize engraved masonry stone tile (48x48) from the cathedral's stone floor region
    floor_crop = base.crop((420, 560, 612, 704)).resize((96, 96), Image.Resampling.LANCZOS)
    floor_crop = ImageEnhance.Contrast(floor_crop).enhance(1.35)
    floor_crop = ImageEnhance.Brightness(floor_crop).enhance(0.68)
    arr = np.array(floor_crop, dtype=np.uint8)
    # Add dark hand-etched masonry block border & top bevel highlight
    arr[0:2, :, :] = np.clip(arr[0:2, :, :].astype(np.int16) + 45, 0, 255).astype(np.uint8)
    arr[-2:, :, :] = (arr[-2:, :, :] * 0.35).astype(np.uint8)
    arr[:, 0:2, :] = (arr[:, 0:2, :] * 0.45).astype(np.uint8)
    arr[:, -2:, :] = (arr[:, -2:, :] * 0.45).astype(np.uint8)
    arr[47:49, :, :] = (arr[47:49, :, :] * 0.35).astype(np.uint8)
    Image.fromarray(arr, "RGB").save(OUT_DIR / "tile_stone.png")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for out_name, (src_name, height, flip) in WHITE_BG_SPRITES.items():
        src = BRAIN_DIR / src_name
        img = extract_white_bg_sprite(src, height, flip)
        img.save(OUT_DIR / out_name)
        print(f"Built {out_name}: {img.size}")

    # Derive cohesive jump/glide and forward-lunge attack poses from the high-res sprint plate
    sprint_src = BRAIN_DIR / "occult_pilgrim_mage_sprint_right_1798039160903.jpg"
    if sprint_src.is_file():
        sprint_hi = extract_white_bg_sprite(sprint_src, 224, False)
        # Jump / aerial glide pose: slightly tilted upward with wider billowing silhouette
        jump_hi = sprint_hi.rotate(11, resample=Image.Resampling.BICUBIC, expand=True)
        jb = jump_hi.getbbox()
        if jb:
            jump_hi = jump_hi.crop(jb)
        ja = jump_hi.width / max(1, jump_hi.height)
        jump_out = jump_hi.resize((max(16, int(round(112 * ja))), 112), Image.Resampling.LANCZOS)
        jump_out.save(OUT_DIR / "player_mage_jump.png")
        print(f"Built player_mage_jump.png: {jump_out.size}")

        # Attack lunge pose: forward affine shear leaning aggressively into the strike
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
        lunge_out = lunge_hi.resize((max(16, int(round(108 * la))), 108), Image.Resampling.LANCZOS)
        lunge_out.save(OUT_DIR / "player_mage_attack.png")
        print(f"Built player_mage_attack.png: {lunge_out.size}")

    for out_name, (src_name, size) in BLACK_BG_SPELLS.items():
        src = BRAIN_DIR / src_name
        img = extract_black_bg_spell(src, size)
        img.save(OUT_DIR / out_name)
        print(f"Built {out_name}: {img.size}")

    build_backgrounds_and_tiles(BRAIN_DIR / BG_SOURCE)
    print("Built 4 zone Dore plates + tile_stone.png")


if __name__ == "__main__":
    main()

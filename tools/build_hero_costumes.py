"""Build 6 heroic protagonist costumes exclusively from the Occult Pilgrim-Mage engraving plate.

Zero mob/enemy assets: every skin is our iconic Witch Hat Atelier x Trench Crusade hero
in distinct Gustave Dore color-graded vestments with glowing eye, blade, and censer accents.
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

BRAIN = Path(r"C:\Users\mbora\.gemini\antigravity\brain\054ff0a4-9ae9-4070-a323-5933b4f32041")
SKINS_DIR = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets\skins")
HERO_SRC = BRAIN / "occult_pilgrim_mage_engraving_1798038229951.jpg"


def extract_hero_base(target_h: int = 340) -> Image.Image:
    """High-res border flood-fill extraction of our Occult Pilgrim-Mage."""
    img = Image.open(HERO_SRC).convert("RGBA")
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
    bg_d = bg.copy()
    bg_d[1:, :] |= bg[:-1, :]
    bg_d[:-1, :] |= bg[1:, :]
    bg_d[:, 1:] |= bg[:, :-1]
    bg_d[:, :-1] |= bg[:, 1:]
    fringe = bg_d & (~bg)
    alpha[fringe] = np.minimum(alpha[fringe], np.clip((248.0 - lum[fringe]) * 3.4, 0, 255).astype(np.uint8))

    arr[:, :, 3] = alpha
    out = Image.fromarray(arr, "RGBA")
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    aspect = out.width / max(1, out.height)
    out = out.resize((max(32, int(round(target_h * aspect))), target_h), Image.Resampling.LANCZOS)
    return out


def grade_costume(
    base: Image.Image,
    shadow_rgb: tuple[int, int, int],
    mid_rgb: tuple[int, int, int],
    hi_rgb: tuple[int, int, int],
    glow_rgb: tuple[int, int, int],
    contrast: float = 1.22,
) -> Image.Image:
    """Apply rich 3-stop Gustave Dore duotone/tritone engraving color-grade + glowing eye/blade/censer."""
    r, g, b, a = base.split()
    gray = Image.merge("RGB", (r, g, b)).convert("L")
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    t = np.array(gray, dtype=np.float32) / 255.0

    # Smooth 3-stop gradient map (shadows -> midtones -> parchment/metallic highlights)
    low_w = np.clip(1.0 - t * 2.0, 0.0, 1.0)
    mid_w = np.clip(1.0 - np.abs(t - 0.5) * 2.0, 0.0, 1.0)
    hi_w = np.clip(t * 2.0 - 1.0, 0.0, 1.0)

    rgb = np.zeros((*t.shape, 3), dtype=np.float32)
    for c in range(3):
        rgb[:, :, c] = low_w * shadow_rgb[c] + mid_w * mid_rgb[c] + hi_w * hi_rgb[c]

    out = Image.fromarray(np.dstack([np.clip(rgb, 0, 255).astype(np.uint8), np.array(a, dtype=np.uint8)]), "RGBA")

    # Add subtle glowing arcane accents at the hero's hooded eye, hanging censer, and dagger blade
    w, h = out.size
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    # Hooded pinprick eye
    ex, ey = int(w * 0.545), int(h * 0.215)
    gd.ellipse([ex - 5, ey - 5, ex + 5, ey + 5], fill=(*glow_rgb, 145))
    gd.ellipse([ex - 2, ey - 2, ex + 2, ey + 2], fill=(255, 252, 240, 255))
    # Hanging brass censer ember core
    cx, cy = int(w * 0.355), int(h * 0.72)
    gd.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(*glow_rgb, 115))
    # Engraved occult dagger rune edge
    gd.line([(int(w * 0.72), int(h * 0.56)), (int(w * 0.94), int(h * 0.63))], fill=(*glow_rgb, 175), width=3)
    glow = glow.filter(ImageFilter.GaussianBlur(radius=1.5))

    out.alpha_composite(glow)
    return out


COSTUMES = {
    "hero_ashen_pilgrim.png": (
        (16, 14, 18), (112, 106, 102), (236, 228, 210), (172, 204, 214),
    ),
    "hero_solar_inquisitor.png": (
        (28, 20, 12), (164, 126, 56), (255, 240, 192), (248, 198, 74),
    ),
    "hero_blood_anchorite.png": (
        (24, 10, 14), (138, 36, 48), (236, 198, 184), (224, 58, 72),
    ),
    "hero_astral_atelier.png": (
        (14, 16, 32), (68, 86, 146), (218, 232, 248), (134, 212, 244),
    ),
    "hero_brimstone_penitent.png": (
        (22, 12, 10), (144, 68, 34), (248, 210, 164), (242, 118, 42),
    ),
    "hero_gilded_specter.png": (
        (18, 24, 24), (104, 138, 124), (242, 246, 234), (146, 234, 194),
    ),
}


def main() -> None:
    SKINS_DIR.mkdir(parents=True, exist_ok=True)
    base = extract_hero_base(340)
    for fname, (sh, mid, hi, glow) in COSTUMES.items():
        graded = grade_costume(base, sh, mid, hi, glow)
        graded.save(SKINS_DIR / fname)
        print(f"Built {fname}: {graded.size}")


if __name__ == "__main__":
    main()

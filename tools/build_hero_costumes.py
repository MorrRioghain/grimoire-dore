"""Extract 4 completely distinct heroic Gustave Dore mage costume models (zero palette swaps, zero mobs)."""

from __future__ import annotations

from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageEnhance

BRAIN = Path(r"C:\Users\mbora\.gemini\antigravity\brain\054ff0a4-9ae9-4070-a323-5933b4f32041")
SKINS_DIR = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets\skins")

HERO_MODELS = {
    "hero_occult_pilgrim.png": "occult_pilgrim_mage_engraving_1798038229951.jpg",
    "hero_astral_archmage.png": "astral_archmage_engraving_1798043304465.jpg",
    "hero_plague_alchemist.png": "plague_mask_alchemist_1798043375978.jpg",
    "hero_abyssal_warlock.png": "abyssal_warlock_1798043371302.jpg",
}


def extract_hero_model(src_path: Path, target_h: int = 340) -> Image.Image:
    """High-res border flood-fill alpha extraction preserving all internal white engraving highlights."""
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
    bg_d = bg.copy()
    bg_d[1:, :] |= bg[:-1, :]
    bg_d[:-1, :] |= bg[1:, :]
    bg_d[:, 1:] |= bg[:, :-1]
    bg_d[:, :-1] |= bg[:, 1:]
    fringe = bg_d & (~bg)
    alpha[fringe] = np.minimum(alpha[fringe], np.clip((248.0 - lum[fringe]) * 3.4, 0, 255).astype(np.uint8))

    # Warm antique parchment engraving polish
    rgb = arr[:, :, :3].astype(np.float32)
    rgb[:, :, 0] = np.clip(rgb[:, :, 0] * 0.99 + 3.0, 0, 255)
    rgb[:, :, 1] = np.clip(rgb[:, :, 1] * 0.95 + 1.0, 0, 255)
    rgb[:, :, 2] = np.clip(rgb[:, :, 2] * 0.87, 0, 255)

    out = Image.fromarray(np.dstack([rgb.astype(np.uint8), alpha]), "RGBA")
    bbox = out.getbbox()
    if bbox:
        out = out.crop(bbox)
    aspect = out.width / max(1, out.height)
    out = out.resize((max(32, int(round(target_h * aspect))), target_h), Image.Resampling.LANCZOS)

    r, g, b, a = out.split()
    rgb_img = ImageEnhance.Contrast(Image.merge("RGB", (r, g, b))).enhance(1.16)
    rgb_img = ImageEnhance.Sharpness(rgb_img).enhance(1.25)
    r, g, b = rgb_img.split()
    return Image.merge("RGBA", (r, g, b, a))


def main() -> None:
    SKINS_DIR.mkdir(parents=True, exist_ok=True)
    # Remove old palette-swap files
    for old in SKINS_DIR.glob("*.png"):
        if old.name not in HERO_MODELS:
            old.unlink(missing_ok=True)
    for out_name, src_name in HERO_MODELS.items():
        img = extract_hero_model(BRAIN / src_name, 340)
        img.save(SKINS_DIR / out_name)
        print(f"Built {out_name}: {img.size}")


if __name__ == "__main__":
    main()

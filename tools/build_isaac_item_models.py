"""Generate 10 bespoke Gustave Dore engraved relic item models + ornate stone pedestal (`assets/items/`)."""

from __future__ import annotations

import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ITEMS_DIR = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets\items")

INK = (14, 12, 16, 255)
CHARCOAL = (48, 44, 48, 255)
STONE = (108, 100, 94, 255)
PARCH = (224, 212, 190, 255)
GOLD = (232, 184, 78, 255)
GOLD_HI = (255, 238, 178, 255)
CRIMSON = (196, 34, 48, 255)
CRIMSON_DARK = (108, 18, 28, 255)
SILVER = (182, 212, 222, 255)
EMERALD = (118, 206, 98, 255)
VIOLET = (174, 108, 228, 255)
EMBER = (232, 112, 42, 255)


def hatch(img: Image.Image) -> Image.Image:
    arr = np.array(img, dtype=np.uint8)
    h, w, _ = arr.shape
    yy, xx = np.mgrid[0:h, 0:w]
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    m = ((xx + yy) % 4 == 0) & (arr[:, :, 3] > 20) & (lum < 175)
    for c in range(3):
        arr[:, :, c] = np.where(m, (arr[:, :, c] * 0.55).astype(np.uint8), arr[:, :, c])
    return Image.fromarray(arr, "RGBA")


def build_pedestal() -> None:
    img = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # Ornate tiered Gothic reliquary altar pedestal
    d.polygon([(8, 94), (88, 94), (80, 78), (16, 78)], fill=CHARCOAL, outline=INK)
    d.rectangle([22, 24, 74, 78], fill=STONE, outline=INK, width=2)
    # Recessed gothic arch niche on front of pedestal
    d.polygon([(32, 74), (32, 42), (48, 30), (64, 42), (64, 74)], fill=INK, outline=PARCH)
    d.line([(48, 36), (48, 68)], fill=GOLD, width=2)
    d.line([(38, 50), (58, 50)], fill=GOLD, width=2)
    # Top stone slab with parchment bevel
    d.polygon([(6, 24), (90, 24), (82, 12), (14, 12)], fill=PARCH, outline=INK)
    d.rectangle([10, 20, 86, 26], fill=CHARCOAL, outline=INK)
    hatch(img).save(ITEMS_DIR / "pedestal.png")


def build_all_relics() -> None:
    S = 96
    # 1. Brimstone Chalice (ornate blood-filled gothic goblet)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(22, 22), (74, 22), (62, 54), (34, 54)], fill=GOLD, outline=INK)
    d.ellipse([22, 14, 74, 28], fill=CRIMSON, outline=INK, width=2)
    d.rectangle([43, 52, 53, 76], fill=GOLD, outline=INK, width=2)
    d.polygon([(28, 84), (68, 84), (58, 74), (38, 74)], fill=GOLD, outline=INK)
    d.polygon([(34, 24), (40, 24), (38, 46)], fill=CRIMSON)
    d.polygon([(56, 24), (62, 24), (60, 42)], fill=CRIMSON)
    hatch(im).save(ITEMS_DIR / "brimstone_chalice.png")

    # 2. The Inner Eye (all-seeing engraved eye with brass rays)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(12):
        a = i * (math.tau / 12.0)
        d.line([(48 + math.cos(a) * 28, 48 + math.sin(a) * 24), (48 + math.cos(a) * 44, 48 + math.sin(a) * 40)], fill=SILVER, width=2)
    d.polygon([(12, 48), (32, 28), (64, 28), (84, 48), (64, 68), (32, 68)], fill=PARCH, outline=INK)
    d.ellipse([32, 32, 64, 64], fill=SILVER, outline=INK, width=2)
    d.ellipse([40, 40, 56, 56], fill=INK)
    d.ellipse([44, 42, 50, 48], fill=GOLD_HI)
    hatch(im).save(ITEMS_DIR / "inner_eye.png")

    # 3. Spoon of Bending (telekinetic bent silver spoon with violet aura)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line([(26, 82), (44, 52), (56, 42), (62, 24)], fill=INK, width=9)
    d.line([(26, 82), (44, 52), (56, 42), (62, 24)], fill=SILVER, width=5)
    d.ellipse([48, 10, 78, 34], fill=SILVER, outline=INK, width=2)
    d.arc([20, 22, 76, 76], 30, 210, fill=VIOLET, width=3)
    hatch(im).save(ITEMS_DIR / "spoon_bender.png")

    # 4. Polyphemus Monocle (cracked brass monocle with chain)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([18, 14, 78, 74], fill=SILVER, outline=GOLD, width=6)
    d.ellipse([18, 14, 78, 74], outline=INK, width=2)
    d.line([(36, 22), (48, 44), (66, 54)], fill=INK, width=2)
    d.line([(48, 44), (32, 62)], fill=INK, width=2)
    d.line([(74, 56), (86, 86)], fill=GOLD, width=3)
    hatch(im).save(ITEMS_DIR / "polyphemus_monocle.png")

    # 5. Cricket's Censer (smoking ornate brass thurible)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line([(48, 8), (30, 44)], fill=SILVER, width=2)
    d.line([(48, 8), (66, 44)], fill=SILVER, width=2)
    d.ellipse([26, 38, 70, 78], fill=GOLD, outline=INK, width=2)
    d.ellipse([36, 48, 60, 66], fill=EMBER, outline=INK, width=2)
    d.polygon([(38, 84), (58, 84), (52, 76), (44, 76)], fill=GOLD, outline=INK)
    hatch(im).save(ITEMS_DIR / "crickets_censer.png")

    # 6. Sacred Heart Relic (radiant crowned bleeding heart)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(48, 84), (16, 46), (26, 24), (48, 36), (70, 24), (80, 46)], fill=CRIMSON, outline=INK)
    d.polygon([(38, 26), (48, 8), (58, 26)], fill=GOLD_HI, outline=INK)
    d.line([(20, 48), (76, 48)], fill=GOLD, width=3)
    d.line([(48, 28), (48, 74)], fill=GOLD, width=3)
    hatch(im).save(ITEMS_DIR / "sacred_heart.png")

    # 7. 20/20 Spectacles (twin brass pince-nez lenses)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([10, 32, 44, 66], fill=SILVER, outline=GOLD, width=4)
    d.ellipse([52, 32, 86, 66], fill=SILVER, outline=GOLD, width=4)
    d.arc([40, 38, 56, 54], 180, 360, fill=GOLD, width=4)
    d.line([(18, 42), (30, 54)], fill=GOLD_HI, width=2)
    d.line([(60, 42), (72, 54)], fill=GOLD_HI, width=2)
    hatch(im).save(ITEMS_DIR / "twenty_twenty.png")

    # 8. Ipecac Phial (bubbling emerald alchemical flask)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([40, 14, 56, 34], fill=PARCH, outline=INK, width=2)
    d.rectangle([38, 10, 58, 16], fill=GOLD, outline=INK, width=2)
    d.ellipse([20, 32, 76, 86], fill=CHARCOAL, outline=PARCH, width=3)
    d.pieslice([24, 36, 72, 82], 0, 180, fill=EMERALD)
    d.ellipse([36, 54, 48, 66], fill=GOLD_HI)
    d.ellipse([52, 46, 60, 54], fill=EMERALD)
    hatch(im).save(ITEMS_DIR / "ipecac_phial.png")

    # 9. Tiny Planet Astrolabe (brass armillary sphere)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([14, 14, 82, 82], outline=GOLD, width=4)
    d.ellipse([14, 32, 82, 64], outline=SILVER, width=3)
    d.ellipse([32, 14, 64, 82], outline=GOLD_HI, width=3)
    d.ellipse([38, 38, 58, 58], fill=SILVER, outline=INK, width=2)
    hatch(im).save(ITEMS_DIR / "tiny_planet.png")

    # 10. Soy Inkwell (engraved ink bottle & white feather quill)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(48, 44), (78, 10), (84, 20), (54, 50)], fill=PARCH, outline=INK)
    d.rectangle([34, 36, 56, 48], fill=GOLD, outline=INK, width=2)
    d.polygon([(22, 48), (68, 48), (74, 84), (16, 84)], fill=INK, outline=PARCH)
    d.rectangle([28, 58, 62, 74], fill=PARCH, outline=INK, width=1)
    hatch(im).save(ITEMS_DIR / "soy_inkwell.png")


def main() -> None:
    ITEMS_DIR.mkdir(parents=True, exist_ok=True)
    build_pedestal()
    build_all_relics()
    print(f"Built pedestal + {len(list(ITEMS_DIR.glob('*.png'))) - 1} engraved Isaac relic item models!")


if __name__ == "__main__":
    main()

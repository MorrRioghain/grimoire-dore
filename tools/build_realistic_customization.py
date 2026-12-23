"""Build a realistic, front-facing Gustave Dore customization kit from museum-grade
public-domain classical sculpture, Gothic plate armor, 18th-century cleric engravings,
and 15th-century woodcut swords — zero stickmen, zero disembodied hands!
"""

from __future__ import annotations

from collections import deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

REFS = Path(r"C:\Users\mbora\.gemini\antigravity\brain\054ff0a4-9ae9-4070-a323-5933b4f32041\scratch\commons_refs")
ASSETS = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets")
DOLL_DIR = ASSETS / "doll"
FPS_DIR = ASSETS / "fps"

W, H = 320, 440
CX = 160


def to_dore_engraving(
    img_rgba: Image.Image,
    tint: tuple[float, float, float] = (1.0, 0.95, 0.86),
    contrast: float = 1.38,
    hatch: bool = True,
) -> Image.Image:
    """Convert any photo or plate into a unified 19th-century Gustave Dore copperplate engraving."""
    r, g, b, a = img_rgba.split()
    gray = Image.merge("RGB", (r, g, b)).convert("L")
    gray = ImageEnhance.Contrast(gray).enhance(contrast)
    g_arr = np.array(gray, dtype=np.float32)
    a_arr = np.array(a, dtype=np.uint8)
    opaque = a_arr > 25

    # Sobel-like ink edge detection for crisp hand-etched outlines
    edges = np.array(gray.filter(ImageFilter.FIND_EDGES), dtype=np.float32)
    ink_lines = np.clip(edges / 115.0, 0.0, 1.0)
    val = np.clip(g_arr * (1.0 - ink_lines * 0.65), 10.0, 248.0)

    if hatch:
        h, w = val.shape
        yy, xx = np.mgrid[0:h, 0:w]
        h1 = ((xx + yy) % 4 == 0) & opaque & (val < 168)
        h2 = ((xx - yy) % 5 == 0) & opaque & (val < 105)
        val = np.where(h1, val * 0.56, val)
        val = np.where(h2, val * 0.58, val)

    rgb = np.zeros((*val.shape, 3), dtype=np.uint8)
    for c in range(3):
        rgb[:, :, c] = np.clip(val * tint[c], 0, 255).astype(np.uint8)
    return Image.fromarray(np.dstack([rgb, a_arr]), "RGBA")


def flood_remove_bg(img_rgb: Image.Image, thresh: float = 212.0) -> Image.Image:
    """Remove clean bright studio/paper background via border flood-fill."""
    arr = np.array(img_rgb.convert("RGBA"), dtype=np.uint8)
    h, w, _ = arr.shape
    lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]

    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()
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
    arr[:, :, 3] = alpha
    return Image.fromarray(arr, "RGBA")


def build_realistic_base_body() -> None:
    """Extract the realistic front-facing classical marble figure (Doryphoros) and engrave it in Dore style."""
    src = Image.open(REFS / "doryphoros_front.jpg").convert("RGB")
    arr = np.array(src, dtype=np.float32)
    h, w, _ = arr.shape

    # Doryphoros is pale low-saturation marble against reddish brick (top) and dark speckled stone (bottom)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    sat = (np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b))

    # Marble mask: strict pale marble (lum > 138, low sat) + keep ONLY the single connected component of the statue!
    yy, xx = np.mgrid[0:h, 0:w]
    marble = (lum > 138) & (sat < 30) & (xx > w * 0.13) & (xx < w * 0.92) & (yy < h * 0.95)
    marble &= ~((xx < w * 0.33) & (yy > h * 0.56))  # remove marble support stump
    marble &= ~((xx > w * 0.21) & (xx < w * 0.31) & (yy > h * 0.45) & (yy < h * 0.53))  # remove strut

    # BFS connected component seeded at chest center -> eliminates 100% of background brick mortar specks!
    seed_y, seed_x = int(h * 0.32), int(w * 0.50)
    keep = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque([(seed_y, seed_x)])
    keep[seed_y, seed_x] = True
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not keep[ny, nx] and marble[ny, nx]:
                keep[ny, nx] = True
                q.append((ny, nx))

    m_img = Image.fromarray((keep.astype(np.uint8) * 255), "L")
    m_img = m_img.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3))
    m_arr = np.array(m_img, dtype=np.uint8)

    rgba = np.dstack([arr.astype(np.uint8), m_arr])
    fig = Image.fromarray(rgba, "RGBA")
    bbox = fig.getbbox()
    if bbox:
        fig = fig.crop(bbox)

    # Fit cleanly to 320x440 paper-doll canvas (feet at y=424, head top at y=36 -> height=388)
    fw, fh = fig.size
    target_h = 388
    target_w = max(40, int(round(fw * (target_h / max(1, fh)))))
    fig = fig.resize((target_w, target_h), Image.Resampling.LANCZOS)
    fig = to_dore_engraving(fig, tint=(0.98, 0.93, 0.84), contrast=1.45, hatch=True)

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    canvas.paste(fig, (CX - target_w // 2, 424 - target_h), fig)

    # Modest engraved dark linen breechcloth over pelvic area so base template is game-appropriate
    d = ImageDraw.Draw(canvas)
    cloth = [(CX - 34, 206), (CX + 26, 206), (CX + 22, 240), (CX - 4, 250), (CX - 30, 238)]
    d.polygon(cloth, fill=(48, 43, 44, 255), outline=(14, 12, 16, 255))
    for cy in range(212, 244, 5):
        d.line([(CX - 28, cy), (CX + 22, cy)], fill=(22, 18, 22, 200), width=1)

    canvas.save(DOLL_DIR / "base_body.png")


def build_realistic_armor_and_robes() -> None:
    """Extract REAL museum Gothic plate armor, 18th-c cleric robes, and clean 15th-c swords."""
    # 1. REAL Metropolitan Museum Gothic Plate Armor (unlabeled, clean studio background)
    met_raw = Image.open(REFS / "met_gothic_clean.jpg").convert("RGB")
    met = flood_remove_bg(met_raw, thresh=202.0)
    # Remove floor shadow at very bottom (y > 0.94)
    mw, mh = met.size
    met_arr = np.array(met)
    met_arr[int(mh * 0.95):, :, 3] = 0
    met = Image.fromarray(met_arr, "RGBA")
    mb = met.getbbox()
    if mb:
        met = met.crop(mb)
    met_dore = to_dore_engraving(met, tint=(0.92, 0.90, 0.88), contrast=1.55, hatch=True)

    # Split MET Gothic armor into aligned Helmet (top 20%) and Full Plate Armor (20%..100%)
    mw, mh = met_dore.size
    sallet = met_dore.crop((0, 0, mw, int(mh * 0.21)))
    sb = sallet.getbbox()
    if sb:
        sallet = sallet.crop(sb)
    sw, sh = sallet.size
    sal_h = 88
    sal_res = sallet.resize((int(sw * (sal_h / max(1, sh))), sal_h), Image.Resampling.LANCZOS)
    sal_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sal_canvas.paste(sal_res, (CX - sal_res.width // 2 - 4, 28), sal_res)
    sal_canvas.save(DOLL_DIR / "hat_iron_capirote.png")

    # Gothic Plate Cuirass + Pauldrons + Gauntlets (20%..62% of MET armor)
    plate_upper = met_dore.crop((0, int(mh * 0.19), mw, int(mh * 0.62)))
    pb = plate_upper.getbbox()
    if pb:
        plate_upper = plate_upper.crop(pb)
    pw, ph = plate_upper.size
    pl_h = 188
    pl_res = plate_upper.resize((int(pw * (pl_h / max(1, ph))), pl_h), Image.Resampling.LANCZOS)
    pl_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pl_canvas.paste(pl_res, (CX - pl_res.width // 2, 92), pl_res)
    pl_canvas.save(DOLL_DIR / "armor_ribbed_cuirass.png")

    # Full Gothic Plate Suit (upper + greaves/sabatons, 19%..100% of MET armor)
    plate_full = met_dore.crop((0, int(mh * 0.19), mw, mh))
    pfb = plate_full.getbbox()
    if pfb:
        plate_full = plate_full.crop(pfb)
    pfw, pfh = plate_full.size
    pf_h = 330
    pf_res = plate_full.resize((int(pfw * (pf_h / max(1, pfh))), pf_h), Image.Resampling.LANCZOS)
    pf_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pf_canvas.paste(pf_res, (CX - pf_res.width // 2, 96), pf_res)
    pf_canvas.save(DOLL_DIR / "armor_barbed_pauldrons.png")

    # Gilded/Aged Bronze Gothic Plate variant (Reliquary Plate)
    bronze_plate = to_dore_engraving(plate_upper, tint=(1.12, 0.92, 0.62), contrast=1.5, hatch=True)
    br_res = bronze_plate.resize((int(pw * (pl_h / max(1, ph))), pl_h), Image.Resampling.LANCZOS)
    br_canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    br_canvas.paste(br_res, (CX - br_res.width // 2, 92), br_res)
    br_canvas.save(DOLL_DIR / "armor_reliquary_harness.png")

    # 2. REAL 18th-Century Copperplate Engraved Cleric Robes & Wide-Brimmed Hat (monk_robe.jpg)
    monk_raw = Image.open(REFS / "monk_robe.jpg").convert("RGB")
    rw, rh = monk_raw.size
    # Crop inside the printed plate border
    monk_inner = monk_raw.crop((int(rw * 0.16), int(rh * 0.09), int(rw * 0.84), int(rh * 0.86)))
    monk_rgba = flood_remove_bg(monk_inner, thresh=148.0)
    # Remove ground hill at bottom (y > 0.88 of inner)
    m_arr = np.array(monk_rgba)
    ih, iw, _ = m_arr.shape
    m_arr[int(ih * 0.88):, :, 3] = 0
    monk_clean = Image.fromarray(m_arr, "RGBA")
    mcb = monk_clean.getbbox()
    if mcb:
        monk_clean = monk_clean.crop(mcb)
    cw, ch = monk_clean.size

    # Extract Wide-Brimmed Pilgrim Hat (top 14% of cleric)
    cleric_hat = monk_clean.crop((0, 0, cw, int(ch * 0.15)))
    chb = cleric_hat.getbbox()
    if chb:
        cleric_hat = cleric_hat.crop(chb)
    chw, chh = cleric_hat.size
    hat_w = 136
    hat_res = cleric_hat.resize((hat_w, max(24, int(chh * (hat_w / max(1, chw))))), Image.Resampling.LANCZOS)
    hat_res = to_dore_engraving(hat_res, tint=(0.94, 0.90, 0.84), contrast=1.3, hatch=False)
    hc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    hc.paste(hat_res, (CX - hat_res.width // 2, 24), hat_res)
    hc.save(DOLL_DIR / "hat_witch_mitre.png")

    # Extract Cleric Liturgical Robes (below neck: 18%..100%)
    cleric_robe = monk_clean.crop((0, int(ch * 0.17), cw, ch))
    crb = cleric_robe.getbbox()
    if crb:
        cleric_robe = cleric_robe.crop(crb)
    crw, crh = cleric_robe.size
    robe_h = 330
    robe_base = cleric_robe.resize((int(crw * (robe_h / max(1, crh))), robe_h), Image.Resampling.LANCZOS)

    for fname, tint in (
        ("robe_inquisitor_trench.png", (0.85, 0.82, 0.84)),
        ("robe_pilgrim_cassock.png", (1.02, 0.95, 0.84)),
        ("robe_ossuary_shroud.png", (1.28, 0.56, 0.58)),
        ("robe_anchorite_mantle.png", (1.22, 1.04, 0.68)),
    ):
        r_img = to_dore_engraving(robe_base, tint=tint, contrast=1.28, hatch=False)
        rc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rc.paste(r_img, (CX - r_img.width // 2, 92), r_img)
        rc.save(DOLL_DIR / fname)

    # 3. REAL 15th-Century Woodcut Engraved Longsword (longsword.jpg — ZERO HANDS ATTACHED!)
    sw_raw = Image.open(REFS / "longsword.jpg").convert("RGB")
    sw_rgba = flood_remove_bg(sw_raw, thresh=215.0)
    # Rotate vertical (tip pointing UP, pommel DOWN)
    sw_vert = sw_rgba.rotate(-90, resample=Image.Resampling.BICUBIC, expand=True)
    svb = sw_vert.getbbox()
    if svb:
        sw_vert = sw_vert.crop(svb)
    sw_dore = to_dore_engraving(sw_vert, tint=(1.02, 0.98, 0.90), contrast=1.45, hatch=False)

    # Paper-doll Greatsword: clean upright blade beside the character's right hand (ZERO disembodied hands!)
    svw, svh = sw_dore.size
    doll_gs_h = 260
    doll_gs = sw_dore.resize((max(24, int(svw * (doll_gs_h / max(1, svh)))), doll_gs_h), Image.Resampling.LANCZOS)
    gsc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gsc.paste(doll_gs, (CX + 68 - doll_gs.width // 2, 232 - doll_gs.height // 2), doll_gs)
    gsc.save(DOLL_DIR / "weapon_greatsword.png")

    # Paper-doll Dagger: compact clean engraved blade beside right hand
    doll_dg_h = 138
    doll_dg = sw_dore.resize((max(18, int(svw * (doll_dg_h / max(1, svh)))), doll_dg_h), Image.Resampling.LANCZOS)
    dgc = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dgc.paste(doll_dg, (CX + 64 - doll_dg.width // 2, 250 - doll_dg.height // 2), doll_dg)
    dgc.save(DOLL_DIR / "weapon_dagger.png")

    # FPS Viewmodel Greatsword & Dagger (tilted cleanly in first-person — ZERO disembodied hands!)
    fps_gs = sw_dore.rotate(24, resample=Image.Resampling.BICUBIC, expand=True)
    fgb = fps_gs.getbbox()
    if fgb:
        fps_gs = fps_gs.crop(fgb)
    fgw, fgh = fps_gs.size
    fps_gs.resize((max(40, int(fgw * (430 / max(1, fgh)))), 430), Image.Resampling.LANCZOS).save(FPS_DIR / "vm_greatsword.png")

    fps_dg = sw_dore.rotate(30, resample=Image.Resampling.BICUBIC, expand=True)
    fdb = fps_dg.getbbox()
    if fdb:
        fps_dg = fps_dg.crop(fdb)
    fdw, fdh = fps_dg.size
    fps_dg.resize((max(36, int(fdw * (300 / max(1, fdh)))), 300), Image.Resampling.LANCZOS).save(FPS_DIR / "vm_dagger.png")


def main() -> None:
    DOLL_DIR.mkdir(parents=True, exist_ok=True)
    FPS_DIR.mkdir(parents=True, exist_ok=True)
    build_realistic_base_body()
    build_realistic_armor_and_robes()
    print("Built realistic front-facing Dore base body, MET Gothic armor, 18th-c cleric robes, and hand-free 15th-c longsword!")


if __name__ == "__main__":
    main()

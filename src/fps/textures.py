"""High-resolution procedural Gustave Dore Gothic textures for 3D lairs, mobs, bosses, and items."""

from __future__ import annotations

import math
import numpy as np


def _hash2(x: np.ndarray, y: np.ndarray, seed: int = 0) -> np.ndarray:
    h = (x.astype(np.int64) * 374761393 + y.astype(np.int64) * 668265263 + int(seed) * 1442695041) & 0x7FFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0x7FFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def _fbm(size: int, seed: int = 0) -> np.ndarray:
    """Fast tileable value-noise FBM in [0, 1]."""
    out = np.zeros((size, size), dtype=np.float32)
    amp = 0.5
    for freq in (4, 8, 16, 32):
        gx = np.linspace(0, freq, size, endpoint=False)
        gy = np.linspace(0, freq, size, endpoint=False)
        ix = np.floor(gx).astype(np.int32)
        iy = np.floor(gy).astype(np.int32)
        fx = gx - ix
        fy = gy - iy
        sx = fx * fx * (3.0 - 2.0 * fx)
        sy = fy * fy * (3.0 - 2.0 * fy)
        x0 = ix[None, :] % freq
        x1 = (x0 + 1) % freq
        y0 = iy[:, None] % freq
        y1 = (y0 + 1) % freq
        c00 = _hash2(x0, y0, seed + freq)
        c10 = _hash2(x1, y0, seed + freq)
        c01 = _hash2(x0, y1, seed + freq)
        c11 = _hash2(x1, y1, seed + freq)
        nx0 = c00 * (1.0 - sx[None, :]) + c10 * sx[None, :]
        nx1 = c01 * (1.0 - sx[None, :]) + c11 * sx[None, :]
        out += (nx0 * (1.0 - sy[:, None]) + nx1 * sy[:, None]) * amp
        amp *= 0.5
    return np.clip(out, 0.0, 1.0)


def _to_rgb_bytes(arr: np.ndarray) -> bytes:
    return np.clip(arr * 255.0, 0, 255).astype(np.uint8).tobytes()


def _relief(rgb, height):
    # Raking light from upper left, with a restrained shadow at the cut.
    relief = (np.roll(height, 1, axis=0) - np.roll(height, -1, axis=0)
              + np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1))
    return _to_rgb_bytes(rgb + np.clip(relief, -.16, .16)[..., None])


def make_floor_flagstone_tex(size: int = 256) -> bytes:
    """Blue-black marble, pale veins, brass compass inlaid at slab junctions."""
    y, x = np.mgrid[:size, :size] / size
    n = _fbm(size, 11)
    grain = _fbm(size, 63)
    u, v = (x*2) % 1, (y*2) % 1
    edge = np.minimum.reduce([u, v, 1-u, 1-v])
    seam = np.clip((edge-.009)*76 + .8*(n-.5), 0, 1)
    vein = np.exp(-60*np.abs(grain + n*.32 - .58))
    lum = .19 + n*.19 + vein*.085 + .035*((x>.5)^(y>.5))
    stone = lum[...,None]*[.81,.92,1.06]
    dx, dy = np.abs(x-.5), np.abs(y-.5)
    r = np.hypot(dx,dy)
    star = np.maximum(dx,dy)+3*np.minimum(dx,dy)
    inlay = (np.abs(star-.19)<.009) | (np.abs(r-.115)<.004) | (r<.027)
    rgb = stone*(.32+.68*seam[...,None])
    rgb[inlay] = (n[inlay,None]*.4+.59)*[.81,.61,.31]
    return _relief(rgb, seam*.099+grain*.14+inlay*.06)


def make_ashlar_wall_tex(size: int = 256) -> bytes:
    """Recessed lancet and quatrefoil carved into staggered limestone."""
    y, x = np.mgrid[:size, :size] / size
    n = _fbm(size, 23)
    row = np.floor(y*12)
    u = (x*2 + .5*(row%2))%1
    v = y*12%1
    joint = np.minimum(np.minimum(u,1-u), np.minimum(v,1-v)*.57)
    block = np.clip((joint-.008+(n-.45)*.018)*63, 0, 1)
    shade = _hash2(np.floor(x*2+.5*(row%2)),row,7)
    dx = np.abs(x-.5)
    arch = np.hypot(dx+.31, np.maximum(y-.52,0)*2.2)-.63
    dist = np.maximum(arch, (.12-y)*2)
    # Clover relief in the spandrel
    dy = np.abs(y-.581)*3.6
    leaf = np.hypot(np.maximum(dx,dy)-.082, np.minimum(dx,dy))-.083
    frame = (np.abs(dist)<.024) | (np.abs(dist-.084)<.017) | (np.abs(leaf)<.012)
    depth = .09*block + .09*(dist>0) + .08*frame + .06*n
    lum = (.20+.135*n+.067*shade)*(.52+.48*block)*(.74+.26*(dist>0))
    lum *= .64+.36*np.clip(y*5,0,1)
    stone = lum[...,None]*[.99,.975,1.05]
    stone[frame] = (.33+.22*n[frame,None])*[1,.89,.72]
    return _relief(stone,depth)


def make_pillar_tex(size: int = 256) -> bytes:
    """Clustered basalt shafts with braided gold collars."""
    y, x = np.mgrid[:size, :size]/size
    n = _fbm(size,31)
    flute = np.sqrt(np.maximum(0,1-((x*5%1)*2-1)**2))
    stone = (.115+.154*flute+.132*n)[...,None]*[.85,.93,1.05]
    t = np.minimum(y,1-y)
    collar = (t>.075)&(t<.155)
    braid = np.abs(np.abs(t-.115)-.024*np.cos(math.tau*x*4))
    trim = (np.abs(t-.072)<.006)|(np.abs(t-.157)<.006)|(collar&(braid<.006))
    stone[collar] *= .58
    stone[trim] = (.56+.39*n[trim,None])*[.94,.69,.32]
    return _relief(stone, .14*flute+trim*.08+collar*.12)


def make_ossuary_tex(size: int = 256) -> bytes:
    """Catacomb skull-and-bone ossuary niches bound in dark iron."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = _fbm(size, seed=47)
    nx = (xx * 4.0) % 1.0 - 0.5
    ny = (yy * 4.0) % 1.0 - 0.5
    rad = np.sqrt(nx * nx + ny * ny)
    skull = rad < 0.34
    eye_l = np.sqrt((nx + 0.12) ** 2 + (ny + 0.04) ** 2) < 0.075
    eye_r = np.sqrt((nx - 0.12) ** 2 + (ny + 0.04) ** 2) < 0.075
    nose = (np.abs(nx) < 0.035) & (ny > -0.14) & (ny < -0.04)
    iron_bar = (np.abs(xx - 0.5) < 0.025) | (np.abs(yy - 0.5) < 0.025)

    shade = np.clip(1.0 - rad * 1.9, 0.0, 1.0)
    r = np.where(skull, 0.52 + shade * 0.30 + (n - 0.5) * 0.10, 0.12 + n * 0.08)
    g = np.where(skull, 0.46 + shade * 0.26 + (n - 0.5) * 0.10, 0.10 + n * 0.07)
    b = np.where(skull, 0.38 + shade * 0.20 + (n - 0.5) * 0.08, 0.12 + n * 0.07)

    hollow = eye_l | eye_r | nose
    r = np.where(hollow, 0.05, r)
    g = np.where(hollow, 0.04, g)
    b = np.where(hollow, 0.06, b)

    r = np.where(iron_bar, 0.18, r)
    g = np.where(iron_bar, 0.17, g)
    b = np.where(iron_bar, 0.20, b)
    return _to_rgb_bytes(np.stack([r, g, b], axis=2))


def make_bookshelf_tex(size: int = 256) -> bytes:
    """Gothic oak scriptorium shelves packed with multicolored leather-bound grimoires."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = _fbm(size, seed=59)
    shelf_y = (yy * 5.0) % 1.0
    is_plank = (shelf_y < 0.12) | (shelf_y > 0.92)

    book_col_i = np.floor(xx * 18.0).astype(np.int32)
    shelf_row_i = np.floor(yy * 5.0).astype(np.int32)
    bh = _hash2(book_col_i, shelf_row_i, 99)
    bx = (xx * 18.0) % 1.0
    gap = (bx < 0.08) | (shelf_y > 0.72 + bh * 0.18)

    # Rich medieval binding colors: crimson, sapphire, emerald, gold, plum, russet
    palette = np.array([
        [0.58, 0.14, 0.16],
        [0.16, 0.28, 0.56],
        [0.16, 0.42, 0.26],
        [0.64, 0.46, 0.16],
        [0.42, 0.18, 0.44],
        [0.48, 0.28, 0.18],
    ], dtype=np.float32)
    idx = (book_col_i * 7 + shelf_row_i * 13) % len(palette)
    col = palette[idx] * (0.78 + 0.35 * np.sin(bx * math.pi))[..., None]
    # Gold spine band
    band = (np.abs(shelf_y - 0.35) < 0.03) | (np.abs(shelf_y - 0.62) < 0.03)
    col = np.where(band[..., None], np.array([0.82, 0.66, 0.28], dtype=np.float32), col)
    col = np.where(gap[..., None], np.array([0.07, 0.06, 0.08], dtype=np.float32), col)

    wood = np.stack([0.28 + n * 0.12, 0.18 + n * 0.08, 0.11 + n * 0.05], axis=2)
    out = np.where(is_plank[..., None], wood, col)
    return _to_rgb_bytes(out)


def make_stained_glass_tex(size: int = 256) -> bytes:
    """Luminous multicolored Gothic stained-glass lancet & rose window framed in iron tracery."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = _fbm(size, seed=71)
    dx = xx - 0.5
    dy = yy - 0.58
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)

    # Rose window petals & lancet panes
    sector = np.floor((ang + math.pi) / (math.tau / 12.0)).astype(np.int32)
    ring = np.floor(rad * 10.0).astype(np.int32)
    lead = (
        (np.abs((ang + math.pi) % (math.tau / 12.0) - (math.tau / 24.0)) > (math.tau / 24.0 - 0.04))
        | (np.abs((rad * 10.0) % 1.0 - 0.5) > 0.44)
        | (xx < 0.08) | (xx > 0.92) | (yy < 0.08) | (yy > 0.92)
    )

    glass_pal = np.array([
        [0.88, 0.18, 0.24],  # Ruby
        [0.20, 0.48, 0.92],  # Sapphire
        [0.96, 0.72, 0.18],  # Solar gold
        [0.58, 0.22, 0.82],  # Amethyst
        [0.18, 0.74, 0.58],  # Emerald-teal
    ], dtype=np.float32)
    gidx = (sector + ring * 2) % len(glass_pal)
    col = glass_pal[gidx] * (0.72 + 0.35 * n)[..., None]

    # Lower lancet vertical stained glass bars
    lower = yy < 0.36
    l_idx = np.floor(xx * 6.0).astype(np.int32) % len(glass_pal)
    l_lead = ((xx * 6.0) % 1.0 < 0.09) | ((yy * 8.0) % 1.0 < 0.08)
    l_col = glass_pal[l_idx] * (0.68 + 0.30 * n)[..., None]
    col = np.where(lower[..., None], l_col, col)
    lead = lead | (lower & l_lead)

    # Dark stone frame outside arch
    col = np.where(lead[..., None], np.array([0.07, 0.065, 0.08], dtype=np.float32), col)
    return _to_rgb_bytes(col)


def make_boss_altar_wall_tex(size: int = 256) -> bytes:
    """Obsidian Boss Sanctum wall with gilded solar sunbursts & crimson velvet tapestry."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = _fbm(size, seed=83)
    in_tapestry = (xx > 0.22) & (xx < 0.78) & (yy > 0.12) & (yy < 0.90)
    border = (
        ((np.abs(xx - 0.22) < 0.03) | (np.abs(xx - 0.78) < 0.03)) & (yy > 0.10) & (yy < 0.92)
    ) | (((np.abs(yy - 0.12) < 0.03) | (np.abs(yy - 0.90) < 0.03)) & (xx > 0.20) & (xx < 0.80))

    dx, dy = xx - 0.5, yy - 0.54
    rad = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(dy, dx)
    sun = (rad < 0.11) | ((rad < 0.23) & (np.sin(ang * 12.0) > 0.62))

    stone = np.stack([0.16 + n * 0.10, 0.14 + n * 0.09, 0.18 + n * 0.10], axis=2)
    velvet = np.stack([0.52 + n * 0.18, 0.09 + n * 0.04, 0.14 + n * 0.06], axis=2)
    gold = np.stack([0.92 + n * 0.08, 0.72 + n * 0.10, 0.24 + n * 0.06], axis=2)

    out = np.where(in_tapestry[..., None], velvet, stone)
    out = np.where((border | sun)[..., None], gold, out)
    return _to_rgb_bytes(out)


def make_vaulted_ceiling_tex(size: int = 256) -> bytes:
    """Ribbed Gothic groin-vault ceiling with gilded keystone bosses & deep starry fresco."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = _fbm(size, seed=97)
    d1 = np.abs(xx - yy)
    d2 = np.abs(xx + yy - 1.0)
    rib = (d1 < 0.055) | (d2 < 0.055) | (xx < 0.04) | (xx > 0.96) | (yy < 0.04) | (yy > 0.96)
    boss = np.sqrt((xx - 0.5) ** 2 + (yy - 0.5) ** 2) < 0.09
    stars = _hash2((xx * 64).astype(np.int32), (yy * 64).astype(np.int32), 123) > 0.988

    r = 0.12 + n * 0.10
    g = 0.13 + n * 0.11
    b = 0.22 + n * 0.14
    r = np.where(stars, 0.92, r)
    g = np.where(stars, 0.84, g)
    b = np.where(stars, 0.55, b)

    r = np.where(rib, 0.34 + n * 0.12, r)
    g = np.where(rib, 0.31 + n * 0.10, g)
    b = np.where(rib, 0.28 + n * 0.10, b)

    r = np.where(boss, 0.88, r)
    g = np.where(boss, 0.68, g)
    b = np.where(boss, 0.24, b)
    return _to_rgb_bytes(np.stack([r, g, b], axis=2))


# ---------------------------------------------------------------------------
# Triplanar Mob, Boss & Material Textures (256x256)
# ---------------------------------------------------------------------------
def make_mob_armor_tex(kind: str, size: int = 256) -> bytes:
    """Rich surface texture mapped via seam-free triplanar shading onto 3D mob/boss meshes."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    n = _fbm(size, seed=sum(map(ord, kind)) & 0xFFFF)
    n2 = _fbm(size, seed=(sum(map(ord, kind)) + 37) & 0xFFFF)

    if kind == "censer_knight":
        # Hammered blackened iron plate + brass filigree trim & rivets
        plate_seam = ((yy * 4.0) % 1.0 < 0.05) | ((xx * 4.0) % 1.0 < 0.04)
        filigree = (np.abs(((yy * 4.0) % 1.0) - 0.12) < 0.03)
        base = 0.28 + n * 0.22
        r = np.where(filigree, 0.85, base * 0.95)
        g = np.where(filigree, 0.64, base * 0.96)
        b = np.where(filigree, 0.24, base * 1.05)
        r = np.where(plate_seam, 0.08, r)
        g = np.where(plate_seam, 0.08, g)
        b = np.where(plate_seam, 0.10, b)
    elif kind == "gargoyle":
        # Cracked weathered obsidian-basalt stone with glowing arcane rune fissures
        crack = np.abs(n - 0.5) < 0.022
        stone = 0.24 + n2 * 0.24
        r = np.where(crack, 0.20, stone * 0.88)
        g = np.where(crack, 0.82, stone * 0.92)
        b = np.where(crack, 0.72, stone * 0.98)
    elif kind == "ink_wraith":
        # Tattered calligraphic parchment & swirling indigo-violet void ink
        swirl = np.sin((xx * 6.0 + n * 2.5) * math.tau) * np.cos((yy * 6.0 - n2 * 2.5) * math.tau)
        ink = swirl > 0.38
        r = np.where(ink, 0.26, 0.68 + n * 0.18)
        g = np.where(ink, 0.14, 0.62 + n * 0.16)
        b = np.where(ink, 0.48, 0.54 + n * 0.14)
    elif kind == "eclipse_warden":
        # Tarnished cathedral gold & obsidian reliquary plate with solar etching
        band = np.sin(yy * math.tau * 6.0 + n * 1.2) > 0.45
        r = np.where(band, 0.94, 0.24 + n * 0.14)
        g = np.where(band, 0.72, 0.20 + n * 0.12)
        b = np.where(band, 0.22, 0.22 + n * 0.12)
    elif kind == "hollow_engraver":
        # Etched bronze-copperplate armor with glowing crimson-magenta incisions
        etch = np.abs(np.sin((xx * 10.0 + yy * 5.0 + n * 2.0) * math.pi)) < 0.08
        r = np.where(etch, 0.92, 0.44 + n * 0.20)
        g = np.where(etch, 0.18, 0.30 + n * 0.14)
        b = np.where(etch, 0.44, 0.28 + n * 0.12)
    else:
        # Carved cathedral marble / metallic patina for pedestals & artifacts
        vein = np.abs(np.sin((xx * 3.0 + yy * 2.0 + n * 3.5) * math.pi)) < 0.07
        r = np.where(vein, 0.42, 0.76 + n2 * 0.16)
        g = np.where(vein, 0.38, 0.73 + n2 * 0.16)
        b = np.where(vein, 0.34, 0.68 + n2 * 0.14)

    return _to_rgb_bytes(np.stack([r, g, b], axis=2))


def campaign_floor(stage, size):
    if stage < 4:
        return make_floor_flagstone_tex(size)
    y,x = np.mgrid[:size,:size] / size
    noise = _fbm(size,100+stage)
    if stage == 4:
        # Sea glass, cut into overlapping scallops
        d = np.minimum.reduce([np.hypot((x*3+i*.5)%1-.5,(y*3+i*.5)%1) for i in range(2)])
        rgb = (.24+.28*noise+.07*np.sin(d*25))[...,None]*[.45,.91,1.06]
        rgb[np.abs(d-.44)<.012] = [.45,.68,.72]
    elif stage == 5:
        d = np.abs(noise-.49)
        rgb = (.11+.24*noise)[...,None]*[1.1,1,.93]
        rgb += np.exp(-75*d)[...,None]*[.83,.31,.055]
    elif stage == 6:
        u,v = (x+y)%1,(x-y)%1
        veins = np.minimum(abs(u-.5),abs(v-.5))
        rgb = (.16+.29*noise)[...,None]*[.68,.95,.71]
        rgb[veins<.016] *= .38
        rgb[np.abs(veins-.048)<.007] = [.5,.46,.24]
    else:
        r = np.hypot(x-.5,y-.5)
        angle = np.arctan2(y-.5,x-.5)
        rgb = (.12+.19*noise)[...,None]*[.76,.72,1.2]
        rgb[(abs(r-.39)<.005)|(abs(r-.19-.105*np.cos(8*angle))<.008)] = [.82,.64,.34]
        rgb[noise>.765] = [.67,.74,.98]
    return _relief(rgb,noise*.19)

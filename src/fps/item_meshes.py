"""Watertight 3D mesh decimation for Hunyuan3D .glb files + 8 sculpted 3D artifact meshes
(Book, Trident, Orb, Amulet, Chalice, Phial, Censer, Wand) + unique 3D enemy attachments.
"""

from __future__ import annotations

import math
import numpy as np
import trimesh


def decimate_watertight(mesh: trimesh.Trimesh, grid_res: int = 58) -> trimesh.Trimesh:
    """Fast, hole-free 3D vertex-clustering decimation preserving solid silhouettes & normals."""
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int32)
    if len(faces) <= 14000:
        return mesh

    vmin = verts.min(axis=0)
    vmax = verts.max(axis=0)
    span = np.maximum(1e-5, vmax - vmin)
    # Quantize vertices onto a 3D grid so nearby vertices merge without creating holes!
    q = np.floor(((verts - vmin) / span) * grid_res).astype(np.int32)
    keys = (q[:, 0].astype(np.int64) * 1000003 + q[:, 1].astype(np.int64) * 1009 + q[:, 2].astype(np.int64))
    _, inv, counts = np.unique(keys, return_inverse=True, return_counts=True)

    # Average positions per merged voxel cell
    n_new = len(counts)
    new_v = np.zeros((n_new, 3), dtype=np.float32)
    np.add.at(new_v, inv, verts)
    new_v /= counts[:, None].astype(np.float32)

    new_f = inv[faces]
    # Drop degenerate triangles where two vertices merged
    valid = (new_f[:, 0] != new_f[:, 1]) & (new_f[:, 1] != new_f[:, 2]) & (new_f[:, 2] != new_f[:, 0])
    new_f = new_f[valid]
    if len(new_f) < 100:
        return mesh
    return trimesh.Trimesh(vertices=new_v, faces=new_f, process=False)


def _cyl_y(radius: float, height: float, sections: int = 12) -> trimesh.Trimesh:
    """Create a Y-up cylinder (trimesh defaults to Z-axis)."""
    m = trimesh.creation.cylinder(radius=radius, height=height, sections=sections)
    m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi * 0.5, [1, 0, 0]))
    return m


def _cone_y(radius: float, height: float, sections: int = 12) -> trimesh.Trimesh:
    """Create a Y-up cone with base at y=0 and apex at y=+height."""
    m = trimesh.creation.cone(radius=radius, height=height, sections=sections)
    m.apply_transform(trimesh.transformations.rotation_matrix(-math.pi * 0.5, [1, 0, 0]))
    return m


# ---------------------------------------------------------------------------
# 8 Recognizable Sculpted 3D Artifact Meshes (Book, Trident, Orb, Amulet, ...)
# ---------------------------------------------------------------------------
def build_3d_book() -> trimesh.Trimesh:
    """Open V-shaped illuminated Gothic Grimoire with arched pages & spine."""
    parts = []
    # Spine
    spine = trimesh.creation.box(extents=[0.12, 0.08, 0.72])
    parts.append(spine)
    # Left & Right angled leather covers + thick white page blocks
    for s in (-1, 1):
        cov = trimesh.creation.box(extents=[0.46, 0.05, 0.72])
        cov.apply_transform(trimesh.transformations.rotation_matrix(-s * 0.28, [0, 0, 1]))
        cov.apply_translation([s * 0.24, 0.06, 0.0])
        parts.append(cov)
        pages = trimesh.creation.box(extents=[0.42, 0.09, 0.66])
        pages.apply_transform(trimesh.transformations.rotation_matrix(-s * 0.24, [0, 0, 1]))
        pages.apply_translation([s * 0.22, 0.12, 0.0])
        parts.append(pages)
    return trimesh.util.concatenate(parts)


def build_3d_trident() -> trimesh.Trimesh:
    """Tall ornate 3-pronged Gothic Trident."""
    parts = []
    shaft = _cyl_y(radius=0.045, height=1.15, sections=10)
    shaft.apply_translation([0, 0.575, 0])
    parts.append(shaft)
    bar = trimesh.creation.box(extents=[0.56, 0.07, 0.07])
    bar.apply_translation([0, 1.12, 0])
    parts.append(bar)
    # Center tall spear prong + 2 flanking barbed prongs
    mid = _cone_y(radius=0.06, height=0.48, sections=8)
    mid.apply_translation([0, 1.15, 0])
    parts.append(mid)
    for s in (-1, 1):
        prong = _cone_y(radius=0.05, height=0.38, sections=8)
        prong.apply_translation([s * 0.24, 1.15, 0])
        parts.append(prong)
    return trimesh.util.concatenate(parts)


def build_3d_orb() -> trimesh.Trimesh:
    """Celestial Astrolabe Orb: glowing sphere encircled by 2 tilted brass rings."""
    parts = [trimesh.creation.icosphere(subdivisions=2, radius=0.28)]
    for ax, ang in (([1, 0, 0], 0.45), ([0, 0, 1], -0.65)):
        ring = trimesh.creation.annulus(r_min=0.38, r_max=0.45, height=0.05, sections=20)
        ring.apply_transform(trimesh.transformations.rotation_matrix(ang, ax))
        parts.append(ring)
    return trimesh.util.concatenate(parts)


def build_3d_amulet() -> trimesh.Trimesh:
    """Carved Gothic Octagonal Reliquary Amulet with bail ring & raised central gem."""
    body = trimesh.creation.cylinder(radius=0.32, height=0.10, sections=8)
    gem = trimesh.creation.icosphere(subdivisions=1, radius=0.14)
    gem.apply_translation([0, 0, 0.07])
    gem_back = trimesh.creation.icosphere(subdivisions=1, radius=0.14)
    gem_back.apply_translation([0, 0, -0.07])
    bail = trimesh.creation.annulus(r_min=0.08, r_max=0.13, height=0.05, sections=12)
    bail.apply_translation([0, 0.38, 0])
    return trimesh.util.concatenate([body, gem, gem_back, bail])


def build_3d_chalice() -> trimesh.Trimesh:
    """Footed Gothic Brimstone Blood Chalice."""
    foot = _cone_y(radius=0.24, height=0.14, sections=12)
    stem = _cyl_y(radius=0.06, height=0.36, sections=10)
    stem.apply_translation([0, 0.30, 0])
    cup = _cone_y(radius=0.28, height=0.38, sections=14)
    cup.apply_transform(trimesh.transformations.rotation_matrix(math.pi, [1, 0, 0]))
    cup.apply_translation([0, 0.84, 0])
    return trimesh.util.concatenate([foot, stem, cup])


def build_3d_phial() -> trimesh.Trimesh:
    """Round-bottomed Alchemical Flask with narrow neck & cork."""
    bulb = trimesh.creation.icosphere(subdivisions=2, radius=0.28)
    bulb.apply_translation([0, 0.28, 0])
    neck = _cyl_y(radius=0.09, height=0.26, sections=10)
    neck.apply_translation([0, 0.60, 0])
    rim = _cyl_y(radius=0.13, height=0.06, sections=10)
    rim.apply_translation([0, 0.74, 0])
    return trimesh.util.concatenate([bulb, neck, rim])


def build_3d_censer() -> trimesh.Trimesh:
    """Hanging Cathedral Brass Thurible Censer."""
    orb = trimesh.creation.icosphere(subdivisions=2, radius=0.24)
    orb.apply_translation([0, 0.28, 0])
    spire = _cone_y(radius=0.18, height=0.28, sections=8)
    spire.apply_translation([0, 0.48, 0])
    chain = _cyl_y(radius=0.025, height=0.36, sections=6)
    chain.apply_translation([0, 0.90, 0])
    return trimesh.util.concatenate([orb, spire, chain])


def build_3d_wand() -> trimesh.Trimesh:
    """Telekinetic Engraved Arcane Scepter / Wand with crescent finial."""
    rod = _cyl_y(radius=0.04, height=0.95, sections=8)
    rod.apply_translation([0, 0.48, 0])
    fin = trimesh.creation.icosphere(subdivisions=1, radius=0.13)
    fin.apply_translation([0, 0.98, 0])
    ring = trimesh.creation.annulus(r_min=0.16, r_max=0.21, height=0.04, sections=14)
    ring.apply_translation([0, 0.98, 0])
    return trimesh.util.concatenate([rod, fin, ring])


# ---------------------------------------------------------------------------
# Unique Animated 3D Attachments for Enemies & Bosses
# ---------------------------------------------------------------------------
def build_solar_halo_mesh() -> trimesh.Trimesh:
    """Spinning 3D Solar Monstrance Halo with 16 sunburst rays (Eclipse Warden)."""
    parts = [trimesh.creation.annulus(r_min=0.40, r_max=0.50, height=0.06, sections=20)]
    for i in range(16):
        a = i * (math.tau / 16.0)
        h = 0.34 if i % 2 == 0 else 0.22
        sp = _cone_y(radius=0.045, height=h, sections=6)
        sp.apply_transform(trimesh.transformations.rotation_matrix(a - math.pi * 0.5, [0, 0, 1]))
        sp.apply_translation([math.cos(a) * 0.48, math.sin(a) * 0.48, 0.0])
        parts.append(sp)
    return trimesh.util.concatenate(parts)


def build_orbiting_plate_mesh() -> trimesh.Trimesh:
    """Floating engraved copperplate / scripture tablet (Hollow Engraver & Ink Wraith)."""
    rim = trimesh.creation.annulus(r_min=.132, r_max=.153, height=.026, sections=16)
    rim.apply_scale([.87, 1.3, 1])
    lozenge = trimesh.creation.icosphere(subdivisions=1, radius=.10)
    lozenge.apply_scale([.57, 1.46, .52])
    return trimesh.util.concatenate([rim, lozenge])


RELIC_MODEL_MAP: dict[str, str] = {
    "brimstone_chalice": "chalice",
    "inner_eye": "trident",
    "spoon_bender": "wand",
    "polyphemus_monocle": "orb",
    "crickets_censer": "censer",
    "sacred_heart": "amulet",
    "twenty_twenty": "amulet",
    "ipecac_phial": "phial",
    "tiny_planet": "orb",
    "soy_inkwell": "book",
}

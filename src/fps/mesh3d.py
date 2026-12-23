"""Lightweight 3D .obj mesh loader & Gustave Dore multi-angle turntable renderer (Meshy.ai ready)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Optional
import numpy as np
import pygame

from src.config import PALETTE

_MODELS_DIR = Path(__file__).resolve().parents[2] / "assets" / "models"


class Mesh3D:
    """Loads a Wavefront .obj mesh (e.g. exported from Meshy.ai) and renders shaded Dore 3D views."""

    def __init__(self, verts: np.ndarray, faces: list[tuple[int, int, int]]) -> None:
        # Center and normalize vertices to unit height [-0.5..0.5]
        vmin = verts.min(axis=0)
        vmax = verts.max(axis=0)
        center = (vmin + vmax) * 0.5
        span = max(1e-5, float((vmax - vmin).max()))
        self.verts = ((verts - center) / span).astype(np.float32)
        self.faces = faces

    @classmethod
    def load_obj(cls, path: Path) -> Optional["Mesh3D"]:
        if not path.is_file():
            return None
        verts: list[list[float]] = []
        faces: list[tuple[int, int, int]] = []
        try:
            for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("v "):
                    parts = line.split()
                    if len(parts) >= 4:
                        verts.append([float(parts[1]), float(parts[2]), float(parts[3])])
                elif line.startswith("f "):
                    idxs = [int(p.split("/")[0]) - 1 for p in line.split()[1:]]
                    for i in range(1, len(idxs) - 1):
                        faces.append((idxs[0], idxs[i], idxs[i + 1]))
        except (OSError, ValueError):
            return None
        if not verts or not faces:
            return None
        return cls(np.array(verts, dtype=np.float32), faces)

    def render_dore_view(self, yaw_rad: float, size: int = 160) -> pygame.Surface:
        """Rasterize the 3D mesh from `yaw_rad` with chiaroscuro flat-shading & ink outlines."""
        surf = pygame.Surface((size, size), pygame.SRCALPHA)
        cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)
        rot = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
        tv = self.verts @ rot.T

        light = np.array([-0.45, 0.65, 0.62], dtype=np.float32)
        light /= np.linalg.norm(light)

        draw_list: list[tuple[float, list[tuple[int, int]], tuple[int, int, int]]] = []
        scale = size * 0.86
        half = size * 0.5
        for i0, i1, i2 in self.faces:
            v0, v1, v2 = tv[i0], tv[i1], tv[i2]
            n = np.cross(v1 - v0, v2 - v0)
            nl = float(np.linalg.norm(n))
            if nl < 1e-6:
                continue
            n /= nl
            if n[2] <= 0.0:
                continue
            depth = float((v0[2] + v1[2] + v2[2]) / 3.0)
            lit = max(0.15, min(1.0, float(np.dot(n, light)) * 0.85 + 0.25))
            col = (
                int(PALETTE["parchment"][0] * lit),
                int(PALETTE["parchment"][1] * lit),
                int(PALETTE["parchment"][2] * lit),
            )
            pts = [
                (int(half + v0[0] * scale), int(half - v0[1] * scale)),
                (int(half + v1[0] * scale), int(half - v1[1] * scale)),
                (int(half + v2[0] * scale), int(half - v2[1] * scale)),
            ]
            draw_list.append((depth, pts, col))

        draw_list.sort(key=lambda item: item[0])
        for _, pts, col in draw_list:
            pygame.draw.polygon(surf, col, pts)
            pygame.draw.polygon(surf, PALETTE["ink_void"], pts, 1)
        return surf


class MeshyModelBank:
    """Caches 8-angle 3D turntables for any Meshy.ai .obj models placed in assets/models/."""

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir or _MODELS_DIR
        self._turntables: dict[str, list[pygame.Surface]] = {}
        self._load_available()

    def _load_available(self) -> None:
        if not self.models_dir.is_dir():
            return
        for obj_path in self.models_dir.glob("*.obj"):
            mesh = Mesh3D.load_obj(obj_path)
            if mesh is not None:
                self._turntables[obj_path.stem.lower()] = [
                    mesh.render_dore_view(i * (math.tau / 8.0), size=168) for i in range(8)
                ]

    def get_view(self, kind: str, rel_angle: float) -> Optional[pygame.Surface]:
        views = self._turntables.get(kind.lower())
        if not views:
            return None
        idx = int(round((rel_angle % math.tau) / (math.tau / 8.0))) % 8
        return views[idx]

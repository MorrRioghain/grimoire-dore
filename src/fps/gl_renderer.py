"""Hardware-accelerated OpenGL 3.3 (ModernGL) 3D engine with Gustave Dore GLSL shaders
and real GPU-animated Tencent Hunyuan3D-2 .glb enemy models.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Optional
import moderngl
import numpy as np
import pygame
import trimesh

from src.config import PALETTE
from src.fps.arc_fx import draw_arcs
from src.fps.seals import draw_seals
from src.fps.chapters import TINTS
from src.fps.textures import campaign_floor
from src.fps.effigies import KINDS, effigy
from src.fps.folio import TIERS, PAGES, RELIC_TIERS
from src.contracts import EnchantmentType, SpellId, WeaponType
from src.engine.art_loader import DoreArtAtlas
from src.fps.customization import CharacterCustomization
from src.fps.item_meshes import (
    RELIC_MODEL_MAP,
    build_3d_amulet,
    build_3d_book,
    build_3d_censer,
    build_3d_chalice,
    build_3d_orb,
    build_3d_phial,
    build_3d_trident,
    build_3d_wand,
    build_orbiting_plate_mesh,
    build_solar_halo_mesh,
    decimate_watertight,
)
from src.fps.textures import (
    make_ashlar_wall_tex,
    make_bookshelf_tex,
    make_boss_altar_wall_tex,
    make_floor_flagstone_tex,
    make_mob_armor_tex,
    make_ossuary_tex,
    make_pillar_tex,
    make_stained_glass_tex,
    make_vaulted_ceiling_tex,
)

_MODELS_DIR = Path(__file__).resolve().parents[2] / "assets" / "models"
_VFX_DIR = Path(__file__).resolve().parents[2] / "assets" / "vfx"
_FPS_DIR = Path(__file__).resolve().parents[2] / "assets" / "fps"
_ITEMS_DIR = Path(__file__).resolve().parents[2] / "assets" / "items"

_ZONE_TINTS: dict[str, tuple[float, float, float]] = {
    **TINTS,
    "nave_of_ash": (1.0, 0.96, 0.88),
    "sunken_scriptorium": (0.80, 0.92, 1.08),
    "belfry_of_eclipses": (1.12, 0.94, 0.72),
    "abyssal_ossuary": (1.08, 0.76, 0.80),
}

# ---------------------------------------------------------------------------
# GLSL 330 Shaders — Gustave Dore Woodcut Engraving + GPU 3D Mesh Animation
# ---------------------------------------------------------------------------
_DORE_VERT = """
#version 330
in vec3 in_pos;
in vec3 in_norm;
in vec2 in_uv;

uniform mat4 u_proj;
uniform mat4 u_view;
uniform mat4 u_model;
uniform float u_anim_time;
uniform int u_anim_mode; // 0=static, 1=walk, 2=windup, 3=attack, 4=hurt, 5=hover_flap, 6=relic

out vec3 v_world_pos;
out vec3 v_world_norm;
out vec3 v_local_pos;
out vec3 v_local_norm;
out vec2 v_uv;

void main() {
    vec3 p = in_pos;
    vec3 n = in_norm;
    float t = u_anim_time;

    float chest = smoothstep(.32,.78,p.y);
    float arm = smoothstep(.095,.19,abs(p.x)) * smoothstep(.2,.4,p.y);
    if (u_anim_mode == 7) {
        // Idle breath and a slow shift of weight, with feet planted.
        p.y += chest*.012*sin(3.1*t);
        p.x += chest*.012*sin(1.65*t);
        p.z += arm*.016*cos(3.1*t);
    } else if (u_anim_mode == 1) {
        float stride = sin(t*8.5);
        float leg = 1.0-smoothstep(.04,.37,p.y);
        float side = sign(p.x);
        p.y += .032*abs(stride)*chest + leg*.055*max(0.,side*cos(t*8.5));
        p.z += side*stride*(leg*.105-arm*.067);
        p.x += stride*.022*chest;
    } else if (u_anim_mode == 2) {
        p.y -= .09*chest;
        p.z -= .14*chest;
        p.y += arm*(.1+.018*sin(22.*t));
    } else if (u_anim_mode == 3) {
        float strike = sin(3.14159*clamp(t/.25,0.,1.));
        p.z += strike*(chest*.18+arm*.22);
        p.y -= strike*chest*.095;
    } else if (u_anim_mode == 4) {
        p.z -= chest*.18*t;
        p.x += chest*.034*sin(9.*t);
    } else if (u_anim_mode == 5) {
        float wing = smoothstep(.09,.49,abs(p.x));
        p.y += .09+.07*sin(t*4.)+wing*sin(t*8.)*.19;
        p.z += wing*cos(t*8.)*.13;
    } else if (u_anim_mode == 8) {
        float hem = 1.-smoothstep(.03,.52,p.y);
        p.y += .10+.08*sin(t*3.6);
        p.x += hem*.07*sin(6.*t+12.*p.y);
        p.z += arm*.055*sin(4.*t);
    } else if (u_anim_mode == 6) {
        // Floating spinning Isaac relic
        p.y += sin(t * 3.6) * 0.12;
    }

    vec4 wp = u_model * vec4(p, 1.0);
    v_world_pos = wp.xyz;
    v_world_norm = normalize(mat3(u_model) * n);
    v_local_pos = in_pos;
    v_local_norm = normalize(in_norm);
    v_uv = in_uv;
    gl_Position = u_proj * u_view * wp;
}
"""

_DORE_FRAG = """
#version 330
in vec3 v_world_pos;
in vec3 v_world_norm;
in vec3 v_local_pos;
in vec3 v_local_norm;
in vec2 v_uv;

uniform sampler2D u_tex;
uniform int u_use_tex; // 0=solid, 1=UV tex, 2=seam-free triplanar 3D mob/prop tex
uniform vec3 u_base_color;
uniform vec3 u_emissive;
uniform vec3 u_cam_pos;
uniform vec3 u_zone_tint;
uniform vec3 u_fog_color;
uniform float u_fog_density;
uniform float u_sun_boost;
uniform float u_hatch_strength;

out vec4 f_color;

vec3 sample_triplanar(vec3 lp, vec3 ln) {
    vec3 w = pow(abs(ln) + vec3(0.001), vec3(4.0));
    w /= (w.x + w.y + w.z);
    vec3 tx = texture(u_tex, lp.zy * 2.2).rgb;
    vec3 ty = texture(u_tex, lp.xz * 2.2).rgb;
    vec3 tz = texture(u_tex, lp.xy * 2.2).rgb;
    return tx * w.x + ty * w.y + tz * w.z;
}

void main() {
    vec3 N = normalize(v_world_norm);
    vec3 V = normalize(u_cam_pos - v_world_pos);
    // Double-sided lighting for thin/scanned meshes
    if (dot(N, V) < 0.0) {
        N = -N;
    }

    // Key cathedral directional light + dynamic player torchlight
    vec3 L_key = normalize(vec3(-0.45, 0.78, 0.42));
    float diff_key = max(dot(N, L_key), 0.0);

    vec3 to_cam = u_cam_pos - v_world_pos;
    float dist = length(to_cam);
    vec3 L_torch = to_cam / max(0.001, dist);
    float atten = 1.0 / (1.0 + 0.055 * dist + 0.016 * dist * dist);
    float diff_torch = max(dot(N, L_torch), 0.0) * atten * 1.55;

    // Dramatic Fresnel chiaroscuro rim highlight + ink silhouette outline
    float ndotv = clamp(dot(N, V), 0.0, 1.0);
    float rim = pow(1.0 - ndotv, 2.5) * 0.52;
    float ink_edge = 1.0 - smoothstep(0.09, 0.22, ndotv);

    float light = clamp(0.24 + diff_key * 0.65 + diff_torch + rim, 0.14, 1.50) * u_sun_boost;

    vec3 albedo = u_base_color;
    if (u_use_tex == 1) {
        albedo *= texture(u_tex, v_uv).rgb;
    } else if (u_use_tex == 2) {
        vec3 grain = sample_triplanar(v_local_pos, v_local_norm);
        albedo *= grain;
        int mat = int(v_uv.x + 0.5);
        if (mat == 1) albedo = vec3(.06,.055,.125) + grain*.24;
        if (mat == 2) albedo = vec3(.87,.56,.20) * (.78 + .44*grain.r);
        if (mat == 3) albedo = vec3(.022,.013,.033);
        if (mat == 4) albedo = vec3(1.7,1.13,.38);
        if (mat == 5) albedo = vec3(.76,.67,.54);
        if (mat == 6) albedo = vec3(.24,.28,.36) + .28*grain;
        if (mat == 2 || mat == 6)
            albedo += .55*pow(max(dot(reflect(-L_key,N),V),0.0),18.0);
    }
    vec3 col = albedo * u_zone_tint * light;

    // Screen-space Gustave Dore woodcut crosshatching in midtones & shadows!
    if (u_hatch_strength > 0.01) {
        float lum = dot(col, vec3(0.299, 0.587, 0.114));
        vec2 sc = gl_FragCoord.xy;
        float h1 = step(0.74, fract((sc.x + sc.y) * 0.22));
        float h2 = step(0.76, fract((sc.x - sc.y) * 0.20));
        float h3 = step(0.79, fract(sc.y * 0.25));
        float shade = 1.0;
        if (lum < 0.48) shade *= mix(1.0, 0.52, h1 * u_hatch_strength);
        if (lum < 0.26) shade *= mix(1.0, 0.48, h2 * u_hatch_strength);
        if (lum < 0.14) shade *= mix(1.0, 0.52, h3 * u_hatch_strength);
        col *= shade;
        // Crisp woodcut silhouette outline on grazing angles of 3D models
        if (u_use_tex != 1) {
            col = mix(col, vec3(0.04, 0.035, 0.05), ink_edge * 0.78);
        }
    }

    col += u_emissive * (0.48 + rim * 1.35);

    // Exponential chiaroscuro ink fog
    float fog = clamp(exp(-dist * u_fog_density), 0.0, 1.0);
    col = mix(u_fog_color, col, fog);
    f_color = vec4(clamp(col, 0.0, 1.0), 1.0);
}
"""


def _perspective(fov_rad: float, aspect: float, near: float, far: float) -> np.ndarray:
    f = 1.0 / math.tan(fov_rad * 0.5)
    m = np.zeros((4, 4), dtype=np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = (2.0 * far * near) / (near - far)
    m[3, 2] = -1.0
    return m


def _look_at(eye: np.ndarray, target: np.ndarray, up: np.ndarray) -> np.ndarray:
    f = target - eye
    f /= max(1e-6, np.linalg.norm(f))
    s = np.cross(f, up)
    s /= max(1e-6, np.linalg.norm(s))
    u = np.cross(s, f)
    m = np.eye(4, dtype=np.float32)
    m[0, :3] = s
    m[1, :3] = u
    m[2, :3] = -f
    m[0, 3] = -np.dot(s, eye)
    m[1, 3] = -np.dot(u, eye)
    m[2, 3] = np.dot(f, eye)
    return m


def _model_mat(tx: float, ty: float, tz: float, yaw: float = 0.0, sx: float = 1.0, sy: float = 1.0, sz: float = 1.0) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    m = np.eye(4, dtype=np.float32)
    m[0, 0] = c * sx
    m[0, 2] = s * sz
    m[1, 1] = sy
    m[2, 0] = -s * sx
    m[2, 2] = c * sz
    m[0, 3] = tx
    m[1, 3] = ty
    m[2, 3] = tz
    return m


def _trimesh_to_vbo_data(mesh: trimesh.Trimesh, max_faces: int = 16000) -> np.ndarray:
    """Watertight vertex-clustered decimation + normalize to feet-at-y=0, max_span=1.0."""
    if len(mesh.faces) > max_faces:
        mesh = decimate_watertight(mesh, grid_res=56)
    verts = np.asarray(mesh.vertices, dtype=np.float32)
    faces = np.asarray(mesh.faces, dtype=np.int32)

    vmin, vmax = verts.min(axis=0), verts.max(axis=0)
    cx = (vmin[0] + vmax[0]) * 0.5
    cz = (vmin[2] + vmax[2]) * 0.5
    min_y = vmin[1]
    scale = max(1e-5, float((vmax - vmin).max()))
    verts = np.stack([(verts[:, 0] - cx) / scale, (verts[:, 1] - min_y) / scale, (verts[:, 2] - cz) / scale], axis=1)

    tri_v = verts[faces]  # (F, 3, 3)
    e1 = tri_v[:, 1, :] - tri_v[:, 0, :]
    e2 = tri_v[:, 2, :] - tri_v[:, 0, :]
    fn = np.cross(e1, e2)
    lens = np.linalg.norm(fn, axis=1, keepdims=True)
    fn = np.where(lens > 1e-6, fn / np.maximum(lens, 1e-6), np.array([0.0, 1.0, 0.0], dtype=np.float32))
    tri_n = np.repeat(fn[:, None, :], 3, axis=1)
    tri_uv = np.zeros((len(faces), 3, 2), dtype=np.float32)

    if "material" in mesh.metadata:
        tri_uv[:, :, 0] = mesh.metadata["material"][faces]
    elif len(faces) > 5000:
        # Area-weighted normals suppress voxel facets on the imported scans.
        normals = np.zeros_like(verts)
        np.add.at(normals, faces.ravel(), np.repeat(np.cross(e1, e2), 3, axis=0))
        normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-8)
        tri_n = 0.78 * normals[faces] + 0.22 * tri_n
    packed = np.concatenate([tri_v, tri_n, tri_uv], axis=2).reshape(-1, 8).astype(np.float32)
    return packed


class ModernGL3DRenderer:
    """True hardware-accelerated OpenGL 3.3 3D renderer with Gustave Dore GLSL shaders."""

    def __init__(self, width: int, height: int, atlas: DoreArtAtlas, render_w: int = 800, render_h: int = 450) -> None:
        self.width = width
        self.height = height
        self.rw = render_w
        self.rh = render_h
        self.atlas = atlas
        self.fov = math.radians(88.0)

        self.ctx = moderngl.create_standalone_context()
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.prog = self.ctx.program(vertex_shader=_DORE_VERT, fragment_shader=_DORE_FRAG)

        self.color_tex = self.ctx.texture((self.rw, self.rh), 4)
        self.depth_rb = self.ctx.depth_renderbuffer((self.rw, self.rh))
        self.fbo = self.ctx.framebuffer(color_attachments=[self.color_tex], depth_attachment=self.depth_rb)

        # Upload wall/floor/ceiling textures to GPU
        self._gl_textures: dict[int, moderngl.Texture] = {}
        self._upload_dungeon_textures()

        # Upload watertight 3D Hunyuan3D .glb models + 8 distinct sculpted 3D artifact VAOs + unique enemy attachments!
        self._enemy_vaos: dict[str, moderngl.VertexArray] = {}
        self._load_3d_enemy_meshes()
        self._pedestal_vao = self._make_vao(_trimesh_to_vbo_data(self._build_pedestal_mesh()))
        self._artifact_vaos: dict[str, moderngl.VertexArray] = {
            "book": self._make_vao(_trimesh_to_vbo_data(build_3d_book())),
            "trident": self._make_vao(_trimesh_to_vbo_data(build_3d_trident())),
            "orb": self._make_vao(_trimesh_to_vbo_data(build_3d_orb())),
            "amulet": self._make_vao(_trimesh_to_vbo_data(build_3d_amulet())),
            "chalice": self._make_vao(_trimesh_to_vbo_data(build_3d_chalice())),
            "phial": self._make_vao(_trimesh_to_vbo_data(build_3d_phial())),
            "censer": self._make_vao(_trimesh_to_vbo_data(build_3d_censer())),
            "wand": self._make_vao(_trimesh_to_vbo_data(build_3d_wand())),
        }
        self._halo_vao = self._make_vao(_trimesh_to_vbo_data(build_solar_halo_mesh()))
        self._plate_vao = self._make_vao(_trimesh_to_vbo_data(build_orbiting_plate_mesh()))
        # Smooth high-subdivision glowing energy core + counter-rotating energy rings (NO basic triangles!)
        self._proj_vao = self._make_vao(_trimesh_to_vbo_data(trimesh.creation.icosphere(subdivisions=2, radius=0.22)))
        self._energy_ring_vao = self._make_vao(_trimesh_to_vbo_data(trimesh.creation.annulus(r_min=0.30, r_max=0.40, height=0.04, sections=24)))
        self._tome_vao = self._artifact_vaos["book"]
        self._gate_vao = self._make_vao(_trimesh_to_vbo_data(trimesh.creation.annulus(r_min=0.75, r_max=1.0, height=0.25, sections=24)))

        # Pre-baked smooth radial-glow bloom surface for multicolor spell VFX
        self._glow_surf = self._make_radial_glow(64)

        # Cached 3D dungeon geometry VAOs per layer_index
        self._built_layer_id: int = -1
        self._dungeon_vaos: list[tuple[int, moderngl.VertexArray]] = []
        self._last_vp: Optional[np.ndarray] = None

        # 2D overlay sprites (first-person Grimoire/Sword viewmodels, Grand Spells, item HUD icons)
        self._vfx_sprites = self._load_dir_sprites(_VFX_DIR)
        self._fps_sprites = self._load_dir_sprites(_FPS_DIR)
        self._item_sprites = self._load_dir_sprites(_ITEMS_DIR)

    def _load_dir_sprites(self, folder: Path) -> dict[str, pygame.Surface]:
        out: dict[str, pygame.Surface] = {}
        if not folder.is_dir():
            return out
        for p in folder.glob("*.png"):
            try:
                img = pygame.image.load(str(p))
                if pygame.display.get_surface() is not None:
                    img = img.convert_alpha()
                out[p.stem.lower()] = img
            except (pygame.error, OSError):
                pass
        return out

    def _surf_to_gl_tex(self, surf: Optional[pygame.Surface], fallback: tuple[int, int, int]) -> moderngl.Texture:
        ts = 128
        if surf is None:
            tmp = pygame.Surface((ts, ts))
            tmp.fill(fallback)
        else:
            tmp = pygame.Surface((ts, ts))
            tmp.fill(PALETTE["ink_deep"])
            tmp.blit(pygame.transform.smoothscale(surf, (ts, ts)), (0, 0))
        raw = pygame.image.tobytes(tmp, "RGB", True)
        tex = self.ctx.texture((ts, ts), 3, raw)
        tex.repeat_x = True
        tex.repeat_y = True
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex.build_mipmaps()
        return tex

    def _make_radial_glow(self, size: int = 64) -> pygame.Surface:
        yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / (size - 1) * 2.0 - 1.0
        r = np.sqrt(xx * xx + yy * yy)
        # Pre-multiply RGB by radial falloff so BLEND_RGB_ADD produces a silky zero-edge bloom halo!
        falloff = (np.clip(1.0 - r, 0.0, 1.0) ** 2.4) * 165.0
        val = falloff.astype(np.uint8)
        rgb = np.stack([val, val, val], axis=2)
        return pygame.image.frombuffer(rgb.tobytes(), (size, size), "RGB").copy()

    def _bytes_to_gl_tex(self, raw: bytes, size: int = 256) -> moderngl.Texture:
        tex = self.ctx.texture((size, size), 3, raw)
        tex.repeat_x = True
        tex.repeat_y = True
        tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex.build_mipmaps()
        return tex

    def _upload_dungeon_textures(self) -> None:
        # High-resolution 256x256 procedural Gothic cathedral textures (lairs + floors + ceilings)
        self._gl_textures[0] = self._bytes_to_gl_tex(make_floor_flagstone_tex(256))
        self._gl_textures[1] = self._bytes_to_gl_tex(make_ashlar_wall_tex(256))
        self._gl_textures[2] = self._bytes_to_gl_tex(make_pillar_tex(256))
        self._gl_textures[3] = self._bytes_to_gl_tex(make_ossuary_tex(256))
        self._gl_textures[4] = self._bytes_to_gl_tex(make_bookshelf_tex(256))
        self._gl_textures[5] = self._bytes_to_gl_tex(make_stained_glass_tex(256))
        self._gl_textures[6] = self._bytes_to_gl_tex(make_boss_altar_wall_tex(256))
        self._gl_textures[9] = self._bytes_to_gl_tex(make_vaulted_ceiling_tex(256))
        # High-resolution 256x256 seam-free triplanar mob, boss & marble/metal textures
        self._mob_tex_ids: dict[str, int] = {
            "censer_knight": 10,
            "gargoyle": 11,
            "ink_wraith": 12,
            "eclipse_warden": 13,
            "hollow_engraver": 14,
            "marble": 15,
        }
        for kind, tid in self._mob_tex_ids.items():
            self._gl_textures[tid] = self._bytes_to_gl_tex(make_mob_armor_tex(kind, 256))

    def _make_vao(self, packed: np.ndarray) -> moderngl.VertexArray:
        vbo = self.ctx.buffer(packed.tobytes())
        return self.ctx.vertex_array(self.prog, [(vbo, "3f 3f 2f", "in_pos", "in_norm", "in_uv")])

    def _load_3d_enemy_meshes(self) -> None:
        for kind in ("censer_knight", "gargoyle", "ink_wraith", "eclipse_warden", "hollow_engraver"):
            glb = _MODELS_DIR / f"{kind}.glb"
            mesh: Optional[trimesh.Trimesh] = None
            if kind in KINDS:
                mesh = effigy(kind)
            elif glb.is_file():
                try:
                    loaded = trimesh.load(str(glb), force="mesh")
                    if isinstance(loaded, trimesh.Scene):
                        loaded = loaded.dump(concatenate=True)
                    mesh = loaded
                except Exception:
                    mesh = None
            if mesh is None:
                mesh = effigy("eclipse_warden" if kind == "censer_knight" else "ink_wraith")
            self._enemy_vaos[kind] = self._make_vao(_trimesh_to_vbo_data(mesh, max_faces=14000))

    def _build_pedestal_mesh(self) -> trimesh.Trimesh:
        base = trimesh.creation.box(extents=[0.75, 0.14, 0.75])
        base.apply_translation([0, 0.07, 0])
        col = trimesh.creation.cylinder(radius=0.26, height=0.58, sections=8)
        col.apply_transform(trimesh.transformations.rotation_matrix(-math.pi * 0.5, [1, 0, 0]))
        col.apply_translation([0, 0.43, 0])
        top = trimesh.creation.box(extents=[0.68, 0.12, 0.68])
        top.apply_translation([0, 0.78, 0])
        return trimesh.util.concatenate([base, col, top])

    def _rebuild_dungeon_vaos(self, world: Any) -> None:
        for _, vao in self._dungeon_vaos:
            vao.release()
        self._dungeon_vaos.clear()

        grid = world.grid
        gh, gw = grid.shape
        wall_h = 3.6
        buckets: dict[int, list[list[float]]] = {k: [] for k in (0, 1, 2, 3, 4, 5, 6, 9)}

        def add_quad(tex_id: int, p0, p1, p2, p3, n, u_max=1.0, v_max=1.0):
            b = buckets[tex_id]
            for pos, uv in ((p0, (0.0, 0.0)), (p1, (u_max, 0.0)), (p2, (u_max, v_max)),
                            (p0, (0.0, 0.0)), (p2, (u_max, v_max)), (p3, (0.0, v_max))):
                b.append([pos[0], pos[1], pos[2], n[0], n[1], n[2], uv[0], uv[1]])

        # Floor & Closed Vaulted Ceiling across entire extended 28x28 cathedral lair
        add_quad(0, (0, 0, 0), (gw, 0, 0), (gw, 0, gh), (0, 0, gh), (0, 1, 0), float(gw) * 0.5, float(gh) * 0.5)
        add_quad(9, (0, wall_h, gh), (gw, wall_h, gh), (gw, wall_h, 0), (0, wall_h, 0), (0, -1, 0), float(gw) * 0.5, float(gh) * 0.5)

        # 3D Wall Faces only where a solid cell borders an open cell
        for gy in range(gh):
            for gx in range(gw):
                cid = int(grid[gy, gx])
                if cid <= 0:
                    continue
                tid = cid if cid in (1, 2, 3, 4, 5, 6) else 1
                v_rep = 1.0
                # North (-Z), South (+Z), West (-X), East (+X)
                if gy > 0 and grid[gy - 1, gx] == 0:
                    add_quad(tid, (gx + 1, 0, gy), (gx, 0, gy), (gx, wall_h, gy), (gx + 1, wall_h, gy), (0, 0, -1), 1.0, v_rep)
                if gy < gh - 1 and grid[gy + 1, gx] == 0:
                    add_quad(tid, (gx, 0, gy + 1), (gx + 1, 0, gy + 1), (gx + 1, wall_h, gy + 1), (gx, wall_h, gy + 1), (0, 0, 1), 1.0, v_rep)
                if gx > 0 and grid[gy, gx - 1] == 0:
                    add_quad(tid, (gx, 0, gy), (gx, 0, gy + 1), (gx, wall_h, gy + 1), (gx, wall_h, gy), (-1, 0, 0), 1.0, v_rep)
                if gx < gw - 1 and grid[gy, gx + 1] == 0:
                    add_quad(tid, (gx + 1, 0, gy + 1), (gx + 1, 0, gy), (gx + 1, wall_h, gy), (gx + 1, wall_h, gy + 1), (1, 0, 0), 1.0, v_rep)

        for tid, verts_list in buckets.items():
            if verts_list:
                arr = np.array(verts_list, dtype=np.float32)
                self._dungeon_vaos.append((tid, self._make_vao(arr)))
        self._built_layer_id = world.layer_index

    def _draw_vao(
        self,
        vao: moderngl.VertexArray,
        model: np.ndarray,
        base_color: tuple[float, float, float],
        use_tex: int = 0,
        tex_id: int = 1,
        emissive: tuple[float, float, float] = (0.0, 0.0, 0.0),
        anim_mode: int = 0,
        anim_time: float = 0.0,
        hatch: float = 0.85,
    ) -> None:
        self.prog["u_model"].write(model.T.tobytes())
        self.prog["u_base_color"].value = base_color
        self.prog["u_use_tex"].value = use_tex
        self.prog["u_emissive"].value = emissive
        self.prog["u_anim_mode"].value = anim_mode
        self.prog["u_anim_time"].value = anim_time
        self.prog["u_hatch_strength"].value = hatch
        if use_tex in (1, 2):
            self._gl_textures[tex_id].use(0)
        vao.render()

    def render_world(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        if self._built_layer_id != world.layer_index:
            self._rebuild_dungeon_vaos(world)
            self._gl_textures[0].write(campaign_floor(world.layer_index,256))
            self._gl_textures[0].build_mipmaps()

        self.fbo.use()
        sun_active = world.active_sun is not None
        mon_active = world.active_monstrosity is not None
        fog_col = (0.24, 0.17, 0.08) if sun_active else ((0.16, 0.04, 0.07) if mon_active else (0.045, 0.04, 0.055))
        self.ctx.clear(fog_col[0], fog_col[1], fog_col[2], 1.0)

        # Camera in 3D: world (x, y) -> OpenGL (X=x, Y=height, Z=y)
        slide_drop = -0.35 if getattr(world, "is_sliding", False) else 0.0
        eye = np.array([world.player_x, 1.15 + world.player_z * 0.85 + slide_drop, world.player_y], dtype=np.float32)
        yaw = float(world.player_yaw)
        pitch = float(world.player_pitch)
        fwd = np.array([
            math.cos(yaw) * math.cos(pitch),
            math.sin(pitch),
            math.sin(yaw) * math.cos(pitch),
        ], dtype=np.float32)
        proj = _perspective(self.fov, self.rw / float(self.rh), 0.12, 56.0)
        view = _look_at(eye, eye + fwd, np.array([0.0, 1.0, 0.0], dtype=np.float32))
        self._last_vp = proj @ view

        self.prog["u_proj"].write(proj.T.tobytes())
        self.prog["u_view"].write(view.T.tobytes())
        self.prog["u_cam_pos"].value = tuple(float(v) for v in eye)
        self.prog["u_zone_tint"].value = _ZONE_TINTS.get(getattr(world, "zone_id", "nave_of_ash"), (1.0, 0.96, 0.88))
        self.prog["u_fog_color"].value = fog_col
        self.prog["u_fog_density"].value = 0.045 if sun_active else 0.062
        self.prog["u_sun_boost"].value = 1.45 if sun_active else 1.0
        self.prog["u_tex"].value = 0

        # 1. Render Textured Closed 3D Vaulted Cathedral Lair (Floors, Ashlar Walls, Stained Glass, Boss Altar & Starry Ceiling)
        for tid, vao in self._dungeon_vaos:
            if tid == 5:
                # Luminous multicolored Gothic stained-glass lancet & rose windows!
                self._draw_vao(vao, np.eye(4, dtype=np.float32), (1.05, 1.05, 1.05), use_tex=1, tex_id=tid, emissive=(0.26, 0.22, 0.30), hatch=0.18)
            elif tid == 6:
                # Boss Sanctum obsidian-and-gold tapestry walls
                self._draw_vao(vao, np.eye(4, dtype=np.float32), (1.05, 1.0, 0.96), use_tex=1, tex_id=tid, emissive=(0.10, 0.05, 0.04), hatch=0.35)
            elif tid == 9:
                self._draw_vao(vao, np.eye(4, dtype=np.float32), (0.90, 0.90, 0.96), use_tex=1, tex_id=tid, emissive=(0.04, 0.04, 0.08), hatch=0.35)
            else:
                self._draw_vao(vao, np.eye(4, dtype=np.float32), (1.05, 1.02, 0.98), use_tex=1, tex_id=tid, hatch=0.42)

        # 2. Render TRUE 3D Textured GPU-Animated Hunyuan3D Enemy & Multi-Phase Boss Meshes!
        for e in world.enemies:
            if e.dead:
                continue
            vao = self._enemy_vaos.get(e.kind)
            if vao is None:
                continue
            h_scale = (2.55 if getattr(e, "phase", 1) >= 2 else 2.25) if e.is_boss else 1.58
            yaw_e = math.atan2(world.player_x - e.x, world.player_y - e.y)
            astate = getattr(e, "anim_state", "idle")
            if astate == "windup":
                amode = 2
                emis = (0.90, 0.24, 0.18) if not e.is_boss else (1.0, 0.68, 0.16)
            elif astate == "attack":
                amode = 3
                emis = (0.50, 0.14, 0.12)
            elif astate == "hurt":
                amode = 4
                emis = (0.95, 0.92, 0.85)
            elif e.kind in ("gargoyle", "ink_wraith"):
                amode = 5 if e.kind == "gargoyle" else 8
                emis = (0.08, 0.06, 0.12)
            else:
                amode = 1 if astate == "walk" else 7
                emis = (0.28, 0.10, 0.14) if (e.is_boss and getattr(e, "phase", 1) >= 2) else (0.05, 0.04, 0.05)

            pose_time = e.anim_time
            if amode == 3:
                pose_time = .25-e.attack_anim_timer
            elif amode == 4:
                pose_time = e.hurt_timer/.14
            mob_tid = self._mob_tex_ids.get(e.kind, 15)
            base_col = (1.15, 1.12, 1.08) if not e.is_boss else (1.22, 1.12, 1.02)
            m = _model_mat(e.x, max(0.0, e.z), e.y, yaw=yaw_e, sx=h_scale, sy=h_scale, sz=h_scale)
            self._draw_vao(vao, m, base_col, use_tex=2, tex_id=mob_tid, emissive=emis, anim_mode=amode, anim_time=pose_time, hatch=0.65)

            # Unique animated 3D signature features per enemy/boss!
            if e.kind == "censer_knight":
                # Swinging fiery brass censer hanging beside the knight!
                sw_a = math.sin(e.anim_time * 4.5 + e.x) * 0.35
                cx_c = e.x + math.cos(yaw_e + 1.3 + sw_a) * 0.55
                cy_c = e.y + math.sin(yaw_e + 1.3 + sw_a) * 0.55
                cm = _model_mat(cx_c, 0.55 + abs(math.sin(e.anim_time * 4.5)) * 0.12, cy_c, yaw=e.anim_time * 2.0, sx=0.55, sy=0.55, sz=0.55)
                self._draw_vao(self._artifact_vaos["censer"], cm, (0.92, 0.72, 0.32), emissive=(0.85, 0.35, 0.10), hatch=0.45)
            elif e.kind == "gargoyle":
                # Rotating spiked iron halo behind flying Cherubim!
                hm = _model_mat(e.x, max(0.0, e.z) + 1.15, e.y, yaw=e.anim_time * 1.4, sx=0.72, sy=0.72, sz=0.72)
                self._draw_vao(self._halo_vao, hm, (0.72, 0.70, 0.68), emissive=(0.25, 0.20, 0.18), hatch=0.6)
            elif e.kind in ("ink_wraith", "hollow_engraver"):
                # Orbiting glowing engraved copperplates / scripture tablets!
                n_plates = 4 if e.is_boss else 2
                orb_r = 0.95 if e.is_boss else 0.68
                for pi in range(n_plates):
                    ang = e.anim_time * (1.8 if e.is_boss else 2.2) + pi * (math.tau / n_plates)
                    px_p = e.x + math.cos(ang) * orb_r
                    py_p = e.y + math.sin(ang) * orb_r
                    pz_p = max(0.0, e.z) + 0.95 + math.sin(e.anim_time * 3.0 + pi) * 0.22
                    pm = _model_mat(px_p, pz_p, py_p, yaw=-ang, sx=0.18, sy=0.26, sz=0.18)
                    col_p = (0.62, 0.17, 0.26) if e.is_boss else (0.32, 0.49, 0.65)
                    self._draw_vao(self._plate_vao, pm, col_p, emissive=(col_p[0] * 0.6, col_p[1] * 0.4, col_p[2] * 0.5), hatch=0.5)

        # 3. Render 3D Textured Marble Pedestals & Distinct Sculpted 3D Artifacts
        for ped in getattr(world, "pedestals", []):
            if ped.collected:
                continue
            self._draw_vao(self._pedestal_vao, _model_mat(ped.x, 0.0, ped.y, sx=0.85, sy=0.85, sz=0.85), (0.88, 0.85, 0.82), use_tex=2, tex_id=15, hatch=0.55)
            rc = tuple(c / 255.0 for c in TIERS[RELIC_TIERS[ped.relic.id]])
            art_key = RELIC_MODEL_MAP.get(ped.relic.id, "orb")
            art_vao = self._artifact_vaos.get(art_key, self._artifact_vaos["orb"])
            sc = 0.85 if art_key in ("trident", "wand") else 0.68
            rm = _model_mat(ped.x, 0.92, ped.y, yaw=time_s * 1.8, sx=sc, sy=sc, sz=sc)
            self._draw_vao(art_vao, rm, rc, use_tex=2, tex_id=15, emissive=(rc[0] * 0.65, rc[1] * 0.65, rc[2] * 0.65), anim_mode=6, anim_time=time_s, hatch=0.35)

        # 4. Render 3D Open Grimoire Spell Tomes (real V-shaped open 3D book!)
        for t in world.tomes:
            if t.collected:
                continue
            tc = (0.95, 0.76, 0.30) if t.quest_item else tuple(c/255 for c in TIERS[PAGES[t.spell_id][0]])
            tm = _model_mat(t.x, 0.85, t.y, yaw=time_s * 1.3, sx=0.72, sy=0.72, sz=0.72)
            self._draw_vao(self._tome_vao, tm, tc, use_tex=2, tex_id=15, emissive=(tc[0] * 0.45, tc[1] * 0.45, tc[2] * 0.45), anim_mode=6, anim_time=time_s, hatch=0.45)

        # 5. Render 3D Descent Gate when layer is cleared
        if getattr(world, "descent_gate", None) is not None:
            gx, gy = world.descent_gate
            gm = _model_mat(gx, 1.15, gy, yaw=time_s * 0.9, sx=1.1, sy=1.1, sz=1.1)
            self._draw_vao(self._gate_vao, gm, (0.96, 0.76, 0.30), emissive=(0.85, 0.60, 0.15), hatch=0.25)

        # 6. Render Multicolor 3D Spell Orbs + Dual Counter-Rotating Energy Rings + Gradient Trails (ZERO basic triangles!)
        for p in world.projectiles:
            pc = tuple(c / 255.0 for c in p.color)
            sc_rgb = tuple(c / 255.0 for c in getattr(p, "secondary_color", (255, 224, 140)))
            gc_rgb = tuple(c / 255.0 for c in getattr(p, "glow_color", (140, 220, 255)))
            ps = 0.52 * float(getattr(p, "scale", 1.0))
            py_h = max(0.22, 0.95 + float(getattr(p, "z", 0.0)))
            # Radiant core orb
            self._draw_vao(self._proj_vao, _model_mat(p.x, py_h, p.y, yaw=time_s * 6.0, sx=ps, sy=ps, sz=ps), (1.0, 1.0, 1.0), emissive=pc, hatch=0.0)
            # Outer counter-rotating multicolor energy halo rings
            rm1 = _model_mat(p.x, py_h, p.y, yaw=time_s * 7.5, sx=ps * 1.45, sy=ps * 1.45, sz=ps * 1.45)
            self._draw_vao(self._energy_ring_vao, rm1, sc_rgb, emissive=sc_rgb, hatch=0.0)
            rm2 = _model_mat(p.x, py_h, p.y, yaw=-time_s * 6.2 + 1.1, sx=ps * 1.25, sy=ps * 1.25, sz=ps * 1.25)
            self._draw_vao(self._energy_ring_vao, rm2, gc_rgb, emissive=gc_rgb, hatch=0.0)

            trail = getattr(p, "trail", None) or []
            n_tr = max(1, len(trail))
            for idx, (tx, ty, tz) in enumerate(trail):
                frac = (idx + 1) / float(n_tr + 1)
                # Smooth multicolor gradient along trajectory ribbon (glow_color -> secondary_color -> core)
                if frac < 0.5:
                    k = frac * 2.0
                    tc = (gc_rgb[0] * (1 - k) + sc_rgb[0] * k, gc_rgb[1] * (1 - k) + sc_rgb[1] * k, gc_rgb[2] * (1 - k) + sc_rgb[2] * k)
                else:
                    k = (frac - 0.5) * 2.0
                    tc = (sc_rgb[0] * (1 - k) + pc[0] * k, sc_rgb[1] * (1 - k) + pc[1] * k, sc_rgb[2] * (1 - k) + pc[2] * k)
                ts_n = ps * (0.28 + 0.56 * frac)
                self._draw_vao(self._proj_vao, _model_mat(tx, max(0.18, 0.95 + tz), ty, sx=ts_n, sy=ts_n, sz=ts_n), tc, emissive=(tc[0] * 0.85, tc[1] * 0.85, tc[2] * 0.85), hatch=0.0)

        # 7. Render 3D Expanding Multicolor Shockwave Rings for Explosions / Ground Slams / Boss Novas
        for ex in getattr(world, "explosions", []):
            prog = 1.0 - (ex.remaining / max(0.01, ex.max_life))
            ec = tuple(c / 255.0 for c in ex.color)
            rad_s = 0.6 + prog * ex.radius * 1.1
            em = _model_mat(ex.x, 0.65 + prog * 0.4, ex.y, yaw=time_s * 4.0, sx=rad_s, sy=rad_s * 0.5, sz=rad_s)
            self._draw_vao(self._energy_ring_vao, em, ec, emissive=(ec[0] * (1.0 - prog), ec[1] * (1.0 - prog), ec[2] * (1.0 - prog)), hatch=0.0)

        # Read GPU framebuffer into Pygame surface & upscale cleanly to 1280x720
        raw_px = self.fbo.read(components=3)
        gl_surf = pygame.image.frombuffer(raw_px, (self.rw, self.rh), "RGB")
        gl_surf = pygame.transform.flip(gl_surf, False, True)
        surface.blit(pygame.transform.scale(gl_surf, (self.width, self.height)), (0, 0))

        # Overlay 2D screen-space Grand Spells, Brimstone beams, skin particles & first-person Grimoire/Sword
        self._draw_overlays_and_viewmodels(surface, world, custom, time_s)

    def _draw_overlays_and_viewmodels(
        self,
        surface: pygame.Surface,
        world: Any,
        custom: CharacterCustomization,
        time_s: float,
    ) -> None:
        w, h = self.width, self.height

        def project(x, y):
            clip = self._last_vp @ np.array([x, .93, y, 1])
            if clip[3] > .15:
                return w*.5*(1+clip[0]/clip[3]), h*.5*(1-clip[1]/clip[3])
        draw_seals(surface,world,project)
        if world.arcs:
            draw_arcs(surface, world.arcs, project)

        # Additive Screen-Space Multicolor Bloom Halos projected onto 3D Spell Projectiles!
        if self._last_vp is not None and world.projectiles:
            vp = self._last_vp
            for p in world.projectiles:
                wp = np.array([p.x, max(0.22, 0.95 + float(getattr(p, "z", 0.0))), p.y, 1.0], dtype=np.float32)
                clip = vp @ wp
                if clip[3] <= 0.15:
                    continue
                ndc_x = clip[0] / clip[3]
                ndc_y = clip[1] / clip[3]
                if abs(ndc_x) > 1.2 or abs(ndc_y) > 1.2:
                    continue
                sx = int((ndc_x * 0.5 + 0.5) * w)
                sy = int((1.0 - (ndc_y * 0.5 + 0.5)) * h)
                rad_px = max(20, min(96, int(130.0 * float(getattr(p, "scale", 1.0)) / max(1.0, float(clip[3])))))
                for col_rgb, mul in ((getattr(p, "glow_color", p.color), 1.25), (p.color, 0.72)):
                    sz = max(12, int(rad_px * mul))
                    g = pygame.transform.smoothscale(self._glow_surf, (sz, sz))
                    g.fill(col_rgb, special_flags=pygame.BLEND_RGB_MULT)
                    surface.blit(g, g.get_rect(center=(sx, sy)), special_flags=pygame.BLEND_RGB_ADD)

        # Grand Spells & Brimstone Crimson Blood-Laser Beam
        if world.active_sun is not None:
            sun_spr = self.atlas.get_sprite("spell_sun", 1)
            if sun_spr is not None:
                rot = pygame.transform.rotozoom(sun_spr, -time_s * 18.0, 0.72)
                surface.blit(rot, rot.get_rect(center=(w // 2, int(h * 0.30))), special_flags=pygame.BLEND_RGB_ADD)
                surface.blit(rot, rot.get_rect(center=(w // 2, int(h * 0.30))))
        if world.active_monstrosity is not None:
            lev_spr = self.atlas.get_sprite("spell_leviathan", 1)
            if lev_spr is not None:
                maw = world.active_monstrosity
                center = project(maw["x"], maw["y"])
                if center is not None:
                    size = .26 + .2*(1 - maw["timer"]/2.5)
                    rot = pygame.transform.rotozoom(lev_spr, math.sin(time_s * 2.5) * 3.0, size)
                    surface.blit(rot, rot.get_rect(center=center))

        for beam in getattr(world, "active_beams", []):
            p = beam.remaining / max(0.01, beam.max_life)
            thick = max(6, int(44 * p))
            pygame.draw.line(surface, (180, 22, 38), (int(w * 0.22), int(h * 0.78)), (w // 2, h // 2), thick + 16)
            pygame.draw.line(surface, beam.color, (int(w * 0.22), int(h * 0.78)), (w // 2, h // 2), thick)
            pygame.draw.line(surface, PALETTE["solar_white"], (int(w * 0.22), int(h * 0.78)), (w // 2, h // 2), max(2, thick // 3))

        # First-person Grimoire & Engraved Longsword viewmodels
        moving = world.is_moving
        bob_x = math.sin(time_s * 8.5) * (12.0 if moving else 2.0)
        bob_y = abs(math.cos(time_s * 8.5)) * (12.0 if moving else 2.5) + world.player_z * 28.0
        cast_p = min(1.0, world.cast_anim_timer / 0.28) if world.cast_anim_timer > 0 else 0.0
        swing_p = min(1.0, world.swing_anim_timer / 0.24) if world.swing_anim_timer > 0 else 0.0
        swing_arc = math.sin(swing_p * math.pi)

        vm_tome = self._fps_sprites.get("vm_tome")
        if vm_tome is not None:
            lx = int(w * 0.14 - bob_x * 0.6 + cast_p * 64)
            ly = int(h * 0.89 + bob_y - cast_p * 50)
            tr = pygame.transform.rotozoom(vm_tome, -6.0 + cast_p * 12.0, 0.84 + cast_p * 0.10)
            surface.blit(tr, tr.get_rect(center=(lx + 14, ly - 10)))

        is_great = world.active_weapon == WeaponType.GREATSWORD
        vm_w = self._fps_sprites.get("vm_greatsword" if is_great else "vm_dagger")
        if vm_w is not None:
            rx = int(w * 0.84 + bob_x * 0.8 - swing_arc * 240)
            ry = int(h * 0.87 + bob_y - swing_arc * 88)
            wr = pygame.transform.rotozoom(vm_w, swing_arc * 48.0 + math.sin(time_s * 3.0) * 1.8, 0.88 if is_great else 0.84)
            surface.blit(wr, wr.get_rect(center=(rx, ry - (34 if is_great else 12))))

        if world.dash_timer > 0.0:
            edge = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.rect(edge, (*custom.skin.accent_color, 55), (0, 0, w, h), 14)
            surface.blit(edge, (0, 0))

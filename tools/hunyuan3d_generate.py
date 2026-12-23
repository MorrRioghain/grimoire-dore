"""Free Tencent Hunyuan3D-2 image-to-3D model generator for Grimoire Dore enemies & bosses.

Uses the free public Hugging Face Space (`tencent/Hunyuan3D-2`) via `gradio_client`
to turn our Gustave Dore x Trench Crusade enemy PNGs into real 3D .glb meshes saved
to `assets/models/<enemy_kind>.glb` (automatically loaded by `src/fps/mesh3d.py`).
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ASSETS = Path(r"C:\Users\mbora\.gemini\antigravity\scratch\grimoire-dore\assets")
MODELS_DIR = ASSETS / "models"

ENEMY_SOURCES = {
    "censer_knight": ASSETS / "enemy_censer_knight.png",
    "gargoyle": ASSETS / "enemy_gargoyle.png",
    "ink_wraith": ASSETS / "enemy_ink_wraith.png",
    "eclipse_warden": ASSETS / "boss_eclipse_warden.png",
    "hollow_engraver": ASSETS / "boss_hollow_engraver.png",
}


def generate_with_hunyuan(target_names: list[str] | None = None) -> int:
    try:
        from gradio_client import Client, handle_file  # type: ignore
    except ImportError:
        print("gradio_client not installed. Run: python -m pip install gradio_client trimesh")
        return 1

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    targets = target_names or list(ENEMY_SOURCES.keys())

    print("Connecting to free Tencent Hunyuan3D-2 Space on Hugging Face...")
    client = None
    for space_id in ("tencent/Hunyuan3D-2", "tencent/Hunyuan3D-2mini"):
        try:
            client = Client(space_id)
            print(f"Connected to {space_id}")
            break
        except Exception as exc:
            print(f"Space {space_id} unavailable: {exc}")
    if client is None:
        print("Could not reach Tencent Hunyuan3D-2 public Spaces right now (queue/sleep). Try again shortly.")
        return 2

    generated = 0
    for kind in targets:
        src = ENEMY_SOURCES.get(kind)
        if src is None or not src.is_file():
            continue
        out_glb = MODELS_DIR / f"{kind}.glb"
        print(f"Generating 3D mesh for {kind} from {src.name}...")
        try:
            res = client.predict(
                image=handle_file(str(src)),
                api_name="/shape_generation",
            )
            # Gradio returns path or tuple containing path to .glb
            mesh_path = None
            if isinstance(res, str) and Path(res).is_file():
                mesh_path = Path(res)
            elif isinstance(res, (list, tuple)):
                for item in res:
                    if isinstance(item, dict) and "value" in item and isinstance(item["value"], str) and Path(item["value"]).is_file():
                        mesh_path = Path(item["value"])
                        break
                    if isinstance(item, str) and Path(item).is_file():
                        mesh_path = Path(item)
                        break
            if mesh_path is not None:
                shutil.copy2(mesh_path, out_glb)
                print(f"Saved 3D model -> {out_glb}")
                generated += 1
            else:
                print(f"Unexpected response for {kind}: {res}")
        except Exception as exc:
            print(f"Hunyuan3D generation failed for {kind}: {exc}")

    print(f"Done: {generated}/{len(targets)} 3D models generated.")
    return 0 if generated > 0 else 2


if __name__ == "__main__":
    sys.exit(generate_with_hunyuan(sys.argv[1:] or None))

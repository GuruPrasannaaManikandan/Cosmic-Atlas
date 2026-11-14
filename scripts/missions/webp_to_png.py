"""Convert the WebP textures written by gltf_decompress.mjs to PNG and point the .gltf at them.

    python scripts/missions/webp_to_png.py <outDir>

Unity cannot import WebP. PNG is lossless, so the pixels are exactly the NASA model's decoded WebP pixels.
"""
import json
import sys
from pathlib import Path

from PIL import Image


def main(d: Path) -> None:
    g = d / "model.gltf"
    js = json.loads(g.read_text(encoding="utf-8"))
    n = 0
    for im in js.get("images", []):
        uri = im.get("uri", "")
        if uri.endswith(".webp"):
            src = d / uri
            dst = src.with_suffix(".png")
            Image.open(src).save(dst, optimize=True)
            src.unlink()
            im["uri"] = dst.name
            im["mimeType"] = "image/png"
            n += 1
    g.write_text(json.dumps(js, indent=1), encoding="utf-8")
    print(f"{d.name}: {n} WebP textures converted to PNG")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

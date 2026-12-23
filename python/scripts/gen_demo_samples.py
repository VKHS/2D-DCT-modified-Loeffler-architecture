#!/usr/bin/env python3
"""Write docs/demo/samples.js: the example photos of the browser demo as grey PNG data URIs.

    python3 python/scripts/gen_demo_samples.py

Embedded data keeps the page usable from a local file as well.  All four photos
are CC0 or public domain, see docs/image_sources.md.
"""

from __future__ import annotations

import base64
import io
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python"))
from loeffler2d.photos import pyramid  # noqa: E402

SAMPLES = (("camera", 1, "Photographer"), ("rocket", 1, "Rocket"), ("coffee", 1, "Coffee"), ("retina", 2, "Retina"))


def main() -> None:
    items = []
    for name, k, title in SAMPLES:
        buf = io.BytesIO()
        Image.fromarray(pyramid(name, (k,))[k]).save(buf, "PNG", optimize=True)
        items.append({"title": title, "src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()})
        print(f"{name}: {buf.tell() / 1024:.0f} kB")
    text = "// Example photos, 8-bit grey PNG; written by python/scripts/gen_demo_samples.py\nconst SAMPLES = " + json.dumps(items, indent=1) + ";\n"
    (ROOT / "docs" / "demo" / "samples.js").write_text(text)


if __name__ == "__main__":
    main()

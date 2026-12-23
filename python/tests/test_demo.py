"""The JavaScript model of the browser demo against the golden vectors and the Python model."""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from loeffler2d import EXACT, CoreProcessor, TSCConfig
from loeffler2d.codec import codec_psnr
from loeffler2d.images import synthetic_scene

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "docs" / "demo" / "dct2d_core.js"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")


def node(script: str, data=None):
    p = subprocess.run(["node", "-e", f"const DCT = require({json.dumps(str(MODEL))});\n{script}"], input=json.dumps(data),
                       capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


@pytest.mark.parametrize("name", ["exact", "tsc", "ladder0", "ladder1", "ladder2"])
def test_golden_vectors(name):
    script = """
const fs = require("fs"), dir = DIR;
const text = (f) => fs.readFileSync(`${dir}/${f}`, "utf8").trim().split("\\n");
const kv = Object.fromEntries(text("config.txt").map((l) => l.split(" = ")));
const cfg = { enable: kv.tsc_enable === "1", skip: kv.tsc_skip === "1", t0: +kv.t0, step: +kv.step, tmax: +kv.tmax };
const rows = text("input_rows.hex"), cols = text("expected_cols.hex"), status = text("expected_status.hex");
const lane = (line, k, digits) => parseInt(line.substr(line.length - digits * (k + 1), digits), 16);
let errors = 0;
status.forEach((s, b) => {
  const px = Array.from({ length: 64 }, (_, i) => lane(rows[8 * b + (i >> 3)], i & 7, 2));
  const r = DCT.block(px, cfg);
  for (let i = 0; i < 64; i++) errors += (r.words[i] & 0xfff) !== lane(cols[8 * b + (i & 7)], i >> 3, 3);
  const word = r.similar.reduce((a, v, k) => a | (v ? 1 << k : 0), 0) | (r.skipped ? 256 : 0) | (r.thr << 9);
  errors += word !== parseInt(s, 16);
});
console.log(JSON.stringify([status.length, errors]));
""".replace("DIR", json.dumps(str(ROOT / "vectors" / "core" / name)))
    blocks, errors = node(script)
    assert blocks in (14, 87) and errors == 0


@pytest.mark.parametrize("tsc", [EXACT, TSCConfig(), TSCConfig(t0=9, step=2, tmax=13, skip=False)])
def test_image_and_codec(tsc):
    img = synthetic_scene(128, seed=3)
    cfg = {"enable": tsc.enable, "skip": tsc.skip, "t0": tsc.t0, "step": tsc.step, "tmax": tsc.tmax}
    out = node("""
const { img, w, h, cfg } = JSON.parse(require("fs").readFileSync(0));
const r = DCT.image(Uint8Array.from(img), w, h, cfg, 75);
console.log(JSON.stringify({ similar: [...r.similar], skipped: [...r.skipped], clocks: r.clocks, psnr: r.psnr }));
""", {"img": img.ravel().tolist(), "w": img.shape[1], "h": img.shape[0], "cfg": cfg})
    coefs, res = CoreProcessor(tsc).forward(img)
    assert np.array_equal(out["similar"], res.similar.sum(-1).ravel())
    assert np.array_equal(out["skipped"], res.skipped.ravel())
    assert out["clocks"] == int(np.where(res.skipped, 104, 128).sum()) + 16
    assert out["psnr"] == pytest.approx(codec_psnr(img, coefs, 75)[0], abs=1e-6)

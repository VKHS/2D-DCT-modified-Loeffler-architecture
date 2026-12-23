// ============================================================================
//  dct2d_core.js  -  bit-accurate model of the paper's processor in JavaScript
//
//  Same integers as rtl/core, hls/ and python/loeffler2d/core_model.py; checked
//  against vectors/core by python/tests/test_demo.py.  Used by docs/index.html.
// ============================================================================
"use strict";

const DCT = (() => {
  // round(c * 2^10)
  const E_K = 554, E_A = 784, E_B = 1892;        // sqrt2 * C6
  const O3_K = 851, O3_A = -283, O3_B = 1420;    // C3
  const O1_K = 1004, O1_A = -805, O1_B = 1204;   // C1
  const R2 = 1448;                               // sqrt2
  const RND = 512, CF = 10;
  const TI = [0, 2, 3, 5, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 22];
  const PAPER = { enable: true, skip: true, t0: 5, step: 1, tmax: 10 };

  const ssu = (x) => (x >> 1) | (x & 1);         // x / 2, ties to odd

  // 8-point DCT: x[i], x[i + sx], ... -> y[o], y[o + sy], ...
  function engine(x, i, sx, y, o, sy) {
    const s0 = ssu(x[i]), s1 = ssu(x[i + sx]), s2 = ssu(x[i + 2 * sx]), s3 = ssu(x[i + 3 * sx]);
    const s4 = ssu(x[i + 4 * sx]), s5 = ssu(x[i + 5 * sx]), s6 = ssu(x[i + 6 * sx]), s7 = ssu(x[i + 7 * sx]);
    // stage 1
    const a0 = ssu(s0 + s7), a1 = ssu(s1 + s6), a2 = ssu(s2 + s5), a3 = ssu(s3 + s4);
    const a4 = ssu(s3 - s4), a5 = ssu(s2 - s5), a6 = ssu(s1 - s6), a7 = ssu(s0 - s7);
    // stage 2
    const b0 = ssu(a0 + a3), b3 = ssu(a0 - a3), b1 = ssu(a1 + a2), b2 = ssu(a1 - a2);
    const p3 = O3_K * (a4 + a7) + RND, p1 = O1_K * (a5 + a6) + RND;
    const b4 = ssu((p3 + O3_A * a7) >> CF), b7 = ssu((p3 - O3_B * a4) >> CF);
    const b5 = ssu((p1 + O1_A * a6) >> CF), b6 = ssu((p1 - O1_B * a5) >> CF);
    // stage 3
    const pe = E_K * (b2 + b3) + RND;
    y[o] = b0 + b1;
    y[o + 4 * sy] = b0 - b1;
    y[o + 2 * sy] = (pe + E_A * b3) >> CF;
    y[o + 6 * sy] = (pe - E_B * b2) >> CF;
    const d4 = ssu(b4 + b6), d6 = ssu(b4 - b6), d7 = ssu(b7 + b5), d5 = ssu(b7 - b5);
    // stage 4
    y[o + sy] = (d7 + d4) * 2;
    y[o + 7 * sy] = (d7 - d4) * 2;
    y[o + 3 * sy] = ((R2 * d5 + RND) >> CF) * 2;
    y[o + 5 * sy] = ((R2 * d6 + RND) >> CF) * 2;
  }

  // One block of 64 pixels (row-major). Returns the output words 2*F[v][u] at 8v + u
  // and everything the TSC unit decided on the way.
  function block(px, cfg) {
    const x = new Int32Array(64), rows = new Int32Array(64), bank = new Int32Array(64), words = new Int32Array(64);
    for (let i = 0; i < 64; i++) x[i] = (px[i] - 128) << 4;
    const similar = Array(8).fill(false), distance = Array(8).fill(null), limit = Array(8).fill(null);
    const line = Array(8).fill(0);
    let kept = 0, thr = cfg.t0, top = true, skipped = false;
    for (let r = 0; r < 8; r++) {
      engine(x, 8 * r, 1, rows, 8 * r, 1);
      if (r > 0) {
        let d = 0;
        for (let k = 0; k < 8; k++) d = Math.max(d, Math.abs(rows[8 * r + k] - rows[8 * kept + k]));
        distance[r] = d;
        limit[r] = TI[thr];
        similar[r] = skipped || (cfg.enable && d < TI[thr]);
        if (!similar[r]) {
          kept = r;
          thr = Math.min(thr + cfg.step, cfg.tmax);
        }
        line[r] = line[r - 1] + (similar[r] ? 0 : 1);
        if (r <= 3) top = top && similar[r];
        if (r === 3) skipped = cfg.enable && cfg.skip && top;
      }
      for (let k = 0; k < 8; k++) bank[8 * r + k] = rows[8 * kept + k];
    }
    for (let u = 0; u < 8; u++) engine(bank, u, 8, words, u, 8);
    return { words, rows, similar, distance, limit, line, skipped, thr };
  }

  // -------------------------------------------------- grey image and codec
  const QT = [16, 11, 10, 16, 24, 40, 51, 61, 12, 12, 14, 19, 26, 58, 60, 55, 14, 13, 16, 24, 40, 57, 69, 56,
    14, 17, 22, 29, 51, 87, 80, 62, 18, 22, 37, 56, 68, 109, 103, 77, 24, 35, 55, 64, 81, 104, 113, 92,
    49, 64, 78, 87, 103, 121, 120, 101, 72, 92, 95, 98, 112, 100, 103, 99];
  const C8 = Array.from({ length: 8 }, (_, k) => Array.from({ length: 8 }, (_, n) =>
    Math.sqrt((k ? 2 : 1) / 8) * Math.cos(((2 * n + 1) * k * Math.PI) / 16)));

  function rint(v) {                             // half to even, like numpy
    const f = Math.floor(v), d = v - f;
    return d < 0.5 ? f : d > 0.5 ? f + 1 : f + (f & 1);
  }

  function quantTable(quality) {
    const s = quality < 50 ? Math.floor(5000 / quality) : 200 - 2 * quality;
    return QT.map((q) => Math.min(255, Math.max(1, Math.floor((q * s + 50) / 100))));
  }

  // quantise, dequantise, inverse DCT, +128, 8 bit
  function decodeBlock(words, qt, out) {
    const f = new Float64Array(64), t = new Float64Array(64);
    for (let i = 0; i < 64; i++) f[i] = qt ? rint(words[i] / 2 / qt[i]) * qt[i] : words[i] / 2;
    for (let n = 0; n < 8; n++) for (let u = 0; u < 8; u++) {
      let s = 0;
      for (let v = 0; v < 8; v++) s += C8[v][n] * f[8 * v + u];
      t[8 * n + u] = s;
    }
    for (let n = 0; n < 8; n++) for (let m = 0; m < 8; m++) {
      let s = 0;
      for (let u = 0; u < 8; u++) s += t[8 * n + u] * C8[u][m];
      out[8 * n + m] = Math.min(255, Math.max(0, rint(s + 128)));
    }
  }

  // grey: Uint8Array of width * height, both multiples of 8
  function image(grey, width, height, cfg, quality) {
    const bw = width / 8, bh = height / 8, qt = quality ? quantTable(quality) : null;
    const similar = new Uint8Array(bw * bh), skipped = new Uint8Array(bw * bh), out = new Uint8ClampedArray(width * height);
    const px = new Uint8Array(64), rec = new Float64Array(64);
    let clocks = 16, se = 0;
    for (let y = 0; y < bh; y++) for (let x = 0; x < bw; x++) {
      for (let i = 0; i < 64; i++) px[i] = grey[(8 * y + (i >> 3)) * width + 8 * x + (i & 7)];
      const b = block(px, cfg), k = y * bw + x;
      similar[k] = b.similar.filter(Boolean).length;
      skipped[k] = b.skipped ? 1 : 0;
      clocks += b.skipped ? 104 : 128;
      decodeBlock(b.words, qt, rec);
      for (let i = 0; i < 64; i++) {
        out[(8 * y + (i >> 3)) * width + 8 * x + (i & 7)] = rec[i];
        se += (rec[i] - px[i]) ** 2;
      }
    }
    const psnr = se ? 10 * Math.log10((255 * 255 * width * height) / se) : Infinity;
    return { similar, skipped, out, clocks, psnr, blocks: bw * bh };
  }

  return { block, image, PAPER, OFF: { ...PAPER, enable: false, skip: false } };
})();

if (typeof module !== "undefined") module.exports = DCT;

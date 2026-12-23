// ============================================================================
//  dct2d_core.cpp  -  the paper's processor in C++ for Vitis HLS
//
//  Bit-exact with rtl/core and python/loeffler2d/core_model.py, and organised
//  like the RTL: a vector passes three slots, one group of eight samples each.
//
//      slot A  transfer()  reads eight samples   (pixels or register bank)
//      slot B  compute()   DCT engine and TSC unit
//      slot C  transfer()  writes eight words    (register bank or output)
//
//  transfer() and compute() work on different registers and can run at the
//  same time.  The group loop plays the role of the 24-state controller.
// ============================================================================
#include "dct2d_core.h"

// round(c * 2^10)   (python/scripts/gen_rtl_constants.py --core)
static const int E_K = 554;     // sqrt2*cos(6pi/16)
static const int E_A = 784;     // sqrt2*(cos(2pi/16)-cos(6pi/16))
static const int E_B = 1892;    // sqrt2*(cos(2pi/16)+cos(6pi/16))
static const int O3_K = 851;    // cos(3pi/16)
static const int O3_A = -283;   // cos(5pi/16)-cos(3pi/16)
static const int O3_B = 1420;   // cos(3pi/16)+cos(5pi/16)
static const int O1_K = 1004;   // cos(pi/16)
static const int O1_A = -805;   // cos(7pi/16)-cos(pi/16)
static const int O1_B = 1204;   // cos(pi/16)+cos(7pi/16)
static const int R2 = 1448;     // sqrt2

// |difference| < TI[m]: threshold m * 0.001 on the [0, 1] intensity scale
static const uint8_t TI[16] = {0, 2, 3, 5, 6, 8, 9, 11, 12, 13, 15, 16, 18, 19, 21, 22};
static const uint8_t ORDER[8] = {0, 4, 2, 6, 7, 3, 5, 1};

enum kind_t { NONE, ROW, DROPPED, COL };
struct slot_t {
    kind_t kind;
    uint8_t idx;
};

// safe scaling unit: x / 2, ties to odd
static inline word_t ssu(word_t x) {
#pragma HLS INLINE
    return (word_t)((x >> 1) | (x & 1));
}

static inline word_t round_shift(prod_t v) {
#pragma HLS INLINE
    return (word_t)((v + (1 << (CORE_CF - 1))) >> CORE_CF);
}

// ---------------------------------------------------------------------------
//  Modified Loeffler engine: SSU in front of every stage, 11 mult, 29 add
// ---------------------------------------------------------------------------
static void core_engine(const word_t x[8], word_t y[8]) {
#pragma HLS INLINE
    word_t s[8], a[8], b[8], d[8];
#pragma HLS ARRAY_PARTITION variable=s complete
#pragma HLS ARRAY_PARTITION variable=a complete
#pragma HLS ARRAY_PARTITION variable=b complete
#pragma HLS ARRAY_PARTITION variable=d complete

    // stage 1
    for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
        s[i] = ssu(x[i]);
    }
    for (int i = 0; i < 4; i++) {
#pragma HLS UNROLL
        a[i] = s[i] + s[7 - i];
        a[7 - i] = s[i] - s[7 - i];
    }

    // stage 2: even butterflies, rotations C3 on lanes 4,7 and C1 on lanes 5,6
    for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
        s[i] = ssu(a[i]);
    }
    b[0] = s[0] + s[3];
    b[3] = s[0] - s[3];
    b[1] = s[1] + s[2];
    b[2] = s[1] - s[2];
    prod_t p3 = (prod_t)O3_K * (word_t)(s[4] + s[7]);
    prod_t p1 = (prod_t)O1_K * (word_t)(s[5] + s[6]);
    b[4] = round_shift(p3 + (prod_t)O3_A * s[7]);
    b[7] = round_shift(p3 - (prod_t)O3_B * s[4]);
    b[5] = round_shift(p1 + (prod_t)O1_A * s[6]);
    b[6] = round_shift(p1 - (prod_t)O1_B * s[5]);

    // stage 3: outputs 0, 4, 2, 6; odd butterflies
    for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
        s[i] = ssu(b[i]);
    }
    prod_t pe = (prod_t)E_K * (word_t)(s[2] + s[3]);
    y[0] = s[0] + s[1];
    y[4] = s[0] - s[1];
    y[2] = round_shift(pe + (prod_t)E_A * s[3]);
    y[6] = round_shift(pe - (prod_t)E_B * s[2]);
    d[4] = s[4] + s[6];
    d[6] = s[4] - s[6];
    d[7] = s[7] + s[5];
    d[5] = s[7] - s[5];

    // stage 4: outputs 7, 1, 3, 5; one bit up to the scale of the even half
    for (int i = 4; i < 8; i++) {
#pragma HLS UNROLL
        s[i] = ssu(d[i]);
    }
    y[1] = (word_t)(s[7] + s[4]) * 2;
    y[7] = (word_t)(s[7] - s[4]) * 2;
    y[3] = round_shift((prod_t)R2 * s[5]) * 2;
    y[5] = round_shift((prod_t)R2 * s[6]) * 2;
}

// ---------------------------------------------------------------------------
//  Slots A and C: eight samples in, eight words out
// ---------------------------------------------------------------------------
static void transfer(stream_t<pixel_t> &px, stream_t<coef_t> &coef, word_t bank[64], const uint8_t line_of[8],
                     slot_t a, slot_t c, uint8_t line, const word_t kept[8], word_t x[8]) {
#pragma HLS INLINE off
TRANSFER:
    for (int j = 0; j < 8; j++) {
#pragma HLS PIPELINE II=1
#pragma HLS DEPENDENCE variable=bank inter false
        // the read address never meets the write address of the same or the next clock
        word_t from_bank = bank[8 * line_of[j] + ORDER[a.idx & 7]];
        if (a.kind == ROW)
            x[j] = (word_t)(((int)px.read() - 128) * 16);
        else if (a.kind == COL)
            x[j] = from_bank;
        if (c.kind == ROW)
            bank[8 * line + ORDER[j]] = kept[ORDER[j]];
        else if (c.kind == COL)
            coef.write((coef_t)kept[ORDER[j]]);
    }
}

// ---------------------------------------------------------------------------
//  Slot B: engine, difference to the kept spectrum
// ---------------------------------------------------------------------------
static void compute(const word_t x[8], const word_t kept[8], uint8_t limit, word_t y[8], bool &below) {
#pragma HLS INLINE off
#pragma HLS PIPELINE
    core_engine(x, y);
    bool all = true;
    for (int k = 0; k < 8; k++) {
#pragma HLS UNROLL
        int d = (int)y[k] - (int)kept[k];
        all = all && ((d < 0 ? -d : d) < limit);
    }
    below = all;
}

// ---------------------------------------------------------------------------
void dct2d_core(stream_t<pixel_t> &px, stream_t<coef_t> &coef, const tsc_config_t &cfg, block_status_t &status) {
#pragma HLS INTERFACE axis port=px
#pragma HLS INTERFACE axis port=coef
#pragma HLS ALLOCATION function instances=compute limit=1
    word_t bank[64];                 // 8x8 register bank
    uint8_t line_of[8];              // address generator: line that holds row r
    word_t x[8], xb[8], y[8], kept[8];
#pragma HLS BIND_STORAGE variable=bank type=ram_1wnr impl=lutram
#pragma HLS ARRAY_PARTITION variable=line_of complete
#pragma HLS ARRAY_PARTITION variable=x complete
#pragma HLS ARRAY_PARTITION variable=xb complete
#pragma HLS ARRAY_PARTITION variable=y complete
#pragma HLS ARRAY_PARTITION variable=kept complete
    for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
        line_of[i] = 0;
        x[i] = xb[i] = y[i] = kept[i] = 0;
    }

    slot_t a = {ROW, 0}, b = {NONE, 0}, c = {NONE, 0};
    uint8_t line = 0, thr = cfg.t0, similar_mask = 0;
    bool top_similar = true, skipped = false;

GROUP:
    while (a.kind != NONE || b.kind != NONE || c.kind != NONE) {
#pragma HLS LOOP_TRIPCOUNT min=15 max=18
        bool below;
        transfer(px, coef, bank, line_of, a, c, line, kept, x);
        compute(xb, kept, TI[thr], y, below);

        // decision about slot B
        bool similar = b.kind == ROW && b.idx != 0 && cfg.enable && below;
        bool skip = similar && cfg.skip && top_similar && b.idx == 3;
        if (b.kind == ROW) {
            if (b.idx != 0 && !similar) {
                int raised = thr + cfg.step;
                thr = (uint8_t)(raised > cfg.tmax ? cfg.tmax : raised);
                line++;
            }
            if (b.idx != 0) top_similar = top_similar && similar;
            line_of[b.idx] = line;
            if (similar) similar_mask |= (uint8_t)(1u << b.idx);
        }
        if (skip) {
            skipped = true;
            similar_mask |= 0xF0;
            for (int r = 4; r < 8; r++) {
#pragma HLS UNROLL
                line_of[r] = line;
            }
        }
        for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
            if (b.kind == COL || (b.kind == ROW && !similar)) kept[i] = y[i];
        }

        // A -> B; row 7 is decided in this group, so column 0 gets it from kept
        for (int i = 0; i < 8; i++) {
#pragma HLS UNROLL
            xb[i] = (i == 7 && a.kind == COL && a.idx == 0) ? kept[0] : x[i];
        }
        c.kind = (b.kind == COL || (b.kind == ROW && !similar)) ? b.kind : NONE;
        c.idx = b.idx;
        b.kind = (skip && a.kind == ROW) ? DROPPED : a.kind;
        b.idx = a.idx;
        if (skip)
            a.kind = COL, a.idx = 0;
        else if (a.kind == ROW && a.idx == 7)
            a.kind = COL, a.idx = 0;
        else if (a.kind == COL && a.idx == 7)
            a.kind = NONE;
        else
            a.idx++;
    }

DROP:
    for (int i = 0; skipped && i < 24; i++) {   // pixels of rows 5..7
#pragma HLS PIPELINE II=1
        (void)px.read();
    }
    status.similar = similar_mask;
    status.skipped = skipped;
    status.thr = thr;
}

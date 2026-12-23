// ============================================================================
//  dct2d_core.h  -  HLS version of the paper's processor (rtl/core)
// ============================================================================
#ifndef DCT2D_CORE_H
#define DCT2D_CORE_H

#include "dct2d_common.h"

#define CORE_W 12   // word length
#define CORE_CF 10  // fractional bits of the constants

typedef signed_word<CORE_W>::type word_t;
typedef signed_word<CORE_W + CORE_CF>::type prod_t;   // products and rotation sums

// One 8x8 block per call.
//   px    64 pixels, row-major
//   coef  64 words 2*F[v][u], column by column; u and v run in the order
//         0,4,2,6,7,3,5,1 in which the flow graph delivers the coefficients
void dct2d_core(stream_t<pixel_t> &px, stream_t<coef_t> &coef, const tsc_config_t &cfg, block_status_t &status);

#endif

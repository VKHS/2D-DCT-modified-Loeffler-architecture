// ============================================================================
//  dct2d_row_parallel.h  -  HLS version of the row-parallel variant
// ============================================================================
#ifndef DCT2D_ROW_PARALLEL_H
#define DCT2D_ROW_PARALLEL_H

#include "dct2d_common.h"

#define RP_CF 13  // fractional bits of the rotation constants
#define RP_RF 2   // guard bits carried from the row to the column pass
#define RP_WR 13  // row-engine word length    (8 + RF + 3)
#define RP_WK 16  // column-engine word length (WR + 3)

typedef signed_word<RP_WR>::type row_t;         // row spectra (scale sqrt8)
typedef signed_word<RP_WK>::type col_t;         // column-engine words (scale 8)
typedef signed_word<RP_WK + 17>::type acc_t;    // products and rotation sums

//  in[r][k]  : pixel k of row r
//  out[v][u] : orthonormal 2-D DCT, vertical frequency v, horizontal frequency u
void dct2d_row_parallel(const pixel_t in[8][8], coef_t out[8][8], const tsc_config_t &cfg, block_status_t &status);

#endif

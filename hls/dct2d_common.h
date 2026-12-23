// ============================================================================
//  dct2d_common.h  -  types shared by the two HLS designs and the test bench
//
//  dct2d_core           architecture of the paper: one engine, 12-bit words
//  dct2d_row_parallel   two engines, one row in and one column out per clock
//
//  With Vitis HLS the arbitrary-precision types and hls::stream are used.  A
//  plain C++17 compiler falls back to 64-bit integers and a small FIFO class;
//  the results are identical because no node overflows its declared width.
//  -DDCT_CHECK_WIDTHS makes the fallback stop at the first value that does not
//  fit the width declared for it.
// ============================================================================
#ifndef DCT2D_COMMON_H
#define DCT2D_COMMON_H

#include <stdint.h>

#if defined(__has_include)
#if __has_include(<ap_int.h>) && __has_include(<hls_stream.h>)
#define DCT_HAVE_VITIS_HLS 1
#endif
#endif

#ifdef DCT_HAVE_VITIS_HLS
#include <ap_int.h>
#include <hls_stream.h>
template <int W> struct signed_word { typedef ap_int<W> type; };
typedef ap_uint<8> pixel_t;
template <typename T> using stream_t = hls::stream<T>;
#else
#include <cstdio>
#include <cstdlib>
#include <deque>
#ifdef DCT_CHECK_WIDTHS
template <int W> class checked_int {
    int64_t v;
public:
    checked_int() : v(0) {}
    checked_int(int64_t x) : v(x) {
        if (x < -(INT64_C(1) << (W - 1)) || x >= (INT64_C(1) << (W - 1))) {
            std::printf("WIDTH ERROR: %lld does not fit %d bits\n", (long long)x, W);
            std::exit(1);
        }
    }
    template <int V> checked_int(const checked_int<V> &x) : checked_int((int64_t)x) {}
    operator int64_t() const { return v; }
};
template <int W> struct signed_word { typedef checked_int<W> type; };
#else
template <int W> struct signed_word { typedef int64_t type; };
#endif
typedef uint8_t pixel_t;
template <typename T> class stream_t {
    std::deque<T> q;
public:
    bool empty() const { return q.empty(); }
    void write(const T &v) { q.push_back(v); }
    T read() { T v = q.front(); q.pop_front(); return v; }
};
#endif

typedef signed_word<12>::type coef_t;   // output words of both designs

// TSC settings; threshold indices count steps of 0.001
struct tsc_config_t {
    bool enable;    // stage 1: replace similar rows
    bool skip;      // stage 2: rows 4..7 follow row 3
    uint8_t t0;     // default threshold   5 = 0.005
    uint8_t step;   // adaptive step       1 = 0.001
    uint8_t tmax;   // maximum threshold  10 = 0.010
};

struct block_status_t {
    uint8_t similar;  // bit r: row r uses the DCT of row r-1
    bool skipped;     // second stage
    uint8_t thr;      // threshold index after the block
};

#endif

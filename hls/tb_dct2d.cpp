// ============================================================================
//  tb_dct2d.cpp  -  C simulation / co-simulation test bench of both HLS designs
//
//      ./hls_csim [vector_set ...]
//      default: all sets of vectors/core and vectors/row_parallel
//
//  Every set names its architecture and TSC settings in config.txt.  All
//  coefficients and the block status are compared.  Returns 0 on success, as
//  csim_design and cosim_design require.
// ============================================================================
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "dct2d_core.h"
#include "dct2d_row_parallel.h"

static const int ORDER[8] = {0, 4, 2, 6, 7, 3, 5, 1};

static std::vector<std::string> read_words(const std::string &path) {
    std::vector<std::string> out;
    std::ifstream f(path.c_str());
    std::string s;
    while (f >> s) out.push_back(s);
    return out;
}

static std::map<std::string, std::string> read_config(const std::string &path) {
    std::map<std::string, std::string> kv;
    std::ifstream f(path.c_str());
    std::string line, key, eq, value;
    while (std::getline(f, line)) {
        std::istringstream is(line);
        if (is >> key >> eq >> value) kv[key] = value;
    }
    return kv;
}

static int hexval(const std::string &s, size_t pos, size_t n) {
    return (int)std::strtol(s.substr(pos, n).c_str(), nullptr, 16);
}

static int run_set(const std::string &dir) {
    std::map<std::string, std::string> kv = read_config(dir + "/config.txt");
    std::vector<std::string> rows = read_words(dir + "/input_rows.hex");
    std::vector<std::string> cols = read_words(dir + "/expected_cols.hex");
    std::vector<std::string> stat = read_words(dir + "/expected_status.hex");
    const std::string arch = kv["architecture"];
    if (rows.empty() || rows.size() != cols.size() || rows.size() != 8 * stat.size() ||
        (arch != "core" && arch != "row_parallel")) {
        std::printf("FAIL: cannot read vector set %s\n", dir.c_str());
        return 1;
    }
    tsc_config_t cfg;
    cfg.enable = std::atoi(kv["tsc_enable"].c_str()) != 0;
    cfg.skip = std::atoi(kv["tsc_skip"].c_str()) != 0;
    cfg.t0 = (uint8_t)std::atoi(kv["t0"].c_str());
    cfg.step = (uint8_t)std::atoi(kv["step"].c_str());
    cfg.tmax = (uint8_t)std::atoi(kv["tmax"].c_str());

    int errors = 0;
    for (size_t b = 0; b < stat.size(); b++) {
        block_status_t st;
        int got[8][8];
        if (arch == "core") {
            static stream_t<pixel_t> px;
            static stream_t<coef_t> coef;
            for (int r = 0; r < 8; r++)
                for (int k = 0; k < 8; k++) px.write((pixel_t)hexval(rows[8 * b + r], 14 - 2 * k, 2));
            dct2d_core(px, coef, cfg, st);
            for (int c = 0; c < 8; c++)
                for (int j = 0; j < 8; j++) got[ORDER[j]][ORDER[c]] = (int)coef.read();
            if (!px.empty() || !coef.empty()) {
                std::printf("STREAM ERROR block %zu: words left in a stream\n", b);
                return 1;
            }
        } else {
            pixel_t in[8][8];
            coef_t out[8][8];
            for (int r = 0; r < 8; r++)
                for (int k = 0; k < 8; k++) in[r][k] = (pixel_t)hexval(rows[8 * b + r], 14 - 2 * k, 2);
            dct2d_row_parallel(in, out, cfg, st);
            for (int v = 0; v < 8; v++)
                for (int u = 0; u < 8; u++) got[v][u] = (int)out[v][u];
        }
        for (int u = 0; u < 8; u++)
            for (int v = 0; v < 8; v++) {
                int e = hexval(cols[8 * b + u], 21 - 3 * v, 3);
                if (e >= 2048) e -= 4096;
                if (got[v][u] != e && ++errors <= 10)
                    std::printf("MISMATCH %s block %zu [%d][%d]: got %d expected %d\n", dir.c_str(), b, v, u,
                                got[v][u], e);
            }
        int gs = (st.thr << 9) | (st.skipped ? 256 : 0) | st.similar;
        if (gs != hexval(stat[b], 0, 4) && ++errors <= 10)
            std::printf("STATUS MISMATCH %s block %zu: got %04x expected %s\n", dir.c_str(), b, gs, stat[b].c_str());
    }
    std::printf("%s: HLS dct2d_%s vec=%s blocks=%zu errors=%d\n", errors ? "FAIL" : "PASS", arch.c_str(),
                dir.c_str(), stat.size(), errors);
    return errors ? 1 : 0;
}

int main(int argc, char **argv) {
    std::vector<std::string> sets(argv + 1, argv + argc);
    if (sets.empty())
        for (const char *arch : {"core", "row_parallel"})
            for (const char *set : {"exact", "tsc", "ladder0", "ladder1", "ladder2"})
                sets.push_back(std::string("vectors/") + arch + "/" + set);
    int fail = 0;
    for (const std::string &s : sets) fail |= run_set(s);
    std::printf(fail ? "HLS C-SIM FAILED\n" : "HLS C-SIM PASSED\n");
    return fail;
}

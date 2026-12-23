// ============================================================================
//  tb_engines.v  -  self-checking test bench of the two 1-D engines
//
//      iverilog -g2005 -o tb_engines.vvp rtl/tb/tb_engines.v rtl/core/core_ssu.v \
//               rtl/core/core_dct_engine.v rtl/row_parallel/loeffler_dct8.v
//      vvp tb_engines.vvp                   (run from the repository root)
//
//  core_dct_engine   full-range 12-bit inputs, 5 to 12 clocks between vectors,
//                    random stalls; all outputs but 3 and 5 are checked with
//                    early_valid, all outputs with out_valid one clock later
//  loeffler_dct8     10-bit row words, one vector per clock
//
//  Vectors: vectors/<architecture>/engine/{input,expected}.hex
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module tb_engines;

    parameter integer NV = 512;

    reg clk = 1'b0;
    always #2.415 clk = ~clk;
    reg rst = 1'b1;
    integer seed, core_errors, rp_errors;
    reg     core_done, rp_done;

    // -------------------------------------------------- engine of the paper
    localparam integer W = 12;
    reg              ce, start;
    reg  [8*W-1:0]   cx;
    wire             early_valid, core_valid;
    wire [8*W-1:0]   cy;
    reg  [8*W-1:0]   cin [0:NV-1], cexp [0:NV-1];

    core_dct_engine u_core (.clk(clk), .rst(rst), .ce(ce), .start(start), .in_x(cx),
                            .early_valid(early_valid), .out_valid(core_valid), .out_y(cy));

    integer ci, ce_n, co_n, wait_n, active, start_at, latency;
    initial begin
        $readmemh("vectors/core/engine/input.hex", cin);
        $readmemh("vectors/core/engine/expected.hex", cexp);
        seed = 1; ci = 0; ce_n = 0; co_n = 0; wait_n = 0; core_errors = 0; core_done = 1'b0;
        active = 0; start_at = 0; latency = -1;
        ce = 1'b0; start = 1'b0; cx = 0;
        repeat (3) @(negedge clk);
        rst = 1'b0;
    end

    always @(negedge clk) if (!rst) begin
        ce    = (($unsigned($random(seed)) % 4) != 0);
        start = (ci < NV) && (wait_n == 0);
        cx    = start ? cin[ci] : {$random(seed), $random(seed), $random(seed)};
    end

    always @(posedge clk) if (!rst && ce) begin
        active = active + 1;                     // clocks with ce = 1
        if (start) begin
            if (ci == 0) start_at = active;
            ci     = ci + 1;
            wait_n = 4 + ($unsigned($random(seed)) % 8);
        end else if (wait_n > 0)
            wait_n = wait_n - 1;
        if (early_valid) begin                   // lanes 0,1,2 / 4 / 6,7
            if (cy[0 +: 3*W] !== cexp[ce_n][0 +: 3*W] || cy[4*W +: W] !== cexp[ce_n][4*W +: W] ||
                cy[6*W +: 2*W] !== cexp[ce_n][6*W +: 2*W]) begin
                core_errors = core_errors + 1;
                if (core_errors <= 5) $display("MISMATCH core engine, early outputs of vector %0d", ce_n);
            end
            ce_n = ce_n + 1;
        end
        if (core_valid) begin
            if (latency < 0) latency = active - start_at;
            if (cy !== cexp[co_n]) begin
                core_errors = core_errors + 1;
                if (core_errors <= 5)
                    $display("MISMATCH core engine, vector %0d: got %h expected %h", co_n, cy, cexp[co_n]);
            end
            co_n = co_n + 1;
            if (co_n == NV) begin
                core_done = 1'b1;
                if (core_errors == 0 && ce_n == NV)
                    $display("PASS: core_dct_engine vectors=%0d latency=%0d", NV, latency);
                else
                    $display("FAIL: core_dct_engine errors=%0d", core_errors);
            end
        end
    end

    // ------------------------------------------------- row-parallel engine
    localparam integer WI = 10, WD = 13;
    reg              rv;
    reg  [8*WI-1:0]  rx;
    wire             rp_valid;
    wire [0:0]       rp_tag;
    wire [8*WD-1:0]  ry;
    reg  [8*WI-1:0]  rin [0:NV-1];
    reg  [8*WD-1:0]  rexp [0:NV-1];

    loeffler_dct8 #(.WI(WI), .WD(WD), .CF(13), .TAGW(1)) u_rp (
        .clk(clk), .rst(rst), .in_valid(rv), .in_tag(1'b0), .in_x(rx),
        .out_valid(rp_valid), .out_tag(rp_tag), .out_y(ry));

    integer ri, ro;
    initial begin
        $readmemh("vectors/row_parallel/engine/input.hex", rin);
        $readmemh("vectors/row_parallel/engine/expected.hex", rexp);
        ri = 0; ro = 0; rp_errors = 0; rp_done = 1'b0; rv = 1'b0; rx = 0;
    end

    always @(negedge clk) if (!rst) begin
        rv = (ri < NV);
        rx = rv ? rin[ri] : 80'd0;
        if (rv) ri = ri + 1;
    end

    always @(posedge clk) if (!rst && rp_valid && !rp_done) begin
        if (ry !== rexp[ro]) begin
            rp_errors = rp_errors + 1;
            if (rp_errors <= 5) $display("MISMATCH row-parallel engine, vector %0d: got %h expected %h", ro, ry, rexp[ro]);
        end
        ro = ro + 1;
        if (ro == NV) begin
            rp_done = 1'b1;
            if (rp_errors == 0) $display("PASS: loeffler_dct8 vectors=%0d", NV);
            else                $display("FAIL: loeffler_dct8 errors=%0d", rp_errors);
        end
    end

    // --------------------------------------------------------------- end
    always @(posedge clk) if (core_done && rp_done) $finish(0);
    initial begin
        #(4.83 * 40 * NV);
        $display("FAIL: engines timeout, core %0d/%0d row-parallel %0d/%0d", co_n, NV, ro, NV);
        $finish(0);
    end

endmodule

`default_nettype wire

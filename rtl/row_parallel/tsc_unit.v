// ============================================================================
//  tsc_unit.v  -  Threshold Set and Comparison unit, one row per clock
//
//  Same rule as rtl/core/core_tsc.v:
//      row r is similar when |Y_r(k) - Y_kept(k)| < TI[thr] for k = 0..7
//      not similar -> thr rises by cfg_step up to cfg_tmax; row 0 -> cfg_t0
//      rows 1, 2, 3 similar -> rows 4..7 take the kept spectrum (second stage)
//
//  Row r arrives before row r-1 is decided, so stage A prepares both cases:
//      a : difference to Y(r-1)      right if row r-1 is kept
//      b : difference to the kept    right if row r-1 is similar
//  Stage B compares both with the threshold and selects with the decision of
//  row r-1.  The loop decision -> selection is one 2:1 multiplexer.  Valid gaps
//  between rows need no special case.
//
//  Latency 2 clocks.  TI[m] = ceil(m*0.001*255*sqrt8*4), WT bits each.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module tsc_unit #(
    parameter integer W  = 13,                   // row-spectrum word length
    parameter integer WT = 6,                    // threshold width
    parameter [16*WT-1:0] TI = {6'd44, 6'd41, 6'd38, 6'd35, 6'd32, 6'd29, 6'd26, 6'd24,
                                6'd21, 6'd18, 6'd15, 6'd12, 6'd9,  6'd6,  6'd3,  6'd0}
) (
    input  wire              clk,
    input  wire              rst,
    input  wire              cfg_tsc_en,         // stage 1
    input  wire              cfg_skip_en,        // stage 2
    input  wire [3:0]        cfg_t0,             // default threshold index
    input  wire [3:0]        cfg_step,           // adaptive step
    input  wire [3:0]        cfg_tmax,           // maximum threshold index
    input  wire              in_valid,
    input  wire [2:0]        in_row,
    input  wire [8*W-1:0]    in_y,
    output reg               out_valid,
    output reg  [2:0]        out_row,
    output reg  [8*W-1:0]    out_y,
    output reg               out_similar,
    output reg               out_skipped         // second stage, valid with rows 3..7
);

    // ------------------------------------------------------------ stage A
    reg  [8*W-1:0]    prev_y;                    // Y(r-1) as received
    reg  [8*W-1:0]    kept_y;                    // spectrum kept for the last decided row
    reg  signed [W:0] da, db;
    reg  [W-1:0]      ma, mb;
    reg  [8*WT-1:0]   low_a_c, low_b_c;          // low bits of the differences
    reg  [7:0]        big_a_c, big_b_c;          // any higher bit set
    integer k;
    always @(*) begin
        da = {(W+1){1'b0}};
        db = {(W+1){1'b0}};
        ma = {W{1'b0}};
        mb = {W{1'b0}};
        for (k = 0; k < 8; k = k + 1) begin
            da = $signed(in_y[k*W +: W]) - $signed(prev_y[k*W +: W]);
            db = $signed(in_y[k*W +: W]) - $signed(kept_y[k*W +: W]);
            ma = da[W] ? -da : da;
            mb = db[W] ? -db : db;
            low_a_c[k*WT +: WT] = ma[WT-1:0];
            low_b_c[k*WT +: WT] = mb[WT-1:0];
            big_a_c[k] = |ma[W-1:WT];
            big_b_c[k] = |mb[W-1:WT];
        end
    end

    reg             va;
    reg  [2:0]      row_a;
    reg  [8*W-1:0]  y_a;
    reg  [8*WT-1:0] low_a, low_b;
    reg  [7:0]      big_a, big_b;
    always @(posedge clk) begin
        if (rst) va <= 1'b0;
        else     va <= in_valid;
        if (in_valid) begin
            row_a  <= in_row;
            y_a    <= in_y;
            prev_y <= in_y;
            low_a  <= low_a_c;
            low_b  <= low_b_c;
            big_a  <= big_a_c;
            big_b  <= big_b_c;
        end
    end

    // ------------------------------------------------------------ stage B
    reg             last_similar;                // decision of the previous row
    reg             top_similar;                 // rows 1..r-1 similar so far
    reg  [3:0]      thr;                         // threshold index in force
    wire [WT-1:0]   limit = TI[thr*WT +: WT];
    reg  [7:0]      below_a, below_b;
    integer j;
    always @(*)
        for (j = 0; j < 8; j = j + 1) begin
            below_a[j] = !big_a[j] && (low_a[j*WT +: WT] < limit);
            below_b[j] = !big_b[j] && (low_b[j*WT +: WT] < limit);
        end

    wire       match   = last_similar ? &below_b : &below_a;
    wire       forced  = out_skipped && row_a[2];
    wire       similar = cfg_tsc_en && (row_a != 3'd0) && (match || forced);
    wire [4:0] raised  = thr + cfg_step;

    always @(posedge clk) begin
        if (rst) begin
            out_valid    <= 1'b0;
            last_similar <= 1'b0;
            top_similar  <= 1'b0;
            thr          <= 4'd0;
            out_skipped  <= 1'b0;
        end else begin
            out_valid <= va;
            if (va) begin
                out_row      <= row_a;
                out_similar  <= similar;
                out_y        <= similar ? kept_y : y_a;
                last_similar <= similar;
                if (!similar)
                    kept_y <= y_a;
                if (row_a == 3'd0) begin
                    thr         <= cfg_t0;
                    top_similar <= 1'b1;
                end else begin
                    if (!similar)
                        thr <= (raised > cfg_tmax) ? cfg_tmax : raised[3:0];
                    top_similar <= top_similar && similar;
                    if (row_a == 3'd3)
                        out_skipped <= cfg_skip_en && top_similar && similar;
                end
            end
        end
    end

endmodule

`default_nettype wire

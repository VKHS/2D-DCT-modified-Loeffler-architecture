// ============================================================================
//  core_tsc.v  -  Threshold Set and Comparison unit
//
//  Compares the DCT of row r with the DCT kept for row r-1.  The rows are
//  similar when every coefficient differs by less than the threshold:
//
//      |Y_r(k) - Y_kept(k)| < TI[thr]   for k = 0..7,   TI[m] = ceil(m * 1.4425)
//
//  which is |X_r(k) - X_kept(k)| / 255 < m * 0.001 for the orthonormal row DCT X.
//
//  Threshold set
//      row 0          : thr <- cfg_t0                       (default 5 = 0.005)
//      not similar    : thr <- min(thr + cfg_step, cfg_tmax)   (1, 10 = 0.010)
//      similar        : thr unchanged
//  Second stage
//      rows 1, 2, 3 similar -> skip: rows 4..7 take the DCT of row 3
//
//  The comparison follows the order in which the flow graph completes the
//  outputs:
//      cmp_early   X(0), X(1), X(2), X(4), X(6), X(7): differences -> registers
//      cmp_late    X(3), X(5): differences -> registers; the six are compared
//      dec_en      X(3), X(5) are compared, decision
//  The decision is combinational so that the controller can branch on it in the
//  same clock.  Its path starts at registers and holds two comparators and an
//  AND: the result of the other six is registered, and so is the limit TI[thr],
//  because the threshold changes only with a decision, long before it is used.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module core_tsc #(
    parameter integer W  = 12,                   // word length
    parameter integer WT = 5,                    // threshold width
    parameter [16*WT-1:0] TI = {5'd22, 5'd21, 5'd19, 5'd18, 5'd16, 5'd15, 5'd13, 5'd12,
                                5'd11, 5'd9,  5'd8,  5'd6,  5'd5,  5'd3,  5'd2,  5'd0}
) (
    input  wire           clk,
    input  wire           rst,
    input  wire           ce,
    input  wire           cfg_tsc_en,            // stage 1
    input  wire           cfg_skip_en,           // stage 2
    input  wire [3:0]     cfg_t0,
    input  wire [3:0]     cfg_step,
    input  wire [3:0]     cfg_tmax,
    input  wire           cmp_early,             // all but X(3), X(5) of this row complete
    input  wire           cmp_late,              // X(3), X(5) complete
    input  wire           dec_en,                // decide about this row
    input  wire [2:0]     row,
    input  wire [8*W-1:0] y,                     // DCT of row r
    input  wire [8*W-1:0] kept,                  // DCT kept for row r-1
    output wire           similar,               // valid with dec_en, else 0
    output wire           skip,                  // only with dec_en
    output reg  [3:0]     thr                    // threshold index in force
);

    localparam [7:0] LATE = 8'b0010_1000;        // X(3), X(5)

    // -------------------------------------------- differences (registered)
    reg signed [W:0]  d;
    reg [W-1:0]       mag;
    reg [8*WT-1:0]    low_c, low_q;              // low bits of |difference|
    reg [7:0]         big_c, big_q;              // any higher bit set
    integer k;
    always @(*) begin
        d   = {(W+1){1'b0}};
        mag = {W{1'b0}};
        for (k = 0; k < 8; k = k + 1) begin
            d   = $signed(y[k*W +: W]) - $signed(kept[k*W +: W]);
            mag = d[W] ? -d : d;
            low_c[k*WT +: WT] = mag[WT-1:0];
            big_c[k]          = |mag[W-1:WT];
        end
    end
    integer n;
    always @(posedge clk)
        for (n = 0; n < 8; n = n + 1)
            if (ce && (LATE[n] ? cmp_late : cmp_early)) begin
                low_q[n*WT +: WT] <= low_c[n*WT +: WT];
                big_q[n]          <= big_c[n];
            end

    // ---------------------------------------------------------- comparison
    reg [WT-1:0] limit;                          // TI[thr], one clock behind thr
    always @(posedge clk) if (ce) limit <= TI[thr*WT +: WT];

    reg [7:0] below;
    integer j;
    always @(*)
        for (j = 0; j < 8; j = j + 1)
            below[j] = !big_q[j] && (low_q[j*WT +: WT] < limit);

    reg early_ok;                                // the six early coefficients are below the limit
    always @(posedge clk) begin
        if (rst)
            early_ok <= 1'b0;
        else if (ce && cmp_late)
            early_ok <= cfg_tsc_en && (row != 3'd0) && (&(below | LATE));
        else if (ce && dec_en)
            early_ok <= 1'b0;
    end
    assign similar = early_ok && (&(below | ~LATE));

    // ------------------------------------ threshold set and second stage
    reg        top_similar;                      // rows 1..r-1 similar so far
    wire [4:0] raised = thr + cfg_step;
    assign skip = dec_en && cfg_skip_en && similar && top_similar && (row == 3'd3);

    always @(posedge clk) begin
        if (rst) begin
            thr         <= 4'd0;
            top_similar <= 1'b0;
        end else if (ce && dec_en) begin
            if (row == 3'd0) begin
                thr         <= cfg_t0;
                top_similar <= 1'b1;
            end else begin
                if (!similar)
                    thr <= (raised > cfg_tmax) ? cfg_tmax : raised[3:0];
                top_similar <= top_similar && similar;
            end
        end
    end

`ifdef FORMAL
`include "formal/tsc_props.vh"
`endif

endmodule

`default_nettype wire

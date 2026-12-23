// ============================================================================
//  dct2d_core_top.v  -  2-D DCT processor of the paper (Fig. 2)
//
//      px_* --> level shift --> +------------+ --> kept --> coef_*
//                               | DCT engine |      |  ^
//                          +--> +------------+      |  | similar rows are
//                          |                        v  | not loaded
//                          +---- 8x8 register bank <-- TSC unit
//
//  One modified Loeffler engine computes both passes.  Row pass: the row
//  spectra go to the register bank under control of the TSC unit.  Column
//  pass: the bank is read column by column; the engine output is the 2-D DCT.
//
//  Streams (valid/ready)
//      px_data    8-bit pixels, row-major, 64 per block
//      coef_data  12-bit coefficients 2*F[v][u] (LSB = 1/2), column by column;
//                 u and v both run in the order 0,4,2,6,7,3,5,1
//
//  Timing      128 clocks per block, 104 when the second TSC stage skips rows
//              4..7; the last coefficient leaves 16 clocks after the block time.
//  Stalls      a missing pixel or a busy sink freezes the core (ce = 0).
//  Skipped     rows 5..7 are not computed; their 24 pixels are accepted and
//              dropped in parallel with the column pass.
//
//  cfg_* inputs are quasi-static.  blk_* describe the block at coef_*.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module dct2d_core_top #(
    parameter integer W  = 12,                   // word length
    parameter integer CF = 10,                   // fractional bits of the constants
    parameter integer WC = 12                    // width of the constants
) (
    input  wire         clk,
    input  wire         rst,
    // configuration (threshold unit: 0.001)
    input  wire         cfg_tsc_en,              // stage 1: replace similar rows
    input  wire         cfg_skip_en,             // stage 2: skip rows 4..7
    input  wire [3:0]   cfg_t0,                  // default threshold   5 = 0.005
    input  wire [3:0]   cfg_step,                // adaptive step       1 = 0.001
    input  wire [3:0]   cfg_tmax,                // maximum threshold  10 = 0.010
    // pixels
    input  wire         px_valid,
    output wire         px_ready,
    input  wire [7:0]   px_data,
    // coefficients
    output wire         coef_valid,
    input  wire         coef_ready,
    output wire [2:0]   coef_u,                  // horizontal frequency
    output wire [2:0]   coef_v,                  // vertical frequency
    output wire [W-1:0] coef_data,
    output wire         coef_last,               // 64th coefficient of a block
    // block status
    output reg  [7:0]   blk_similar,             // row r uses the DCT of row r-1
    output reg          blk_skipped,             // rows 4..7 were not computed
    output wire [3:0]   blk_thr,                 // threshold index after the block
    output wire [4:0]   state                    // state code of Fig. 4
);

    // ------------------------------------------------------------ handshake
    wire       a_row, a_col, b_row, b_col, c_row, c_col;
    wire [2:0] a_idx, b_idx, c_idx, order;
    wire       similar, skip;

    reg  [4:0] drop_cnt;                         // pixels of rows 5..7 still to drop
    wire       dropping  = (drop_cnt != 5'd0);
    wire       in_stall  = a_row && (!px_valid || dropping);
    wire       out_stall = c_col && !coef_ready;
    wire       ce        = !in_stall && !out_stall;

    assign px_ready   = !rst && (dropping || (a_row && !out_stall));
    assign coef_valid = c_col && !in_stall;

    wire [2:0] j    = state[2:0];
    wire       last = (j == 3'd7);

    always @(posedge clk) begin
        if (rst)                       drop_cnt <= 5'd0;
        else if (ce && last && skip)   drop_cnt <= 5'd24;
        else if (dropping && px_valid) drop_cnt <= drop_cnt - 5'd1;
    end

    core_controller u_ctrl (
        .clk(clk), .rst(rst), .ce(ce),
        .px_avail(px_valid && !dropping), .similar(similar), .skip(skip),
        .state(state), .order(order),
        .a_row(a_row), .a_col(a_col), .a_idx(a_idx),
        .b_row(b_row), .b_col(b_col), .b_drop(), .b_idx(b_idx),
        .c_row(c_row), .c_col(c_col), .c_idx(c_idx)
    );

    // ---------------------------------------- slot A: serial-in register x
    wire [W-1:0] px_word = {~px_data[7], px_data[6:0], {(W-8){1'b0}}};   // (p-128) << (W-8)
    wire [W-1:0] bank_q;
    reg  [8*W-1:0] x;
    integer i;
    always @(posedge clk)
        if (ce && (a_row || a_col))
            for (i = 0; i < 8; i = i + 1)
                if (j == i)
                    x[i*W +: W] <= a_row ? px_word : bank_q;

    // ------------------------------------------------- slot B: DCT engine
    // Rows start with the eighth sample still at the port.  Columns start one
    // clock later: row 7 is decided in the very clock in which column 0 needs
    // it, so column 0 takes its eighth sample from the kept spectrum.
    reg  [8*W-1:0] kept;                         // spectrum of the last kept row / column
    wire start_row = a_row && last;
    wire start_col = b_col && (j == 3'd0);
    wire [W-1:0] x7 = start_row       ? px_word      :
                      (b_idx == 3'd0) ? kept[0 +: W] : x[7*W +: W];

    wire [8*W-1:0] y;
    wire           y_early, y_valid;
    core_dct_engine #(.W(W), .CF(CF), .WC(WC)) u_engine (
        .clk(clk), .rst(rst), .ce(ce),
        .start(start_row || start_col), .in_x({x7, x[0 +: 7*W]}),
        .early_valid(y_early), .out_valid(y_valid), .out_y(y)
    );

    // --------------------------------------------- slot B: TSC decision
    wire dec_en = b_row && last;
    core_tsc #(.W(W)) u_tsc (
        .clk(clk), .rst(rst), .ce(ce),
        .cfg_tsc_en(cfg_tsc_en), .cfg_skip_en(cfg_skip_en),
        .cfg_t0(cfg_t0), .cfg_step(cfg_step), .cfg_tmax(cfg_tmax),
        .cmp_early(b_row && y_early), .cmp_late(b_row && y_valid), .dec_en(dec_en), .row(b_idx),
        .y(y), .kept(kept),
        .similar(similar), .skip(skip), .thr(blk_thr)
    );

    always @(posedge clk)
        if (ce && last && (b_col || (b_row && !similar)))
            kept <= y;

    always @(posedge clk) begin
        if (rst) begin
            blk_similar <= 8'd0;
            blk_skipped <= 1'b0;
        end else if (ce && dec_en) begin
            blk_similar[b_idx] <= similar;       // row 0 is never similar
            if (skip)          blk_similar[7:4] <= 4'hF;
            if (b_idx == 3'd3) blk_skipped      <= skip;
        end
    end

    // ------------------------------- slot C: register bank or coefficients
    reg [W-1:0] write_word;
    integer k;
    always @(*) begin
        write_word = {W{1'b0}};
        for (k = 0; k < 8; k = k + 1)
            if (order == k)
                write_word = kept[k*W +: W];
    end

    wire [2:0] bank_line;
    core_register_bank #(.W(W)) u_bank (
        .clk(clk), .rst(rst), .ce(ce),
        .dec_en(dec_en), .dec_row(b_idx), .similar(similar), .skip(skip), .line(bank_line),
        .wr_en(c_row), .wr_col(order), .wr_data(write_word),
        .rd_row_next(j + 3'd1), .rd_col({a_idx[0] ^ a_idx[2], a_idx[1] ^ a_idx[2], a_idx[2]}),
        .rd_data(bank_q)
    );

    assign coef_u    = {c_idx[0] ^ c_idx[2], c_idx[1] ^ c_idx[2], c_idx[2]};
    assign coef_v    = order;
    assign coef_data = write_word;
    assign coef_last = c_col && last && (c_idx == 3'd7);

endmodule

`default_nettype wire

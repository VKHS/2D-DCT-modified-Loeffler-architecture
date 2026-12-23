// ============================================================================
//  core_controller.v  -  24-state controller (Fig. 4 of the paper)
//
//  The state code is {group, j}.  j counts the eight samples of a vector, the
//  group says what is written while the next samples are read:
//
//      00 jjj   read x(j)      nothing to write (start-up, idle)
//      01 jjj   read x'(j)     write X(order[j])
//      10 jjj   read x''(j)    no write, the last row was similar
//
//  order = 0,4,2,6,7,3,5,1  (order in which the flow graph delivers the outputs)
//
//      00000 .. 00111 -> 01000
//      01111 : similarity = 0 -> 01000     similarity = 1 -> 10000
//      10111 : similarity = 0 -> 01000     similarity = 1 -> 10000
//
//  A vector occupies three slots, one group each:
//
//      A  read     : eight samples enter, one per clock
//      B  compute  : the engine and the TSC unit work on it
//      C  write    : eight coefficients leave, one per clock
//
//  Three slots mean that a vector is written two groups after it was read, so
//  the start group 00 is passed twice before the first write.
//
//  Vector sequence of a block:  rows 0..7, then columns 0,4,2,6,7,3,5,1.
//  When the TSC unit asks for a skip (decision of row 3), row 4 is already in
//  slot A: it is dropped and the columns start in the next group.
//
//  After the last column the next block starts if a pixel is waiting.  If not,
//  idle groups let the two vectors in flight finish; the empty core then waits
//  in state 00000.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module core_controller (
    input  wire       clk,
    input  wire       rst,
    input  wire       ce,
    input  wire       px_avail,                  // first pixel of a new block is waiting
    input  wire       similar,                   // TSC decision about slot B (j = 7)
    input  wire       skip,                      // TSC second stage (j = 7, row 3)
    output reg  [4:0] state,
    output wire [2:0] order,                     // coefficient written in this clock
    output reg        a_row, a_col,              // slot A: row / column being read
    output reg  [2:0] a_idx,
    output reg        b_row, b_col,              // slot B: row / column being computed
    output reg        b_drop,                    //         row 4 of a skipped block, dropped
    output reg  [2:0] b_idx,
    output wire       c_row, c_col,              // slot C: row -> bank / column -> output
    output reg  [2:0] c_idx
);

    localparam [1:0] G_START = 2'b00,
                     G_WRITE = 2'b01,
                     G_KEEP  = 2'b10;

    reg  c_is_col;

    wire [2:0] j    = state[2:0];
    wire       last = (j == 3'd7);

    assign order = {j[0] ^ j[2], j[1] ^ j[2], j[2]};
    assign c_row = (state[4:3] == G_WRITE) && !c_is_col;
    assign c_col = (state[4:3] == G_WRITE) &&  c_is_col;

    // ------------------------------------------------------- state register
    always @(posedge clk) begin
        if (rst)
            state <= {G_START, 3'd0};
        else if (ce) begin
            state[2:0] <= j + 3'd1;
            if (last) begin
                if (b_col || (b_row && !similar)) state[4:3] <= G_WRITE;
                else if (b_row || b_drop)         state[4:3] <= G_KEEP;
                else                              state[4:3] <= G_START;
            end
        end
    end

    // ------------------------------------------------------- vector slots
    // The core runs empty when slot A is idle and slot B has nothing either.
    // Behind column 7 slot B holds column 6, so looking at slot B is enough.
    wire b_busy = b_row || b_col || b_drop;

    always @(posedge clk) begin
        if (rst) begin
            a_row <= 1'b1;   a_col <= 1'b0;   a_idx <= 3'd0;
            b_row <= 1'b0;   b_col <= 1'b0;   b_idx <= 3'd0;   b_drop <= 1'b0;
            c_is_col <= 1'b0;                 c_idx <= 3'd0;
        end else if (ce && last) begin
            // B -> C
            c_is_col <= b_col;
            c_idx    <= b_idx;
            // A -> B
            b_row    <= a_row && !skip;
            b_drop   <= a_row &&  skip;
            b_col    <= a_col;
            b_idx    <= a_idx;
            // next vector -> A
            a_idx    <= a_idx + 3'd1;            // wraps to 0 after row 7 / column 7
            if (skip) begin
                a_row <= 1'b0;   a_col <= 1'b1;   a_idx <= 3'd0;
            end else if (a_row) begin
                if (a_idx == 3'd7) begin
                    a_row <= 1'b0;   a_col <= 1'b1;
                end
            end else if (!a_col || (a_idx == 3'd7)) begin
                a_idx <= 3'd0;
                a_col <= 1'b0;
                a_row <= px_avail || !b_busy;
            end
        end
    end

`ifdef FORMAL
`include "formal/controller_props.vh"
`endif

endmodule

`default_nettype wire

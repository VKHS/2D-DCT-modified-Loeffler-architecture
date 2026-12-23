// ============================================================================
//  dct2d_controller.v  -  block sequencing of the row-parallel processor
//
//  * tags every input row with its index 0..7 (blocks arrive row by row)
//  * collects the TSC decisions of the block being written
//  * issues the eight columns of a block to the column engine in the eight
//    clocks after its row 7 entered the transpose buffer.  A block that is
//    complete exactly when column 7 is issued follows without a gap: one block
//    every eight clocks.  rd_valid is the state of this sequence:
//
//      idle (rd_valid = 0) --row 7 written--> read (rd_col 0..7) --column 7--> idle
//                                                ^____row 7 written at column 7___|
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module dct2d_controller (
    input  wire       clk,
    input  wire       rst,
    // input rows
    input  wire       in_valid,
    output reg  [2:0] in_row,                    // index tag of the current input row
    // rows leaving the TSC unit (= transpose-buffer writes)
    input  wire       wr_valid,
    input  wire [2:0] wr_row,
    input  wire       wr_similar,
    input  wire       wr_skipped,
    // column issue
    output reg        rd_valid,
    output reg  [2:0] rd_col,
    output wire       rd_last,
    output reg        rd_skipped,                // second TSC stage of the block being read
    output reg  [7:0] rd_similar                 // similar rows of the block being read
);

    reg  [6:0] acc_similar;                      // decisions of rows 0..6
    wire       blk_done = wr_valid && (wr_row == 3'd7);

    assign rd_last = (rd_col == 3'd7);

    always @(posedge clk) begin
        if (rst) begin
            in_row   <= 3'd0;
            rd_valid <= 1'b0;
        end else begin
            if (in_valid)
                in_row <= in_row + 3'd1;
            if (blk_done)
                rd_valid <= 1'b1;
            else if (rd_last)
                rd_valid <= 1'b0;
        end
    end

    always @(posedge clk) begin
        if (wr_valid && !blk_done)
            acc_similar[wr_row] <= wr_similar;
        if (blk_done) begin
            rd_col     <= 3'd0;
            rd_skipped <= wr_skipped;
            rd_similar <= {wr_similar, acc_similar};
        end else if (rd_valid)
            rd_col <= rd_col + 3'd1;
    end

endmodule

`default_nettype wire

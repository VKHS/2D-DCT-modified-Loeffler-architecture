// ============================================================================
//  core_register_bank.v  -  8x8 register bank with address generator
//
//  Row spectra are stored in consecutive lines.  A row that is similar to its
//  predecessor is not stored: the address generator gives both rows the same
//  line.  line_of[r] is the line that holds row r.
//
//      decision for row r      line           line_of[r]
//      row 0                   0              0
//      not similar             line + 1       line + 1     "next line of the register file"
//      similar                 line           line         "same address for both rows"
//      skip (with row 3)       line           line         for rows 3..7
//
//  One write port (row pass) and one read port (column pass, combinational).
//  The line of the next read is looked up one clock ahead (rd_row_next).
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module core_register_bank #(
    parameter integer W = 12
) (
    input  wire         clk,
    input  wire         rst,
    input  wire         ce,
    // address generator: decision of the TSC unit
    input  wire         dec_en,
    input  wire [2:0]   dec_row,
    input  wire         similar,
    input  wire         skip,
    output reg  [2:0]   line,                    // line of the last decided row
    // write port
    input  wire         wr_en,
    input  wire [2:0]   wr_col,
    input  wire [W-1:0] wr_data,
    // read port
    input  wire [2:0]   rd_row_next,             // logical row read in the next clock
    input  wire [2:0]   rd_col,
    output wire [W-1:0] rd_data
);

    reg [W-1:0] bank [0:63];
    reg [2:0]   line_of [0:7];
    reg [2:0]   rd_line;

    wire [2:0] line_next = (dec_row == 3'd0) ? 3'd0 :
                           similar           ? line : line + 3'd1;
    integer r;
    always @(posedge clk) begin
        if (rst) begin
            line <= 3'd0;
            for (r = 0; r < 8; r = r + 1)
                line_of[r] <= 3'd0;
        end else if (ce && dec_en) begin
            line             <= line_next;
            line_of[dec_row] <= line_next;
            if (skip)
                for (r = 4; r < 8; r = r + 1)
                    line_of[r] <= line_next;
        end
    end

    always @(posedge clk) if (ce) rd_line <= line_of[rd_row_next];

    always @(posedge clk) if (ce && wr_en) bank[{line, wr_col}] <= wr_data;

    assign rd_data = bank[{rd_line, rd_col}];

`ifdef FORMAL
`include "formal/bank_props.vh"
`endif

endmodule

`default_nettype wire

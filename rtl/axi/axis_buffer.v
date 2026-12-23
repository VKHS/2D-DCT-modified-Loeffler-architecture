// ============================================================================
//  axis_buffer.v  -  two-entry stream buffer, one word per clock
//
//  in_ready and all outputs come from registers, so a chain of blocks is cut
//  into short paths in both directions.
//
//      in_* --> [spare] --> [out] --> out_*
//          \________________/^
//
//  A word that arrives while the output register is stalled waits in `spare`;
//  `full` says so and closes the input for the next clock.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module axis_buffer #(
    parameter integer W = 8
) (
    input  wire         clk,
    input  wire         rst,
    input  wire         in_valid,
    output wire         in_ready,
    input  wire [W-1:0] in_data,
    output reg          out_valid,
    input  wire         out_ready,
    output reg  [W-1:0] out_data
);

    reg         full;
    reg [W-1:0] spare;
    wire        move = out_ready || !out_valid;  // the output register takes a word

    assign in_ready = !full;

    always @(posedge clk) begin
        if (rst) begin
            out_valid <= 1'b0;
            full      <= 1'b0;
        end else if (move) begin
            out_valid <= full || in_valid;
            full      <= 1'b0;
        end else if (in_valid)
            full      <= 1'b1;
    end

    always @(posedge clk) begin
        if (move)  out_data <= full ? spare : in_data;
        if (!full) spare    <= in_data;
    end

`ifdef FORMAL
`include "formal/axis_props.vh"
`endif

endmodule

`default_nettype wire

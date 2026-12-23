// ============================================================================
//  core_ssu.v  -  rank of safe scaling units (SSU, Fig. 3 of the paper)
//
//  Every lane is halved in front of a butterfly or rotation stage, so the sum
//  or difference of two W-bit words always fits in W bits.
//
//      y = x / 2,  ties to the odd neighbour:   y = (x >>> 1) | x[0]
//
//  A one-bit shift is exact or a tie.  Sending ties to the odd neighbour is
//  unbiased and needs one OR gate per lane instead of a rounding adder.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module core_ssu #(
    parameter integer W = 12,                    // word length
    parameter integer N = 8                      // lanes
) (
    input  wire [N*W-1:0] x,
    output reg  [N*W-1:0] y
);
    integer i;
    always @(*)
        for (i = 0; i < N; i = i + 1)
            y[i*W +: W] = {x[i*W + W-1], x[i*W + 2 +: W-2], x[i*W + 1] | x[i*W]};

`ifdef FORMAL
`include "formal/ssu_props.vh"
`endif

endmodule

`default_nettype wire

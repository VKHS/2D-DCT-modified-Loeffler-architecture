// ============================================================================
//  core_dct_engine.v  -  modified Loeffler DCT engine of the paper (Fig. 3)
//
//  12-bit words, one SSU rank in front of each of the four stages,
//  11 multiplications and 29 additions per 8-point DCT.
//
//      stage 1   8 SSU   butterflies x(i) +- x(7-i)
//      stage 2   8 SSU   even butterflies; rotations C3 and C1
//      stage 3   8 SSU   X(0), X(4); sqrt2*C6 rotation -> X(2), X(6); odd butterflies
//      stage 4   4 SSU   X(7), X(1); sqrt2 scalings -> X(3), X(5)
//
//  Rotations use the three-multiplier form (fused, rounded once per output)
//      z = K*(p+q),   P = z + A*q,   Q = z - B*p
//
//  Pipeline: seven registers P1..P7, each loaded only when a vector passes
//  (enable = ce & valid of the previous stage).  X(0),X(4) are complete in P3,
//  X(2),X(6) in P5, X(7),X(1) in P6, X(3),X(5) in P7.  Every register keeps its
//  value until the next vector arrives, seven clocks later at the earliest, so
//  the early outputs need no alignment registers.
//
//  The odd half passes four SSU ranks, the even half three.  The output shifts
//  the odd half left by one bit: all lanes then have the scale 1/sqrt(8).
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module core_dct_engine #(
    parameter integer W  = 12,                   // word length
    parameter integer CF = 10,                   // fractional bits of the constants
    parameter integer WC = 12,                   // constant width (signed)
    // round(c * 2^CF); python/scripts/gen_rtl_constants.py --core --cf <CF>
    parameter signed [WC-1:0] E_K  =   554,      // sqrt2*cos(6pi/16)
    parameter signed [WC-1:0] E_A  =   784,      // sqrt2*(cos(2pi/16)-cos(6pi/16))
    parameter signed [WC-1:0] E_B  =  1892,      // sqrt2*(cos(2pi/16)+cos(6pi/16))
    parameter signed [WC-1:0] O3_K =   851,      // cos(3pi/16)
    parameter signed [WC-1:0] O3_A =  -283,      // cos(5pi/16)-cos(3pi/16)
    parameter signed [WC-1:0] O3_B =  1420,      // cos(3pi/16)+cos(5pi/16)
    parameter signed [WC-1:0] O1_K =  1004,      // cos(pi/16)
    parameter signed [WC-1:0] O1_A =  -805,      // cos(7pi/16)-cos(pi/16)
    parameter signed [WC-1:0] O1_B =  1204,      // cos(pi/16)+cos(7pi/16)
    parameter signed [WC-1:0] R2   =  1448       // sqrt2
) (
    input  wire           clk,
    input  wire           rst,
    input  wire           ce,                    // global enable (stalls freeze the core)
    input  wire           start,                 // in_x is sampled in this clock
    input  wire [8*W-1:0] in_x,                  // x(k) at [k*W +: W]
    output wire           early_valid,           // all outputs but X(3), X(5) complete
    output wire           out_valid,             // all outputs complete
    output wire [8*W-1:0] out_y                  // X(k) at [k*W +: W]
);

    localparam integer WP = W + CF;              // product width, holds every rotation sum
    localparam signed [WP-1:0] RND = 1 <<< (CF - 1);

    reg [6:0] v;                                 // v[i]: register P(i+1) holds a new vector
    always @(posedge clk) begin
        if (rst)     v <= 7'd0;
        else if (ce) v <= {v[5:0], start};
    end
    assign early_valid = v[5];
    assign out_valid   = v[6];

    // ------------------------------------------------------ stage 1 -> P1
    wire [8*W-1:0] s1;
    core_ssu #(.W(W), .N(8)) u_ssu1 (.x(in_x), .y(s1));
    wire signed [W-1:0] s1_0 = s1[0*W +: W];
    wire signed [W-1:0] s1_1 = s1[1*W +: W];
    wire signed [W-1:0] s1_2 = s1[2*W +: W];
    wire signed [W-1:0] s1_3 = s1[3*W +: W];
    wire signed [W-1:0] s1_4 = s1[4*W +: W];
    wire signed [W-1:0] s1_5 = s1[5*W +: W];
    wire signed [W-1:0] s1_6 = s1[6*W +: W];
    wire signed [W-1:0] s1_7 = s1[7*W +: W];

    reg signed [W-1:0] a0, a1, a2, a3, a4, a5, a6, a7;
    always @(posedge clk) if (ce && start) begin
        a0 <= s1_0 + s1_7;   a7 <= s1_0 - s1_7;
        a1 <= s1_1 + s1_6;   a6 <= s1_1 - s1_6;
        a2 <= s1_2 + s1_5;   a5 <= s1_2 - s1_5;
        a3 <= s1_3 + s1_4;   a4 <= s1_3 - s1_4;
    end

    // ---------------------------- stage 2 -> P2 (butterflies, pre-additions)
    wire [8*W-1:0] s2;
    core_ssu #(.W(W), .N(8)) u_ssu2 (.x({a7, a6, a5, a4, a3, a2, a1, a0}), .y(s2));
    wire signed [W-1:0] s2_0 = s2[0*W +: W];
    wire signed [W-1:0] s2_1 = s2[1*W +: W];
    wire signed [W-1:0] s2_2 = s2[2*W +: W];
    wire signed [W-1:0] s2_3 = s2[3*W +: W];
    wire signed [W-1:0] s2_4 = s2[4*W +: W];
    wire signed [W-1:0] s2_5 = s2[5*W +: W];
    wire signed [W-1:0] s2_6 = s2[6*W +: W];
    wire signed [W-1:0] s2_7 = s2[7*W +: W];

    reg signed [W-1:0] b0, b1, b2, b3, s47, s56;
    reg signed [W-2:0] t4, t5, t6, t7;           // halved words need one bit less
    always @(posedge clk) if (ce && v[0]) begin
        b0  <= s2_0 + s2_3;   b3  <= s2_0 - s2_3;
        b1  <= s2_1 + s2_2;   b2  <= s2_1 - s2_2;
        s47 <= s2_4 + s2_7;   s56 <= s2_5 + s2_6;
        t4  <= s2_4;   t5 <= s2_5;   t6 <= s2_6;   t7 <= s2_7;
    end

    // -------------------- P3: products of C3 and C1; stage 3 X(0), X(4)
    wire [4*W-1:0] s3e;
    core_ssu #(.W(W), .N(4)) u_ssu3_even (.x({b3, b2, b1, b0}), .y(s3e));
    wire signed [W-1:0] s3_0 = s3e[0*W +: W];
    wire signed [W-1:0] s3_1 = s3e[1*W +: W];
    wire signed [W-1:0] s3_2 = s3e[2*W +: W];
    wire signed [W-1:0] s3_3 = s3e[3*W +: W];

    reg signed [WP-1:0] p3k, p3a, p3b, p1k, p1a, p1b;
    reg signed [W-1:0]  y0, y4, s23;
    reg signed [W-2:0]  u2, u3;
    always @(posedge clk) if (ce && v[1]) begin
        p3k <= O3_K * s47;    p3a <= O3_A * t7;    p3b <= O3_B * t4;
        p1k <= O1_K * s56;    p1a <= O1_A * t6;    p1b <= O1_B * t5;
        y0  <= s3_0 + s3_1;   y4  <= s3_0 - s3_1;
        s23 <= s3_2 + s3_3;   u2  <= s3_2;         u3  <= s3_3;
    end

    // ------------------ P4: rotation outputs C3, C1; products of sqrt2*C6
    wire signed [WP-1:0] r4 = p3k + p3a + RND;
    wire signed [WP-1:0] r7 = p3k - p3b + RND;
    wire signed [WP-1:0] r5 = p1k + p1a + RND;
    wire signed [WP-1:0] r6 = p1k - p1b + RND;
    reg signed [W-1:0]  b4, b5, b6, b7;
    reg signed [WP-1:0] pek, pea, peb;
    always @(posedge clk) if (ce && v[2]) begin
        b4  <= r4 >>> CF;     b7  <= r7 >>> CF;
        b5  <= r5 >>> CF;     b6  <= r6 >>> CF;
        pek <= E_K * s23;     pea <= E_A * u3;     peb <= E_B * u2;
    end

    // --------------------- stage 3 -> P5: odd butterflies; X(2), X(6)
    wire [4*W-1:0] s3o;
    core_ssu #(.W(W), .N(4)) u_ssu3_odd (.x({b7, b6, b5, b4}), .y(s3o));
    wire signed [W-1:0] s3_4 = s3o[0*W +: W];
    wire signed [W-1:0] s3_5 = s3o[1*W +: W];
    wire signed [W-1:0] s3_6 = s3o[2*W +: W];
    wire signed [W-1:0] s3_7 = s3o[3*W +: W];

    wire signed [WP-1:0] q2 = pek + pea + RND;
    wire signed [WP-1:0] q6 = pek - peb + RND;
    reg signed [W-1:0] d4, d5, d6, d7, y2, y6;
    always @(posedge clk) if (ce && v[3]) begin
        d4 <= s3_4 + s3_6;    d6 <= s3_4 - s3_6;
        d7 <= s3_7 + s3_5;    d5 <= s3_7 - s3_5;
        y2 <= q2 >>> CF;      y6 <= q6 >>> CF;
    end

    // --------------------- stage 4 -> P6: X(1), X(7); sqrt2 products
    wire [4*W-1:0] s4;
    core_ssu #(.W(W), .N(4)) u_ssu4 (.x({d7, d6, d5, d4}), .y(s4));
    wire signed [W-1:0] s4_4 = s4[0*W +: W];
    wire signed [W-1:0] s4_5 = s4[1*W +: W];
    wire signed [W-1:0] s4_6 = s4[2*W +: W];
    wire signed [W-1:0] s4_7 = s4[3*W +: W];

    reg signed [W-2:0]  y1, y7;                  // odd half before re-alignment
    reg signed [WP-1:0] pr3, pr5;
    always @(posedge clk) if (ce && v[4]) begin
        y1  <= s4_7 + s4_4;   y7  <= s4_7 - s4_4;
        pr3 <= R2 * s4_5;     pr5 <= R2 * s4_6;
    end

    // --------------------------------------------- P7: X(3), X(5)
    wire signed [WP-1:0] q3 = pr3 + RND;
    wire signed [WP-1:0] q5 = pr5 + RND;
    reg signed [W-2:0] y3, y5;
    always @(posedge clk) if (ce && v[5]) begin
        y3 <= q3 >>> CF;
        y5 <= q5 >>> CF;
    end

    // ------------------------------ common scale: odd half one bit up
    assign out_y = {y7, 1'b0, y6, y5, 1'b0, y4, y3, 1'b0, y2, y1, 1'b0, y0};

endmodule

`default_nettype wire

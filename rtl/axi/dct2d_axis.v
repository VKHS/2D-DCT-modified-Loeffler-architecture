// ============================================================================
//  dct2d_axis.v  -  the processor of the paper with AXI4-Stream ports
//
//      s_axis --> axis_buffer --> dct2d_core_top --> axis_buffer --> m_axis
//                      |                                  ^
//                      +------------ end of frame --------+
//
//  s_axis   TDATA  8-bit pixel; blocks of 64 pixels, row-major
//           TLAST  with the last pixel of a frame (any number of whole blocks)
//  m_axis   TDATA  coefficient 2*F[v][u], sign-extended to 16 bits
//           TUSER  {v, u}; u and v both run in the order 0,4,2,6,7,3,5,1
//           TLAST  with the last coefficient of the frame
//
//  A DMA engine can feed s_axis and drain m_axis directly.  There is no
//  combinational path between the two streams.  Throughput is that of the core,
//  128 clocks per block or 104 with rows 4..7 skipped; latency grows by two.
//
//  cfg_*    settings of the TSC unit, quasi-static; all 0 gives the exact DCT
//
//  When rows 4..7 are skipped, a block can be finished before a slow source has
//  sent all its pixels.  The last coefficient then waits for the 64th pixel,
//  because that one says whether the frame ends here.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module dct2d_axis (
    input  wire        aclk,
    input  wire        aresetn,
    // settings
    input  wire        cfg_tsc_en,
    input  wire        cfg_skip_en,
    input  wire [3:0]  cfg_t0,
    input  wire [3:0]  cfg_step,
    input  wire [3:0]  cfg_tmax,
    // pixels
    input  wire [7:0]  s_axis_tdata,
    input  wire        s_axis_tvalid,
    output wire        s_axis_tready,
    input  wire        s_axis_tlast,
    // coefficients
    output wire [15:0] m_axis_tdata,
    output wire [5:0]  m_axis_tuser,
    output wire        m_axis_tvalid,
    input  wire        m_axis_tready,
    output wire        m_axis_tlast
);

    wire rst = !aresetn;

    // -------------------------------------------------------------- pixels
    wire       px_valid, px_ready, px_last;
    wire [7:0] px_data;
    axis_buffer #(.W(9)) u_in (
        .clk(aclk), .rst(rst),
        .in_valid(s_axis_tvalid), .in_ready(s_axis_tready), .in_data({s_axis_tlast, s_axis_tdata}),
        .out_valid(px_valid), .out_ready(px_ready), .out_data({px_last, px_data})
    );

    // ---------------------------------------------------------------- core
    wire        coef_valid, coef_ready, coef_last;
    wire [2:0]  coef_u, coef_v;
    wire [11:0] coef_data;
    dct2d_core_top u_core (
        .clk(aclk), .rst(rst),
        .cfg_tsc_en(cfg_tsc_en), .cfg_skip_en(cfg_skip_en),
        .cfg_t0(cfg_t0), .cfg_step(cfg_step), .cfg_tmax(cfg_tmax),
        .px_valid(px_valid), .px_ready(px_ready), .px_data(px_data),
        .coef_valid(coef_valid), .coef_ready(coef_ready),
        .coef_u(coef_u), .coef_v(coef_v), .coef_data(coef_data), .coef_last(coef_last),
        .blk_similar(), .blk_skipped(), .blk_thr(), .state()
    );

    // -------------------------------------------------------- end of frame
    // The 64th pixel of a block always follows the last coefficient of the
    // block before, so one register is enough.
    reg  [5:0] n_px;
    reg        known, frame_end;                 // 64th pixel seen, its TLAST
    wire       wait_px   = coef_last && !known;
    wire       out_ready;
    wire       out_valid = coef_valid && !wait_px;
    assign     coef_ready = out_ready && !wait_px;

    always @(posedge aclk) begin
        if (rst) begin
            n_px  <= 6'd0;
            known <= 1'b0;
        end else begin
            if (px_valid && px_ready) n_px <= n_px + 6'd1;
            if (px_valid && px_ready && (n_px == 6'd63))
                known <= 1'b1;
            else if (out_valid && out_ready && coef_last)
                known <= 1'b0;
        end
        if (px_valid && px_ready && (n_px == 6'd63))
            frame_end <= px_last;
    end

    // -------------------------------------------------------- coefficients
    axis_buffer #(.W(23)) u_out (
        .clk(aclk), .rst(rst),
        .in_valid(out_valid), .in_ready(out_ready),
        .in_data({coef_last && frame_end, coef_v, coef_u, {4{coef_data[11]}}, coef_data}),
        .out_valid(m_axis_tvalid), .out_ready(m_axis_tready),
        .out_data({m_axis_tlast, m_axis_tuser, m_axis_tdata})
    );

endmodule

`default_nettype wire

// ============================================================================
//  tb_axis.v  -  self-checking test bench of the AXI4-Stream version
//
//      iverilog -g2005 -o tb_axis.vvp rtl/tb/tb_axis.v -f rtl/axi/files.f
//      vvp tb_axis.vvp +vec=vectors/core/tsc [options]     (from the repository root)
//
//  +vec=<dir>       vector set; block count and TSC settings come from config.txt
//  +frame=<n>       TLAST after every n blocks and after the last one (default 1)
//  +stall_in=<p>    p % of the clocks without a new pixel          (default 0)
//  +stall_out=<p>   p % of the clocks with a busy sink             (default 0)
//  +seed=<n>        seed of the stall patterns                     (default 1)
//  +vcd=<file>      waveform dump
//
//  Checks: TDATA, TUSER and TLAST of every coefficient; a word that is not
//  taken stays valid and unchanged; nothing leaves after the last block; the
//  number of clocks without stalls (that of the core + 2).
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module tb_axis;

    parameter integer MAXB = 4096;               // capacity in blocks

    reg clk = 1'b0;
    always #2.415 clk = ~clk;

    reg         resetn = 1'b0;
    reg         cfg_tsc_en, cfg_skip_en;
    reg  [3:0]  cfg_t0, cfg_step, cfg_tmax;
    reg  [7:0]  s_tdata;
    reg         s_tvalid, s_tlast;
    wire        s_tready;
    wire [15:0] m_tdata;
    wire [5:0]  m_tuser;
    wire        m_tvalid, m_tlast;
    reg         m_tready;

    dct2d_axis dut (
        .aclk(clk), .aresetn(resetn),
        .cfg_tsc_en(cfg_tsc_en), .cfg_skip_en(cfg_skip_en),
        .cfg_t0(cfg_t0), .cfg_step(cfg_step), .cfg_tmax(cfg_tmax),
        .s_axis_tdata(s_tdata), .s_axis_tvalid(s_tvalid), .s_axis_tready(s_tready), .s_axis_tlast(s_tlast),
        .m_axis_tdata(m_tdata), .m_axis_tuser(m_tuser), .m_axis_tvalid(m_tvalid), .m_axis_tready(m_tready),
        .m_axis_tlast(m_tlast)
    );

    // ------------------------------------------------------------ vectors
    reg [63:0] rows   [0:8*MAXB-1];
    reg [95:0] cols   [0:8*MAXB-1];
    reg [15:0] status [0:MAXB-1];

    reg [8*256-1:0] vec, path, line, vcd;
    reg [8*32-1:0]  key;
    integer nb, frame, stall_in, stall_out, seed_i, seed_o, fd, val, rc, i, expected_cycles;
    integer npx, ncoef, errors, cycle, first_in, last_out, quiet;
    reg     started;

    initial begin
        if (!$value$plusargs("vec=%s", vec))             vec = "vectors/core/tsc";
        if (!$value$plusargs("frame=%d", frame))         frame = 1;
        if (!$value$plusargs("stall_in=%d", stall_in))   stall_in = 0;
        if (!$value$plusargs("stall_out=%d", stall_out)) stall_out = 0;
        if (!$value$plusargs("seed=%d", seed_i))         seed_i = 1;
        seed_o = seed_i + 1000;
        nb = 0;
        $sformat(path, "%0s/config.txt", vec);
        fd = $fopen(path, "r");
        if (fd == 0) begin
            $display("FAIL: cannot open %0s", path);
            $finish(0);
        end
        while (!$feof(fd)) begin
            rc = $fgets(line, fd);
            if (rc != 0) rc = $sscanf(line, "%s = %d", key, val);
            if (rc == 2) begin
                if (key == "n_blocks")   nb          = val;
                if (key == "tsc_enable") cfg_tsc_en  = val;
                if (key == "tsc_skip")   cfg_skip_en = val;
                if (key == "t0")         cfg_t0      = val;
                if (key == "step")       cfg_step    = val;
                if (key == "tmax")       cfg_tmax    = val;
            end
        end
        $fclose(fd);
        $sformat(path, "%0s/input_rows.hex", vec);       $readmemh(path, rows, 0, 8*nb-1);
        $sformat(path, "%0s/expected_cols.hex", vec);    $readmemh(path, cols, 0, 8*nb-1);
        $sformat(path, "%0s/expected_status.hex", vec);  $readmemh(path, status, 0, nb-1);
        if ($value$plusargs("vcd=%s", vcd)) begin
            $dumpfile(vcd);
            $dumpvars(0, tb_axis);
        end
        expected_cycles = 18;
        for (i = 0; i < nb; i = i + 1)
            expected_cycles = expected_cycles + (status[i][8] ? 104 : 128);
        npx = 0; ncoef = 0; errors = 0; cycle = 0; first_in = 0; last_out = 0; quiet = 0;
        started = 1'b0; took = 1'b0;
        s_tvalid = 1'b0; s_tdata = 8'd0; s_tlast = 1'b0; m_tready = 1'b0;
        repeat (4) @(negedge clk);
        resetn  = 1'b1;
        started = 1'b1;
    end

    // ------------------------------------------------------------ stimulus
    reg took;
    always @(negedge clk) if (started) begin
        if (took || !s_tvalid) begin
            s_tvalid = (npx < 64*nb) && (($unsigned($random(seed_i)) % 100) >= stall_in);
            s_tdata  = s_tvalid ? rows[npx / 8][8*(npx % 8) +: 8] : $random(seed_i);
            s_tlast  = s_tvalid ? ((npx + 1) % (64*frame) == 0) || (npx + 1 == 64*nb) : $random(seed_i);
        end
        m_tready = (($unsigned($random(seed_o)) % 100) >= stall_out);
    end

    // ------------------------------------------------------------- checker
    function [2:0] order(input [2:0] n);         // 0,4,2,6,7,3,5,1
        order = {n[0] ^ n[2], n[1] ^ n[2], n[2]};
    endfunction

    reg [95:0] col;
    reg [11:0] word;
    reg [2:0]  u, v;
    reg        last, waiting;
    reg [22:0] want, held;
    initial waiting = 1'b0;

    always @(posedge clk) if (started) begin
        cycle = cycle + 1;
        took  = s_tvalid && s_tready;
        if (took) begin
            if (npx == 0) first_in = cycle;
            npx = npx + 1;
        end
        if (waiting && (!m_tvalid || {m_tlast, m_tuser, m_tdata} !== held)) begin
            errors = errors + 1;
            $display("PROTOCOL ERROR: a waiting word changed, coefficient %0d", ncoef);
        end
        waiting = m_tvalid && !m_tready;
        held    = {m_tlast, m_tuser, m_tdata};
        if (m_tvalid !== 1'b0 && m_tready) begin
            u    = order((ncoef / 8) % 8);
            v    = order(ncoef % 8);
            col  = cols[8 * (ncoef / 64) + u];
            word = col[12*v +: 12];
            last = ((ncoef + 1) % (64*frame) == 0) || (ncoef + 1 == 64*nb);
            want = {last, v, u, {4{word[11]}}, word};
            if (ncoef >= 64*nb || held !== want) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH block %0d coefficient %0d: got %h expected %h", ncoef / 64, ncoef % 64, held, want);
            end
            ncoef    = ncoef + 1;
            last_out = cycle;
        end
        quiet = (took || (m_tvalid && m_tready)) ? 0 : quiet + 1;
        if (quiet == 300 && ncoef >= 64*nb && npx == 64*nb) begin
            if (stall_in == 0 && stall_out == 0 && last_out - first_in + 1 != expected_cycles) begin
                errors = errors + 1;
                $display("CYCLE ERROR: %0d clocks, expected %0d", last_out - first_in + 1, expected_cycles);
            end
            if (errors == 0)
                $display("PASS: axis vec=%0s blocks=%0d frame=%0d stall_in=%0d stall_out=%0d cycles=%0d",
                         vec, nb, frame, stall_in, stall_out, last_out - first_in + 1);
            else
                $display("FAIL: axis vec=%0s errors=%0d", vec, errors);
            $finish(0);
        end
        if (quiet == 5000 || errors > 20) begin
            $display("FAIL: axis vec=%0s stopped early, errors=%0d pixels=%0d coefficients=%0d", vec, errors, npx, ncoef);
            $finish(0);
        end
    end

endmodule

`default_nettype wire

// ============================================================================
//  tb_row_parallel.v  -  self-checking test bench of the row-parallel variant
//
//      iverilog -g2005 -o tb_rp.vvp rtl/tb/tb_row_parallel.v rtl/row_parallel/*.v
//      vvp tb_rp.vvp +vec=vectors/row_parallel/tsc [options]   (repository root)
//
//  +vec=<dir>       vector set; block count and TSC settings come from config.txt
//  +stall_in=<p>    p % of the clocks without a new row            (default 0)
//  +seed=<n>        seed of the stall pattern                      (default 1)
//  +resets=<n>      n resets at random times, each followed by a fresh start
//                   with block 0                                   (default 0)
//  +vcd=<file>      waveform dump
//
//  Checks: every coefficient, column order, block status, input count and,
//  without gaps, the exact number of clocks: 8 per block + 25.
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module tb_row_parallel;

    parameter integer MAXB = 32768;              // capacity in blocks

    reg clk = 1'b0;
    always #2.415 clk = ~clk;                    // 4.83 ns

    reg         rst = 1'b1;
    reg         cfg_tsc_en, cfg_skip_en;
    reg  [3:0]  cfg_t0, cfg_step, cfg_tmax;
    reg         in_valid;
    reg  [63:0] in_row;
    wire        out_valid, out_last, out_skipped;
    wire [2:0]  out_col;
    wire [95:0] out_coef;
    wire [7:0]  out_similar;

    dct2d_top dut (
        .clk(clk), .rst(rst),
        .cfg_tsc_en(cfg_tsc_en), .cfg_skip_en(cfg_skip_en),
        .cfg_t0(cfg_t0), .cfg_step(cfg_step), .cfg_tmax(cfg_tmax),
        .in_valid(in_valid), .in_row(in_row),
        .out_valid(out_valid), .out_col(out_col), .out_last(out_last),
        .out_coef(out_coef), .out_similar(out_similar), .out_skipped(out_skipped)
    );

    reg [63:0] rows   [0:8*MAXB-1];
    reg [95:0] cols   [0:8*MAXB-1];
    reg [15:0] status [0:MAXB-1];

    reg [8*256-1:0] vec, path, line, vcd;
    reg [8*32-1:0]  key;
    integer nb, stall_in, seed, resets, fd, val, rc;
    integer nin, ncol, errors, cycle, first_in, seed_r, resets_left, reset_in, reset_len;
    reg     started;

    task read_config;
        begin
            nb = 0;
            $sformat(path, "%0s/config.txt", vec);
            fd = $fopen(path, "r");
            if (fd == 0) begin
                $display("FAIL: cannot open %0s", path);
                $finish(0);
            end
            while (!$feof(fd)) begin
                rc = $fgets(line, fd);
                if (rc != 0) begin
                    rc = $sscanf(line, "%s = %d", key, val);
                    if (rc == 2) begin
                        if (key == "n_blocks")   nb          = val;
                        if (key == "tsc_enable") cfg_tsc_en  = val;
                        if (key == "tsc_skip")   cfg_skip_en = val;
                        if (key == "t0")         cfg_t0      = val;
                        if (key == "step")       cfg_step    = val;
                        if (key == "tmax")       cfg_tmax    = val;
                    end
                end
            end
            $fclose(fd);
        end
    endtask

    initial begin
        if (!$value$plusargs("vec=%s", vec))           vec = "vectors/row_parallel/tsc";
        if (!$value$plusargs("stall_in=%d", stall_in)) stall_in = 0;
        if (!$value$plusargs("seed=%d", seed))         seed = 1;
        if (!$value$plusargs("resets=%d", resets))     resets = 0;
        read_config;
        $sformat(path, "%0s/input_rows.hex", vec);       $readmemh(path, rows, 0, 8*nb-1);
        $sformat(path, "%0s/expected_cols.hex", vec);    $readmemh(path, cols, 0, 8*nb-1);
        $sformat(path, "%0s/expected_status.hex", vec);  $readmemh(path, status, 0, nb-1);
        if ($value$plusargs("vcd=%s", vcd)) begin
            $dumpfile(vcd);
            $dumpvars(0, tb_row_parallel);
        end
        nin = 0; ncol = 0; errors = 0; cycle = 0; first_in = -1;
        seed_r = seed + 2000;
        resets_left = resets; reset_len = 0;
        reset_in = 1 + $unsigned($random(seed_r)) % 120;
        started = 1'b0; in_valid = 1'b0; in_row = 64'd0;
        repeat (4) @(negedge clk);
        rst = 1'b0;
        started = 1'b1;
    end

    always @(negedge clk) if (started) begin
        if (resets_left > 0) reset_in = reset_in - 1;
        if (resets_left > 0 && reset_in == 0) begin
            rst = 1'b1;                          // anywhere in a block
            reset_len   = 1 + $unsigned($random(seed_r)) % 3;
            reset_in    = 1 + reset_len + $unsigned($random(seed_r)) % 120;
            resets_left = resets_left - 1;
            nin = 0; ncol = 0; cycle = 0; first_in = -1;
        end else if (reset_len > 1)
            reset_len = reset_len - 1;
        else
            rst = 1'b0;
        in_valid = !rst && (nin < 8*nb) && (($unsigned($random(seed)) % 100) >= stall_in);
        in_row   = in_valid ? rows[nin] : {$random(seed), $random(seed)};
    end

    always @(posedge clk) if (started && !rst) begin
        cycle = cycle + 1;
        if (in_valid) begin
            if (first_in < 0) first_in = cycle;
            nin = nin + 1;
        end
        if (out_valid) begin
            if (out_coef !== cols[ncol]) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH block %0d column %0d: got %h expected %h",
                             ncol / 8, ncol % 8, out_coef, cols[ncol]);
            end
            if (out_col !== ncol[2:0] || out_last !== (ncol[2:0] == 3'd7)) begin
                errors = errors + 1;
                $display("ORDER ERROR: column %0d last %b, expected column %0d", out_col, out_last, ncol % 8);
            end
            if (out_last && {out_skipped, out_similar} !== status[ncol / 8][8:0]) begin
                errors = errors + 1;
                $display("STATUS MISMATCH block %0d: got %h expected %h",
                         ncol / 8, {out_skipped, out_similar}, status[ncol / 8][8:0]);
            end
            ncol = ncol + 1;
            if (ncol == 8*nb) begin
                if (nin != 8*nb) begin
                    errors = errors + 1;
                    $display("INPUT COUNT ERROR: %0d rows, expected %0d", nin, 8*nb);
                end
                if (stall_in == 0 && cycle - first_in + 1 != 8*nb + 25) begin
                    errors = errors + 1;
                    $display("CYCLE ERROR: %0d clocks, expected %0d", cycle - first_in + 1, 8*nb + 25);
                end
                if (errors == 0)
                    $display("PASS: row_parallel vec=%0s blocks=%0d stall_in=%0d resets=%0d cycles=%0d",
                             vec, nb, stall_in, resets, cycle - first_in + 1);
                else
                    $display("FAIL: row_parallel vec=%0s errors=%0d", vec, errors);
                $finish(0);
            end
        end
    end

    integer quiet;
    initial quiet = 0;
    always @(posedge clk) if (started) begin
        quiet = (!in_valid && !out_valid) ? quiet + 1 : 0;
        if (quiet == 5000 || errors > 20) begin
            $display("FAIL: row_parallel vec=%0s stopped early, errors=%0d rows=%0d columns=%0d", vec, errors, nin, ncol);
            $finish(0);
        end
    end

endmodule

`default_nettype wire

// ============================================================================
//  tb_core.v  -  self-checking test bench of the paper's processor
//
//      iverilog -g2005 -o tb_core.vvp rtl/tb/tb_core.v rtl/tb/core_monitor.v rtl/core/*.v
//      vvp tb_core.vvp +vec=vectors/core/tsc [options]     (from the repository root)
//
//  +vec=<dir>       vector set; block count and TSC settings come from config.txt
//  +stall_in=<p>    p % of the clocks without a new pixel          (default 0)
//  +stall_out=<p>   p % of the clocks with a busy sink             (default 0)
//  +seed=<n>        seed of the stall patterns                     (default 1)
//  +resets=<n>      n resets at random times, each followed by a fresh start
//                   with block 0                                   (default 0)
//  +split=<n>       pause the pixel stream after every n blocks until the core
//                   is empty                                       (default off)
//  +vcd=<file>      waveform dump
//
//  Checks
//      every coefficient, the block status and the pixel count
//      legal state transitions and stream protocol (core_monitor.v)
//      the group sequence: 01xxx for every stored row and every column, 10xxx for
//      every similar or dropped row, in the order given by the golden status
//      state 00000 and px_ready right after reset and after the last block
//      without stalls the exact number of clocks: 128 per block, 104 per block
//      with rows 4..7 skipped, + 16
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module tb_core;

    parameter integer MAXB = 32768;              // capacity in blocks

    reg clk = 1'b0;
    always #2.415 clk = ~clk;                    // 4.83 ns, the clock of the paper

    reg         rst = 1'b1;
    reg         cfg_tsc_en, cfg_skip_en;
    reg  [3:0]  cfg_t0, cfg_step, cfg_tmax;
    reg         px_valid;
    reg  [7:0]  px_data;
    wire        px_ready;
    wire        coef_valid, coef_last;
    reg         coef_ready;
    wire [2:0]  coef_u, coef_v;
    wire [11:0] coef_data;
    wire [7:0]  blk_similar;
    wire        blk_skipped;
    wire [3:0]  blk_thr;
    wire [4:0]  state;

    dct2d_core_top dut (
        .clk(clk), .rst(rst),
        .cfg_tsc_en(cfg_tsc_en), .cfg_skip_en(cfg_skip_en),
        .cfg_t0(cfg_t0), .cfg_step(cfg_step), .cfg_tmax(cfg_tmax),
        .px_valid(px_valid), .px_ready(px_ready), .px_data(px_data),
        .coef_valid(coef_valid), .coef_ready(coef_ready), .coef_u(coef_u), .coef_v(coef_v),
        .coef_data(coef_data), .coef_last(coef_last),
        .blk_similar(blk_similar), .blk_skipped(blk_skipped), .blk_thr(blk_thr), .state(state)
    );

    wire [31:0]    seen;
    wire signed [31:0] mon_errors;
    core_monitor monitor (
        .clk(clk), .rst(rst), .state(state),
        .coef_valid(coef_valid), .coef_ready(coef_ready), .coef_u(coef_u), .coef_v(coef_v),
        .coef_data(coef_data), .coef_last(coef_last), .errors(mon_errors), .seen(seen)
    );

    // ------------------------------------------------------------ vectors
    reg [63:0] rows   [0:8*MAXB-1];
    reg [95:0] cols   [0:8*MAXB-1];
    reg [15:0] status [0:MAXB-1];

    reg [8*256-1:0] vec, path, line, vcd;
    reg [8*32-1:0]  key;
    integer nb, stall_in, stall_out, seed, resets, split, fd, val, rc;
    integer seed_i, seed_o, seed_r;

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

    // ------------------------------------------------------------ stimulus
    integer npx, ncoef, errors, cycle, first_in, last_out, expected_cycles, i, nstates, idle;
    integer resets_left, reset_in, reset_len;
    reg     took, started, done, fresh;

    initial begin
        if (!$value$plusargs("vec=%s", vec))             vec = "vectors/core/tsc";
        if (!$value$plusargs("stall_in=%d", stall_in))   stall_in = 0;
        if (!$value$plusargs("stall_out=%d", stall_out)) stall_out = 0;
        if (!$value$plusargs("seed=%d", seed))           seed = 1;
        if (!$value$plusargs("resets=%d", resets))       resets = 0;
        if (!$value$plusargs("split=%d", split))         split = 0;
        read_config;
        $sformat(path, "%0s/input_rows.hex", vec);       $readmemh(path, rows, 0, 8*nb-1);
        $sformat(path, "%0s/expected_cols.hex", vec);    $readmemh(path, cols, 0, 8*nb-1);
        $sformat(path, "%0s/expected_status.hex", vec);  $readmemh(path, status, 0, nb-1);
        if ($value$plusargs("vcd=%s", vcd)) begin
            $dumpfile(vcd);
            $dumpvars(0, tb_core);
        end
        expected_cycles = 16;
        for (i = 0; i < nb; i = i + 1)
            expected_cycles = expected_cycles + (status[i][8] ? 104 : 128);
        seed_i = seed;
        seed_o = seed + 1000;
        seed_r = seed + 2000;
        npx = 0; ncoef = 0; errors = 0; cycle = 0; first_in = -1; last_out = 0; idle = 0;
        resets_left = resets; reset_len = 0;
        reset_in = 1 + $unsigned($random(seed_r)) % 700;
        took = 1'b0; done = 1'b0; started = 1'b0; fresh = 1'b1;
        px_valid = 1'b0; px_data = 8'd0; coef_ready = 1'b0;
        repeat (4) @(negedge clk);
        rst = 1'b0;
        started = 1'b1;
    end

    // the pixel stream pauses after every <split> blocks until all their coefficients are out
    wire hold = (split != 0) && (npx != 0) && (npx % (64 * split) == 0) && (ncoef != npx);

    always @(negedge clk) if (started) begin
        if (resets_left > 0) reset_in = reset_in - 1;
        if (resets_left > 0 && reset_in == 0) begin
            rst = 1'b1;                          // anywhere in a block
            reset_len   = 1 + $unsigned($random(seed_r)) % 3;
            reset_in    = 1 + reset_len + $unsigned($random(seed_r)) % 700;
            resets_left = resets_left - 1;
            npx = 0; ncoef = 0; first_in = -1; cycle = 0; fresh = 1'b1;
            px_valid = 1'b0;
        end else if (reset_len > 1) begin
            reset_len = reset_len - 1;
        end else begin
            rst = 1'b0;
            if (took || !px_valid) begin
                px_valid = (npx < 64*nb) && !hold && (($unsigned($random(seed_i)) % 100) >= stall_in);
                px_data  = px_valid ? rows[npx / 8][8*(npx % 8) +: 8] : $random(seed_i);
            end
        end
        coef_ready = (($unsigned($random(seed_o)) % 100) >= stall_out);
    end

    // ------------------------------------------------------------- checker
    reg [95:0] col;
    always @(posedge clk) if (started) begin
        cycle = cycle + 1;
        took  = px_valid && px_ready && !rst;
        if (took) begin
            if (first_in < 0) first_in = cycle;
            npx = npx + 1;
        end
        if (!rst && fresh) begin
            fresh = 1'b0;
            if (state !== 5'b00000 || px_ready !== 1'b1 || coef_valid !== 1'b0) begin
                errors = errors + 1;
                $display("RESET ERROR: state %b px_ready %b coef_valid %b", state, px_ready, coef_valid);
            end
        end
        if (!rst && coef_valid && coef_ready && !done) begin
            col = cols[8 * (ncoef / 64) + coef_u];
            if (coef_data !== col[12*coef_v +: 12]) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH block %0d u=%0d v=%0d: got %h expected %h",
                             ncoef / 64, coef_u, coef_v, coef_data, col[12*coef_v +: 12]);
            end
            if (coef_last && {blk_thr, blk_skipped, blk_similar} !== status[ncoef / 64][12:0]) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("STATUS MISMATCH block %0d: got %h expected %h", ncoef / 64,
                             {blk_thr, blk_skipped, blk_similar}, status[ncoef / 64][12:0]);
            end
            ncoef    = ncoef + 1;
            last_out = cycle;
        end
        if (!rst && resets_left == 0 && ncoef == 64*nb && npx == 64*nb) begin
            done = 1'b1;
            idle = idle + 1;                     // the empty core must come to rest in 00000
            if (idle == 32) finish_run;
        end
    end

    // -------------------------------------------- group sequence of Fig. 4
    integer    gb, gk;                           // block and vector expected next
    reg  [4:0] last_state;
    reg        skip_b, keep_k;
    initial begin gb = 0; gk = 0; last_state = 5'b11111; end
    always @(posedge clk) begin
        if (rst) begin
            gb = 0; gk = 0; last_state = 5'b11111;
        end else if (started) begin
            if (state !== last_state && state[2:0] === 3'd0 && state[4:3] !== 2'b00) begin
                skip_b = status[gb][8];
                keep_k = skip_b ? (gk >= 1 && gk <= 4) : (gk <= 7 && status[gb][gk]);
                if (gb >= nb || state[4:3] !== (keep_k ? 2'b10 : 2'b01)) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("SEQUENCE ERROR block %0d vector %0d: state %b", gb, gk, state);
                end
                gk = gk + 1;
                if (gk == (skip_b ? 13 : 16)) begin gk = 0; gb = gb + 1; end
            end
            last_state = state;
        end
    end

    task finish_run;
        begin
            if (state !== 5'b00000 || coef_valid !== 1'b0 || px_ready !== 1'b1) begin
                errors = errors + 1;
                $display("REST ERROR: state %b coef_valid %b px_ready %b", state, coef_valid, px_ready);
            end
            if (stall_in == 0 && stall_out == 0 && split == 0 && last_out - first_in + 1 != expected_cycles) begin
                errors = errors + 1;
                $display("CYCLE ERROR: %0d clocks, expected %0d", last_out - first_in + 1, expected_cycles);
            end
            if (gb != nb || gk != 0) begin
                errors = errors + 1;
                $display("SEQUENCE ERROR: %0d blocks and %0d vectors seen, expected %0d blocks", gb, gk, nb);
            end
            errors  = errors + mon_errors;
            nstates = 0;
            for (i = 0; i < 32; i = i + 1) nstates = nstates + seen[i];
            if (errors == 0)
                $display("PASS: core vec=%0s blocks=%0d stall_in=%0d stall_out=%0d split=%0d resets=%0d states=%0d cycles=%0d",
                         vec, nb, stall_in, stall_out, split, resets, nstates, last_out - first_in + 1);
            else
                $display("FAIL: core vec=%0s errors=%0d", vec, errors);
            $finish(0);
        end
    endtask

    // ------------------------------------------------------------ watchdog
    integer quiet;
    initial quiet = 0;
    always @(posedge clk) if (started) begin
        quiet = (!took && !(coef_valid && coef_ready)) ? quiet + 1 : 0;
        if (quiet == 5000 || errors + mon_errors > 20 || $time > 4.83 * (100000 + 60 * expected_cycles)) begin
            $display("FAIL: core vec=%0s stopped early, errors=%0d pixels=%0d coefficients=%0d",
                     vec, errors + mon_errors, npx, ncoef);
            $finish(0);
        end
    end

endmodule

`default_nettype wire

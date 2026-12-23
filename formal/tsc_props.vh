// ============================================================================
//  tsc_props.vh  -  properties of core_tsc
//
//  Included at the end of the module when FORMAL is defined.  Every row passes
//  cmp_early, cmp_late and dec_en in this order, with any number of clocks in
//  between; rows come in the order 0..7, a skip ends the block; the
//  configuration does not change.
//
//      T1  row 0 loads the default threshold and is never similar
//      T2  a row that is not similar raises the threshold by one step, but
//          never above the maximum; a similar row leaves it unchanged
//      T3  a skip needs similar rows 1, 2 and 3
//      T4  similar means |y - kept| < TI[thr] for all eight coefficients, each
//          taken in the clock in which it is complete
//      T5  with cfg_tsc_en = 0 no row is similar and no block is skipped
//      T6  similar is 0 except between the comparison and the decision
// ============================================================================
    reg       f_init = 1'b0;
    reg       f_dec  = 1'b0;
    reg [1:0] f_phase;                           // 0 before cmp_early, 1 before cmp_late, 2 before dec_en
    reg       f_similar;
    reg [2:0] f_row, f_last, f_count;            // next row, last row, similar rows so far
    reg [3:0] f_thr, f_t0, f_step, f_tmax;
    reg       f_en;
    reg [8*W-1:0] f_y, f_kept;                   // spectra, every lane from the clock of its comparison
    integer   f_n;
    always @(posedge clk) begin
        f_init    <= 1'b1;
        f_dec     <= f_init && !rst && ce && dec_en;
        f_similar <= similar;
        f_thr     <= thr;
        {f_en, f_t0, f_step, f_tmax} <= {cfg_tsc_en, cfg_t0, cfg_step, cfg_tmax};
        for (f_n = 0; f_n < 8; f_n = f_n + 1)
            if (ce && ((f_n == 3 || f_n == 5) ? cmp_late : cmp_early)) begin
                f_y[f_n*W +: W]    <= y[f_n*W +: W];
                f_kept[f_n*W +: W] <= kept[f_n*W +: W];
            end
        if (rst) begin
            f_row   <= 3'd0;
            f_phase <= 2'd0;
        end else if (ce) begin
            if (cmp_early) f_phase <= 2'd1;
            if (cmp_late)  f_phase <= 2'd2;
            if (dec_en) begin
                f_phase <= 2'd0;
                f_row   <= skip ? 3'd0 : f_row + 3'd1;
                f_last  <= f_row;
                f_count <= (f_row == 3'd0) ? 3'd0 : f_count + similar;
            end
        end
    end

    always @(*) begin
        if (!f_init) assume (rst);
        assume (row == f_row);
        if (cmp_early) assume (f_phase == 2'd0 && !cmp_late && !dec_en);
        if (cmp_late)  assume (f_phase == 2'd1 && !dec_en);
        if (dec_en)    assume (f_phase == 2'd2);
        if (f_init)    assume ({cfg_tsc_en, cfg_t0, cfg_step, cfg_tmax} == {f_en, f_t0, f_step, f_tmax});
    end

    reg signed [W:0] f_d;
    reg [W:0]        f_m;
    reg              f_first, f_all;             // the six early lanes, all lanes below the threshold
    wire [4:0]       f_raised = f_thr + f_step;
    integer          f_k;
    always @(*) begin
        f_first = 1'b1;
        f_all   = 1'b1;
        f_d     = 0;
        f_m     = 0;
        for (f_k = 0; f_k < 8; f_k = f_k + 1) begin
            f_d     = $signed(f_y[f_k*W +: W]) - $signed(f_kept[f_k*W +: W]);
            f_m     = f_d < 0 ? -f_d : f_d;
            f_all   = f_all && (f_m < TI[thr*WT +: WT]);
            f_first = f_first && (f_k == 3 || f_k == 5 || f_m < TI[thr*WT +: WT]);
            if (f_init && (f_phase == 2'd2 || (f_phase == 2'd1 && f_k != 3 && f_k != 5)))
                assert (low_q[f_k*WT +: WT] == f_m[WT-1:0] && big_q[f_k] == |f_m[W-1:WT]);
        end
        if (f_init) begin
            assert (f_phase != 2'd3);
            if (f_phase != 2'd0) assert (limit == TI[thr*WT +: WT]);
            assert (early_ok == (f_phase == 2'd2 && cfg_tsc_en && row != 3'd0 && f_first));
            if (row == 3'd0)     assert (!similar);                                           // T1
            if (f_phase == 2'd2 && row != 3'd0) assert (similar == (cfg_tsc_en && f_all));    // T4
            if (f_phase != 2'd2) assert (!similar);                                           // T6
            if (!cfg_tsc_en)     assert (!similar && !skip);                                  // T5
            if (row != 3'd0) begin
                assert (f_count <= row - 3'd1);
                assert (top_similar == (f_count == row - 3'd1));
            end
            if (skip) assert (dec_en && cfg_skip_en && similar && row == 3'd3 && f_count == 3'd2);   // T3
            if (f_dec) begin                                                                  // T1, T2
                if (f_last == 3'd0) assert (thr == f_t0);
                else if (f_similar) assert (thr == f_thr);
                else                assert (thr == (f_raised > f_tmax ? f_tmax : f_raised[3:0]));
            end
        end
    end

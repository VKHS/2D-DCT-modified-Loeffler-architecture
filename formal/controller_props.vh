// ============================================================================
//  controller_props.vh  -  properties of core_controller
//
//  Included at the end of the module when FORMAL is defined.  Proven for all
//  input sequences by induction, scripts/run_formal.sh.  All inputs are free,
//  except for what the TSC unit guarantees (assume statements).
//
//      S1  the state code is one of the 24 codes of Fig. 4
//      S2  transitions follow Fig. 4 (with the fill and idle group 00)
//      S3  ce = 0 changes nothing
//      S4  vectors are read in order: row r -> r+1, row 7 or a skip -> column 0,
//          column c -> c+1; a new block starts only behind column 7
//      S5  a vector is written two groups after it was read; group 10 belongs to
//          a similar or a dropped row and only to those
//      S6  eight writes of a group use the order 0,4,2,6,7,3,5,1
// ============================================================================
    reg       f_init = 1'b0;                     // the first clock is a reset
    reg       f_run  = 1'b0;                     // the previous clock was not a reset
    reg       f_ce, f_px, f_similar, f_skip;     // values of the previous clock
    reg [4:0] f_state;
    reg [4:0] f_a;
    reg [5:0] f_b;
    reg [3:0] f_c;
    always @(posedge clk) begin
        f_init <= 1'b1;
        f_run  <= f_init && !rst;
        {f_ce, f_px, f_similar, f_skip} <= {ce, px_avail, similar, skip};
        f_state <= state;
        f_a     <= {a_row, a_col, a_idx};
        f_b     <= {b_row, b_col, b_drop, b_idx};
        f_c     <= {c_is_col, c_idx};
    end

    always @(*) begin
        if (!f_init) assume (rst);
        if (similar) assume (!(b_row && b_idx == 3'd0));                        // row 0 is never similar
        if (skip)    assume (last && b_row && b_idx == 3'd3 && similar);
    end

    wire [1:0] f_g = state[4:3];
    always @(*) if (f_init) begin
        assert (f_g != 2'b11);                                                  // S1
        assert (order == (state[2:0] == 0 ? 3'd0 : state[2:0] == 1 ? 3'd4 :     // S6
                          state[2:0] == 2 ? 3'd2 : state[2:0] == 3 ? 3'd6 :
                          state[2:0] == 4 ? 3'd7 : state[2:0] == 5 ? 3'd3 :
                          state[2:0] == 6 ? 3'd5 : 3'd1));
        assert (c_row == (f_g == 2'b01 && !c_is_col) && c_col == (f_g == 2'b01 && c_is_col));
        // every slot holds one vector at most
        assert (!(a_row && a_col));
        assert (b_row + b_col + b_drop <= 1);
        // slot B holds the predecessor of slot A
        if (a_row && a_idx != 0) assert (b_row && b_idx == a_idx - 3'd1);
        if (a_col && a_idx != 0) assert (b_col && b_idx == a_idx - 3'd1);
        if (a_col && a_idx == 0) assert ((b_row && b_idx == 3'd7) || b_drop);
        if (!a_col && (!a_row || a_idx == 0)) begin
            assert (!b_row && !b_drop && a_idx == 3'd0);
            if (b_col) assert (b_idx == 3'd7);
        end
        // slot C holds the predecessor of slot B
        if (b_row && b_idx != 0) begin
            assert (f_g != 2'b00);
            if (f_g == 2'b01) assert (c_row && c_idx == b_idx - 3'd1);
        end
        if (b_col && b_idx != 0) assert (c_col && c_idx == b_idx - 3'd1);
        if (b_col && b_idx == 0) begin
            assert (f_g != 2'b00);
            if (f_g == 2'b01) assert (c_row && c_idx == 3'd7);
        end
        if (b_drop) assert (f_g == 2'b10);
        if (!b_col && !b_drop && (!b_row || b_idx == 0)) begin
            assert (f_g != 2'b10);
            if (f_g == 2'b01) assert (c_col && c_idx == 3'd7);
        end
    end

    always @(*) if (f_init && f_run) begin
        if (!f_ce) begin                                                        // S3
            assert (state == f_state);
            assert ({a_row, a_col, a_idx} == f_a && {b_row, b_col, b_drop, b_idx} == f_b);
            assert ({c_is_col, c_idx} == f_c);
        end else if (f_state[2:0] != 3'd7) begin                                // S2
            assert (state == f_state + 5'd1);
            assert ({a_row, a_col, a_idx} == f_a && {b_row, b_col, b_drop, b_idx} == f_b);
        end else begin
            assert (state[2:0] == 3'd0);
            if (f_state[4:3] == 2'b00) assert (f_g == 2'b01 || f_g == 2'b00);
            if (f_state[4:3] == 2'b10) assert (f_g == 2'b10 || f_g == 2'b01);
            // S5: {row, col, drop} of slot B decide the next group
            assert ((f_g == 2'b10) == ((f_b[5] && f_similar) || f_b[3]));
            assert ((f_g == 2'b01) == ((f_b[5] && !f_similar) || f_b[4]));
            if (f_g == 2'b01) assert (c_idx == f_b[2:0] && c_col == f_b[4]);
            if (f_skip) assert (b_drop);
            else        assert (b_row == f_a[4] && b_col == f_a[3]);
            if (f_a[4] || f_a[3]) assert (b_idx == f_a[2:0]);
            // S4
            if (f_skip || f_a == {2'b10, 3'd7})        assert ({a_row, a_col, a_idx} == {2'b01, 3'd0});
            else if (f_a[4] || (f_a[3] && f_a[2:0] != 3'd7))
                                                       assert ({a_row, a_col, a_idx} == f_a + 5'd1);
            else begin
                assert (!a_col && a_idx == 3'd0);
                if (f_px) assert (a_row);
            end
        end
    end

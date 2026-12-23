// ============================================================================
//  bank_props.vh  -  properties of core_register_bank
//
//  Included at the end of the module when FORMAL is defined.  The rows of a
//  block are decided in the order 0..7; a skip ends the sequence at row 3.
//
//      B1  row 0 is in line 0; every other row is in the line of its
//          predecessor (similar) or in the next one (not similar)
//      B2  a similar row has the address of its predecessor
//      B3  after a skip rows 3..7 have one address
//      B4  a written word stays in its line until it is overwritten
//  ============================================================================
    reg       f_init = 1'b0;
    reg       f_dec  = 1'b0;                     // a decision was taken in the previous clock
    reg       f_similar, f_skip;
    reg [2:0] f_row;                             // row to be decided next
    reg [2:0] f_last;                            // row decided last
    always @(posedge clk) begin
        f_init    <= 1'b1;
        f_dec     <= f_init && !rst && ce && dec_en;
        f_similar <= similar;
        f_skip    <= skip;
        if (rst)
            f_row <= 3'd0;
        else if (ce && dec_en) begin
            f_row  <= skip ? 3'd0 : f_row + 3'd1;
            f_last <= f_row;
        end
    end

    always @(*) begin
        if (!f_init) assume (rst);
        assume (dec_row == f_row);
        if (similar) assume (dec_row != 3'd0);
        if (skip)    assume (dec_en && similar && dec_row == 3'd3);
    end

    integer f_k;
    always @(*) if (f_init) begin
        if (f_row != 3'd0) begin                                                // B1
            assert (line_of[0] == 3'd0);
            assert (line_of[f_row - 3'd1] == line);
            assert (line <= f_row - 3'd1);
        end
        for (f_k = 1; f_k < 8; f_k = f_k + 1)
            if (f_row > f_k)
                assert (line_of[f_k] == line_of[f_k - 1] || line_of[f_k] == line_of[f_k - 1] + 3'd1);
        if (f_dec) begin
            if (f_last != 3'd0)                                                 // B2
                assert ((line_of[f_last] == line_of[f_last - 3'd1]) == f_similar);
            if (f_skip)                                                         // B3
                assert (line_of[3] == line && line_of[4] == line && line_of[5] == line &&
                        line_of[6] == line && line_of[7] == line);
        end
    end

    // B4: one arbitrary cell
    (* anyconst *) wire [5:0] f_cell;
    reg         f_known = 1'b0;
    reg [W-1:0] f_word;
    always @(posedge clk)
        if (ce && wr_en && {line, wr_col} == f_cell) begin
            f_known <= 1'b1;
            f_word  <= wr_data;
        end
    always @(*) if (f_known) begin
        assert (bank[f_cell] == f_word);
        if ({rd_line, rd_col} == f_cell) assert (rd_data == f_word);
    end

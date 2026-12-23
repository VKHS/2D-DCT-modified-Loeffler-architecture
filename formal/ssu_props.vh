// ============================================================================
//  ssu_props.vh  -  the safe scaling unit makes every butterfly safe
//
//  Included at the end of core_ssu when FORMAL is defined; for all input words:
//
//      C1  the sum and the difference of two scaled words fit in W bits
//      C2  scaling is a division by two with an error of half an LSB at most
//      C3  ties go to the odd neighbour
// ============================================================================
    wire signed [W-1:0] f_x  = x[0 +: W];
    wire signed [W-1:0] f_a  = y[0 +: W];
    wire signed [W-1:0] f_b  = y[W +: W];
    wire signed [W-1:0] f_sw = f_a + f_b;        // as in the engine
    wire signed [W-1:0] f_dw = f_a - f_b;
    wire signed [W+1:0] f_s  = f_a + f_b;        // with room for an overflow
    wire signed [W+1:0] f_d  = f_a - f_b;
    wire signed [W+1:0] f_e  = 2 * f_a - f_x;
    always @(*) begin
        assert (f_sw == f_s && f_dw == f_d);
        assert (f_e >= -1 && f_e <= 1);
        if (f_x[0]) assert (f_a[0]);
    end

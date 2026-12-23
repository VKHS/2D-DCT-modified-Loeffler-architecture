// ============================================================================
//  axis_props.vh  -  properties of axis_buffer
//
//  Included at the end of the module when FORMAL is defined.  A counter and two
//  words model the queue that the buffer has to be.
//
//      X1  no word is lost or doubled, never more than two are inside, and the
//          input is closed only then
//      X2  words leave in the order in which they came
//      X3  a word that is offered stays valid and unchanged until it is taken
// ============================================================================
    reg         f_init = 1'b0;
    reg [1:0]   f_n;                             // words inside
    reg [W-1:0] f_q0, f_q1;                      // the oldest word and the next one
    reg         f_wait;                          // a word was offered but not taken
    reg [W-1:0] f_word;
    wire        f_in  = in_valid && in_ready;
    wire        f_out = out_valid && out_ready;
    always @(posedge clk) begin
        f_init <= 1'b1;
        f_n    <= rst ? 2'd0 : f_n + f_in - f_out;
        if (f_in && (f_n == 2'd0 || f_out)) f_q0 <= in_data;
        else if (f_out)                     f_q0 <= f_q1;
        if (f_in)                           f_q1 <= in_data;
        f_wait <= !rst && out_valid && !out_ready;
        f_word <= out_data;
    end

    always @(*) if (!f_init) assume (rst);

    always @(*) if (f_init) begin
        assert (f_n <= 2'd2);                                                   // X1
        assert (out_valid == (f_n != 2'd0));
        assert (in_ready == (f_n != 2'd2));
        if (f_n != 2'd0) assert (out_data == f_q0);                             // X2
        if (f_n == 2'd2) assert (spare == f_q1);
        if (f_wait)      assert (out_valid && out_data == f_word);              // X3
    end

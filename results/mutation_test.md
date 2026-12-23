# Mutation test

`python3 python/scripts/mutation_test.py` changes one operator, constant or assignment of the RTL at a time and runs the test bench.

## rtl/core

350 mutants: 302 detected, 48 without effect on the function, 0 undetected.

| kind of error | mutants | detected | without effect | undetected |
|---|---|---|---|---|
| add/sub | 46 | 45 | 1 | 0 |
| compare | 19 | 18 | 1 | 0 |
| constant | 85 | 70 | 15 | 0 |
| deleted | 107 | 95 | 12 | 0 |
| logic | 77 | 66 | 11 | 0 |
| or | 1 | 1 | 0 | 0 |
| reduction | 1 | 1 | 0 | 0 |
| shift | 8 | 0 | 8 | 0 |
| xor | 6 | 6 | 0 | 0 |

| passes the test bench | reason |
|---|---|
| `core_dct_engine.v:58 [deleted] if (rst)     v <= 7'd0;  ->  if (rst);` | old valid bits leave the pipeline before the first vector starts |
| `core_dct_engine.v:77 [logic] always @(posedge clk) if (ce && start) begin  ->  always @(posedge clk) if (ce \|\| start) begin` | loads values that nobody uses: more switching, same outputs |
| `core_dct_engine.v:98 [logic] always @(posedge clk) if (ce && v[0]) begin  ->  always @(posedge clk) if (ce \|\| v[0]) begin` | loads values that nobody uses: more switching, same outputs |
| `core_dct_engine.v:130 [logic] always @(posedge clk) if (ce && v[2]) begin  ->  always @(posedge clk) if (ce \|\| v[2]) begin` | loads values that nobody uses: more switching, same outputs |
| `core_dct_engine.v:131 [shift] b4  <= r4 >>> CF;     b7  <= r7 >>> CF;  ->  b4  <= r4 >> CF;     b7  <= r7 >>> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:131 [shift] b4  <= r4 >>> CF;     b7  <= r7 >>> CF;  ->  b4  <= r4 >>> CF;     b7  <= r7 >> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:132 [shift] b5  <= r5 >>> CF;     b6  <= r6 >>> CF;  ->  b5  <= r5 >> CF;     b6  <= r6 >>> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:132 [shift] b5  <= r5 >>> CF;     b6  <= r6 >>> CF;  ->  b5  <= r5 >>> CF;     b6  <= r6 >> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:147 [logic] always @(posedge clk) if (ce && v[3]) begin  ->  always @(posedge clk) if (ce \|\| v[3]) begin` | loads values that nobody uses: more switching, same outputs |
| `core_dct_engine.v:150 [shift] y2 <= q2 >>> CF;      y6 <= q6 >>> CF;  ->  y2 <= q2 >> CF;      y6 <= q6 >>> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:150 [shift] y2 <= q2 >>> CF;      y6 <= q6 >>> CF;  ->  y2 <= q2 >>> CF;      y6 <= q6 >> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:163 [logic] always @(posedge clk) if (ce && v[4]) begin  ->  always @(posedge clk) if (ce \|\| v[4]) begin` | loads values that nobody uses: more switching, same outputs |
| `core_dct_engine.v:172 [logic] always @(posedge clk) if (ce && v[5]) begin  ->  always @(posedge clk) if (ce \|\| v[5]) begin` | loads values that nobody uses: more switching, same outputs |
| `core_dct_engine.v:173 [shift] y3 <= q3 >>> CF;  ->  y3 <= q3 >> CF;` | the bits above the word are cut off |
| `core_dct_engine.v:174 [shift] y5 <= q5 >>> CF;  ->  y5 <= q5 >> CF;` | the bits above the word are cut off |
| `core_tsc.v:65 [constant] d   = {(W+1){1'b0}};  ->  d   = {(W+1){1'b1}};` | default of a loop variable, always overwritten |
| `core_tsc.v:66 [constant] mag = {W{1'b0}};  ->  mag = {W{1'b1}};` | default of a loop variable, always overwritten |
| `core_tsc.v:77 [logic] if (ce && (LATE[n] ? cmp_late : cmp_early)) begin  ->  if (ce \|\| (LATE[n] ? cmp_late : cmp_early)) begin` | the last load before the decision is the same |
| `core_tsc.v:95 [constant] early_ok <= 1'b0;  ->  early_ok <= 1'b1;` | similar is used only in the clock of the decision |
| `core_tsc.v:95 [deleted] early_ok <= 1'b0;  ->  ;` | similar is used only in the clock of the decision |
| `core_tsc.v:96 [logic] else if (ce && cmp_late)  ->  else if (ce \|\| cmp_late)` | similar is used only in the clock of the decision |
| `core_tsc.v:99 [constant] early_ok <= 1'b0;  ->  early_ok <= 1'b1;` | similar is used only in the clock of the decision |
| `core_tsc.v:99 [deleted] early_ok <= 1'b0;  ->  ;` | similar is used only in the clock of the decision |
| `core_tsc.v:110 [constant] thr         <= 4'd0;  ->  thr         <= 4'd1;` | row 0 sets the threshold before it is used |
| `core_tsc.v:110 [deleted] thr         <= 4'd0;  ->  ;` | row 0 sets the threshold before it is used |
| `core_tsc.v:111 [constant] top_similar <= 1'b0;  ->  top_similar <= 1'b1;` | row 0 sets the flag before it is used |
| `core_tsc.v:111 [deleted] top_similar <= 1'b0;  ->  ;` | row 0 sets the flag before it is used |
| `core_tsc.v:118 [compare] thr <= (raised > cfg_tmax) ? cfg_tmax : raised[3:0];  ->  thr <= (raised >= cfg_tmax) ? cfg_tmax : raised[3:0];` | both branches give the same value when equal |
| `core_register_bank.v:46 [constant] wire [2:0] line_next = (dec_row == 3'd0) ? 3'd0 :  ->  wire [2:0] line_next = (dec_row == 3'd0) ? 3'd1 :` | only renames the lines |
| `core_register_bank.v:47 [add/sub] similar           ? line : line + 3'd1;  ->  similar           ? line : line - 3'd1;` | only renames the lines |
| `core_register_bank.v:51 [constant] line <= 3'd0;  ->  line <= 3'd1;` | row 0 sets the line before it is used |
| `core_register_bank.v:51 [deleted] line <= 3'd0;  ->  ;` | row 0 sets the line before it is used |
| `core_register_bank.v:53 [constant] line_of[r] <= 3'd0;  ->  line_of[r] <= 3'd1;` | every entry is written before it is read |
| `core_register_bank.v:53 [deleted] line_of[r] <= 3'd0;  ->  ;` | every entry is written before it is read |
| `core_controller.v:90 [constant] b_row <= 1'b0;   b_col <= 1'b0;   b_idx <= 3'd0;   b_drop <= 1'b0;  ->  b_row <= 1'b0;   b_col <= 1'b0;   b_idx <= 3'd1;   b_drop <= 1'b0;` | index of an empty slot |
| `core_controller.v:90 [deleted] b_row <= 1'b0;   b_col <= 1'b0;   b_idx <= 3'd0;   b_drop <= 1'b0;  ->  b_row <= 1'b0;   b_col <= 1'b0;;   b_drop <= 1'b0;` | index of an empty slot |
| `core_controller.v:91 [constant] c_is_col <= 1'b0;                 c_idx <= 3'd0;  ->  c_is_col <= 1'b0;                 c_idx <= 3'd1;` | slot C is empty after reset |
| `core_controller.v:91 [constant] c_is_col <= 1'b0;                 c_idx <= 3'd0;  ->  c_is_col <= 1'b1;                 c_idx <= 3'd0;` | slot C is empty after reset |
| `core_controller.v:91 [deleted] c_is_col <= 1'b0;                 c_idx <= 3'd0;  ->  ;                 c_idx <= 3'd0;` | slot C is empty after reset |
| `core_controller.v:91 [deleted] c_is_col <= 1'b0;                 c_idx <= 3'd0;  ->  c_is_col <= 1'b0;;` | slot C is empty after reset |
| `core_controller.v:98 [logic] b_drop   <= a_row &&  skip;  ->  b_drop   <= a_row \|\|  skip;` | b_drop is only looked at when b_row is 0 |
| `dct2d_core_top.v:128 [logic] .cmp_early(b_row && y_early), .cmp_late(b_row && y_valid), .dec_en(dec_en), .row(b_idx),  ->  .cmp_early(b_row \|\| y_early), .cmp_late(b_row && y_valid), .dec_en(dec_en), .row(b_idx),` | the last load before the comparison is the same |
| `dct2d_core_top.v:128 [logic] .cmp_early(b_row && y_early), .cmp_late(b_row && y_valid), .dec_en(dec_en), .row(b_idx),  ->  .cmp_early(b_row && y_early), .cmp_late(b_row \|\| y_valid), .dec_en(dec_en), .row(b_idx),` | similar is used only in the clock of the decision |
| `dct2d_core_top.v:139 [constant] blk_similar <= 8'd0;  ->  blk_similar <= 8'd1;` | written again for every block |
| `dct2d_core_top.v:139 [deleted] blk_similar <= 8'd0;  ->  ;` | written again for every block |
| `dct2d_core_top.v:140 [constant] blk_skipped <= 1'b0;  ->  blk_skipped <= 1'b1;` | written again for every block |
| `dct2d_core_top.v:140 [deleted] blk_skipped <= 1'b0;  ->  ;` | written again for every block |
| `dct2d_core_top.v:152 [constant] write_word = {W{1'b0}};  ->  write_word = {W{1'b1}};` | default of a loop variable, always overwritten |

## rtl/row_parallel

259 mutants: 231 detected, 28 without effect on the function, 0 undetected.

| kind of error | mutants | detected | without effect | undetected |
|---|---|---|---|---|
| add/sub | 48 | 48 | 0 | 0 |
| compare | 9 | 8 | 1 | 0 |
| constant | 63 | 51 | 12 | 0 |
| deleted | 108 | 103 | 5 | 0 |
| logic | 18 | 17 | 1 | 0 |
| reduction | 4 | 4 | 0 | 0 |
| shift | 9 | 0 | 9 | 0 |

| passes the test bench | reason |
|---|---|
| `loeffler_dct8.v:114 [shift] b4   <= sum_b4 >>> CF;  ->  b4   <= sum_b4 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:115 [shift] b7   <= sum_b7 >>> CF;  ->  b7   <= sum_b7 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:116 [shift] b5   <= sum_b5 >>> CF;  ->  b5   <= sum_b5 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:117 [shift] b6   <= sum_b6 >>> CF;  ->  b6   <= sum_b6 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:132 [shift] y2_5 <= sum_y2 >>> CF;  ->  y2_5 <= sum_y2 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:133 [shift] y6_5 <= sum_y6 >>> CF;  ->  y6_5 <= sum_y6 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:157 [shift] o3 <= sum_y3 >>> CF;  ->  o3 <= sum_y3 >> CF;` | the bits above the word are cut off |
| `loeffler_dct8.v:159 [shift] o5 <= sum_y5 >>> CF;  ->  o5 <= sum_y5 >> CF;` | the bits above the word are cut off |
| `tsc_unit.v:25 [constant] 6'd21, 6'd18, 6'd15, 6'd12, 6'd9,  6'd6,  6'd3,  6'd0}  ->  6'd21, 6'd18, 6'd15, 6'd12, 6'd9,  6'd6,  6'd4,  6'd0}` | no two rows of 8-bit pixels have the distance 3 |
| `tsc_unit.v:53 [constant] da = {(W+1){1'b0}};  ->  da = {(W+1){1'b1}};` | default of a loop variable, always overwritten |
| `tsc_unit.v:54 [constant] db = {(W+1){1'b0}};  ->  db = {(W+1){1'b1}};` | default of a loop variable, always overwritten |
| `tsc_unit.v:55 [constant] ma = {W{1'b0}};  ->  ma = {W{1'b1}};` | default of a loop variable, always overwritten |
| `tsc_unit.v:56 [constant] mb = {W{1'b0}};  ->  mb = {W{1'b1}};` | default of a loop variable, always overwritten |
| `tsc_unit.v:109 [constant] last_similar <= 1'b0;  ->  last_similar <= 1'b1;` | row 0 sets the flag before it is used |
| `tsc_unit.v:109 [deleted] last_similar <= 1'b0;  ->  ;` | row 0 sets the flag before it is used |
| `tsc_unit.v:110 [constant] top_similar  <= 1'b0;  ->  top_similar  <= 1'b1;` | row 0 sets the flag before it is used |
| `tsc_unit.v:110 [deleted] top_similar  <= 1'b0;  ->  ;` | row 0 sets the flag before it is used |
| `tsc_unit.v:111 [constant] thr          <= 4'd0;  ->  thr          <= 4'd1;` | row 0 sets the threshold before it is used |
| `tsc_unit.v:111 [deleted] thr          <= 4'd0;  ->  ;` | row 0 sets the threshold before it is used |
| `tsc_unit.v:112 [constant] out_skipped  <= 1'b0;  ->  out_skipped  <= 1'b1;` | row 3 sets the flag before it is used |
| `tsc_unit.v:112 [deleted] out_skipped  <= 1'b0;  ->  ;` | row 3 sets the flag before it is used |
| `tsc_unit.v:127 [compare] thr <= (raised > cfg_tmax) ? cfg_tmax : raised[3:0];  ->  thr <= (raised >= cfg_tmax) ? cfg_tmax : raised[3:0];` | both branches give the same value when equal |
| `transpose_buffer.v:38 [constant] wr_orient <= 1'b0;  ->  wr_orient <= 1'b1;` | either orientation can come first |
| `transpose_buffer.v:39 [constant] rd_orient <= 1'b0;  ->  rd_orient <= 1'b1;` | set by the first complete block |
| `transpose_buffer.v:39 [deleted] rd_orient <= 1'b0;  ->  ;` | set by the first complete block |
| `dct2d_controller.v:56 [logic] if (wr_valid && !blk_done)  ->  if (wr_valid \|\| !blk_done)` | writes the last decision once more |
| `dct2d_top.v:128 [constant] zr = {(WK+1){1'b0}};  ->  zr = {(WK+1){1'b1}};` | default of a loop variable, always overwritten |
| `dct2d_top.v:131 [shift] coef_c[v*WO +: WO] = zr >>> (RF + 3);  ->  coef_c[v*WO +: WO] = zr >> (RF + 3);` | the bits above the word are cut off |

## rtl/axi

47 mutants: 47 detected, 0 without effect on the function, 0 undetected.

| kind of error | mutants | detected | without effect | undetected |
|---|---|---|---|---|
| add/sub | 1 | 1 | 0 | 0 |
| compare | 2 | 2 | 0 | 0 |
| constant | 11 | 11 | 0 | 0 |
| deleted | 13 | 13 | 0 | 0 |
| logic | 20 | 20 | 0 | 0 |

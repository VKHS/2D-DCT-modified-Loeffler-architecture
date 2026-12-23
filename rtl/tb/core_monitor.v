// ============================================================================
//  core_monitor.v  -  protocol and state-sequence checks of dct2d_core_top
//
//  Looks only at the ports, so it also works on a synthesized netlist.
//
//  State sequence (Fig. 4 of the paper)
//      inside a group     code -> code + 1, or unchanged while the core stalls
//      00111              -> 01000, or -> 00000 (pipeline filling, idle)
//      01111              -> 01000 | 10000, or -> 00000 (after the last column)
//      10111              -> 10000 | 01000
//      11xxx              never
//  Stream protocol
//      a coefficient that is not accepted stays valid and unchanged
//      coefficients are valid only in states 01xxx
//      u and v follow the order 0,4,2,6,7,3,5,1; coef_last marks the 64th
//  Coverage
//      number of different state codes seen since the last clear
// ============================================================================
`timescale 1ns / 1ps
`default_nettype none

module core_monitor (
    input  wire        clk,
    input  wire        rst,
    input  wire [4:0]  state,
    input  wire        coef_valid,
    input  wire        coef_ready,
    input  wire [2:0]  coef_u,
    input  wire [2:0]  coef_v,
    input  wire [11:0] coef_data,
    input  wire        coef_last,
    output integer     errors,
    output reg  [31:0] seen                      // bit i: state code i was visited
);

    reg         armed;                           // the previous clock was not a reset
    reg  [4:0]  prev_state;
    reg         prev_waiting;
    reg  [18:0] prev_coef;
    reg  [5:0]  count;                           // coefficient number inside a block
    wire [18:0] coef = {coef_u, coef_v, coef_data, coef_last};
    wire [1:0]  g    = state[4:3];
    wire [2:0]  want_u = {count[3] ^ count[5], count[4] ^ count[5], count[5]};
    wire [2:0]  want_v = {count[0] ^ count[2], count[1] ^ count[2], count[2]};
    reg         legal;

    task report;
        input [8*40-1:0] what;
        begin
            errors = errors + 1;
            if (errors <= 10)
                $display("MONITOR %0s: state %b -> %b at %0t", what, prev_state, state, $time);
        end
    endtask

    initial begin
        errors = 0;
        seen   = 32'd0;
        armed  = 1'b0;
        count  = 6'd0;
    end

    always @(posedge clk) begin
        if (rst) begin
            armed <= 1'b0;
            count <= 6'd0;
        end else begin
            seen[state] <= 1'b1;
            if (armed) begin
                case (prev_state)
                    5'b00111: legal = (state == 5'b01000) || (state == 5'b00000);
                    5'b01111: legal = (state == 5'b01000) || (state == 5'b10000) || (state == 5'b00000);
                    5'b10111: legal = (state == 5'b10000) || (state == 5'b01000);
                    default:  legal = (state == prev_state + 5'd1);
                endcase
                if (!legal && (state !== prev_state)) report("illegal state transition");
                if (prev_waiting && (!coef_valid || (coef !== prev_coef)))
                    report("coefficient changed while waiting");
            end
            if (g === 2'b11 || (^state) === 1'bx) report("state code outside the 24 states");
            if (coef_valid !== 1'b0 && g !== 2'b01) report("coefficient outside states 01xxx");
            if (coef_valid === 1'b1 && coef_ready) begin
                if (coef_u !== want_u || coef_v !== want_v) report("coefficient order");
                if (coef_last !== (count == 6'd63))         report("coef_last");
                count <= count + 6'd1;
            end
            armed        <= 1'b1;
            prev_state   <= state;
            prev_waiting <= coef_valid && !coef_ready;
            prev_coef    <= coef;
        end
    end

endmodule

`default_nettype wire

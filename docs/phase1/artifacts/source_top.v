module top(input clk, input rst_n, output reg [3:0] count); always @(posedge clk or negedge rst_n) if (!rst_n) count <= 0; else count <= count + 1; endmodule

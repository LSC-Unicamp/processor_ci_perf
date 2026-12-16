`include "config.vh"
`timescale 1ns/1ps
module tb;
  reg clk=0, rst=1;
  wire internal_rst, pc_end;
  RISCuin dut(.clk(clk), .rst(rst), .internal_rst(internal_rst), .pc_end(pc_end));
  always #5 clk=~clk;
  initial begin
    #1;
    if (internal_rst !== 1'b0) $fatal(1, "internal_rst is not driven low");
    if (dut.prog_m.memory[0] !== 32'h00518193) $fatal(1, "program image was not loaded");
    repeat (2) @(posedge clk);
    rst = 0;
    repeat (6) @(posedge clk);
    if (internal_rst !== 1'b0) $fatal(1, "internal_rst changed");
    $display("RISCUIN_IMAGE_RESET_PASS");
    $finish;
  end
endmodule

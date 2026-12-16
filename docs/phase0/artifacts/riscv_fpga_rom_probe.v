module tb;
  reg [11:0] address = 0;
  reg clk = 0;
  wire [31:0] data;
  rom dut(.address(address), .data_out(data), .clk(clk));
  initial begin
    #1; if (data !== 32'h00008437) $fatal(1, "first instruction");
    address = 12'h00c;
    #1; if (data !== 32'h014000ef) $fatal(1, "jal instruction");
    address = 12'h02c;
    #1; if (data !== 32'h00008067) $fatal(1, "ret instruction");
    address = 12'h030;
    #1; if (data !== 32'h00000013) $fatal(1, "padding instruction");
    $display("REAL_ROM_IMAGE_PASS");
    $finish;
  end
endmodule

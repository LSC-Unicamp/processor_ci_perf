module tb;
  reg raw_clk = 0, button_reset = 0;
  wire speaker_p, speaker_m, ioport_0, ioport_1, ioport_2, ioport_3, spi_clk, spi_mosi;
  wire [15:0] mem_addr;
  wire [31:0] mem_write;
  wire [3:0] mem_mask;
  wire mem_enable, mem_we;
  always #2 raw_clk = ~raw_clk;
  riscv dut(.raw_clk(raw_clk), .button_reset(button_reset), .button_halt(1'b1),
    .button_program_select(1'b1), .button_0(1'b0), .eeprom_do(1'b0), .spi_miso(1'b0),
    .processor_ci_mem_read(32'h00000013), .processor_ci_mem_address(mem_addr),
    .processor_ci_mem_write(mem_write), .processor_ci_mem_write_mask(mem_mask),
    .processor_ci_mem_enable(mem_enable), .processor_ci_mem_write_enable(mem_we),
    .speaker_p(speaker_p), .speaker_m(speaker_m),
    .ioport_0(ioport_0), .ioport_1(ioport_1), .ioport_2(ioport_2), .ioport_3(ioport_3),
    .spi_clk(spi_clk), .spi_mosi(spi_mosi));
  initial begin
    #9 button_reset = 1;
    repeat (8) @(posedge raw_clk);
    #1;
    if ({speaker_p,speaker_m,ioport_0,ioport_1,ioport_2,ioport_3,spi_clk,spi_mosi} !== 8'b0)
      $fatal(1, "idle peripheral outputs");
    if (mem_addr === 16'hxxxx) $fatal(1, "external memory address unknown");
    $display("EXTERNAL_MEMORY_IDLE_OUTPUTS_PASS addr=%h", mem_addr);
    $finish;
  end
endmodule

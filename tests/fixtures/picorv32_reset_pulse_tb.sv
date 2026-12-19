`timescale 1ns/1ps

module phase4_picorv32_reset_pulse_tb;
    logic clk = 0;
    logic rst = 1;
    logic rx = 1;
    wire tx, miso, intr;
    integer cycles = 0;
    integer requests = 0;

    fpga_top dut (
        .clk(clk), .rst(rst), .rx(rx), .tx(tx),
        .sck(1'b0), .cs(1'b1), .mosi(1'b0),
        .miso(miso), .rw(1'b0), .intr(intr)
    );

    always #20 clk = ~clk;

    always @(posedge clk) begin
        cycles <= cycles + 1;
        if (dut.ptop.core_stb && dut.ptop.core_cyc)
            requests <= requests + 1;
        if (cycles > 30000)
            $fatal(1, "probe_timeout requests=%0d rst_n=%0b", requests, dut.rst_n);
    end

    task automatic send_byte(input logic [7:0] value);
        rx = 0;
        repeat (217) @(negedge clk);
        for (int bit_index = 0; bit_index < 8; bit_index++) begin
            rx = value[bit_index];
            repeat (217) @(negedge clk);
        end
        rx = 1;
        repeat (217) @(negedge clk);
    endtask

    task automatic send_command(input logic [7:0] command_byte);
        send_byte(8'h00);
        send_byte(8'h00);
        send_byte(8'h00);
        send_byte(command_byte);
        repeat (20) @(posedge clk);
    endtask

    initial begin
        repeat (3) @(negedge clk);
        rst = 0;
        repeat (80) @(posedge clk);
        if (dut.rst_n !== 1'b1)
            $fatal(1, "startup_reset_not_released rst_n=%0b", dut.rst_n);
        send_command(8'h4f); // Switch memory to core, using actual UART input.
        // WRITE_CLK word 0x00010043: 256 system-clock core pulses.
        send_byte(8'h00);
        send_byte(8'h01);
        send_byte(8'h00);
        send_byte(8'h43);
        wait (dut.ptop.core_stb && dut.ptop.core_cyc);
        @(negedge clk);
        if (!(dut.ptop.core_stb && dut.ptop.core_cyc))
            $fatal(1, "traffic_not_active_at_reset cycles=%0d", cycles);
        rst = 1;
        repeat (4) @(negedge clk);
        rst = 0;
        repeat (4) @(posedge clk);
        if (dut.rst_n !== 1'b0)
            $fatal(1, "traffic_reset_not_asserted rst_n=%0b", dut.rst_n);
        repeat (80) @(posedge clk);
        if (dut.rst_n !== 1'b1)
            $fatal(1, "traffic_reset_not_released rst_n=%0b", dut.rst_n);
        $display("PHASE4_RESET_PASS cycles=%0d requests=%0d", cycles, requests);
        $finish;
    end
endmodule

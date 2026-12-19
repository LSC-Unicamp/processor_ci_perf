`timescale 1ns/1ps

// Diagnostic for the exact Colorlight PicoRV32 integration. It must first
// observe serial decoding and a real core request before assessing reset.
module phase4_picorv32_reset_latched_tb;
    logic clk = 0;
    logic rst = 1;
    logic rx = 1;
    wire tx, miso, intr;
    integer cycles = 0;
    integer rx_bytes = 0;
    integer completed_words = 0;
    integer decoded_reset = 0;
    integer decoded_switch = 0;
    integer decoded_pulse = 0;
    integer pulse_writes = 0;
    integer core_edges = 0;
    integer core_reset_edges = 0;
    integer requests = 0;
    integer board_reset_core_edges = 0;
    integer board_reset_hold = 0;
    logic monitor_armed = 0;
    logic board_reset_triggered = 0;
    logic request_active_at_reset = 0;
    logic board_reset_seen_low = 0;
    logic board_reset_seen_high = 0;

    fpga_top dut (
        .clk(clk), .rst(rst), .rx(rx), .tx(tx),
        .sck(1'b0), .cs(1'b1), .mosi(1'b0),
        .miso(miso), .rw(1'b0), .intr(intr)
    );

    always #20 clk = ~clk; // 25 MHz, selected header BIT_RATE=115200.

    always @(posedge clk) begin
        cycles <= cycles + 1;
        if (dut.ptop.u_Controller.Uart.uart_rx_valid) rx_bytes <= rx_bytes + 1;
        if (dut.ptop.u_Controller.communication_read_response)
            completed_words <= completed_words + 1;
        if (dut.ptop.u_Controller.Interpreter.state == 8'h52)
            decoded_reset <= decoded_reset + 1;
        if (dut.ptop.u_Controller.Interpreter.state == 8'h4f)
            decoded_switch <= decoded_switch + 1;
        if (dut.ptop.u_Controller.Interpreter.state == 8'h43)
            decoded_pulse <= decoded_pulse + 1;
        if (dut.ptop.u_Controller.write_pulse) pulse_writes <= pulse_writes + 1;
        if (dut.ptop.core_cyc && dut.ptop.core_stb) requests <= requests + 1;
        if (board_reset_triggered && !dut.rst_n && dut.ptop.rst_core)
            board_reset_core_edges <= board_reset_core_edges + 1;
        if (board_reset_triggered && !dut.rst_n)
            board_reset_seen_low <= 1;
        if (board_reset_seen_low && dut.rst_n)
            board_reset_seen_high <= 1;
        if (cycles > 50000)
            $fatal(1, "chain_timeout rx=%0d words=%0d R=%0d O=%0d C=%0d pulse=%0d core_edges=%0d reset_edges=%0d req=%0d rst_n=%0b",
                   rx_bytes, completed_words, decoded_reset, decoded_switch,
                   decoded_pulse, pulse_writes, core_edges, core_reset_edges,
                   requests, dut.rst_n);
    end

    // Arm before the UART stream. Sample after a system-clock edge, while
    // a registered core request is still active, and latch the trigger.
    // This cannot miss a short request while send_byte finishes its stop bit.
    always @(negedge clk) begin
        if (!board_reset_triggered && monitor_armed && decoded_pulse > 0 &&
            dut.ptop.u_Controller.memory_mux_selector &&
            dut.ptop.core_cyc && dut.ptop.core_stb) begin
            board_reset_triggered = 1;
            request_active_at_reset = 1;
            rst = 1;
        end else if (board_reset_triggered && rst) begin
            board_reset_hold = board_reset_hold + 1;
            if (board_reset_hold == 4) rst = 0;
        end
    end

    always @(posedge dut.ptop.clk_core) begin
        core_edges <= core_edges + 1;
        if (dut.ptop.rst_core) core_reset_edges <= core_reset_edges + 1;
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

    task automatic send_command(input logic [7:0] opcode);
        send_byte(8'h00);
        send_byte(8'h00);
        send_byte(8'h00);
        send_byte(opcode);
        repeat (20) @(posedge clk);
    endtask

    initial begin
        repeat (3) @(negedge clk);
        rst = 0;
        repeat (80) @(posedge clk);
        if (dut.rst_n !== 1'b1)
            $fatal(1, "startup_controller_reset_not_released");
        monitor_armed = 1;

        // Board reset initializes Controller, but Interpreter only asserts
        // PicoRV32 reset through the explicit R opcode.
        send_command(8'h52);
        repeat (80) @(posedge clk);
        if (rx_bytes < 4 || completed_words < 1 || decoded_reset < 1 ||
            core_reset_edges < 1 || dut.ptop.rst_core !== 1'b0)
            $fatal(1, "core_reset_command_not_observed rx=%0d words=%0d R=%0d core_reset_edges=%0d",
                   rx_bytes, completed_words, decoded_reset, core_reset_edges);

        send_command(8'h4f); // Controller memory selection.
        send_byte(8'h00);
        send_byte(8'h01);
        send_byte(8'h00);
        send_byte(8'h43); // C word, 256 requested core pulses.
        wait (board_reset_triggered);
        if (rx_bytes < 12 || completed_words < 3 || decoded_switch < 1 ||
            decoded_pulse < 1 || pulse_writes < 2 || requests < 1 ||
            !request_active_at_reset)
            $fatal(1, "request_chain_incomplete rx=%0d words=%0d O=%0d C=%0d pulse=%0d req=%0d",
                   rx_bytes, completed_words, decoded_switch, decoded_pulse,
                   pulse_writes, requests);
        wait (board_reset_seen_low);
        wait (board_reset_seen_high);
        if (!board_reset_seen_low || !board_reset_seen_high)
            $fatal(1, "board_reset_transition_not_observed");
        $display("CHAIN_RESULT rx=%0d words=%0d R=%0d O=%0d C=%0d pulse=%0d core_edges=%0d reset_edges=%0d req=%0d board_reset_core_edges=%0d",
                 rx_bytes, completed_words, decoded_reset, decoded_switch,
                 decoded_pulse, pulse_writes, core_edges, core_reset_edges,
                 requests, board_reset_core_edges);
        if (board_reset_core_edges == 0)
            $fatal(1, "board_reset_did_not_assert_processor_reset");
        $finish;
    end
endmodule

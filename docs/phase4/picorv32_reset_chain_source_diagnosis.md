# PicoRV32 board reset and command-chain diagnosis

This source-only diagnosis applies to the exact Phase 4 Colorlight i9 target.
The selected overlay wrapper, Controller, Interpreter, clock divider, UART
wrapper, UART receiver, and generated header SHA-256 values are respectively:

```
094d95ed676e5989dc1d28146ecb569b14baedd1f392e6d957bb40bcf7ff0d58
6e11e1206a1a97da739f084f5bb83f1ae751fdb9582cce850eaf84aff0f94463
c35fc2d5e8cf4dbf9f08dbf7631ec640ef6740501b9761398d0ab11372729d21
80692e0860abb62fd8b82b3995df9e62aac2033952272e8bf23646fc78e0f695
68d5bcd8d926b1d3bf24f7ca19aa2aa2669899928c0af179faf203c368645f39
0295dbde45729965fe0101b6be5299898d901ebe0d4d65a35952a49a2311b85e
3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d
```

The two saved probes sent `O+r` and `O+C` and observed no core request.
Their negative results remain in the adjacent checkpoints. The header sets
`CLOCK_FREQ=25_000_000` and `BIT_RATE=115200`; 217 system cycles per UART
bit is consistent with the receiver's integer bit period. UART assembles
four bytes through its synchronous FIFO read path (UART lines 56–95 and
255–267). Interpreter decodes the low byte (lines 141–162), where the
fixture places the opcode. Source alone cannot prove the commands arrived:
neither earlier probe observed receiver-valid or decoded words.

Both probes omitted the explicit PicoRV32 reset command. The wrapper connects
Controller `rst_core_o` to PicoRV32 `resetn` through inversion (wrapper lines
116–118 and 188–190); Controller connects that output to Interpreter
`core_reset` (Controller lines 302–306). Interpreter clears `core_reset`
on board reset and only asserts it in the UART `R` opcode state, `0x52`
(Interpreter lines 113, 119–132, 156–162 and 202–225). That state also
loads clock pulses. `O` selects core memory (lines 340–342), and `C` sets a
pulse count (lines 186–190). The selected divider emits core clock only while
its pulse counter is nonzero (divider lines 22–25 and 48–59). Therefore the
next bounded command sequence is `R`, then `O`, then `C(256)`.

The same exact source contains a separate reset wiring defect: board reset
`rst_n` resets Interpreter, but its reset branch leaves `core_reset=0`.
PicoRV32 therefore sees `resetn=1` during board reset. Board reset can clear
the divider pulse count, but does not assert the processor reset input. This
is a source-backed negative wiring classification. The selected PicoRV32 core
SHA-256 is `0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
Its main state logic samples `!resetn` in `always @(posedge clk)` (core lines
1402 and 1457). Merely joining board reset to that input while the pulse
divider stops core clocks would not establish a sampled reset. A reviewed
correction must provide asserted processor reset and core-clock edges that
sample it, then requalify the changed source and build for P4A-02.

The third fixture is
`tests/fixtures/phase4_picorv32_reset_chain_tb.sv`, SHA-256
`9fc42bb096414b66f9db19a8f6fdf05617aeb4b8f82281b55a2082f09eb38899`.
It sends `R`, `O`, `C(256)` and counts UART receive, word completion, opcode,
clock and request events. All 16 RTL inputs and the header passed exact hash
checks. Its 17-file list is
`/home/gabcro/.cache/processorci-perf/phase4-reset-chain-run/sources.f`,
SHA-256 `6a82c53fabacefc48c3ff0b16c174a5d2cb8f1c72b5c6e09c35853304a080fd0`.
After several blocked resource preflights, one launch passed with
13,979,762,688 bytes MemAvailable and 100,187,496,448 bytes free scratch.
One Verilator `--binary --timing -j 1` compile passed in 5.70 s at 399,724
KiB peak RSS. Its sole run exited 1 in 0.02 s at 4,440 KiB peak RSS. The
first fatal was `chain_timeout` at 2,000,060,000 ps, cycle 50,000, but its
counters show RX bytes 12, completed words 3, decoded `R/O/C` once each,
pulse writes 2, core-clock edges 278, core-reset edges 21 and core-request
samples 2. The fixture began its `wait(core_cyc && core_stb)` only after the
final UART stop bit and missed those short requests; it never applied board
reset. That was a testbench observation-timing failure, not a passing reset
result. Raw third compile stdout/stderr SHA-256 values are
`5f42ef6da019c22add0830b920dc0d16b219e8c73a59b6c573d6f6b5afa033c5`
and `d21b063585c457970b0a266eefe578c87a7097274ba94ae2f8176f130b658531`;
run stdout/stderr are
`1164d186833f39fc8e70178131891e543d563549e51791bfff22b2c0990c6a79`
and `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
The third `obj` tree occupied 159,946,467 bytes.

The reviewed fourth fixture
`tests/fixtures/phase4_picorv32_reset_latched_tb.sv`, SHA-256
`b94b70b677ed5f00273ec9a8a599f22b2c0c7907f5011aedfa68ad76f0ce9030`,
armed a monitor before UART transmission. At a negative system-clock edge
with `core_cyc && core_stb` active after decoded `C` and Controller memory
selection, it latched the request and immediately asserted board `rst`.
It independently latched Controller `rst_n` low and high and counted
processor-reset assertion during that interval. Its fresh 17-file list is
`/home/gabcro/.cache/processorci-perf/phase4-reset-latched-run/sources.f`,
SHA-256 `d61877b89f8af248c012d465f69ddae0ed37357668add655801f9c4043a98de7`.
The same 16 RTL and header hashes passed preflight. Available RAM was
13,939,380,224 bytes and free scratch 100,172,992,512 bytes at launch.
The sole Verilator `-j 1` compile passed in 5.94 s at 399,568 KiB peak RSS;
the sole run exited 1 in 0.01 s at 4,096 KiB peak RSS. The `obj` tree took
162,048,484 bytes.

The fourth run first reported `CHAIN_RESULT rx=12 words=3 R=1 O=1 C=1
pulse=2 core_edges=28 reset_edges=21 req=2 board_reset_core_edges=0`.
It then failed at 1,049,600,000 ps with
`board_reset_did_not_assert_processor_reset`. The harness reached active
traffic, asserted the board reset input during that request, and observed
the Controller reset interval; it recorded no PicoRV32 reset assertion in
that interval. This confirms the source-backed reset-path defect for the
selected profile. Compile stdout/stderr SHA-256 values are
`b42031147b33a02cf1e899f6689c6325c9a95b9fd83f62e832599221a4c8b03d`
and `879b700a8f65f3e466a590a41b7cce2677db0394d8eff0988381144914e113bb`;
run stdout/stderr are
`d8b7b2b86c1074a5ff51063f7e2838c75f3000d134c1fdc156a6fa3636a75ea1`
and `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
The compile/run argv file hashes are
`491022fcf8be077ee9121478b0467244eb149c1f1dd90014c27997d38718cef1`
and `034f7e091214d01c19cdd104bc847eadd8c78a6bb5b2d4c01b0d00f60c0d747e`.
No more simulation was run. P4A-02 is an observed negative and remains open.

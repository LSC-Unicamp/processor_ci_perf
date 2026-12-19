# Selected NEORV32 published-source FPGA metrics review

This independently reviews saved job
`588c82f5406a2f9bc94839c917bbbf1a309970662b3b22704c836c4dccf363f8`
under `/home/gabcro/.cache/processorci-perf/phase3-neorv32-published/`.
The plan digest is
`d3a3f153a3101ef31354666d575946f823287a118dec372209bda4e05d072280`;
its plan and terminal execution receipt have SHA-256
`0402ea7f310086bd5798479ee41cb0e67b06f4bdc596c19bf2cf9e5ac2751542`
and `18cd64efdab9d133e3e59462d1e8c53aeb163ce35ef1bff56cc54b7a25d2f16f`.
Exit 0 describes the outer Perf process. All ten saved artifacts, stdout and
stderr match the receipt hashes:

| Artifact under `results/` | SHA-256 |
| --- | --- |
| `vhdl_execution_plan.json` | `6103a78d0e772363d3bf2ae5589add6b0953558ab2750d85667cc2fc6703ce37` |
| `vhdl_conversion.log` and `vhdl_conversion.stdout.log` | `fc96a426f64f9beebb26cbeb255f888ae61a1fb82571ceb37966e5a4a62ee174` |
| `vhdl_conversion.stderr.log` | `d72f10cb6f9cd71ed56104636f8e1ea68d43ce096a2088e92703a0cc37f5af17` |
| `vhdl_converted.v` | `650273ade7bc4fa08a70abb6ba30df440b10328235d94ea2f583a978b4b633ff` |
| `processor_ci_defines.vh` | `3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d` |
| `reports/colorlight_i9_flow.json` | `01e745a19df4ccf81012181658d929abe00838926c7318cb1f7d9432101d58ad` |
| `reports/colorlight_i9_report.csv` | `795d2c693e3a91ad6110cbcc691550838e6594e505dc0fea19b5e8d40ccac95a` |
| `build/colorlight_i9.synth.json` | `686f7a4ad031fd7a8dcfcd565a8de0f246019c500be89eaa26b0300c3a4e0cb3` |
| `build/colorlight_i9.pnr.json` (empty) | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

The external Perf catalog at
`/home/gabcro/.cache/processorci-perf/phase3-neorv32-published-catalog.json`
has SHA-256 `fe93081f970f6c8f24f5580f9972241e5bd4982910320617e26a883e26c942aa`.
Its one VHDL selection names the published Discover config and accepted
source-stage receipt. The config SHA-256 is
`9c94af894d38db97b54ca880addd4b4b2d638c81ab7f72b6926887b123a11d6c`;
the receipt SHA-256 is
`8ee334d5afc9e4bc39664ab3a664262cbc6a2c82873b8c3bac4e9da05ba4769b`.
The receipt explicitly accepts `fpga_metrics` source membership and order
only, and records the previous candidate run's successful conversion and
synthesis with failed nextpnr timing. The current job stages those exact
published bytes, and its execution plan repeats the receipt hash. The
catalog file itself is external to the job's input receipt (`catalog_path`
is null); this review pins the catalog used for comparison separately.

The clean NEORV32 checkout HEAD is
`352535060d629fe2d268020e85b7959b83774581`. All 20 current file bytes
match the accepted receipt, published config and staged manifest in the same
order. The published config has no `fpga_metrics` include/exclude delta;
every file is assigned library `neorv32`, and the selected top is
`neorv32_cpu` under VHDL-08. The effective source-list digest remains
`2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3`.

The actual conversion command is Yosys `-m ghdl -p` with `ghdl --std=08
--work=neorv32`, the 20 absolute ordered VHDL files, `-e neorv32_cpu`,
`flatten`, and `write_verilog` to scratch. Its output declares
`module neorv32_cpu`. The following Perf invocation synthesizes only that
derived Verilog with top `neorv32_cpu`, reports enabled, and `--no-bitstream`.
The frontend flow records exactly one successful Yosys `read_verilog_sv`/
`abc9` attempt and no fallback. The mapped synthesis JSON retains the
`neorv32_cpu` top with 2,617 cells, including 1,455 LUT4, 716 `TRELLIS_FF`
and 41 `TRELLIS_DPR16X4` distributed RAM cells.

Saved stdout records nextpnr using the intended 25 MHz `clk_i` LPF via
`--lpf /home/gabcro/Code/Processor_CI/processor_ci_perf/profiles/fpga_metrics/neorv32_core_clock25.lpf`
(SHA-256 `a2fb7587696727c0dd202a49afa0a5d039a521e4991bcd4b506f741cef6b3c29`),
with `--45k --package CABGA381 --speed 6 --out-of-context`. Its stderr
records routing complete, then `std::invalid_argument: stoi`. No place-route
report exists and the PNR JSON is zero bytes. The printed 108.47 MHz clock
estimate is not a valid completed timing result. The fallback CSV measures
only synthesis `TRELLIS_COMB=1455` and `TRELLIS_FF=716`; it omits memory,
which must be **unavailable**, not zero, given the 41 mapped RAM cells.
Fmax, WNS, power and bitstream are unavailable. The clock-only target has no
board pin or board timing claim.

Compared with unreviewed candidate job `957b8465…`, the converted Verilog,
frontend flow and fallback CSV are byte identical; mapped top and cell-type
counts are equal. The synthesis JSON raw bytes differ, so no netlist byte
equality is claimed. The selected run adds the accepted Discover source
receipt and a published neutral config; the target profile still carries
`candidate` in its name and is not a placed qualification. No historical
selected NEORV32 final-job receipt exists for exact legacy comparison.
This is an accepted source selection with a partial synthesis measurement,
and nextpnr remains an unresolved backend failure. No heavy tool was run in
this review, and the frozen checklist is unchanged.

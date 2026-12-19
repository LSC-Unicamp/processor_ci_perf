# PicoRV32 FPGA metrics MCP repair probe

On 2026-12-19, the in-process FastMCP client exercised `inspect_metrics`,
`plan_metrics`, `start_metrics`, `status_metrics`, `result_metrics`,
`classify_metrics`, `propose_metrics`, and `replay_metrics` against one pinned
PicoRV32 source. Disposable inputs and raw job state are under
`/home/gabcro/.cache/processorci-perf/fpga-mcp-repair-20261219/`.

## Deliberately bad metrics target

The selected ECP5 target added
`--nextpnr-args=--processorci-partial-probe-unsupported` to the otherwise
unchanged PicoRV32 job. The initial MCP job is
`e37cff01175542bbf186708eeb454752233a8ad85feca1112cf729d7d1615e06`
(plan digest `e2e7b988afd6f57ac3e5b1c12b09c52f4ef627d5b200f5c10272380ee83f115c`).
Yosys synthesis succeeded, but nextpnr rejected the option at attempted
placement. The typed result is `partial_synthesis`: 1,240 mapped LUT4 and 573
flip-flops, with timing unavailable. The outer process exit was zero because
the flow retained a synthesis result. MCP classification used the hashed raw
stdout line `unrecognised option '--processorci-partial-probe-unsupported'`
and returned `backend_option_rejected`, `target_owner`, and a candidate-only
target repair proposal. The initial execution receipt SHA-256 is
`a4dea60e9fd6204d428c4a691845f7ce6001e07597f1f86aa4663d7401350dd1`.

The reviewed change removed only that target option. Its receipt is
`review.json` (SHA-256
`68d46b95428d0d30bc25db7989fb8d2cac64ea5a8fc56a716ea265920964738e`)
in the disposable run directory. The source digest remained
`a9d855392055f24a1cadeae02a6b877abf160ea688ea0f34a5383c1ced9ee043`;
the target digest changed from
`d4f0ba3db5a6d11e05a5ad992bd4f25742592c9a6ce6d901bc3fe2adf7a8975b`
to `5844551bef113ba0297ee0bb61ea219b958d53e7c034b1c556a2b9a6f534eb38`.
MCP admitted the replay in a separate job directory. Its admission receipt
SHA-256 is `e3944b4ade9e88fcf04a817793f05c4dbfbfa7ce4919c0fedf0722d5751e4a79`.

The replay job
`b34cf99dac03f09f0815417f1cc5cadf3358a7be0294dfeaf83d1b09626a32ff`
reached route and returned `measured_ooc`: 1,826 LUTs, 573 flip-flops, 32
distributed RAM write cells, 0 block RAM cells, and an internal-clock Fmax
of 101.55 MHz against a 25 MHz clock request. Its execution receipt SHA-256
is `445dcbbc50f548aafea09882d12795b5c7d91197157953e55e091ada1d9f40a3`.
This is out-of-context metrics evidence, with no board timing or bitstream.

## Deliberately faulty core source

A first disposable checkout with invalid syntax was repinned to its own
revision and source SHA-256. MCP rejected it with `phase0_source_mismatch`
before synthesis because the original Pico inspection profile requires the
historical Phase 0 source. This rejection is retained in `fault-catalog.json`.

For a real source-axis repair run, a second disposable PicoRV32 checkout
(`ab346fa994b07881339d7f48f1666a7f8ea1c306`) was made deliberately
wrong: line 163 reads `processorci_missing_image.hex`, which does not exist.
Its source SHA-256 is
`7e6bf0e1daf5a6bb7522d86f010b77d5075e7404555b79f33aaa1eac8b612b72`.
The new, explicitly selected `picorv32-reviewed-source-probe-v1` inspection
profile checks the baseline Phase 0 revision and hash, the separate candidate
revision and hash, the exact missing-image injection, the neutral config,
target, tools and final argv. It leaves the standard historical profile's
source equality rule intact. The source-probe manifest SHA-256 is
`36feaa45b0d6c22cc4f51f3f43b0ccd61ceff87359d79aaa800739165bf85d8c`.

MCP admitted and started the faulty source job
`f2d95d451dae32be83e5e083c2934539411e9541290ea0a41673c4d07353bf54`.
Yosys failed at the frontend on its raw stderr line `ERROR:Can not open file
\`processorci_missing_image.hex\` for $readmemh.` The classifier was extended
to recognize Yosys's `Can not open` spelling; it returned `missing_image`,
`source_owner`, and a candidate-only source repair proposal. The failing
execution and diagnostic receipt SHA-256 values are
`094e290cff706e15891328d63e35db2405085685ad46e3a84795b4a305b07db2`
and `7741616dc1d07a8f299c5235f8174864dbdde9ed57f8061a4e3e5533db6280d9`.

The reviewed source change restores the original pinned PicoRV32 source;
its review receipt SHA-256 is
`b21a716106ec4deb80fed8c048ba1f68a38c896ce7655eae8152812ecb8a8710`.
The target digest stayed
`5844551bef113ba0297ee0bb61ea219b958d53e7c034b1c556a2b9a6f534eb38`.
Since source variants share one target ID, `replay_metrics` now accepts a
separate candidate catalog while the original catalog verifies the failed
job. Both catalogs use the same isolated state root; the service still
requires a pinned review receipt and exactly one changed digest axis.
The replay admission receipt SHA-256 is
`4d8091db93e78dee795f98c0b97f7135bfd4c3e1c53d707200b8258a2d67e49a`.

The repaired job
`779491ec657c69c889d58473632fe935aa59dc2f1bbca10dcd6e43783f93d32b`
reached route with `measured_ooc`, 1,826 LUTs and 101.55 MHz internal-clock
Fmax. Its execution receipt SHA-256 is
`399fa6a2315b7f62a198b28c64c0f66b2762452d9cb6b7a7aad70f0f828ffe2c`.
The original failed job and its raw reports remain separate. This validates
the repair mechanism for this deliberately faulty source and reviewed replay;
it does not establish automatic source repair, board timing or generic-core
source admission. No frozen roadmap check or production core source changed.

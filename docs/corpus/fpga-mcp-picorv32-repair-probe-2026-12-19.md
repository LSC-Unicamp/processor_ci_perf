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

A disposable PicoRV32 checkout was committed at
`39b539657aed429fe78f4341093080ec08ad426b` with the extra invalid line
`INVALID_CORE_SYNTAX_FOR_MCP_PROBE`. Its `picorv32.v` SHA-256 is
`79e64f1d84ab467b5eb53f0dd290dae04e3bfb59732a8c7d67051641bba8825e`.
The disposable neutral config and metrics manifest were repinned to that
checkout, so the input revision and byte checks passed. MCP `plan_metrics`
and `inspect_metrics` both returned `phase0_source_mismatch` before synthesis:
the Pico inspector still requires source identity with its original Phase 0
receipt. This is a fail-closed result, but it prevents exercising a source
repair loop on a deliberately faulty core through the current selected
metrics profile. No faulty RTL was synthesized or repaired in this probe.

The next source-repair test needs a separate, reviewed source-candidate
inspection profile that admits a deliberately changed checkout without
presenting it as the historical Phase 0 source. It should retain exact
source, revision, tool, target, and reviewer receipts, then replay one source
axis change and verify the corrected metrics. No frozen roadmap check or
production source was changed by this probe.

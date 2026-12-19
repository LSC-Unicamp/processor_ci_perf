# Thirty real cores: first Perf FPGA metrics pass

This is an exploratory execution of the [audited selection](real-core-30-audit.md),
in its CSV order, against the current Perf checkout. The input list is fixed at
RV-Bench release `bc479527debe00bee704f16a86b2ae739114adad`. The
[result table](real-core-30-fpga-first-pass.csv) has one row per config. The
[compressed receipts](real-core-30-fpga-receipts.json.gz) contain each source
file hash, preparation record, exact Perf argv, run status, and output hashes;
decode with `gzip -dc`. Full generated projects and raw logs remain under
`/home/gabcro/.cache/processorci-perf/corpus30-prepared/runs/`.
The compressed receipt SHA-256 is
`b0a290ba6f663d1b086c1b4dac1eaa0f7b4e085568bf70085334d018c4672490`.

The later [checked-profile Yosys replay](real-core-30-yosys-checked-profiles.md)
uses the five reviewed FPGA source and configuration profiles. This original
pass and its receipts remain a record of the first attempt.
The later [pinned Synlig replay](real-core-30-synlig-followup.md) also resolves
the RV12 and Ibex frontend boundary without changing their selected inputs.
The [remaining pinned Synlig cases](real-core-30-synlig-remaining.md) separate
direct Synlig successes from runs completed through native or Slang fallback.

## Dependency preparation

- **VeeR-EL2:** an isolated worktree at pinned commit
  `aefefae20b77fa61ba306bff36a72f42ae4cc028` ran the config's exact
  `RV_ROOT=$(pwd) BUILD_PATH=config perl configs/veer.config
  -set=build_ahb_lite=1 -unset=assert_on` command. Its missing
  `config/common_defines.vh` was generated with SHA-256
  `cedcd7fd23f21803bc27a3f6d3c19cc2f447990a5b715f35626cc7e919af40a9`.
  All 55 configured files were then present and hashed before the Perf run.
- **CVA6:** an isolated worktree at pinned commit
  `c62515de1a624d0c10a8bf4592028464dfe76b83` applied the release's
  reviewed patch, ran `bender checkout`, and initialized the `core/cvfpu`
  and `core/cache_subsystem/hpdcache` submodules recursively. The
  `Bender.lock` SHA-256 is
  `a3ddd18d5d0dee785f86e3a419aa05ded4b6208646355b456bb84874cc810735`;
  the two direct submodules are pinned at `58ca3c376beb914b2b80b811d4b270c063d4e6f7`
  and `04de80896981527c34fbbd35d7b1ef787a082d7c`. The original 160
  missing configured files became zero; all 319 selected files were hashed.
- Other lock-recorded patches were read from the frozen RV-Bench release and
  applied only to private worktrees. This matters because the live RV-Bench
  checkout has newer patch bytes. VexRiscv's SBT generator initially failed
  under the host Java 27; the exact generator command succeeded with the
  installed Java 17, and the resulting RTL was hashed before its Perf run.

## Result

| Outcome | Count | Meaning |
| --- | ---: | --- |
| Placed | 14 | Perf synthesis and nextpnr completed and wrote a place-and-route report. |
| Synthesis only | 2 | PipyV and NEORV32 produced utilization, but no completed nextpnr report or timing. |
| Flow failed | 10 | The frontend, conversion output, or selected target rejected the input; exact errors are retained. |
| Timed out | 3 | e603_hbird, RV32IC-CPU, and CVA6 reached their bounded wall limits. |
| Conversion blocked | 1 | NOEL-V's 108 ordered VHDL files analyzed, but GHDL synthesis failed on an out-of-bounds index. |

NEORV32 used its existing pinned VHDL-to-Verilog route, then Perf; it is one
of the synthesis-only rows. ReonV's 109 ordered VHDL files converted, but
Perf rejected an unresolved `clk2xsync` module in the first-pass Verilog;
the attribution follow-up below identifies the omitted configured generic.
VeeR-EL2's prepared source reached the Slang frontend, which rejected an
unconnected top interface port. A separate candidate enabling Slang's top
interface-port option reached ABC9 mapping but timed out after 120 seconds;
it is not counted as a passing metrics run. The original failure remains in
the result table.

The repeated failures are informative: five selected jobs hit inferred-latch
rejection, two SystemVerilog package parsing, one loop-unroll limit, and the
VHDL jobs exposed a conversion error and a launch-profile gap. These
are distinct from the two prepared-dependency gaps and from time limits.

## Limits and next qualification boundary

Every job used the core's fixed top and Perf's core-only ECP5-45F
`colorlight_i9` metrics path with `--no-bitstream`. A 25 MHz constraint was
emitted only when the audited config named a clock port; otherwise the run is
an unconstrained resource probe. The 14 placed reports therefore cannot be
compared as a common timing leaderboard. The first pass did not replay
simulation lint for every config, prove active source/include closure for all
30, or review a target profile for each core. A passing tool exit is **not** a
certified stage job, core-correctness result, or approval of a repair.

## Attribution follow-up

The first-pass ReonV failure was caused by this launcher's VHDL conversion:
it omitted the configured `clk2x=0` generic, so the top used its default
`clk2x=1` and emitted an unresolved `clk2xsync` reference. A separate
conversion with `-gclk2x=0` generated Verilog SHA-256
`0d4d8036fa8c9a6fd6853078b11ff1c383935a8ce13f78f78e030da30c9a7639`.
Perf then produced a synthesis utilization report SHA-256
`a0120f71e6337221aec0c2824660e059812fe7822a28a036384810f4a6bc0314`.
The corrected nextpnr run crashed with `std::invalid_argument: stoi`, so this
follow-up establishes resource synthesis, not placed timing. It does not
change the immutable first-pass row.

The placed Pequeno-Risco-5 row contains **zero mapped cells**. Its selected
top defaults `MEMORY_FILE` to empty; the instruction memory is never loaded
and synthesis removes the design. This is a source/input mismatch that a
design-preservation gate must reject before accepting a metric. The current
batch recorded the tool's exit and raw counts, but that row is not a usable
core measurement.

Only PicoRV32's flat config names a clock port. NEORV32 used its separate
reviewed 25 MHz constraint; the other 28 first-pass jobs were unconstrained
resource probes. PipyV's place-and-route exceeded the 60-second limit;
NEORV32's nextpnr crashed with the same `stoi` exception as corrected ReonV.
Perf intentionally preserves synthesis utilization when placement fails, so
these two first-pass rows remain synthesis-only even though the outer command
exited zero.

The base Verilog/SystemVerilog sweep launcher is
`python scripts/run_real_core_fpga_corpus.py ROOT --start 1 --stop 30`.
It hashes the frozen config and patch bytes, prepares private source trees,
uses published Discover FPGA selections where available, runs Perf in a
separate directory per core, and retains failures. The VHDL conversion and
follow-up commands are recorded separately in the compressed receipt. The
two manually prepared large dependency trees must exist at
`ROOT/Cores-VeeR-EL2` and `ROOT/cva6`.

## Workflow corrections after the attribution review

The FPGA flow now rejects an empty selected mapped top before placement. A
fresh Pequeno-Risco-5 run returned `design_not_preserved` with
`empty_mapped_top: Core`; its mapped top had zero cells and no placement report
was emitted. The receipt is at
`/home/gabcro/.cache/processorci-perf/corpus30-fix-20261219/runs/09-Pequeno-Risco-5/result.json`
(SHA-256 `b854174c9085ce08c1f5a86b57da1e37de0596f5b50300d5320a1b6582e728f8`).
The flow also deletes the previous mapped JSON before synthesis, so an old
nonempty netlist cannot validate a new empty run.
The two active PicoRV32 FPGA profile manifests now pin the reviewed flow
engine bytes; historical execution receipts were not rewritten.

The exploratory corpus launcher now converts the exact ordered ReonV VHDL
selection in its three GHDL libraries and resolves `clk2x=0` through
RV-Bench's pinned parameter catalog. Its fresh converted Verilog SHA-256 is
`4a656dc3b93269a77c455f79de3dda3a6d1caafd76207670af5411a9d4a5e272`;
the selected mapped `leon3x` has 2,438 cells. The receipt is at
`/home/gabcro/.cache/processorci-perf/corpus30-reon-fix-20261219/runs/23-ReonV/result.json`
(SHA-256 `1ac90bc53f1d48c923dee526fb12bcaab90b29e5f1c09632208eb938a18aca25`).
Nextpnr still terminates with `std::invalid_argument: stoi`, so the launcher
now records this run as `synthesis_only`; it makes no placed timing claim.
Other VHDL corpus entries still require their separately reviewed conversion
paths. The first-pass receipts remain unchanged.

## ReonV placement and MCP repair follow-up

The ReonV nextpnr failure was isolated to optional post-placement JSON export:
the same mapped input completed with `--report` alone, producing a valid
19,105-byte report, while `--write` left a zero-byte JSON and threw `stoi`
after placement and timing. Perf now offers `--omit-pnr-json` for metrics jobs;
the corpus runner selects it only for ReonV. The default command and the
existing selected PicoRV32 profiles still write the post-placement JSON.

The fresh ReonV run at
`/home/gabcro/.cache/processorci-perf/corpus30-reon-placement-final-20261219/runs/23-ReonV/result.json`
(receipt SHA-256 `b83e06c5baea0b6c7ca6bd03ec0bd0784c4be599edcf28f5e6efd3509ca5785d`)
exited zero with status `placed`. Its report SHA-256 is
`d672490e1a5c4981fb05b2b9d536d1dde07c0bdd34b95f876aeb043eaf46b7c4`;
it records 1,498 placed TRELLIS_COMB, 579 TRELLIS_FF and 2 DP16KD cells.
The report has `clk2` and `gclk2` timing entries, each against nextpnr's
12 MHz unconstrained default. Neither is a reviewed source-backed target
clock, so this is an exploratory placement result, not qualified timing or
hardware evidence. The optional post-placement JSON remains absent.

I exercised the actual FastMCP facade on the separate selected PicoRV32
diagnostic target. The failed job
`4701810c55e6c1259596dae3547d9e64fdfe4706ba8ad2de9f515151d953be25`
reached synthesis and produced `partial_synthesis`; MCP classified the
deliberately invalid nextpnr option as `backend_option_rejected` and proposed
one reviewed target change. A pinned review receipt (SHA-256
`77d2b123b860ed2f2ca281c9860a9756ecdf3d448e2e9c4993e77a9b78e0d279`)
verified the source digest and all other argv tokens stayed equal. MCP admitted
a new disposable replay job
`aed377be598a17926461c9cc0dddeb79b2e995e89f96ca953c598da015e516db`;
its admission receipt SHA-256 is
`42c25f55a80333d0a45349521c4caab6dc6bfcd69d45d9e6922bb6bd8962b752`.
The replay succeeded with `measured_ooc`. Raw MCP state and results are under
`/home/gabcro/.cache/processorci-perf/mcp-repair-final-20261219/`. This validates
the selected failure, proposal, review and replay path; ReonV itself needed no
repair proposal after placement succeeded.

## ReonV JSON export and source-backed timing

The optional `--write` crash came from VHDL record-field labels in the mapped
top ports, such as `ahbi[hgrant]`. The selected flow now offers
`--normalize-record-ports`, which copies the mapped JSON, escapes only those
symbolic port labels, and records the original and derived hashes plus the
exact name map. The default flow is unchanged. The final ReonV run renamed
104 ports; the corpus runner reversed that map and verified the *entire*
original mapped JSON document, including its cell connections. Nextpnr then
placed the core and exported a parseable 5,486,749-byte post-PNR JSON
(SHA-256 `f40ea767c2ac4e16480d1eaeaf6962c04e392c077f87d935a3037caf14475e54`).

The selected `leon3x.vhd` is pinned at SHA-256
`92a2733214d6d9a7891809ffc443ce748dcd0021d5017f240c0c17fbc277f987`.
The reference `leon3-terasic-de2-115` top (SHA-256
`d9be5ed324a70e2f78bc4412a39621b5f8ee324c943c47992bb858b9a41eff9b`)
feeds its 50 MHz input through the clock generator to `clkm` and connects
`clk`, `gclk2`, `gfclk2`, and `clk2` to that net when `clk2x=0`. Its pinned
configuration (SHA-256
`f633c5f6ce628903d48d12182147371ba98b57d19bbff78337ea94d7860e37fc`)
sets clock multiplier and divider to 5/5. The selected bare-core job applies
50 MHz constraints to both active clock ports, `gclk2` and `clk2` (LPF SHA-256
`37de8bbeb13be7f0635a45285186bcbf0c473bfc0889684ae4c9e78e54f4270f`).
The pinned nextpnr report (SHA-256
`26533b1fbac8077b984606c8547941b5738eea6d4922cde9c24c55c6b803c4b3`)
reports 101.947 MHz and 171.233 MHz respectively, so both meet the selected
target. The typed result retains both values and uses the slower 101.947 MHz
as the out-of-context limit; its receipt is at
`/home/gabcro/.cache/processorci-perf/corpus30-reon-json-clock-qualified-verified-20261219/runs/23-ReonV/result.json`
(SHA-256 `0c8860c1a34ecfc176b087444ec52f199e922171e64366ccac19f7cbe1ecc50b`).
This is source-backed, out-of-context timing for a bare core. The reference
board ties the ports, but the selected core job leaves them as separate
inputs; no Colorlight clock connection, I/O path coverage, bitstream, or
physical hardware timing is qualified.

## Continued corpus qualification

The original 30-row CSV and compressed receipts remain immutable. The
following fresh, isolated runs address only rows whose prior results left a
specific workflow question; the other original receipts were not rerun.

| Selected row | Follow-up result | Receipt SHA-256 |
| --- | --- | --- |
| `21 neorv32` | The reviewed 20-source VHDL-08 GHDL/Yosys conversion produced the same converted Verilog SHA as the earlier selected job. With record-field port normalization, nextpnr placed and exported a parseable post-PNR JSON. Reversing the name map restored the complete mapped document. The source-bound `clk_i` report measured 109.721 MHz against the selected 25 MHz LPF; this is bare-core, out-of-context timing. | `579f1392b677666a0d42bf1585a57ea8e243c2585cd043e7f47e406a94ecc1fa` |
| `12 PipyV` | A bounded retry raised nextpnr's limit from 60 to 180 seconds and the outer wall limit to 240 seconds. It placed in 88.474 seconds total and exported post-PNR JSON. The reported 50.528 MHz is against nextpnr's 12 MHz default because this selected source set has no reviewed clock constraint, so timing is exploratory. | `534e85c9c7699b6788807afd454e0418aa8fc25473ac202cfec930f2944fba3e` |
| `01 picorv32` | A fresh default-command control placed in 4.426 seconds without record-port normalization. Its utilization CSV SHA matches the original first-pass CSV exactly. | `41847c40d351caaa17269fde41123557d9fa670f01835de1eb1a7a027c981a82` |

Raw projects and logs are under
`/home/gabcro/.cache/processorci-perf/corpus30-neorv32-qualification-final-20261219/`,
`/home/gabcro/.cache/processorci-perf/corpus30-pipyv-placement-20261219/`,
and `/home/gabcro/.cache/processorci-perf/corpus30-pico-control-20261219/`.
The selected ReonV follow-up is recorded above. The corpus runner now accepts
explicit positive `--nextpnr-timeout` and `--wall-timeout` overrides while
retaining its 60-second nextpnr default. It also replays the pinned NEORV32
conversion and applies record-port normalization only to the two reviewed
VHDL metrics routes.

With the accepted follow-ups, 17 of the 30 selected jobs have a placement
report. One of those is Pequeno-Risco-5's original zero-cell result, now
explicitly rejected by the design-preservation gate, leaving **16 nonempty
placed-core reports**. The remaining selected outcomes are five
inferred-latch failures, two SystemVerilog/frontend parse failures, NF5's
loop-unroll limit, VeeR-EL2's unqualified top-interface profile, three bounded
timeouts (e603_hbird, RV32IC-CPU, CVA6), and NOEL-V's VHDL conversion index
error. These are distinct from the record-port JSON issue. A placement report
alone does not establish a source-backed clock target for the other cores;
no 30-core timing leaderboard or hardware qualification follows from this
corpus.

## Workflow-gap correction and failure attribution

The pinned PipyV `src/riscv_top.v` (SHA-256
`efcd120548eea98714c9c42dbc7df8f349156acc59e429dde289f805282222bc`)
connects its `EXCLK` directly to the selected CPU's `clk_in`; its pinned
`src/Basys-3-Master.xdc` (SHA-256
`ab68b68cda8f85dc6708e746a4714960bc1b933f23d3ab36ee67cf25a14925bd`)
specifies a 10 ns clock. A new bare-core ECP5 run used a source-bound 100 MHz
reference target, with the longer bounded placement budget. Nextpnr completed
placement and reported 50.528 MHz. The first typed normalization correctly
exposed a Perf parser defect: the CSV's 197.91% **Fmax target ratio** was
mistakenly rejected by the 100% **resource utilization** limit. The parser
now permits ratios above 100% only for Fmax. Pure replay of the pinned raw
reports and a fresh end-to-end run both return `placed` with
`timing_objective=failed`, rather than discarding the measured failure. The
final receipt is at
`/home/gabcro/.cache/processorci-perf/corpus30-pipyv-clock100-final-20261219/runs/12-PipyV/result.json`
(SHA-256 `fb3c2d1f135e8f4d97062a9e8e40c86ce94a801a8da46c271f2938de3e218b85`).
The Basys3 clock is reference evidence for the selected CPU port; the ECP5
bare-core run does not qualify that board or its I/O paths.

The corpus runner now has a read-only `--classify-existing` mode. It reads
the 30 original receipts and raw logs without rewriting them, identifies the
stage and owner of each observed boundary, and keeps a placed report distinct
from an outer process that merely exited zero. Its saved 30-row output is at
`/home/gabcro/.cache/processorci-perf/corpus30-prepared/classification-20261219.json`
(SHA-256 `75f0cac5ec4646bbdf9d48b761ba3c2e5e36ec356feabf22a393a5cf2aeda6f9`).
The archived rows classify as 13 placed, five latch rejections, three
execution timeouts, two frontend incompatibilities, and one each of empty
mapping, incomplete placement, frontend unroll limit, unavailable
implementation, VHDL conversion index error, unresolved converted module,
and unbound top interface. The newer follow-ups supersede the original
PipyV, NEORV32, and ReonV outcomes; they do not erase them.

RV12 and Ibex failed the original native Yosys and Slang reads; that corpus
run did not execute Synlig. Their later pinned Synlig placements are recorded
above. VeeR-EL2's selected bare top has an unbound interface;
the source-backed `--allow-toplevel-iface-ports` candidate passed parsing
but reached a very large ABC9 mapping problem without a complete result.
Neither is evidence that the core RTL is wrong. The five inferred-latch
cases, NF5's oversized reset loop, NOEL-V's indexed VHDL function, and the
remaining longer syntheses need separate source/target review. Perf keeps these
as finite repair or support decisions instead of silently changing RTL,
frontend, latch policy, memory implementation, or target capacity.

An extended, bounded e603 run resolved one of those timeouts without changing
the source list. Yosys completed synthesis, then nextpnr rejected the mapped
design because the ECP5 45k target has no `TRELLIS_COMB` sites left. The
report counts 135,158 used against 43,848 available (308%); the run took
287.698 seconds and ended `synthesis_only`, with no timing claim. The saved
receipt is
`/home/gabcro/.cache/processorci-perf/corpus30-e603-extended-20261219/runs/05-e603_hbird/result.json`
(SHA-256 `6c3b3d95c201fb0ce08f23a7296e9f8b5f1497190c111f694101dc5ff61cf2e4`).
The failure classifier calls this `target_capacity_exceeded`, owned by the
target profile, rather than a synthesis, source-list, or parser failure. A
larger FPGA target or an approved smaller e603 implementation is needed for
placement; changing the timeout cannot make this mapped design fit. The
production metrics service now also recognizes nextpnr's `Unable to place`
diagnostic after successful synthesis, so its existing failure API returns
`no_fit` at the attempted place stage instead of a false `none` result.

A bounded RV32IC retry likewise kept the pinned source set. It reached
`RTL/Memory/Memory.v`, whose 4,096 byte array uses variable-index reads and
writes. Yosys reported that it was replacing the memory with registers;
its process grew to about 17 GiB RSS before a safe operator stop at 82.624
seconds. The new receipt is
`/home/gabcro/.cache/processorci-perf/corpus30-rv32ic-extended-20261219/runs/15-RV32IC-CPU/result.json`
(SHA-256 `f1759e75b2267210429ed7301acfdef01b551b407979ed7326c3876fc46e4913`).
It records exit code -15 and no mapped or placed result. The classifier
labels this `execution_interrupted`; the source log and memory usage explain
why it was stopped. A source-backed synthesizable memory profile or an
approved memory rewrite is needed before a meaningful FPGA implementation
claim. This run does not show a missing file or a Perf parser defect.

# Phase 0A selected baseline: PicoRV32 and Ibex

This source-only checkpoint extends the [202-config inventory](release_inventory.md)
for P0A-01. It pins two selected source checkouts and traces the preparation
recipe and historical execution records. Its baseline disposition uses the
frozen check's explicit allowance to mark unavailable historical final inputs
as unavailable; it does not qualify any neutral ASIC, FPGA metrics or FPGA
hardware final job.

## Pinned inputs and preparation rule

The selected RV-Bench release manifest is
`bc479527debe00bee704f16a86b2ae739114adad:config/release-selection-v1.3.json`
(SHA-256 `b6687a8ccd9358d067b5706ca547430fa0d2a8113e37276fd48066a5938b998e`).
Its `config/cores_lock.csv` has SHA-256
`8a35818288b463d8633235542008fc43e4a3bbfc9bf21446455ad651023fed2b`
and pins PicoRV32 to `87c89acc18994c8cf9a2311e871818e87d304568`
and Ibex to `19592a1fc7ba7e85427906cd4d86b8356b91a45d`.
The two current local source checkouts are at those exact commits. PicoRV32
is clean; Ibex has an untracked `obj_dir/`, outside the selected 58 RTL paths.
No selected tracked source file is modified.

At the pinned RV-Bench commit, the synthesis tools' `needs_prepared_source`
setting and the Runner's call to `materialise(..., needs_prepared_source=True)`
require a private source copy. The materializer copies or reflinks the pinned
clone, optionally applies a declared patch, runs a declared `pre_script`, and
records a stamp and prepared-tree hashes. Neither selected legacy config
declares `patch`, `pre_script` or `source_files`; both have no config-driven
generated RTL output. Their default selected parameters are absent
(PicoRV32) or `{}` (Ibex), with no stage defines in these flat configs.
This says nothing about synthesis-generated scripts, filelists or derived
artifacts in a later job.

| Pinned RV-Bench code at `bc479527` | SHA-256 |
| --- | --- |
| `src/rv_bench/core/materialize.py` | `63b0376ee9a4341b79e478b47068b573f12f45d786a5f13131ae8f0989d07244` |
| `src/rv_bench/core/runner.py` | `8df22b950143ca5d978503a35c03b365b956bb8e4223677009a380293be6088a` |
| `src/rv_bench/builtin_tools/synth_asic.py` | `619b77a4c41be209d8e758e881bf100ae4d1c57b2c8fad4a28fa00a167ff462d` |
| `src/rv_bench/builtin_tools/synth_fpga.py` | `7f020dbfcb173727d57b2b359726d29af6e36dbc4dbc2790dcaa66aff74f8237` |

The local `work/<key>/.rvbench-materialised.json` stamps say `generated=false`
and `strategy=reflink`, but their config hashes (`fe204913...` for PicoRV32,
`49725ed4...` for Ibex) differ from the selected release config hashes below.
They are **not** fresh preparation receipts for the selected config bytes.
An executed current job must rematerialize or independently verify its
prepared source tree and stamp.

## Selected source bytes and neutral bases

| Selection | Legacy config SHA-256 | Source files and exact byte pin | Neutral base |
| --- | --- | --- | --- |
| PicoRV32 `picorv32` | `5d1ebde8a445dccafb619c42a8c10780b9bbcf96d79c13728da13091216d50d1` | One selected `picorv32.v`, SHA-256 `0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`; top `picorv32`; no include directories | No published PicoRV32 neutral config in Discover's `published/core-config` tree |
| Ibex `ibex` | `4bd90ca5fcb2b824fa41ce89616d113f8dcf261daa4e0c873edca06c55b12216` | 58 ordered SV files, all present and tracked; top `ibex_top`; five include directories. Ordered path/hash manifest digest `6c6ee7458046effd4754719d51b1558233c9235dd2514d8ea8032bfb5533da5e` | Discover v1 lint base SHA-256 `f960d51aa931b71fde06da1459edf01fd789fc7560040fff73f0b86de5d2f752`; v1.1 Wrapper-qualified base SHA-256 `abf1559d35ea892f6723ffc17fb4e58df56b5cc8f2e5e32674503d0281254a85` |

The ordered Ibex manifest digest is SHA-256 of compact, sorted-key JSON
encoding the config-order list of `{"path": <relative path>, "sha256":
<file byte digest>}` objects. Its first source is
`vendor/lowrisc_ip/ip/prim/rtl/prim_secded_pkg.sv` (SHA-256
`bcbd03333a30e7a1cb01195d1c40c7d0e736f91d9f73c2347ef5b0bd9dc3c82b`);
its last is `rtl/ibex_top.sv` (SHA-256
`4ac2430fa4467bf9be66afc90465240c216f36d0158ec6d0f7064bb36d9a200e`).
The pinned Ibex source commit and this algorithm reproduce every member
hash. Both published Ibex neutral bases have the same 58 core files in the
legacy order. The v1 lint base has the same five include directories; the
v1.1 Wrapper base adds `.` and a `wrapper_validation` stage. Neither has
an `asic`, `fpga_metrics` or `fpga_hardware` stage. The Wrapper stage's
`PIPELINED_WISHBONE` define is not an asserted Perf synthesis define.

## Archived executed legacy boundary

The local `results.zip` archive has SHA-256
`665f635d3e0b72bee985cfb7159a842bb02c61e65f1866b5f1915e990c8695a3`.
The [PicoRV32 compile-path baseline](compile-path-baseline.md) already
attributes its three selected executed ASIC, metrics and hardware jobs.
All three carry source commit `87c89acc...`, and the archived prepared-source
map's selected `picorv32.v` hash matches the current selected byte hash.
The ASIC job's generated `rtl.f` is absent from the archive.

Ibex has the following executed archived jobs. Paths are below
`results/ibex/`; each row's hash pins the exact `run.json` member. Each
`job.log` retains the executed Perf command, but all listed run records say
`provenance_complete=false` and name an older config digest
`c41f918411aec98eba042981b41d64135849edeee3e8e8d8a250b056f7731cdf`.
The archived prepared-source map matches all 58 current selected source-file
hashes; that alone cannot repair the changed config and external-input gaps.

| Archived job directory | Outcome | `run.json` SHA-256 | Final core RTL boundary visible in `job.log` |
| --- | --- | --- | --- |
| `synth-asic/backend=openroad/technology=asap7/` | Failed, rc 3 | `07fd6e1c47c01ebf70670a84e65a322a543caab05cfb8c71148c01ed7be9e815` | `--top ibex_top --filelist <scratch>/rtl.f`; filelist bytes absent |
| `synth-fpga/backend=vivado/technology=digilent_nexys4_ddr/variant=metrics/` | Reported passed | `8f637f0b8bb0396caa693a3fd40e5a1e89278f4d6080d286a164ad41b914355a` | `--top ibex_top --no-bitstream --files` then 58 ordered core paths, matching current config order |
| `synth-fpga/backend=vivado/technology=digilent_nexys4_ddr/variant=hardware/` | Reported passed | `95c6bf4dfba962e6725f06f4a983322f5278f8d19fe444a32f5727da66193177` | `--top fpga_top --files` then the same 58 core paths and 15 Wrapper/Controller assets |
| `synth-fpga/backend=yosys/technology=colorlight_i9/variant=metrics/` | Reported passed | `6043abc6e9db63b704b08063cb4e491eb6e951860bd6657ff8c0741a2d45195e` | `--top ibex_top --no-bitstream --files` then the same 58 core paths |
| `synth-fpga/backend=yosys/technology=colorlight_i9/variant=hardware/` | Failed, rc 1 | `6ba9a7a0f6ac05223d4baaaf8d616f85d3c5e0051837497a8f4528f98816cc82` | `--top fpga_top --files` then the same 58 core paths and 15 external assets |

The archive also has a failed Vivado `opensdrlab_kintex7` Ibex metrics
record; it is not a substitute for the selected successful metrics path.
The `job.log` file paths above are attributable to the archive, but the
archived jobs' provenance deviations include incomplete checkout/edition,
source lock and toolchain evidence. The current checkout's config SHA differs
from the archived SHA even though selected source bytes match. The archived
ASIC generated filelist and final ORFS script bytes are not saved, and the
hardware Wrapper/Controller inputs need separate hash and binding review.

## P0A-01 disposition

This checkpoint provides source checkout revisions, two exact config-byte
pins, one selected PicoRV32 source hash, the ordered Ibex source-hash digest,
neutral-base identities and the preparation rule. The selected archived
PicoRV32 ASIC, FPGA metrics and FPGA hardware commands were executed; their
observed final inputs and argv are preserved in the
[attributed excerpt](artifacts/picorv32_legacy_excerpt.json). The ASIC
generated `rtl.f` bytes and external tool/PDK inputs are explicitly
**unavailable**, rather than reconstructed from a dry run. Neither selected
config generates core RTL during preparation; frontend and target choices are
recorded with each archived command. This satisfies P0A-01's **baseline
capture** wording, which permits an unavailable final input. The archived
jobs are not complete provenance or neutral final-job equality evidence;
P0C-03 and P0D-01 separately require current stage receipts. No synthesis,
elaboration or hardware run was performed for this document.

# PicoRV32 ASIC final-job construction boundary

The selected PicoRV32 ASIC job uses one prepared RTL file, top `picorv32`,
asap7, and the Slang frontend. The selected config has no include directories,
declared stage defines, top parameter overrides, or `synth_slang_args`. The
config SHA-256 is
`5d1ebde8a445dccafb619c42a8c10780b9bbcf96d79c13728da13091216d50d1`;
the prepared source SHA-256 is
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
Perf's selected sources were hashed as follows:

| Input | SHA-256 |
| --- | --- |
| `main.py` | `ff532451f7619e7d057f94518c38b5a1c7e4dc2ca0e7111dc98ec69b5126e73e` |
| `core/asic.py` | `cd0c7d32aa1153faae10c36871ba7d3e5b256251f6f76e365f7b8ea4c257a8a1` |
| `templates/openroad.j2` | `8892e4c607506f723b85fa502177055f8119888d7108560d581eca5b160d0574` |
| `constraints/openroad.sdc` | `c25840482bfc930ffd4dba7be3b3b0a531e892679471a705b296f843fb84f634` |

One isolated invocation of the current Perf CLI used the same one-line
[`rtl.f`](artifacts/picorv32_asic_rtl.f) as the
[Slang graph probe](picorv32-asic-slang-frontend.md):

```text
cd /tmp/perf-p0-asic-final-job
/usr/bin/time -v -o time.txt timeout 30 python \
  /tmp/perf-p0-asic-followup/main.py \
  --flow asic --technology asap7 --top picorv32 --reports \
  --report-path /tmp/perf-p0-asic-final-job/reports \
  --filelist /tmp/perf-p0-asic-final-job/rtl.f
```

It generated the saved [`openroad.mk`](artifacts/picorv32_asic_final_attempt.openroad.mk)
with `DESIGN_NAME=picorv32`, `PLATFORM=asap7`,
`VERILOG_FILES_FILE=/tmp/perf-p0-asic-final-job/rtl.f`,
`SYNTH_HDL_FRONTEND=slang`, and `SYNTH_SLANG_ARGS=-F $(VERILOG_FILES_FILE)`.
It then exited **1 before invoking `make`, Slang, or OpenROAD** because
`OPENROAD_INSTALL_PATH` defaults to `/eda/asic/OpenROAD-flow-scripts/`, which
does not exist on this host; RV-Bench's expected
`toolchain/openroad-flow-scripts` is absent as well. The attempt took 0.13 s
and peaked at 26,552 KiB RSS. The [stdout](artifacts/picorv32_asic_final_attempt.stdout),
[stderr](artifacts/picorv32_asic_final_attempt.stderr), and
[GNU Time](artifacts/picorv32_asic_final_attempt.time) records are retained.
This is a concrete failure receipt, not a successful final ASIC job or
historical-versus-neutral equality claim. The generated makefile embeds
temporary paths and is saved as the exact attempt, not as a portable job.

The [bounded Yosys Slang probe](picorv32-asic-slang-frontend.md) establishes
only a frontend source graph. Its 68 inferred latches are consistent with
source-level retention when two-bit `mem_wordsize` is 3: the case at
`picorv32.v:401` covers only 0, 1, and 2 and has no default. The native
`read_verilog; proc` probe instead marks the switch `full_case` and reports
no latch for those outputs. The selected config provides no Slang option to
alter this treatment. Source assignments seen on the decoded memory paths
write 0, 1, or 2, but formal unreachability of 3 has not been established.
This is an unresolved frontend design-preservation difference, not proof that
either mapped ASIC implementation is correct. The lack of ORFS and the PDK
prevents a final source/asset receipt, mapping, timing, or resource check.

| Saved attempt artifact | SHA-256 |
| --- | --- |
| Generated `openroad.mk` | `58ba7f28c17ed5fed707b09dc9d078174acbe743d99f6afd172a883f233a35e5` |
| Stdout | `b5f61313a392e078c8ed8c50640abc856a530b824ef01c4338384fae9eeaa115` |
| Stderr | `47d39988407f6a92dd8f1586f6dd09b1509cec0d25933b1d60cbe6acf5cb02dc` |
| GNU Time | `4373e9b5132cfe60ee4eb966063eee0bba21ce7ffa932882bf158229ffb85bfc` |

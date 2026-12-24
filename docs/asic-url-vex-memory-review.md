# URL VexRiscv ASIC memory boundary

The saved URL-only VexRiscv ASAP7 job `731a1062707860334ebb2ab0a5a59577e6bb51d7bbf232b42bef501a1bddc3a4` failed during ORFS synthesis. Its generated `VexRiscv.v` is SHA-256 `23a5b77354176ac1a0e55cb2062304566a8bcf617c07d48f6fb4d209ed5a21b5` at upstream `baf7dc82f855eddaf5b0a20a6802c526f127e38a`; the Discover stage config is SHA-256 `e8e0e3fb8d4987a27853dd688710e1b45c3b7877893b95b4fa494645b3af2067`. The saved stdout is SHA-256 `b7036a43687ed5ac43f1ca206dfe85f7174a619e0db8a0d749c00fc91bc24390`.

ORFS reported eight inferred arrays: one 1024 × 32 instruction cache, four 1024 × 8 data cache arrays, two 128 × 22 tag arrays, and one optimized zero-bit register array. The largest is 32,768 bits and the nonzero total is 71,168 bits. The observed stop is `SYNTH_MEMORY_MAX_BITS=4096`; the log contains no unbound macro or missing LEF/Liberty diagnostic. The reviewed candidate cap is 131,072 bits, consistent with Perf's earlier source-pinned Vex synthesis profile, but bound independently to this newer generated source. This cap permits synthesis to attempt mapping. It does not prove an SRAM implementation, area, timing, power, routing, or functional correctness. No FakeRAM replacement is justified by this failure alone.

The profile in `profiles/asic/vexriscv_url_memory_review.json` retains the failed job, config, source and stdout pins. Generate a new catalog without changing the old one:

```sh
python -m scripts.prepare_vex_asic_memory_candidate \
  --failed-job /tmp/processorci-url-vex-integration3/state/perf-jobs/731a1062707860334ebb2ab0a5a59577e6bb51d7bbf232b42bef501a1bddc3a4 \
  --catalog /tmp/processorci-url-vex-integration3/state/host-perf/7dd68e2eb80d46b4802272c1a133f301/asic-asap7-orfs-catalog.json \
  --output /tmp/perf-vex-asap7-i3/candidate-catalog.json
```

The candidate keeps the neutral job and target profile unchanged, inserts Docker `--env SYNTH_MEMORY_MAX_BITS=131072`, and adds the reviewed memory profile digest `7b79f08ced9625df0bebb1b285f880f651d35434eb4e231e135359f3b8432f92`. The original failed receipt is immutable. The candidate needs a separate executable replay and operator selection before a public URL run may use the raised cap. Perf's diagnosis now ignores the Python launcher exception's requested stage list and classifies the actual ORFS memory error.

The generated candidate catalog in the local evidence root is SHA-256 `e19bd6c760cd20976f6e32b28791e0923c632782ae1a5845991c2d8ad5f6be16`. Reclassification of the original job selects stdout line 310 and `memory_size_limit`, with the raw stdout hash above.

## Bounded verification

The focused repair and memory-profile suites passed 21 tests. The candidate generator accepted the pinned saved job and rejected a changed Docker argv. Perf's planner produced a distinct candidate job ID `b9ba135044ff52de09ee1a309900490789c8444748006a738a2b88d8677b7321`, retaining the old neutral digest `98832f9555f03ac95048e61fe0897739815c0b748ae327f37869d947dce6201f` and target digest `67b069668fa7ab2f15491bfc9a52a4eeadbde86be9d2450cc90285d9a41503d8`.

A single isolated synthesis-only replay in `/tmp/perf-vex-asap7-i3/synth-replay` passed. It used the exact saved `openroad.mk` and `rtl.f` bytes in a fresh root, the same source checkout and ORFS image `sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`, one Make worker and the reviewed environment variable. The exact inner command was:

```sh
timeout 1740 make -j1 --file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile DESIGN_CONFIG=openroad.mk synth
```

Docker bound the fresh root at `/work`, the Perf worktree at `/perf` read-only, and the pinned Vex source at `/source` read-only. It set `HOME=/work/home`, `XDG_CACHE_HOME=/work/cache`, `NUM_CORES=1`, `CLK_PORT=clk`, and `SYNTH_MEMORY_MAX_BITS=131072`, with the saved image and a 28 GiB container memory cap. At launch the host had 14 GiB MemAvailable and 15 GiB free scratch space. The replay exited zero after 1:45.14 wall time; ORFS reported 1,491,592 KiB peak Yosys memory and 1,211,512 KiB peak OpenROAD synthesis database memory. Scratch occupied 257 MiB. The mapped hierarchy contains 421,303 cells and `synth_check.txt` reports zero structural problems. The raw stdout SHA-256 is `48feaf506b89f3938a15d4a4c5953fb9c2978763ccd6bb98719eb262d19a147f`; the check and stat report SHA-256 values are `cac4aeb2db71c465b4386ee27b4bc17fc32f2aaaf503c0ef7ff48b399a6eccde` and `c786d70e996fd62a49ff9450388084e85d6faea5ca6de969e20fd28f7d61969a`.

The fresh root's copied `rtl.f` and `openroad.mk` have SHA-256 values `a090c5356997ce009e5574c8588c5fcb899df034256d2a8ff4e6f751a100b3b2` and `2d0d1592af6bd0d2e7b688cf242b8505af15d2f7102be5017395c6fbf5c7defe`; the generated `1_synth.odb` is SHA-256 `67abf5db2c9704c0e3151579c5612b41e91426b61b808cddfaca28a28d8fb4ca`.

The synthesis-only result does not qualify a physical ASIC job. The public host must select a reviewed candidate catalog and run its own final job before physical metrics can be accepted. The original dynamic URL plan had no `memory_profile_digest`, so Perf's formal `asic-replay` path for a pre-catalogued memory change does not apply to that old plan; the generated catalog is a new pinned selection.

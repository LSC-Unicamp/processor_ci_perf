# P2D selected macro job: private execution plan

The `riscv_fpga` area-only ASIC job now has a source-only Phase 1 plan. This checkpoint does **not** record a new synthesis run or close P2D-02.

## Selected inputs and transformation

- Published Discover neutral config: `riscv_fpga.json`, SHA-256 `02e71d4b2c460b7208ae87ef3f0eba963819ef39648b41881a91225ba04df98d`.
- Prepared source root: `/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/source`, upstream commit `def2d90ed133fc0c052478dcbe6663295cdf8c21`. Its nine ordered ASIC source hashes are in `profiles/asic/riscv_fpga_macro_area_inputs.json`.
- The private `rtl.f` keeps seven original source paths in their neutral order. It substitutes a staged reviewed RAM wrapper for `src/ram.v` and a staged reviewed clocked Mandelbrot candidate for `src/mandelbrot.v`. The candidate must be exactly the one-token `state = STATE_LAST;` to `state <= STATE_LAST;` change from the original pinned file. The reviewed patch is separately staged and hash checked.
- The selected FakeRAM LEF and Liberty, ROM, SDC, old Make template, manifest, runner and source inventory are hash-pinned staged inputs. The generated `openroad.mk` replaces exactly the reviewed source root, private `rtl.f`, LEF, Liberty and SDC paths. The staged ROM is at the same relative `rom.txt` path used by the reviewed job; the inventory remains in private scratch for later result verification.
- The target is `riscv-fpga-asap7-area`, `raw_clk` at the pinned 10 ps SDC period. Mixed FakeRAM and standard-cell units and the scratch macro shape limit this target to **area estimation only**; timing, power, equivalence and memory correctness remain unsupported.

The manifest, runner and target profile are pinned by `core/phase2_macro_plan.py`. Its fixed catalog record has `asic_inspection_kind=selected_macro_area`; `inspect_selected_macro_plan(record, plan, state_root)` rebuilds the exact neutral inputs and Phase 1 plan before returning a supported, area-only admission with the matching plan digest. The runner's preflight checks its copied input bytes, original source revision/hashes, reviewed one-token candidate and exact generated paths before touching Docker. It rejects preexisting `rtl.f` or `openroad.mk` symlinks even when their targets contain matching bytes. The planned Docker command retains the saved successful job's default container user, exact image ID, two CPUs, 16 GiB container cap, `-j1`, `CLK_PORT=raw_clk`, `RVB_MEM_MACROS=1`, and `check-yosys check-openroad synth`. An in-container GNU `timeout` sends TERM after 540 seconds and KILL ten seconds later, leaving a bounded teardown margin before Phase 1's 600-second watchdog. Phase 1 separately bounds the process to one worker and 20 GiB. The earlier saved run used the container default user; forcing a host UID:GID would change an unverified ORFS permission condition.

## Verification and remaining boundary

`python -m pytest -q tests/test_phase2_macro_plan.py` passed two source-only tests: selected neutral resolve/plan/private render, and fail-closed candidate mutation. No Docker, HDL compile, or synthesis ran. The first plan attempt rejected `/usr/bin/python3` because it is a symlink; the final plan pins the real `/usr/bin/python3.14` executable.

The parent service still needs to expose this exact catalog through shared CLI/MCP plan/start/status/result verbs. A fresh private run and independent result review are required for P2D-02. The previous saved macro area result remains separate historical evidence and cannot be presented as a result of this new plan.

The subsequent [shared-service checkpoint](phase2d-asic-service-checkpoint.md)
records the separate private run, independent receipt review and P2D-02
disposition. The source-only limits above describe this earlier plan checkpoint.

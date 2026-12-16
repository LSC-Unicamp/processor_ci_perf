# PicoRV32 neutral hardware frontend projection

The [unpublished PicoRV32 effective-job candidate](artifacts/picorv32_unpublished_stage_receipts.json)
retains core top `picorv32` and one core RTL file. The
[versioned Colorlight i9 profile](../../profiles/fpga_hardware/picorv32_colorlight_i9_v1.json)
selects the separate hardware integration top `fpga_top`, fifteen ordered
Wrapper/Controller/shared assets, a board constraint, and the generated
header. `core.hardware_target.project_yosys_hardware` validates a pinned
profile digest, the effective-job identity, and every listed file's bytes
before returning a Yosys frontend script. It accepts no source, top or asset
replacement from the request. The profile does not alter the neutral core
document or `effective_job.top`.

For this selected run, the profile file has SHA-256
`c1cb50a7543e182ae6d31bfb8d9aa1a246af338e78f009256d88582d488154f8`
and canonical profile digest
`983decb2597e93b329696a4d90e8e942c54b71b5ccbbc3ea8fb4d1d7680f34f4`.
The [projection receipt](artifacts/picorv32_neutral_hardware_frontend_projection.json)
records its checked ordered paths/hashes, constraint, generator and header,
the unchanged core top, integration top and exact
[Yosys script](artifacts/picorv32_neutral_hardware_frontend.ys). The sixteen
ordered RTL hashes and integration top match the prior
[executed hardware manifest](artifacts/picorv32_hardware_pcpi_inputs.json).

## Executed frontend check

The header was expanded from the pinned compressed fixture into private
`/tmp/perf-p0-hw-target/processor_ci_defines.vh`. Before launch, the host had
12,728,308 KiB available memory and 4,442,792 KiB free in `/tmp`. The one
bounded run used Yosys `0.69+274`:

```text
/usr/bin/time -v -o docs/phase0/artifacts/picorv32_neutral_hardware_frontend.time \
  timeout 120 /home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin/yosys \
  -Q -l docs/phase0/artifacts/picorv32_neutral_hardware_frontend.log \
  -s docs/phase0/artifacts/picorv32_neutral_hardware_frontend.ys
```

The command exited **0** in 0.20 seconds with 38,020 KiB peak RSS. The
[compressed raw log](artifacts/picorv32_neutral_hardware_frontend.log.gz)
shows `fpga_top`, **zero** `check -assert` problems, **zero** warnings, 2,469
hierarchy cells and four memories totaling 33,920 bits. The full checked
projection was recomputed after the run and matched the saved receipt. Two
focused pure target-profile tests and the directly implicated source-receipt
tests passed (4 total); syntax and diff checks passed.

This is one **current neutral hardware frontend** execution. It establishes
source/order/top/outcome agreement with the earlier current Yosys frontend
run. Scratch-dependent include/log paths differ, so the literal argv differs.
The constraint was byte-pinned but not consumed by this frontend-only script.
No nextpnr placement, timing, bitstream or behavioral check ran. It is not an
archived legacy equality result: the historical job has incomplete provenance
and predates the Controller/Wrapper corrections. P0C-03 and the other Phase 0
checks remain open under the frozen wording.

| Artifact | SHA-256 |
| --- | --- |
| Projection receipt | `e9564a88885585b2647cb37c05b226fd234418c20e5cbe722bda428e57cd8cc3` |
| Yosys script | `f09b51e0073ac71e5cfb4ae99d615a59676b03a65551cdcb19fe79d1bb41d247` |
| Compressed raw log | `65098bf0a9225e4f815ec2e72d72ab6418002edbdf107f6f324eb5e3c6a600c6` |
| GNU Time | `76f56e906da76e83e2394ab69dea8da359098499c4d8b511c3da72fe18940b1c` |
| Empty stderr | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

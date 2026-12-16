# NOEL-V VHDL-2008 probe: invalid selection

The frozen Phase 0 representative matrix includes NOEL-V for its 108 VHDL
files and three per-file libraries (`grlib`, `techmap`, `gaisler`). The selected
flat config has SHA-256
`69221156a25d9e99ed9a0dde77d561cee344f16330918a991348203854f503b8`.
The prepared stamp matches that config, source revision
`46010c63148aa63d45051a8ed76abc0ff2af3e90`, and patch SHA-256
`d092466b8cb4860b3f928affe98f8cd344ddeab9fa52b902cdd9282b33b098e1`.
All 108 selected paths exist; the [attempt receipt](artifacts/noelv_vhdl08_probe.json)
pins their bytes and records each launched argv.

One GHDL 6.0.0 attempt was started with `--std=08 -fsynopsys`, each file's
authored work library, and three library search paths. It stopped at input
8 (`lib/grlib/stdlib/stdio.vhd`) with `HRead` and `HWrite` redeclaration
errors. No top elaboration ran. The [raw log](artifacts/noelv_vhdl08_probe.log),
[script](artifacts/noelv_vhdl08_probe.py), and
[GNU Time record](artifacts/noelv_vhdl08_probe.time) are retained. It took
0.18 seconds and peaked at 18,484 KiB RSS.

This was **not a valid selected-stage test**: the config explicitly sets
`language_version=93c`, and the archived executed ASIC and FPGA conversion
commands use `ghdl --std=93c --work=gaisler -Wno-hide`. The `--std=08`
run therefore does not establish a NOEL-V RTL defect. The archive's
FPGA metrics conversion also stopped at `riscv_disas.vhd` as an empty design
file; that is a separate historical boundary and not a result of this run.

The resource preflight recorded 11,544,776 KiB `MemAvailable`, below the
team's 12 GiB launch threshold, and 4,440,516 KiB free in `/tmp`. The
preflight command exited 3, but a following shell command still launched the
probe. This control error is recorded and the corrected follow-up uses a
fail-closed preflight inside the same launch script. No Phase 0 check is
marked complete from this invalid attempt.

| Artifact | SHA-256 |
| --- | --- |
| Attempt receipt | `9c9479b3224744f5e5917d70f33b8f88c71696568a50b6a048f31fdbc52d6ddc` |
| Raw log | `99855692bdf270e5ea3c21d77f8705e3fa018c71c16ec47f1e7a4dcf24395c52` |
| Script | `ede7c4a2b72b398931768c18b1792e14a74d9d3bd4f6e860812e8aaaaa8765df` |
| GNU Time | `a244277a721b315cb87cdb3438033707c71febdc040a8b5427d2522bf0f9f035` |

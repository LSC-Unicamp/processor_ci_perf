# PicoRV32 ASIC core frontend and design-preservation probe

This is a bounded check of the selected **ASIC core source graph** for Phase 0B-01
and 0C-02. The selected PicoRV32 config names one prepared Verilog source and
top `picorv32`, with no include directories, library mappings, stage defines,
or parameter overrides. Its source checkout is
`87c89acc18994c8cf9a2311e871818e87d304568`; the prepared file matches the
checkout byte for byte and has SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
The [one-line filelist](artifacts/picorv32_asic_rtl.f) pins the selected input.

OpenROAD-flow-scripts and the asap7 PDK are absent on this host. The bundled
Yosys `0.69+274` has the Slang plugin used by the declared ASIC frontend, so
one local `read_slang` elaboration was run. This is **not** the final ORFS
command or an ASIC synthesis result. The exact
[script](artifacts/picorv32_asic_slang.ys) and invocation were:

```text
/usr/bin/time -v -o docs/phase0/artifacts/picorv32_asic_slang.time \
  timeout 120 /home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin/yosys \
  -Q -m slang -l docs/phase0/artifacts/picorv32_asic_slang.log \
  -s docs/phase0/artifacts/picorv32_asic_slang.ys
```

The selected source graph resolved to exactly one elaborated module,
`picorv32`, with no blackbox module. `hierarchy -check` and `check -assert`
passed with zero problems and no warnings. The top's `clk` input is bit 2 in
the [saved word-level netlist](artifacts/picorv32_asic_slang_netlist.json.gz),
and every one of its 151 `$dff` cells has `CLK` connected to bit 2. The
32-by-32 `cpuregs` memory is retained (1,024 bits), along with 1,543 cells.
The [machine summary](artifacts/picorv32_asic_slang_summary.json) records
those counts and cell types. Exit status was 0; elapsed time was 0.10 seconds
and peak process RSS was 39,064 KiB.

**Preservation flag:** Slang inferred 68 `$dlatch` cells, all attributed to
`picorv32.v:401`. `mem_wordsize` is two bits, but that `always @*` case assigns
the 32-bit `mem_la_wdata`, 4-bit `mem_la_wstrb`, and 32-bit `mem_rdata_word`
only for values 0, 1, and 2. On value 3, ordinary RTL semantics retain their
prior values. The `full_case` attribute declares an intended unreachable
case; the source assignments inspected in the fetch and decoded memory paths
write 0, 1, or 2, but no proof of unreachability was made. The earlier Yosys
`read_verilog; proc` probe explicitly marked that switch `full_case`, reported
no latch for these signals, and retained 1,599 process-level cells. The
68-cell difference is therefore consistent with the frontends handling this
source attribute differently, rather than evidence of a missing source file
or a known tool defect. The latches need review under the actual ORFS frontend
and selected parameters before ASIC design preservation or resource
plausibility can pass. The selected default parameters, including
`ENABLE_PCPI=0`, have not been changed to suppress this result. No source
delta is proposed from this probe alone.

The [compressed full log](artifacts/picorv32_asic_slang.log.gz),
[netlist](artifacts/picorv32_asic_slang_netlist.json.gz),
[GNU Time record](artifacts/picorv32_asic_slang.time), and
[empty stderr](artifacts/picorv32_asic_slang.stderr) are retained. This closes
neither P0B-01 nor P0C-02: the final ORFS `rtl.f`, preprocessing behavior,
PDK, and target stage execution remain unavailable; the other representative
source graphs and the FPGA metrics stage still require qualification.

| Artifact | SHA-256 |
| --- | --- |
| Filelist | `c11bc3ead04aeea6e54b3beed07e98493a556cb901038c1acb30fa347ca59b5a` |
| Yosys script | `fae2e7b755bcd5b1990320439454da6ac71b4460761c0ef9235ddb049c8daa4b` |
| Machine summary | `486e9db13076e64ab4d994055dfbfcb924903991c53a68bbe22adc401a870dc2` |
| Compressed log | `92eb36100faea8b297312268fd24efcee6b53ec063de4ffcab41ebcd8574f255` |
| Compressed netlist | `5da90295fd32ce4c5c44269d6f5f36e0b6bd4ba46c96d15f666202dfa8831b42` |
| GNU Time | `3ac271d1e635bdb8bf140dc235b2f7f8f4e145913ebd48eeef5edd0ca5170f1d` |
| Stderr | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |

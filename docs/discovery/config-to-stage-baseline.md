# Discover config to stage baseline

`python -m scripts.probe_config_stage_baselines CONFIG DISCOVER_REPORT SOURCE_ROOT PROFILE OUTPUT`
loads one neutral Discover config. `DISCOVER_REPORT` may be a saved successful
Discover lint report with the exact effective simulation inputs. Use `-` when
such a report is unavailable; Perf then runs a bounded Verilator lint replay
from the config's own files, top, includes and defines. Replay currently
rejects custom lint flags and selected parameters. The report route requires
the effective simulation source order, top, include directories, explicit
defines, selected parameters and source revision to agree. Both routes pin
source bytes and check the source Git revision. An
untracked build directory may coexist with the selected checkout; tracked
edits, an untracked selected source, or a different HEAD are rejected. A
generated source needs a separate provenance and byte receipt before this
boundary can admit it.

The versioned profile has this form:

```json
{
  "schema_version": "1.0.0",
  "stages": {
    "asic": {"frontend": "yosys", "defines": [], "target": "generic-asic"},
    "fpga_metrics": {"frontend": "yosys", "defines": [], "target": "generic-fpga"}
  }
}
```

`frontend` may be `yosys` (built-in Verilog reader) or `slang` (Yosys Slang
plugin). `target` is a label for this generic baseline; it does not select a
PDK, FPGA device, library view or mapped backend.

Each stage starts with the **same lint-backed simulation file list** and
fixed top. Its neutral stage defines and profile defines are combined in
order. Existing neutral stage file deltas are recorded, but are not applied
to the baseline. The probe runs Yosys hierarchy and structural checks before
generic synthesis, saving exact argv, tool and source hashes, exit status,
log hashes and lossless compressed stdout/stderr. A failed probe is an
ambiguous diagnostic pending classification;
a passing probe is a `no_delta_candidate`, not a qualified stage job. Neither
outcome changes the Discover config. ASIC physical results and FPGA mapped
target results require later checked jobs.
FPGA hardware is explicitly deferred until a qualified Wrapper/Controller
asset set is supplied; the receipt records that deferral.

This first executable boundary accepts Verilog/SystemVerilog through Yosys or
the Yosys Slang plugin. The plugin handles SystemVerilog constructs that the
built-in Yosys reader cannot parse. Selected design parameters and nonempty
stage tool flags are rejected until exact frontend projection is implemented.
Discover GHDL lint ingestion and VHDL or mixed HDL probes are pending. The
probe marks a VHDL or mixed list as unsupported if one reaches this boundary.
It does not establish include
closure, generated-source lineage, selected parameter projections, target
library binding or structural design-preservation claims. Those remain in
the general discovery plan; the frozen Phase 0 checklist is unchanged.

## Pinned PicoRV32 replay

The [saved baseline receipt](../phase0/artifacts/picorv32_config_stage_baseline_receipt.json)
uses Discover's published PicoRV32 config at source revision
`87c89acc18994c8cf9a2311e871818e87d304568`. No matching Discover report
was available, so Perf replayed Verilator lint against the config's exact
`picorv32.v` input and `picorv32` top. ASIC then passed Yosys structural and
generic synthesis probes; FPGA metrics passed the same probes through Yosys
Slang. Both remain `no_delta_candidate` because target mapping and structural
design-preservation review are separate gates.

The archived Ibex profile report is **not** admissible as a matching lint
receipt for its published neutral config. Its successful command defines
`EN_EXCEPT`, `EN_RVZICSR` and `PIPELINED_WISHBONE`, while that config records no
simulation defines. The adapter rejects it with `lint_option_mismatch`.

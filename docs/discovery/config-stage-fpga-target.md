# Bounded ECP5 target replay

The generic candidate result is a frontend check, not a target job. The
replay_fpga_target API adds one explicit ECP5 45K/CABGA381/speed 6 replay for
a proven, one-file FPGA metrics source addition. Its caller supplies the exact
proof, generic qualification, source checkout, new output directory, tools and
a versioned perf-fpga-metrics-target-profile. The target profile pins the
25 MHz clock port and complete LPF, seed, time and memory limits, one worker,
Yosys and nextpnr launchers and executable bytes, and Yosys's internal
abc9_map.v bytes. This route has no public target default.

The runner checks the source revision and file hashes, snapshots selected RTL
and LPF bytes into a private input directory, then invokes one Yosys Slang
synth_ecp5 and one nextpnr ECP5 place/route. It checks the final opened RTL
order, fresh active candidate binding and port widths, mapped top ports,
candidate-origin cells and retained flip-flops. The route report must name
the selected one-bit input clock, contain a finite achieved FMAX at or above
the profile's requested frequency, and retain at least the mapped flip-flops.
Exact argv, compressed raw logs, tool versions, source and target hashes,
mapped JSON, route report and text configuration remain in the output
directory. A changed source, tool or constraint fails closed.

This OSS CAD Suite version emits two tool-internal warnings during the selected
mapping pass. The runner accepts only their exact text and context:

1. The bit lexer warning names the installed Yosys
   share/yosys/abc9_map.v:35, whose bytes are pinned in the target profile.
2. The ABC network-is-combinational warning is followed in the same log
   by an ABC networks-are-equivalent message.

Every other Yosys warning and every nextpnr warning fails the replay. The
classified warnings and their exact text are retained in the receipt. The
focused test adds an unrelated DUT warning to a real log and verifies
rejection.

The one focused real-tool test passed with two ordered RTL inputs, eight
mapped and routed TRELLIS_FF, and an achieved FMAX above the pinned 25 MHz
request. This is a **synthetic** source candidate and a bounded target
execution check. The result stays independent_review=pending and
config_publication=blocked; it is no real-core qualification, functional
equivalence claim, general candidate-class support or board/bitstream
qualification. The frozen checklist and denominator are unchanged.

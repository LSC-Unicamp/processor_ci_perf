# HDL fixture paths

These testbenches have role-based filenames. Their bytes, including the HDL
module names used by the recorded Verilator commands, are unchanged.

| Current fixture | Historical filename | SHA-256 |
| --- | --- | --- |
| `picorv32_reset_tb.sv` | `phase4_picorv32_reset_tb.sv` | `b099e923ae9b2417c4775c1b30fd35453af7981325adf9f9b90c787eca2733e1` |
| `picorv32_reset_pulse_tb.sv` | `phase4_picorv32_reset_pulse_tb.sv` | `e5b505947bd66e470d2b9a4421a175c723f90ab5577f9e27e12c02a52318f073` |
| `picorv32_reset_chain_tb.sv` | `phase4_picorv32_reset_chain_tb.sv` | `9fc42bb096414b66f9db19a8f6fdf05617aeb4b8f82281b55a2082f09eb38899` |
| `picorv32_reset_latched_tb.sv` | `phase4_picorv32_reset_latched_tb.sv` | `b94b70b677ed5f00273ec9a8a599f22b2c0c7907f5011aedfa68ad76f0ce9030` |

The selected historical hardware catalog and raw compile/source logs still
record the former absolute path of the latched fixture. The current inspector
accepts that one exact archived path as an identity alias, reads the renamed
file, and verifies the same pinned digest. It does not admit other path aliases.

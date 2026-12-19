# Selected PicoRV32 split-reset admission

This is a source-only Phase 4A admission of the selected Colorlight i9 reset
contract. It does not change the frozen P4A-02 check or claim a physical board
run. The selected core and 15 external RTL inputs remain pinned by the Phase 0
hardware profile. The fourth exact-source probe used the tracked fixture
`tests/fixtures/phase4_picorv32_reset_latched_tb.sv` (SHA-256
`b94b70b677ed5f00273ec9a8a599f22b2c0c7907f5011aedfa68ad76f0ce9030`).
Its archived compile argv and ordered 17-file list have SHA-256 values
`491022fcf8be077ee9121478b0467244eb149c1f1dd90014c27997d38718cef1`
and `d61877b89f8af248c012d465f69ddae0ed37357668add655801f9c4043a98de7`.
The archived raw run stdout is SHA-256
`d8b7b2b86c1074a5ff51063f7e2838c75f3000d134c1fdc156a6fa3636a75ea1`.
The selected communication source snapshot is SHA-256
`2fb6b98e4cdc8b4de4b6bc7961a329394a3eef44802df9d477f444a51b125156`
from pinned `tools/communication` revision
`ba3f163a9d1c30888f2fa508c44b3cf3b6b234fd`.

The probe decoded one `R`, one `O`, one `C`, observed 21 processor-reset
clock edges, two core requests, and a Controller reset transition when board
`rst` was asserted during a request. It recorded zero processor-reset edges
during that board reset. Its final assertion failed because that fixture
assumed board `rst` must itself assert PicoRV32 reset. The frozen P4A-02 wording
requires verified clock and reset connections but does not require that
specific behavior.

The admitted operational contract is narrower and explicit: board `rst`
resets the Controller and stops its pulsed core clock; it does not directly
reset PicoRV32. The next execution must go through the UART `u` (`0x75`)
command, which enters `RESET_CORE`, asserts Pico reset and supplies core-clock
pulses before execution resumes. The selected serial client sends `0x75` in
`execute_until_stop()`. `R` and board interruption were observed separately;
the complete post-board-reset `u` recovery sequence was **not** executed.
Neither autonomous Pico reset nor transparent recovery of an interrupted
transaction is claimed. Direct `resume_clk` without a new execution reset is
outside the admitted contract.

The catalog and inspector require exact archived fixture, log, source-list,
compile argv, communication source, and selected RTL hashes. A missing item
keeps reset unqualified; changed paths, hashes or selected RTL fail closed.
Focused pure source checks passed without another compiler, simulator, or
board action. Wrapper integration report and new Phase 4 bitstream build
remain separate admission steps.

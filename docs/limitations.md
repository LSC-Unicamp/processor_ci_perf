# Current limits

- The role-based layout does not expand stage or target support. Only jobs
  admitted by their pinned catalog and source receipts have executable claims.
- Source-delta proposals require a same-top compile-input proof. Lint or
  generic synthesis success alone does not qualify an ASIC or FPGA final job.
- Physical FPGA board execution remains unavailable on this host. Saved
  build and measurement evidence does not establish on-board behavior.
- The optional MCP facade requires FastMCP; legacy synthesis and the selected
  CLI remain importable without it.
- The exact e603 synthesis qualification currently fails because Yosys exits
  successfully but leaves an incomplete JSON netlist. Its source and archived
  receipts are unchanged; no fresh qualification is claimed from that failure.

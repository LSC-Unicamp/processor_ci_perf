"""Compatibility entry point for the selected ASIC catalog command."""

if __package__ in (None, ""):
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.asic_catalog import main


if __name__ == "__main__":
    main()

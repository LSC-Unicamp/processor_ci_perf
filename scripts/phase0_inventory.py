"""Compatibility entry point for the release inventory command."""

try:
    from scripts.inventory import main
except ModuleNotFoundError:
    from inventory import main


if __name__ == "__main__":
    main()

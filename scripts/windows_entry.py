"""Console entry point collected by PyInstaller."""

import sys

from filepilot.cli import main

if __name__ == "__main__":
    raise SystemExit(main(["gui"] if len(sys.argv) == 1 else None))

"""CLI entrypoint for running InspectLog as a module (py -m hardwareverify)."""

import multiprocessing
import sys


def main() -> None:
    # Required for PyInstaller frozen executables so child worker processes never spawn a duplicate GUI
    multiprocessing.freeze_support()

    # Safety guard: if any third-party library mistakenly re-executes this binary with helper flags, exit cleanly
    if any(arg in ("--json", "--multiprocessing-fork") for arg in sys.argv[1:]):
        sys.exit(0)

    from hardwareverify.app import run
    sys.exit(run())


if __name__ == "__main__":
    main()

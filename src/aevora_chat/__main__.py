"""Command line entry point."""

from __future__ import annotations

import argparse
import sys

from aevora_chat import APP_NAME, __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="aevora-chat", description=f"{APP_NAME}: unofficial desktop app for WhatsApp Web"
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    parser.add_argument(
        "--minimised",
        "--minimized",
        action="store_true",
        help="start in the tray (used when starting on login)",
    )
    args = parser.parse_args(argv)

    from aevora_chat.gui.app import run_gui

    return run_gui(minimised=args.minimised)


if __name__ == "__main__":
    sys.exit(main())

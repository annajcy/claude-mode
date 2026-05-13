from __future__ import annotations

import argparse
import sys

from claude_mode.commands import build_parser
from claude_mode.commands.mode import command_run


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "run":
        return command_run(argparse.Namespace(claude_args=argv[1:]))
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

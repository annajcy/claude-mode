from __future__ import annotations

import argparse
import sys

from claude_mode.commands import build_parser, build_run_parser
from claude_mode.commands.mode import command_run


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "run":
        run_parser = build_run_parser()
        parsed, rest = run_parser.parse_known_args(argv[1:])
        return command_run(
            argparse.Namespace(
                profile=parsed.profile,
                sub=parsed.sub,
                claude_args=rest,
            )
        )
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

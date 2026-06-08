"""CLI argument parser for a file processing tool.

BUG: Multiple bugs. Fix so validate.py passes.
"""

import sys


def parse_args(argv: list[str]) -> dict:
    """Parse CLI arguments.

    Supported args:
      --input <file>       Input file path (required)
      --output <file>      Output file path (default: "output.txt")
      --format <fmt>       Output format: json|csv|txt (default: "txt")
      --verbose            Enable verbose mode
      --limit <n>          Max rows to process (default: no limit, represented as -1)
      --help               Show help
    """
    args = {
        "input": None,
        "output": "output.txt",
        "format": "txt",
        "verbose": False,
        "limit": -1,
        "help": False,
    }

    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--help":
            args["help"] = True
        elif arg == "--verbose":
            args["verbose"] = True
        elif arg == "--input":
            args["input"] = argv[i + 1]
            i += 1
        elif arg == "--output":
            args["output"] = argv[i + 1]
            i += 1
        elif arg == "--format":
            val = argv[i + 1]
            if val not in ("json", "csv", "txt"):
                raise ValueError(f"Invalid format: {val}")
            args["format"] = val
            i += 1
        elif arg == "--limit":
            args["limit"] = int(argv[i + 1])
            i += 2  # BUG: should be i += 1 (already increment at end of loop)
        else:
            raise ValueError(f"Unknown argument: {arg}")
        i += 1

    return args


def validate_args(args: dict) -> list[str]:
    """Validate parsed args, return list of error messages."""
    errors = []
    if args["help"]:
        return errors  # no validation needed if help requested

    if not args["input"]:
        errors.append("--input is required")

    if args["format"] not in ("json", "csv", "txt"):
        errors.append(f"Invalid format: {args['format']}")

    if args["limit"] != -1 and args["limit"] < 0:  # BUG: should be <= 0
        errors.append("--limit must be positive")

    return errors

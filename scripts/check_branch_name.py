"""Check proposed Python-YTRipper branch names without changing Git refs."""

import argparse
import re
import sys


BRANCH_NAME = re.compile(r"main|(bugfix|task|feature|qa)/((win|lnx)/)?[a-z0-9]+(-[a-z0-9]+)*")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="+", help="Short branch names without refs/heads/")
    invalid = [name for name in parser.parse_args().names if not BRANCH_NAME.fullmatch(name)]
    if invalid:
        for name in invalid:
            print(f"Invalid branch name {name!r}", file=sys.stderr)
        print("See CONTRIBUTING.md for examples and allowed prefixes.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

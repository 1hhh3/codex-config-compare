"""Compare local Codex JSONL logs."""
import argparse

from compare import configure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    configure(modes.add_parser('compare', help=__doc__))
    args = parser.parse_args()
    try:
        args.export(args)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()

"""Command-line entry point for the configuration translator."""

import argparse
import sys
from pathlib import Path

from translator import TranslationError, translate


def main(argv=None):
    """Read a UTF-8 file and write XML or report a diagnostic."""
    parser = argparse.ArgumentParser(
        description="Преобразует конфигурацию варианта 18 в XML."
    )
    parser.add_argument(
        "-i", "--input", required=True, type=Path, help="путь к файлу UTF-8"
    )
    args = parser.parse_args(argv)
    try:
        source = args.input.read_text(encoding="utf-8-sig")
        result = translate(source)
    except (OSError, UnicodeError, TranslationError) as error:
        print(f"{args.input}: {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write((result + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Validate every plant record under data/ against the Plant Name Expression Syntax.

The syntax is defined in SYNTAX.md. Parsing reuses the SyntaxParser in
scripts/batch-load-plants.py so the repository keeps a single Python parser.

Checks, for every record that is not blank and not a comment (first byte '#'):

1. The record parses (see the validation rules in SYNTAX.md).
2. The record is already in canonical form: no stray whitespace around
   delimiters and `:subsp.*` expanded.
3. The record's outer genus matches the genus file it lives in.
4. The record appears only once across the whole data/ tree.

Files must be UTF-8 and live at data/<Family>/<Genus>.txt.

A common name that only repeats the genus (canonicalization rule 8) is
reported as a warning and does not fail the run.

Exit status is 0 when everything is valid and 1 otherwise. When run inside
GitHub Actions, each problem is also emitted as an annotation so it shows up
against the offending line of the pull request diff.
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

SCRIPT_DIR = Path(__file__).resolve().parent
PARSER_SOURCE = SCRIPT_DIR / "batch-load-plants.py"
IGNORED_FILE_NAMES = {".gitkeep"}


def load_parser_module() -> ModuleType:
    """Import batch-load-plants.py, whose file name is not a valid module name."""
    spec = importlib.util.spec_from_file_location("batch_load_plants", PARSER_SOURCE)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load parser from {PARSER_SOURCE}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_parser_module = load_parser_module()
SyntaxParser = _parser_module.SyntaxParser
ParseError = _parser_module.ParseError


@dataclass(frozen=True)
class Problem:
    path: Path
    line: int | None
    message: str
    level: str = "error"


WARNING_PREFIX = "warning: "


def normalize_name(value: str) -> str:
    return " ".join(value.split()).casefold()


def validate_record(record: str, genus_file: str | None = None) -> list[str]:
    """Return the problems with one record; an empty list means it is valid.

    Messages that start with WARNING_PREFIX are advisory only.
    """
    try:
        parsed = SyntaxParser(record).parse()
    except ParseError as error:
        return [f"syntax error: {error}"]

    problems: list[str] = []
    if parsed.canonical != record:
        problems.append(f"not in canonical form; expected {parsed.canonical!r}")
    if parsed.common_name is not None and normalize_name(parsed.common_name) == normalize_name(parsed.genus):
        problems.append(f"{WARNING_PREFIX}common name {{{parsed.common_name}}} repeats the genus and should be omitted")
    if genus_file is not None and parsed.genus != genus_file:
        problems.append(f"genus {parsed.genus!r} does not match genus file {genus_file + '.txt'!r}")
    return problems


def validate_tree(root: Path) -> tuple[int, list[Problem]]:
    data_root = root / "data"
    if not data_root.is_dir():
        raise FileNotFoundError(f"data directory not found: {data_root}")

    problems: list[Problem] = []
    seen: dict[str, tuple[Path, int]] = {}
    record_count = 0

    for path in sorted(data_root.rglob("*"), key=lambda p: p.as_posix()):
        if path.is_dir() or path.name in IGNORED_FILE_NAMES:
            continue
        relative = path.relative_to(root)
        if path.suffix != ".txt" or path.parent.parent != data_root:
            problems.append(Problem(relative, None, "unexpected file; genus files belong at data/<Family>/<Genus>.txt"))
            continue

        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as error:
            problems.append(Problem(relative, None, f"file is not valid UTF-8: {error}"))
            continue

        genus_file = path.stem
        for line_number, record in enumerate(text.splitlines(), start=1):
            if not record.strip() or record.startswith("#"):
                continue
            record_count += 1

            for message in validate_record(record, genus_file):
                if message.startswith(WARNING_PREFIX):
                    problems.append(Problem(relative, line_number, message[len(WARNING_PREFIX):], "warning"))
                else:
                    problems.append(Problem(relative, line_number, message))

            key = record.strip()
            previous = seen.get(key)
            if previous is not None:
                problems.append(
                    Problem(relative, line_number, f"duplicate record; first seen at {previous[0]}:{previous[1]}")
                )
            else:
                seen[key] = (relative, line_number)

    return record_count, problems


def escape_annotation(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def report(problems: list[Problem], annotate: bool) -> None:
    for problem in problems:
        location = f"{problem.path}:{problem.line}" if problem.line else str(problem.path)
        print(f"{location}: {problem.level}: {problem.message}")
        if annotate:
            props = f"file={escape_annotation(str(problem.path))}"
            if problem.line:
                props += f",line={problem.line}"
            print(f"::{problem.level} {props}::{escape_annotation(problem.message)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        type=Path,
        default=SCRIPT_DIR.parent,
        help="Repository root that contains the data/ directory.",
    )
    args = parser.parse_args()

    record_count, problems = validate_tree(args.root)
    report(problems, annotate=os.environ.get("GITHUB_ACTIONS") == "true")

    errors = sum(1 for problem in problems if problem.level == "error")
    warnings = len(problems) - errors
    print(f"\nChecked {record_count} records: {errors} error(s), {warnings} warning(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

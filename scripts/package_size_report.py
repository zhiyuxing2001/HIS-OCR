"""Print a compact package-size audit suitable for GitHub Actions annotations."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _size(path: Path) -> int:
    if path.is_symlink():
        return 0
    if path.is_file():
        return path.stat().st_size
    return sum(_size(child) for child in path.iterdir())


def _mib(size: int) -> str:
    return f"{size / (1024 * 1024):.1f} MiB"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--label", default="package")
    args = parser.parse_args()
    directory = args.directory.resolve()

    entries = sorted(
        ((child.name, _size(child)) for child in directory.iterdir()),
        key=lambda item: item[1],
        reverse=True,
    )
    files = [path for path in directory.rglob("*") if path.is_file()]
    total = sum(path.stat().st_size for path in files)
    top_level = "; ".join(f"{name}={_mib(size)}" for name, size in entries[:16])
    largest = "; ".join(
        f"{path.relative_to(directory)}={_mib(path.stat().st_size)}"
        for path in sorted(files, key=lambda item: item.stat().st_size, reverse=True)[
            :12
        ]
    )
    print(f"{args.label}: {_mib(total)}, {len(files)} files")
    print(f"top-level: {top_level}")
    print(f"largest files: {largest}")
    print(
        f"::notice title=Package size ({args.label})::{_mib(total)}, {len(files)} files"
    )
    print(f"::notice title=Package top-level ({args.label})::{top_level}")
    print(f"::notice title=Package largest files ({args.label})::{largest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

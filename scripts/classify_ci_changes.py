"""Decide whether an exact commit range changes only documentation Markdown."""

import re
import subprocess
import sys
from pathlib import Path


def docs_only(base: str, head: str, *, cwd: Path | None = None) -> bool:
    # Missing refs (manual dispatch, initial push) and unknown history run full CI.
    if not all(re.fullmatch(r"[0-9a-f]{40}", ref) for ref in (base, head)):
        return False

    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", "-z", "--no-renames", base, head, "--"],
            cwd=cwd,
            check=False,
            capture_output=True,
        )
    except OSError:
        return False

    if result.returncode != 0:
        return False

    # NUL-delimited paths preserve unusual filenames; disabling rename detection
    # ensures that moving code into docs still registers the deleted code path.
    paths = result.stdout.split(b"\0")[:-1]
    return bool(paths) and all(
        path.startswith(b"docs/") and path.endswith(b".md") for path in paths
    )


if __name__ == "__main__":
    print("true" if docs_only(*sys.argv[1:]) else "false")

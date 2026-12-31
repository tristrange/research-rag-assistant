"""Offline inventory for a stopped synthetic schedule. Never resume inference."""

import json
import sys
from pathlib import Path

from scripts import frozen_preflight as frozen
from scripts.split_ablation import Schedule, audit, plan


def inventory(root: Path) -> dict[str, list[str]]:
    raw, schedule = plan()
    prefix: Schedule = []
    verified: list[str] = []
    blocked: list[str] = []
    pending: list[str] = []
    for inputs, initial, order in schedule:
        completed = ""
        for arm in order:
            key = f"{inputs.matrix_ordinal}-{arm}"
            if not any(root.glob(f"{key}.*")):
                pending.append(key)
                continue
            if blocked or pending:
                raise ValueError("unexpected record after stop")
            result = root / f"{key}.json"
            record = root / f"{key}.provenance.json"
            if (
                not result.is_file()
                or not record.is_file()
                or frozen.compare(inputs, 1, record.read_bytes(), result.read_bytes())
            ):
                blocked.append(key)
                continue
            completed += arm
            verified.append(key)
        if completed:
            prefix.append((inputs, initial, completed))
    # Same plan bytes and checks as the complete audit. A bad binding still raises.
    audit(root, raw, prefix)
    return {"verified": verified, "blocked": blocked, "pending": pending}


if __name__ == "__main__":
    report = inventory(Path(sys.argv[1]))
    print(json.dumps(report))
    if report["blocked"] or report["pending"]:
        raise SystemExit(1)

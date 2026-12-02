#!/usr/bin/env python3
"""One-shot verification: static analysis + dynamic unittest suite."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd: list[str]) -> int:
    print(f"+ {' '.join(cmd)}")
    completed = subprocess.run(cmd, cwd=ROOT)
    print(f"exit={completed.returncode}")
    return completed.returncode


def main() -> int:
    evidence = ROOT / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    log_path = evidence / "checks.txt"

    lines = [
        f"SmartRoute Phase 2 checks @ {stamp}",
        f"python={sys.version.replace(chr(10), ' ')}",
        "",
    ]

    commands = [
        [sys.executable, "scripts/static_check.py"],
        [
            sys.executable,
            "-m",
            "unittest",
            "-v",
            "tests.test_pipeline",
            "tests.test_app",
            "tests.test_faq_cases",
        ],
    ]

    overall = 0
    for cmd in commands:
        print(f"+ {' '.join(cmd)}")
        completed = subprocess.run(
            cmd,
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        output = (completed.stdout or "") + (completed.stderr or "")
        print(output, end="" if output.endswith("\n") else "\n")
        print(f"exit={completed.returncode}")
        lines.append(f"$ {' '.join(cmd)}")
        lines.append(output.rstrip())
        lines.append(f"exit={completed.returncode}")
        lines.append("")
        if completed.returncode != 0:
            overall = completed.returncode

    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {log_path}")
    return overall


if __name__ == "__main__":
    raise SystemExit(main())

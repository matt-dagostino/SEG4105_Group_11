#!/usr/bin/env python3
"""
Monte Carlo schedule model for the Phase 2 activity network.

Samples independent triangular durations (seed 4105, 10_000 trials).
Integration activity F waits for C, D and E (max predecessor finish).
Nearest-rank percentiles are reported for activity I's finish.
"""

from __future__ import annotations

import argparse
import random
import sys
from dataclasses import dataclass
from pathlib import Path

# Optimistic / most likely / pessimistic elapsed weeks from Phase 2 report.
ACTIVITIES: dict[str, tuple[float, float, float]] = {
    "A": (0.8, 1.0, 1.5),
    "B": (1.5, 2.0, 2.7),
    "C": (3.0, 4.0, 5.5),
    "D": (2.5, 4.0, 6.0),
    "E": (2.0, 3.0, 4.5),
    "F": (1.5, 2.0, 3.5),
    "G": (0.75, 1.0, 1.75),
    "H": (0.75, 1.0, 2.0),
    "I": (0.5, 1.0, 1.75),
}

PREDECESSORS: dict[str, tuple[str, ...]] = {
    "A": (),
    "B": ("A",),
    "C": ("B",),
    "D": ("B",),
    "E": ("B",),
    "F": ("C", "D", "E"),
    "G": ("F",),
    "H": ("G",),
    "I": ("H",),
}

ORDER = ("A", "B", "C", "D", "E", "F", "G", "H", "I")
DEFAULT_SEED = 4105
DEFAULT_TRIALS = 10_000
DEADLINE_WEEKS = 12.0


@dataclass(frozen=True)
class SimulationResult:
    finishes: list[float]
    p_by_deadline: float
    p50: float
    p80: float
    p90: float


def sample_duration(rng: random.Random, bounds: tuple[float, float, float]) -> float:
    optimistic, most_likely, pessimistic = bounds
    return rng.triangular(optimistic, pessimistic, most_likely)


def trial_finish(rng: random.Random) -> float:
    finish: dict[str, float] = {}
    for activity in ORDER:
        duration = sample_duration(rng, ACTIVITIES[activity])
        preds = PREDECESSORS[activity]
        start = max((finish[p] for p in preds), default=0.0)
        finish[activity] = start + duration
    return finish["I"]


def nearest_rank(sorted_values: list[float], percentile: float) -> float:
    """Nearest-rank percentile with rank = ceil(p/100 * N), 1-indexed."""
    n = len(sorted_values)
    if n == 0:
        raise ValueError("empty sample")
    rank = int((percentile / 100.0) * n)
    if (percentile / 100.0) * n > rank:
        rank += 1
    rank = min(max(rank, 1), n)
    return sorted_values[rank - 1]


def run_simulation(seed: int = DEFAULT_SEED, trials: int = DEFAULT_TRIALS) -> SimulationResult:
    rng = random.Random(seed)
    finishes = [trial_finish(rng) for _ in range(trials)]
    finishes.sort()
    within = sum(1 for value in finishes if value <= DEADLINE_WEEKS)
    return SimulationResult(
        finishes=finishes,
        p_by_deadline=100.0 * within / trials,
        p50=nearest_rank(finishes, 50),
        p80=nearest_rank(finishes, 80),
        p90=nearest_rank(finishes, 90),
    )


def format_report(result: SimulationResult, seed: int, trials: int) -> str:
    within = sum(1 for value in result.finishes if value <= DEADLINE_WEEKS)
    lines = [
        "SmartRoute AI — Monte Carlo schedule simulation",
        f"seed={seed} trials={trials}",
        "",
        "Network: A→B→(C|D|E)→F→G→H→I",
        "Parallel core activities C (classifier), D (FAQ) and E (qualification)",
        "gate integration F; F starts at max(finish_C, finish_D, finish_E).",
        "Finish date = finish of activity I (fixes and handoff).",
        "",
        "Duration inputs (optimistic / most likely / pessimistic weeks):",
    ]
    for activity in ORDER:
        o, m, p = ACTIVITIES[activity]
        lines.append(f"  {activity}: {o} / {m} / {p}")
    lines.extend(
        [
            "",
            f"P(finish <= {DEADLINE_WEEKS:.0f} weeks): {result.p_by_deadline:.2f}% "
            f"({within} of {trials})",
            f"Median (P50): {result.p50:.2f} weeks",
            f"P80: {result.p80:.2f} weeks",
            f"P90: {result.p90:.2f} weeks",
            "",
            "Interpretation: percentiles are planning dates under these triangular",
            "assumptions only. They do not estimate historical team velocity.",
            "Phase 2 published reference (for comparison): By W12 3.25%,",
            "P50 13.52, P80 14.26, P90 14.65 weeks.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="SmartRoute schedule Monte Carlo")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument(
        "--out",
        default="",
        help="Optional output path (default: evidence/simulation.txt)",
    )
    args = parser.parse_args()

    result = run_simulation(seed=args.seed, trials=args.trials)
    report = format_report(result, seed=args.seed, trials=args.trials)
    print(report, end="")

    out_path = Path(args.out) if args.out else Path("evidence/simulation.txt")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")
    print(f"Wrote {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

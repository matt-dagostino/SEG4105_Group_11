#!/usr/bin/env python3
"""
Phase 2 proposed web-service sequence (unsupported FAQ handoff).

Renders a simple Matplotlib sequence sketch when matplotlib is available;
otherwise prints the interaction list for the report companion.
"""

from __future__ import annotations

from pathlib import Path

STEPS = [
    ("Customer", "SmartRoute", "POST /inquiries {client_message_id, message}"),
    ("SmartRoute", "Customer", "202 case_id, status=pending, status_url"),
    ("SmartRoute", "Helpdesk", "POST /tickets + Idempotency-Key"),
    ("Helpdesk", "SmartRoute", "receipt / remote_id (or lost ack → retry)"),
    ("Customer", "SmartRoute", "GET /cases/{id}"),
    ("SmartRoute", "Customer", "case state + receipt once acknowledged"),
]


def main() -> int:
    out = Path(__file__).resolve().parent / "web_sequence.txt"
    lines = ["Phase 2 unsupported-FAQ handoff sequence", ""]
    for idx, (src, dst, msg) in enumerate(STEPS, start=1):
        lines.append(f"{idx}. {src} → {dst}: {msg}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(out.read_text(encoding="utf-8"), end="")

    try:
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError:
        print("(matplotlib not installed — text sequence written only)")
        return 0

    fig, ax = plt.subplots(figsize=(10, 5))
    actors = ["Customer", "SmartRoute", "Helpdesk"]
    xs = {name: i for i, name in enumerate(actors)}
    for i, name in enumerate(actors):
        ax.plot([i, i], [0, len(STEPS) + 1], color="#888", linewidth=1)
        ax.text(i, len(STEPS) + 1.2, name, ha="center", fontsize=10)
    for idx, (src, dst, msg) in enumerate(STEPS, start=1):
        y = len(STEPS) + 1 - idx
        ax.annotate(
            "",
            xy=(xs[dst], y),
            xytext=(xs[src], y),
            arrowprops=dict(arrowstyle="->", color="#0B7A66"),
        )
        ax.text((xs[src] + xs[dst]) / 2, y + 0.15, msg, ha="center", fontsize=7)
    ax.set_axis_off()
    ax.set_ylim(0, len(STEPS) + 2)
    png = Path(__file__).resolve().parent / "web_sequence.png"
    fig.tight_layout()
    fig.savefig(png, dpi=140)
    print(f"wrote {png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Generate provider-by-case coverage tables and record human grades."""

import argparse
import json
from pathlib import Path

from benchmark.state import Attempt, BenchmarkStore

VALID_SCORES = (
    "caught",          # Identified the real defect or behavior change
    "missed",          # Failed to catch a real defect
    "false_positive",  # Warned about something already handled or incorrect
    "needs_context",   # Correctly stated deployment/runtime info is needed
    "clean_pass",      # Quiet or approving review on a sound change
)

STATUS_LABELS = {
    "completed": "done",
    "quota_exceeded": "quota",
    "error": "error",
    "timeout": "timeout",
    "pending": "pending",
}


def format_coverage_table(attempts: list[Attempt], case_ids: list[str]) -> str:
    """Render a Markdown provider-by-case coverage and score table."""
    by_provider: dict[str, dict[str, Attempt]] = {}
    for attempt in attempts:
        by_provider.setdefault(attempt.provider_id, {})[attempt.case_id] = attempt

    header = "| Provider | " + " | ".join(case_ids) + " | Completed | Quota | Error |"
    sep = "| --- | " + " | ".join("---" for _ in case_ids) + " | --- | --- | --- |"
    lines = [header, sep]

    for provider_id in sorted(by_provider):
        cases = by_provider[provider_id]
        cells: list[str] = []
        completed = quota = errors = 0
        for cid in case_ids:
            attempt = cases.get(cid)
            if attempt is None:
                cells.append("unattempted")
                continue
            if attempt.status == "completed":
                completed += 1
                label = attempt.score or STATUS_LABELS["completed"]
                if attempt.review_url:
                    cells.append(f"[{label}]({attempt.review_url})")
                else:
                    cells.append(label)
            elif attempt.status == "quota_exceeded":
                quota += 1
                cells.append("quota")
            elif attempt.status in ("error", "timeout"):
                errors += 1
                cells.append(attempt.status)
            else:
                cells.append(attempt.status)
        lines.append(
            f"| {provider_id} | " + " | ".join(cells) + f" | {completed} | {quota} | {errors} |"
        )

    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Inspect and score benchmark results.")
    parser.add_argument("--db", default="results/benchmark.db", help="Path to SQLite state database")
    sub = parser.add_subparsers(dest="command", required=True)

    table_cmd = sub.add_parser("table", help="Print Markdown provider-by-case table")
    table_cmd.add_argument("--run-id", help="Optional run ID filter")

    score_cmd = sub.add_parser("score", help="Grade a captured review")
    score_cmd.add_argument("--run-id", default="run-1")
    score_cmd.add_argument("--provider", required=True)
    score_cmd.add_argument("--case", required=True)
    score_cmd.add_argument("--context", default="code_only", choices=("code_only", "with_snapshot"))
    score_cmd.add_argument("--score", required=True, choices=VALID_SCORES)
    score_cmd.add_argument("--notes", required=True)

    show_cmd = sub.add_parser("show", help="Print raw captured comments for a provider/case")
    show_cmd.add_argument("--run-id", default="run-1")
    show_cmd.add_argument("--provider", required=True)
    show_cmd.add_argument("--case", required=True)
    show_cmd.add_argument("--context", default="code_only", choices=("code_only", "with_snapshot"))

    args = parser.parse_args(argv)
    with BenchmarkStore(Path(args.db)) as store:
        if args.command == "table":
            attempts = store.list_attempts(args.run_id)
            case_ids = [f"{i:02d}" for i in range(1, 9)]
            print(format_coverage_table(attempts, case_ids))
        elif args.command == "score":
            store.record_score(
                run_id=args.run_id,
                provider_id=args.provider,
                case_id=args.case,
                context_condition=args.context,
                score=args.score,
                notes=args.notes,
            )
            print(f"Recorded {args.score} for {args.provider} case {args.case} ({args.context})")
        elif args.command == "show":
            attempt = store.get_latest_attempt(args.provider, args.case, args.context, args.run_id)
            if not attempt:
                print("No attempt found.")
                return 1
            print(f"PR: {attempt.pr_url}")
            print(f"Status: {attempt.status} | Score: {attempt.score or 'ungraded'}")
            if attempt.raw_comments_json:
                print(json.dumps(json.loads(attempt.raw_comments_json), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

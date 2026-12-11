"""Resumable benchmark runner for AI code review providers."""

import argparse
import sys
import time
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path

from benchmark.github_client import GitHubClient, GitHubError
from benchmark.providers import Provider, get_provider
from benchmark.state import BenchmarkStore, utc_now


@dataclass(frozen=True)
class CaseSpec:
    """Loaded benchmark case definition."""

    case_id: str
    title: str
    body: str
    evidence: str | None


SUCCESSFUL_CONCLUSIONS = {"success", "neutral"}


def parse_time(value: str) -> datetime:
    """Parse GitHub (Z) and stored (+00:00) ISO timestamps to aware datetimes, second precision."""
    return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(microsecond=0)


def load_cases(cases_dir: Path, selected_cases: list[str] | None = None) -> list[CaseSpec]:
    """Load case directories sorted by ID."""
    specs: list[CaseSpec] = []
    for entry in sorted(cases_dir.iterdir()):
        if not entry.is_dir() or not entry.name.isdigit():
            continue
        if selected_cases and entry.name not in selected_cases:
            continue
        title = (entry / "title.txt").read_text(encoding="utf-8").strip()
        body = (entry / "body.md").read_text(encoding="utf-8").strip()
        evidence_path = entry / "evidence.md"
        evidence = (
            evidence_path.read_text(encoding="utf-8").strip()
            if evidence_path.exists()
            else None
        )
        specs.append(CaseSpec(case_id=entry.name, title=title, body=body, evidence=evidence))
    return specs


def build_pr_body(case: CaseSpec, with_evidence: bool) -> str:
    """Build the PR body, optionally appending the deployment snapshot."""
    if with_evidence and case.evidence:
        return f"{case.body}\n\n---\n\n{case.evidence}"
    return case.body


def filter_provider_comments(provider: Provider, feedback: list[dict]) -> list[dict]:
    """Keep only unique comments/reviews authored by the target provider."""
    seen: set[tuple[str, int]] = set()
    matched: list[dict] = []
    for item in feedback:
        if not provider.matches_author(item.get("author", "")):
            continue
        key = (item.get("kind", ""), int(item.get("id", 0)))
        if key in seen:
            continue
        seen.add(key)
        matched.append(item)
    return matched


def is_quota_message(provider: Provider, comments: list[dict]) -> bool:
    """Return True if the provider responded with a quota or rate-limit notice."""
    combined = "\n".join(c.get("body", "").lower() for c in comments)
    return any(marker in combined for marker in provider.quota_markers)


def run_case(
    *,
    store: BenchmarkStore,
    gh: GitHubClient,
    provider: Provider,
    case: CaseSpec,
    repo: str,
    run_id: str,
    base_branch: str,
    with_evidence: bool,
    timeout_seconds: int,
    poll_interval: int,
    dry_run: bool = False,
    refresh: bool = False,
    settle_seconds: int = 0,
) -> str:
    """Execute or resume a single provider-case observation. Returns terminal status."""
    context_condition = "with_snapshot" if (with_evidence and case.evidence) else "code_only"
    existing = store.get_latest_attempt(provider.id, case.case_id, context_condition, run_id)
    if existing and existing.status == "completed" and not refresh:
        print(f"[skip] {provider.id} case {case.case_id} ({context_condition}) already completed")
        return "completed"

    head_branch = f"pilot/{case.case_id}"
    if dry_run:
        print(
            f"[dry-run] {provider.id} case {case.case_id} -> {repo} "
            f"({base_branch} <- {head_branch}, {context_condition})"
        )
        return "dry_run"

    pr = None
    # Only check runs started for this attempt count. Repeat and --with-evidence
    # runs reuse the same head SHA, whose earlier check runs are still attached.
    not_before = parse_time(utc_now())
    open_pr = gh.find_open_pr(repo, head_branch)
    if open_pr is not None:
        if existing and existing.pr_number == open_pr.number:
            pr = open_pr  # resuming this same attempt
            not_before = parse_time(existing.created_at)
        else:
            # An open PR from another run or context condition: its feedback
            # belongs to that attempt, never to this one.
            store.upsert_attempt(
                run_id=run_id,
                provider_id=provider.id,
                case_id=case.case_id,
                context_condition=context_condition,
                repo=repo,
                status="error",
                # Deliberately no pr_number: storing it would let a retry
                # "resume" the foreign PR. The number stays in the message only.
                error_message=f"{head_branch} already has open PR #{open_pr.number} from another attempt; close it and rerun",
            )
            print(f"[error] {provider.id} case {case.case_id}: stale open PR #{open_pr.number}, close it first")
            return "error"
    if pr is None:
        pr = gh.create_pr(
            repo=repo,
            base_branch=base_branch,
            head_branch=head_branch,
            title=case.title,
            body=build_pr_body(case, with_evidence),
        )
        if provider.trigger_comment:
            gh.post_comment(repo, pr.number, provider.trigger_comment)

    store.upsert_attempt(
        run_id=run_id,
        provider_id=provider.id,
        case_id=case.case_id,
        context_condition=context_condition,
        repo=repo,
        status="pending",
        pr_number=pr.number,
        pr_url=pr.url,
        base_sha=pr.base_sha,
        head_sha=pr.head_sha,
    )

    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        feedback = gh.fetch_pr_feedback(repo, pr.number)
        provider_comments = filter_provider_comments(provider, feedback)
        check_done = False
        completed_check = None
        if provider.check_run_name:
            check_runs = gh.fetch_check_runs(repo, pr.head_sha)
            completed_check = next(
                (
                    cr
                    for cr in check_runs
                    if cr.get("name", "").lower() == provider.check_run_name.lower()
                    and cr.get("status") == "completed"
                    and cr.get("started_at")
                    and parse_time(cr["started_at"]) >= not_before
                ),
                None,
            )
            check_done = completed_check is not None

        if provider_comments and is_quota_message(provider, provider_comments):
            status = "quota_exceeded"
        elif check_done and completed_check.get("conclusion") not in SUCCESSFUL_CONCLUSIONS:
            # failure / cancelled / timed_out / skipped is not a quiet review
            status = "error"
        elif check_done or (not provider.check_run_name and provider_comments):
            status = "completed"
        else:
            status = None

        if status:
            # The check can finish between our two API calls, and comments can
            # land just after it; wait the settle window, then re-read feedback.
            if settle_seconds:
                time.sleep(settle_seconds)
            provider_comments = filter_provider_comments(provider, gh.fetch_pr_feedback(repo, pr.number))
            review_url = (
                (provider_comments[0].get("url") if provider_comments else None)
                or (completed_check.get("url") if completed_check else None)
                or pr.url
            )
            store.upsert_attempt(
                run_id=run_id,
                provider_id=provider.id,
                case_id=case.case_id,
                context_condition=context_condition,
                repo=repo,
                status=status,
                pr_number=pr.number,
                pr_url=pr.url,
                base_sha=pr.base_sha,
                head_sha=pr.head_sha,
                review_url=review_url,
                raw_comments=provider_comments,
                error_message=(f"check run concluded {completed_check.get('conclusion')!r}"
                               if status == "error" and completed_check else None),
            )
            label = " (quiet review)" if not provider_comments else ""
            print(f"[{status}] {provider.id} case {case.case_id}: {len(provider_comments)} item(s){label}")
            return status
        time.sleep(poll_interval)

    store.upsert_attempt(
        run_id=run_id,
        provider_id=provider.id,
        case_id=case.case_id,
        context_condition=context_condition,
        repo=repo,
        status="timeout",
        pr_number=pr.number,
        pr_url=pr.url,
        base_sha=pr.base_sha,
        head_sha=pr.head_sha,
        error_message=f"No response from {provider.id} within {timeout_seconds}s",
    )
    print(f"[timeout] {provider.id} case {case.case_id} ({pr.url})")
    return "timeout"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run AI code reviewers on benchmark cases.")
    parser.add_argument("--provider", required=True, help="Provider ID (proofline, coderabbit, greptile)")
    parser.add_argument("--repo", required=True, help="Isolated GitHub repo (owner/name) for this provider")
    parser.add_argument("--run-id", default="run-1", help="Run identifier (e.g., run-1, repeat-1)")
    parser.add_argument("--base-branch", default="pilot/base", help="Base branch in the isolated repo")
    parser.add_argument("--cases", nargs="*", help="Optional subset of case IDs (e.g., 01 02)")
    parser.add_argument("--with-evidence", action="store_true", help="Include cases/XX/evidence.md when present")
    parser.add_argument("--timeout", type=int, default=300, help="Seconds to wait per PR for a review")
    parser.add_argument("--poll-interval", type=int, default=15, help="Polling interval in seconds")
    parser.add_argument("--db", default="results/benchmark.db", help="Path to SQLite state database")
    parser.add_argument("--dry-run", action="store_true", help="Print actions without calling GitHub")
    parser.add_argument("--settle", type=int, default=60,
                        help="Seconds to keep listening after the provider's check finishes before saving its comments")
    parser.add_argument("--refresh", action="store_true", help="Re-fetch feedback for already completed cases")
    args = parser.parse_args(argv)

    provider = get_provider(args.provider)
    cases_dir = Path(__file__).resolve().parent.parent / "cases"
    cases = load_cases(cases_dir, args.cases)
    if not cases:
        print("No matching cases found.", file=sys.stderr)
        return 1

    gh = GitHubClient()
    with BenchmarkStore(Path(args.db)) as store:
        for case in cases:
            try:
                status = run_case(
                    store=store,
                    gh=gh,
                    provider=provider,
                    case=case,
                    repo=args.repo,
                    run_id=args.run_id,
                    base_branch=args.base_branch,
                    with_evidence=args.with_evidence,
                    timeout_seconds=args.timeout,
                    poll_interval=args.poll_interval,
                    dry_run=args.dry_run,
                    refresh=args.refresh,
                    settle_seconds=args.settle,
                )
            except GitHubError as exc:
                context_condition = "with_snapshot" if (args.with_evidence and case.evidence) else "code_only"
                store.upsert_attempt(
                    run_id=args.run_id,
                    provider_id=provider.id,
                    case_id=case.case_id,
                    context_condition=context_condition,
                    repo=args.repo,
                    status="error",
                    error_message=str(exc),
                )
                print(f"[error] {provider.id} case {case.case_id}: {exc}", file=sys.stderr)
                return 1

            if status == "quota_exceeded":
                print(f"Stopping {provider.id} early due to quota limit.", file=sys.stderr)
                break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

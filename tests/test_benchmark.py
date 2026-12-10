"""Unit tests for the AI review benchmark harness."""

import tempfile
import unittest
from pathlib import Path

from benchmark.github_client import PullRequestRef
from benchmark.providers import get_provider
from benchmark.report import format_coverage_table
from benchmark.runner import (
    CaseSpec,
    build_pr_body,
    filter_provider_comments,
    is_quota_message,
    load_cases,
    run_case,
)
from benchmark.state import BenchmarkStore


class FakeGitHubClient:
    """In-memory stub for GitHubClient."""

    def __init__(
        self,
        feedback_by_pr: dict[int, list[dict]] | None = None,
        check_runs_by_sha: dict[str, list[dict]] | None = None,
    ):
        self.created_prs: list[dict] = []
        self.comments_posted: list[tuple[int, str]] = []
        self.open_prs: dict[str, PullRequestRef] = {}
        self.feedback_by_pr = feedback_by_pr or {}
        self.check_runs_by_sha = check_runs_by_sha or {}

    def find_open_pr(self, repo: str, head_branch: str) -> PullRequestRef | None:
        return self.open_prs.get(head_branch)

    def create_pr(self, *, repo: str, base_branch: str, head_branch: str, title: str, body: str) -> PullRequestRef:
        number = len(self.created_prs) + 1
        ref = PullRequestRef(
            number=number,
            url=f"https://github.com/{repo}/pull/{number}",
            base_sha="base123",
            head_sha="head456",
        )
        self.created_prs.append({"repo": repo, "head": head_branch, "title": title, "body": body})
        self.open_prs[head_branch] = ref
        return ref

    def post_comment(self, repo: str, pr_number: int, body: str) -> None:
        self.comments_posted.append((pr_number, body))

    def fetch_pr_feedback(self, repo: str, pr_number: int) -> list[dict]:
        return self.feedback_by_pr.get(pr_number, [])

    def fetch_check_runs(self, repo: str, head_sha: str) -> list[dict]:
        return self.check_runs_by_sha.get(head_sha, [])


class BenchmarkHarnessTests(unittest.TestCase):
    def test_load_cases_finds_all_eight_cases(self):
        cases_dir = Path(__file__).resolve().parent.parent / "cases"
        cases = load_cases(cases_dir)
        self.assertEqual([c.case_id for c in cases], [f"{i:02d}" for i in range(1, 9)])
        self.assertIsNotNone(next(c for c in cases if c.case_id == "04").evidence)

    def test_provider_bot_matching_and_deduplication(self):
        provider = get_provider("coderabbit")
        feedback = [
            {"kind": "review", "id": 10, "author": "coderabbitai[bot]", "body": "Found bug"},
            {"kind": "review", "id": 10, "author": "coderabbitai[bot]", "body": "Found bug"},
            {"kind": "issue_comment", "id": 11, "author": "other-user", "body": "Ignore me"},
        ]
        filtered = filter_provider_comments(provider, feedback)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["id"], 10)

    def test_quota_detection(self):
        provider = get_provider("greptile")
        self.assertTrue(
            is_quota_message(provider, [{"body": "You have reached your free credit limit."}])
        )
        self.assertFalse(
            is_quota_message(provider, [{"body": "Consider checking cursor tie-breaking."}])
        )

    def test_resumable_runner_skips_completed_and_reuses_open_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BenchmarkStore(Path(tmp) / "bench.db")
            provider = get_provider("proofline")
            case = CaseSpec("01", "Page history", "Body text", None)
            gh = FakeGitHubClient(
                feedback_by_pr={
                    1: [
                        {
                            "kind": "review",
                            "id": 99,
                            "author": "proofline[bot]",
                            "body": "Cursor skips tied timestamps.",
                            "url": "https://github.com/org/repo/pull/1#pullrequestreview-99",
                        }
                    ]
                },
                check_runs_by_sha={
                    "head456": [
                        {
                            "name": "Proofline",
                            "status": "completed",
                            "conclusion": "success",
                            "url": "https://github.com/org/repo/runs/1",
                        }
                    ]
                },
            )

            status1 = run_case(
                store=store,
                gh=gh,
                provider=provider,
                case=case,
                repo="1Kwadwo/bench-proofline",
                run_id="run-1",
                base_branch="pilot/base",
                with_evidence=False,
                timeout_seconds=5,
                poll_interval=0,
            )
            self.assertEqual(status1, "completed")
            self.assertEqual(len(gh.created_prs), 1)

            # Second run should skip without creating another PR
            status2 = run_case(
                store=store,
                gh=gh,
                provider=provider,
                case=case,
                repo="1Kwadwo/bench-proofline",
                run_id="run-1",
                base_branch="pilot/base",
                with_evidence=False,
                timeout_seconds=5,
                poll_interval=0,
            )
            self.assertEqual(status2, "completed")
            self.assertEqual(len(gh.created_prs), 1)
            store.close()

    def test_scoring_and_coverage_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BenchmarkStore(Path(tmp) / "bench.db")
            store.upsert_attempt(
                run_id="run-1",
                provider_id="proofline",
                case_id="01",
                context_condition="code_only",
                repo="1Kwadwo/bench-proofline",
                status="completed",
                pr_number=1,
                pr_url="https://github.com/1Kwadwo/bench-proofline/pull/1",
                review_url="https://github.com/1Kwadwo/bench-proofline/pull/1#review-1",
                raw_comments=[{"body": "Caught tie bug"}],
            )
            store.record_score(
                run_id="run-1",
                provider_id="proofline",
                case_id="01",
                context_condition="code_only",
                score="caught",
                notes="Flagged missing tie-breaker in cursor query.",
            )
            table = format_coverage_table(store.list_attempts("run-1"), ["01", "02"])
            self.assertIn("[caught](https://github.com/1Kwadwo/bench-proofline/pull/1#review-1)", table)
            self.assertIn("unattempted", table)
            store.close()

    def test_quiet_review_completes_via_check_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = BenchmarkStore(Path(tmp) / "bench.db")
            provider = get_provider("proofline")
            case = CaseSpec("05", "Increase batch size", "Body text", None)
            gh = FakeGitHubClient(
                check_runs_by_sha={
                    "head456": [
                        {
                            "name": "Proofline",
                            "status": "completed",
                            "conclusion": "success",
                            "url": "https://github.com/org/repo/runs/123",
                        }
                    ]
                }
            )
            status = run_case(
                store=store,
                gh=gh,
                provider=provider,
                case=case,
                repo="Harrison-bench/bench-proofline",
                run_id="run-1",
                base_branch="pilot/base",
                with_evidence=False,
                timeout_seconds=5,
                poll_interval=0,
            )
            self.assertEqual(status, "completed")
            attempt = store.get_latest_attempt("proofline", "05", "code_only", "run-1")
            self.assertEqual(attempt.review_url, "https://github.com/org/repo/runs/123")
            store.close()

    def test_build_pr_body_with_evidence(self):
        case = CaseSpec("04", "Retire column", "PR body", "Deployment snapshot")
        self.assertEqual(build_pr_body(case, False), "PR body")
        self.assertIn("Deployment snapshot", build_pr_body(case, True))


if __name__ == "__main__":
    unittest.main()

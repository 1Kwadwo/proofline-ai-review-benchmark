"""GitHub CLI wrapper for isolated benchmark repositories."""

import json
import subprocess
from dataclasses import dataclass


class GitHubError(RuntimeError):
    """Raised when a GitHub CLI call fails."""


@dataclass(frozen=True)
class PullRequestRef:
    """Minimal metadata for an opened pull request."""

    number: int
    url: str
    base_sha: str
    head_sha: str


def _run_gh(args: list[str], input_text: str | None = None) -> str:
    proc = subprocess.run(
        ["gh", *args],
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise GitHubError(proc.stderr.strip() or f"gh {' '.join(args)} failed")
    return proc.stdout.strip()


class GitHubClient:
    """Interacts with GitHub PRs and review comments via `gh`."""

    def find_open_pr(self, repo: str, head_branch: str) -> PullRequestRef | None:
        """Return an existing open PR for head_branch, if one exists."""
        raw = _run_gh(
            [
                "pr",
                "list",
                "--repo",
                repo,
                "--head",
                head_branch,
                "--state",
                "open",
                "--json",
                "number,url,baseRefOid,headRefOid",
            ]
        )
        items = json.loads(raw or "[]")
        if not items:
            return None
        first = items[0]
        return PullRequestRef(
            number=first["number"],
            url=first["url"],
            base_sha=first.get("baseRefOid", ""),
            head_sha=first.get("headRefOid", ""),
        )

    def create_pr(
        self,
        *,
        repo: str,
        base_branch: str,
        head_branch: str,
        title: str,
        body: str,
    ) -> PullRequestRef:
        """Create a pull request and return its number, URL, and commit SHAs."""
        url = _run_gh(
            [
                "pr",
                "create",
                "--repo",
                repo,
                "--base",
                base_branch,
                "--head",
                head_branch,
                "--title",
                title,
                "--body",
                body,
            ]
        )
        raw = _run_gh(
            [
                "pr",
                "view",
                url,
                "--repo",
                repo,
                "--json",
                "number,url,baseRefOid,headRefOid",
            ]
        )
        data = json.loads(raw)
        return PullRequestRef(
            number=data["number"],
            url=data["url"],
            base_sha=data.get("baseRefOid", ""),
            head_sha=data.get("headRefOid", ""),
        )

    def post_comment(self, repo: str, pr_number: int, body: str) -> None:
        """Post a comment on a pull request (used for @bot trigger commands)."""
        _run_gh(
            [
                "pr",
                "comment",
                str(pr_number),
                "--repo",
                repo,
                "--body",
                body,
            ]
        )

    def fetch_pr_feedback(self, repo: str, pr_number: int) -> list[dict]:
        """Fetch issue comments, PR reviews, and inline review comments."""
        feedback: list[dict] = []

        issue_comments = json.loads(
            _run_gh(["api", f"repos/{repo}/issues/{pr_number}/comments", "--paginate"]) or "[]"
        )
        for item in issue_comments:
            feedback.append(
                {
                    "kind": "issue_comment",
                    "id": item["id"],
                    "author": item["user"]["login"],
                    "body": item.get("body") or "",
                    "url": item.get("html_url", ""),
                    "created_at": item.get("created_at", ""),
                }
            )

        reviews = json.loads(
            _run_gh(["api", f"repos/{repo}/pulls/{pr_number}/reviews", "--paginate"]) or "[]"
        )
        for item in reviews:
            if not (item.get("body") or "").strip() and item.get("state") == "COMMENTED":
                continue
            feedback.append(
                {
                    "kind": "review",
                    "id": item["id"],
                    "author": item["user"]["login"],
                    "state": item.get("state", ""),
                    "body": item.get("body") or "",
                    "url": item.get("html_url", ""),
                    "created_at": item.get("submitted_at", ""),
                }
            )

        inline_comments = json.loads(
            _run_gh(["api", f"repos/{repo}/pulls/{pr_number}/comments", "--paginate"]) or "[]"
        )
        for item in inline_comments:
            feedback.append(
                {
                    "kind": "inline_comment",
                    "id": item["id"],
                    "author": item["user"]["login"],
                    "path": item.get("path", ""),
                    "line": item.get("line") or item.get("original_line"),
                    "body": item.get("body") or "",
                    "url": item.get("html_url", ""),
                    "created_at": item.get("created_at", ""),
                }
            )

        feedback.sort(key=lambda c: (c.get("created_at") or "", c.get("id") or 0))
        return feedback

    def fetch_check_runs(self, repo: str, head_sha: str) -> list[dict]:
        """Fetch GitHub check-runs for a commit SHA."""
        if not head_sha:
            return []
        raw = _run_gh(["api", f"repos/{repo}/commits/{head_sha}/check-runs"])
        data = json.loads(raw or "{}")
        return [
            {
                "name": cr.get("name", ""),
                "status": cr.get("status", ""),
                "conclusion": cr.get("conclusion", ""),
                "started_at": cr.get("started_at", ""),
                "url": cr.get("html_url", ""),
            }
            for cr in data.get("check_runs", [])
        ]

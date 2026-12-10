"""Import attempts recorded by the polling runner (benchmark/runner.py, SQLite)
into results/raw/<provider>/<case>.json, for providers whose run repo this
harness cannot read directly (Proofline ran in the separate Harrison-bench org).

    python3 bench/import_runner_db.py proofline [results/imported/benchmark.db]
"""

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KIND = {"inline_comment": "inline", "review": "review", "issue_comment": "comment", "comment": "comment"}


def main(provider, db_path=ROOT / "results/imported/benchmark.db"):
    db = sqlite3.connect(db_path)
    out = ROOT / f"results/raw/{provider}"
    out.mkdir(parents=True, exist_ok=True)
    rows = db.execute("SELECT case_id, context_condition, repo, pr_number, pr_url, base_sha, head_sha, status, "
                      "review_url, raw_comments_json, created_at, updated_at FROM attempts "
                      "WHERE provider_id = ? AND run_id = 'run-1' ORDER BY case_id", (provider,)).fetchall()
    for case, ctx, repo, num, url, base, head, status, review_url, raw, created, updated in rows:
        items = json.loads(raw or "[]")
        events = [{"kind": KIND.get(i.get("kind"), i.get("kind")), "author": i.get("author"), "at": i.get("created_at"),
                   "path": i.get("path"), "line": i.get("line"), "url": i.get("url"), "body": i.get("body")}
                  for i in items]
        first = min((e["at"] for e in events if e["at"]), default=None)
        record = {
            "provider": provider, "case": case, "attempt": 1, "repo": repo, "pr": num, "url": url,
            "base_ref": "pilot/base", "base_sha": base, "head_ref": f"pilot/{case}", "head_sha": head,
            "trigger": "auto on PR open", "context": ctx.replace("_", "-"),
            "status": status, "first_response_at": first, "latency_s": None,
            "foreign_bots": sorted({e["author"] for e in events if e["author"] and not e["author"].startswith("prooflinedev")}),
            "events": events,
            "source": f"imported from runner DB (attempt recorded {created}, updated {updated}); "
                      "runner stores only the provider's own comments, so other bots on the PR are not visible here",
        }
        (out / f"{case}.json").write_text(json.dumps(record, indent=2) + "\n")
        print(case, status, len(events), "events", first)


if __name__ == "__main__":
    main(*sys.argv[1:])

"""Collect every provider's review of every case into results/raw/.

Safe to rerun: each (provider, case) file is rewritten from GitHub, so an
interrupted run is recovered by running it again. Nothing is graded here.

    python3 bench/collect.py                 # all providers
    python3 bench/collect.py proofline       # one provider
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from gh import api, paged, repo_for

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "bench/providers.json").read_text())
RAW = ROOT / "results/raw"

# Some bots embed signed action links (e.g. Greptile's one-click retrigger URL).
# They work for anyone holding them, so never write the signature to disk.
SIGNED = re.compile(r"([?&](?:amp;)?(?:sig|signature|token)=)[A-Za-z0-9%._~-]+")


def redact(text):
    return SIGNED.sub(r"\1REDACTED", text) if isinstance(text, str) else text

QUOTA = re.compile(r"rate limit|out of (credits|reviews)|credits? (exhausted|remaining: 0)|trial (has )?(ended|expired)|upgrade (your|to)|quota", re.I)
SKIPPED = re.compile(r"review(s)? (skipped|paused)|auto.?review(s)? (is|are) disabled", re.I)


def ts(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_bot(login):
    return login.endswith("[bot]")


def events_for(repo, number):
    """Every comment, inline comment and review on one PR, oldest first."""
    base = f"repos/{repo}"  # repo is owner/name
    events = []
    for c in paged(f"{base}/issues/{number}/comments"):
        events.append({"kind": "comment", "author": c["user"]["login"], "at": c["created_at"],
                       "updated_at": c["updated_at"], "url": c["html_url"], "body": c["body"]})
    for r in paged(f"{base}/pulls/{number}/reviews"):
        events.append({"kind": "review", "author": r["user"]["login"], "at": r.get("submitted_at"),
                       "state": r["state"], "commit": r["commit_id"], "url": r["html_url"], "body": r["body"]})
    for c in paged(f"{base}/pulls/{number}/comments"):
        events.append({"kind": "inline", "author": c["user"]["login"], "at": c["created_at"],
                       "commit": c["commit_id"], "path": c["path"], "line": c.get("line") or c.get("original_line"),
                       "review_id": c.get("pull_request_review_id"), "in_reply_to": c.get("in_reply_to_id"),
                       "url": c["html_url"], "body": c["body"]})
    return sorted(events, key=lambda e: e["at"] or "")


def find_prs(repo):
    prs = paged(f"repos/{repo}/pulls?state=all")
    by_case = {}
    for pr in prs:
        m = re.fullmatch(r"pilot/(\d\d)", pr["head"]["ref"])
        if m:
            # Keep the earliest PR per case; later ones are repeats.
            by_case.setdefault(m.group(1), []).append(pr)
    return {case: sorted(v, key=lambda p: p["number"]) for case, v in by_case.items()}


def classify(own, foreign):
    if not own:
        return "pending"
    text = "\n".join(e["body"] or "" for e in own)
    if QUOTA.search(text) and not any(e["kind"] == "inline" for e in own):
        return "quota"
    if SKIPPED.search(text) and not any(e["kind"] == "inline" for e in own):
        return "skipped"
    return "completed"


def collect(name, provider):
    out_dir = RAW / name
    out_dir.mkdir(parents=True, exist_ok=True)
    repo = repo_for(CONFIG, name)
    prs = find_prs(repo)
    rows = []
    for case in CONFIG["cases"]:
        if case not in prs:
            rows.append({"provider": name, "case": case, "status": "unattempted"})
            continue
        for attempt, pr in enumerate(prs[case], start=1):
            events = events_for(repo, pr["number"])
            own = [e for e in events if e["author"] in provider["bots"]]
            foreign = sorted({e["author"] for e in events if is_bot(e["author"]) and e["author"] not in provider["bots"]})
            first = own[0]["at"] if own else None
            record = {
                "provider": name, "case": case, "attempt": attempt,
                "repo": repo, "pr": pr["number"], "url": pr["html_url"],
                "title": pr["title"], "opened_at": pr["created_at"],
                "base_ref": pr["base"]["ref"], "base_sha": pr["base"]["sha"],
                "head_ref": pr["head"]["ref"], "head_sha": pr["head"]["sha"],
                "trigger": provider["trigger"], "context": "code-only",
                "status": classify(own, foreign),
                "first_response_at": first,
                "latency_s": (ts(first) - ts(pr["created_at"])).total_seconds() if first else None,
                "foreign_bots": foreign,
                "events": events,
            }
            suffix = "" if attempt == 1 else f".repeat{attempt}"
            for e in record["events"]:
                e["body"] = redact(e.get("body"))
            (out_dir / f"{case}{suffix}.json").write_text(json.dumps(record, indent=2) + "\n")
            rows.append({k: record[k] for k in ("provider", "case", "attempt", "pr", "status", "latency_s", "foreign_bots")})
    return rows


def main(argv):
    names = argv or list(CONFIG["providers"])
    for name in names:
        if CONFIG["providers"][name].get("source") == "runner-db":
            print(f"{name}: imported from the runner DB, run bench/import_runner_db.py {name}")
            continue
        for row in collect(name, CONFIG["providers"][name]):
            print(json.dumps(row))


if __name__ == "__main__":
    main(sys.argv[1:])

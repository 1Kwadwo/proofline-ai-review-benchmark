"""Open one PR per case in a provider's run repository.

PR title/body come from cases/NN/{title.txt,body.md} so every provider sees the
same text. Skips cases that already have an open PR unless --repeat is given
(then the new PR is recorded by collect.py as attempt 2, 3, ...).

    python3 bench/open_prs.py proofline
    python3 bench/open_prs.py greptile --repeat --close-old   # clean rerun
"""

import argparse
import json
import time
from pathlib import Path

from gh import api, paged

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "bench/providers.json").read_text())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("provider")
    p.add_argument("--repeat", action="store_true")
    p.add_argument("--close-old", action="store_true")
    p.add_argument("--draft", action="store_true",
                   help="open as draft; CodeRabbit skips drafts by default, so a stray install cannot post first")
    p.add_argument("--trigger", help="comment to post after opening, e.g. @greptileai")
    p.add_argument("--gap", type=int, default=60, help="seconds between PRs, to stay under rate limits")
    args = p.parse_args()
    repo = f"{CONFIG['owner']}/{CONFIG['providers'][args.provider]['repo']}"
    existing = {pr["head"]["ref"]: pr for pr in paged(f"repos/{repo}/pulls?state=open")}
    for case in CONFIG["cases"]:
        head = f"pilot/{case}"
        if head in existing and not args.repeat:
            print(f"{case}: PR #{existing[head]['number']} already open, skipped")
            continue
        if head in existing and args.close_old:
            api(f"repos/{repo}/pulls/{existing[head]['number']}", "PATCH", {"state": "closed"})
        pr = api(f"repos/{repo}/pulls", "POST", {
            "title": (ROOT / f"cases/{case}/title.txt").read_text().strip(),
            "body": (ROOT / f"cases/{case}/body.md").read_text().strip(),
            "head": head, "base": "pilot/base", **({"draft": "true"} if args.draft else {})})
        if args.trigger:
            api(f"repos/{repo}/issues/{pr['number']}/comments", "POST", {"body": args.trigger})
        print(f"{case}: opened {pr['html_url']}")
        time.sleep(args.gap)


if __name__ == "__main__":
    main()

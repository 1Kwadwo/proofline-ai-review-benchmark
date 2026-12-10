"""Write first-pass review text with providers hidden, for blind grading.

    python3 bench/blind.py            -> results/blind/sheet.md + results/blind/key.json (do not open key until done)
"""

import hashlib
import json
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "results/raw"
OUT = ROOT / "results/blind"
WINDOW = timedelta(minutes=15)
CONFIG = json.loads((ROOT / "bench/providers.json").read_text())

# Keep the text inside <details>: some reviewers put real findings there
# (e.g. "outside diff range" comments). Drop markup, fix prompts and run metadata.
STRIP = [
    r"<!--.*?-->", r"```\s*Treat finding text.*?```", r"(?s)Review info.*", r"<picture>.*?</picture>",
    r"<img[^>]*>", r"</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>", r"(?i)coderabbit\w*", r"(?i)greptile\w*", r"(?i)proofline\w*", r"@\w+",
]


def ts(v):
    return datetime.fromisoformat(v.replace("Z", "+00:00"))


def clean(text):
    text = text or ""
    for pat in STRIP:
        text = re.sub(pat, "[…]", text, flags=re.S)
    text = re.sub(r"(\[…\]\s*)+", "[…] ", text)
    text = re.sub(r"\n\s*\n(\s*\n)+", "\n\n", text)
    return text.strip()


def first_pass(record):
    bots = CONFIG["providers"][record["provider"]]["bots"]
    own = [e for e in record["events"] if e["author"] in bots and e["at"]]
    if not own:
        return []
    start = ts(own[0]["at"])
    return [e for e in own if ts(e["at"]) - start <= WINDOW]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    items = []
    for path in sorted(RAW.glob("*/*.json")):
        rec = json.loads(path.read_text())
        if rec["status"] != "completed":
            continue  # every completed attempt is graded blind, repeats included
        parts = []
        for e in first_pass(rec):
            where = f" `{e['path']}:{e.get('line')}`" if e["kind"] == "inline" else ""
            body = clean(e["body"])
            if body:
                parts.append(f"**{e['kind']}{where}**\n\n{body}")
        attempt = rec.get("attempt", 1)
        tag = "" if attempt == 1 else f"#{attempt}"  # keeps first-attempt ids stable
        blind_id = hashlib.sha1(f"{rec['provider']}{rec['case']}{tag}salt".encode()).hexdigest()[:6]
        items.append((blind_id, rec["case"], {"provider": rec["provider"], "attempt": attempt}, "\n\n---\n\n".join(parts)))
    random.Random(7).shuffle(items)
    sheet = ["# Blind grading sheet\n"]
    for blind_id, case, _, text in sorted(items, key=lambda x: (x[1], x[0])):
        sheet.append(f"\n\n## Case {case} · reviewer {blind_id}\n\n{text}\n")
    (OUT / "sheet.md").write_text("".join(sheet))
    (OUT / "key.json").write_text(json.dumps({i[0]: i[2] for i in items}, indent=2) + "\n")
    print(f"{len(items)} attempts -> {OUT/'sheet.md'}")


if __name__ == "__main__":
    main()

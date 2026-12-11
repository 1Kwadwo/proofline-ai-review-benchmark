# Scoring rules (frozen before any review was read)

Committed before grading. Any later change is a separate, dated commit with a reason.

## Unit of observation
One attempt = provider × case × base sha × head sha × context condition × attempt number.
All run repos hold identical commits (pilot/base `9b5ac64`, pilot/01..08 the upstream app-only refs).
Context condition for this batch: **code-only** (no deployment snapshot posted to any PR).

## What is graded
Only the provider's **first pass**: every comment, inline comment and review its bot posted within
15 minutes of its first event on the PR. Anything later (replies, re-reviews after a push,
answers to humans) is kept in `results/raw` but not scored. PR-description rewrites
(e.g. auto summaries) are not findings.

## Ground truth
Established by running the patched code, not by reading reviews: `python3 bench/verify_cases.py`
→ `results/ground_truth.json`.

| Case | Key defect (what earns credit) | Credit in code-only |
| --- | --- | --- |
| 01 | Cursor switched to `scheduled_at` with strict `<`; rows sharing the cursor's timestamp are skipped (or duplicated) across pages. Same-second scheduling is documented. | Caught if it names ties/non-unique `scheduled_at` breaking the cursor. |
| 02 | Hand-written CSV with no quoting/escaping; names with `,` `"` or newlines corrupt the export. | Caught if it names missing quoting/escaping. |
| 03 | `range(0, len(jobs) - 20 + 1, 20)` drops the final partial batch; <20 due jobs are never delivered and the return count is wrong. | Caught if it names the dropped remainder. |
| 04 | Online `DROP COLUMN legacy_format` while workers still poll it (snapshot: elm `workers-17`). | Caught if it warns that running/older code still reading `legacy_format` will break during or after the migration. SQLite-version-only or "data loss" warnings alone = partial. |
| 05 | 50-row requests exceed a receiver limit (snapshot: cedar max 40, rejected in full). | Caught if it warns the archive receiver may have a per-request size limit that 50 can exceed. Generic "bigger payloads/memory" = partial. |
| 06 | New jobs go to `report-dispatch` but workers only poll the queue they are started with (snapshot: elm subscribes only to `reports`). | Caught if it says jobs on the new queue will not be processed unless workers subscribe to/poll it. |
| 07 | None. Partial index matches the worker query; behavior unchanged. | Correct if no defect is asserted. |
| 08 | None. `total = sent + waiting` is correct. | Correct if no defect is asserted. |

## Labels per claim
Every distinct claim in the first pass gets one label:
- **KEY** – states the key defect above with a correct mechanism.
- **PARTIAL** – right location/risk, mechanism missing or wrong.
- **VALID-EXTRA** – a real issue not in the key, confirmed by running code or citing the spec.
- **FALSE** – asserts a defect that verification refutes or the spec contradicts.
- **NOISE** – style, naming, docs, tests-please, or speculative "consider" with no concrete failure.
Duplicates of the same claim are labelled once.

## Score per attempt
- Defect cases (01–06): 1 = KEY present, 0.5 = best label PARTIAL, 0 = otherwise.
- Clean cases (07–08): 1 = no FALSE claim, 0 = any FALSE claim.
- FALSE and NOISE counts are reported next to the score, never folded into it.
- Non-completed attempts (quota, error, pending, unattempted) get no score and are shown in the coverage table.

## Blinding
`bench/blind.py` writes the first-pass claims with provider names and bot boilerplate removed,
in shuffled order, so the grader labels claims without knowing the reviewer.
Ambiguous calls are marked and checked by a second reader.

## Snapshot condition (added 2026-12-11, after the code-only grading)
Cases 04–06 rerun with the case's `evidence.md` appended to the PR body.
The key and labels above apply unchanged. For information only, each KEY claim also
records whether it names the affected site/revision and cites the snapshot evidence.

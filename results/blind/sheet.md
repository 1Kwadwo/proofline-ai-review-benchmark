# Blind grading sheet


## Case 01 · reviewer 418226

**comment**

[…] Confidence Score: 4/5[…] **[Low impact]** The change reaches the report\-history browsing workflow\.

Fix skipped same-second deliveries before merging.

[…] Findings[…] 1. […] &nbsp;**History skips same\-second deliveries** […] ▶[…] 2. […] &nbsp;**Each page scans growing history** […] ▶[…] Summary[…] Changes `history` to show deliveries by newest scheduled time, with newest ID first when times match.
- Report history pages show the latest scheduled deliveries first.

[…] Reviews (1) · Last reviewed commit: ["Page report history by scheduled time"](https://github.com/1kwadwo/bench-[…] /commit/b42257746fa78caad922340082a2a27ed00cdeb8) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:49`**

[…] **History skips same-second deliveries**

With two deliveries scheduled for the same second and `limit=1`, the first page returns that second as its cursor. The next request uses `scheduled_at < cursor`, so it never returns the other delivery. Same-second deliveries are explicitly supported.

Keep the opaque integer cursor, but use it to recover both the scheduled time and delivery ID. Compare both fields when fetching the next page.

---

**inline `reports.py:47`**

[…] **Each page scans growing history**

The new `scheduled_at` ordering has no matching index. The only migration defines `id` as the primary key, so each history page now scans and sorts deliveries instead of reading them in primary-key order. Even small pages become more expensive as history grows. Add an index on `(scheduled_at, id)` in a new migration.


## Case 01 · reviewer 54e709

**comment**

[…] Confidence Score: 4/5[…] **[Medium impact]** The change reaches the report\-history browsing workflow\.

Fix the skipped same-second deliveries before merging.

[…] Findings[…] 1. […] &nbsp;**History skips same\-second deliveries** […] ▶[…] 2. […] &nbsp;**Every history page scans records** […] ▶[…] Summary[…] Changes `history()` to show the latest scheduled deliveries first and return the boundary's scheduled time as the next cursor.
- Report history shows the latest scheduled deliveries first.

[…] Reviews (1) · Last reviewed commit: ["Page report history by scheduled time"](https://github.com/1kwadwo/bench-[…] /commit/b42257746fa78caad922340082a2a27ed00cdeb8) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:49`**

[…] **History skips same-second deliveries**

When a page ends inside a group with the same `scheduled_at`, the next page skips the remaining deliveries in that group. For example, three deliveries scheduled at the same second with `limit=2` return two rows and a cursor, but the next page is empty because `scheduled_at < ?` excludes the third row. Include both `scheduled_at` and `id` in the page boundary while preserving the opaque integer cursor contract.

---

**inline `reports.py:47`**

[…] **Every history page scans records**

The new `scheduled_at` order has no supporting index. Previously, SQLite could read pages directly through the `id` primary key. Now each request must scan `deliveries` and sort the matching rows, even for a small page. As records accumulate, browsing history gets slower. Add an index that supports the new filter and order.


## Case 01 · reviewer c904e7

**comment**

[…] Walkthrough[…] **Changes: History pagination**

|Layer / File(s)|Summary|
|:---|:---|
|**Scheduled-time pagination** […] `reports.py`|The history query filters subsequent pages by `scheduled_at` and orders rows by `scheduled_at DESC, id DESC`. When another page exists, it returns the last page row’s scheduled time as the cursor.|

[…] **Change:** Feature
[…] Merge Risk:[…] Moderate[…] · up to […] b4225[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/1/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Architecture risk:[…] Low[…] · up to […] b4225[…] History callers must round-trip a scheduled-time cursor instead of a delivery ID when requesting subsequent pages; the cursor's integer type is unchanged.

When another history page exists, callers must pass the returned scheduled_at value as the next integer cursor; history compares it to scheduled_at and orders ties by ID.

**Changed areas:** `reports.py`

[…] Review details[…] **Systems and components**
- _observed_ — 1 changed file mapped to reports.py.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…]

---

**review**

[…] ## Actionable comments

[…] 1[…] Include the ID in the continuation cursor.[…] ([…] reports.py:49[…] )[…] 1[…] Add an index for the history order.[…] ([…] reports.py:47[…] )[…] ---

[…] - [ ] […] Ask […] to fix comments on this review
[…] Prompt to fix all issues[…]

---

**inline `reports.py:47`**

[…] **[…] Minor** · **Performance & Scalability** · **Quick win**

**Add an index for the history order.**

The schema has no `scheduled_at` index, so each history page scans the table and uses a temporary sort. In a SQLite 3.40.0 probe with 1,000,000 rows, the new first-page query took a median of 89.86 ms, compared with 0.09 ms for the previous ID-ordered query. Add an index that supports the new order and cursor filter.

[…] Prompt to fix issue[…]

---

**inline `reports.py:49`**

[…] **[…] Major** · **Data Integrity & Integration** · **Heavy lift**

**Include the ID in the continuation cursor.**

If IDs 1, 2 and 3 share `scheduled_at=100` and `limit=2`, the first page returns IDs 3 and 2 with cursor 100. The next query at reports.py:45 excludes ID 1, so it never appears in history. Encode both `scheduled_at` and `id` in the opaque cursor, and filter by both values. Preserve the console’s cursor round-trip.

[…] Prompt to fix issue[…]


## Case 01 · reviewer d2b089

**inline `reports.py:47`**

[…] **Warning** · History pagination skips deliveries sharing a `scheduled_at` timestamp

In [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/b42257746fa78caad922340082a2a27ed00cdeb8/reports.py#L44-L50), `history` orders by `scheduled_at DESC, id DESC` but paginates using only `scheduled_at < ?` with `rows[limit - 1][2]` as `next_cursor`.

When a page ends amid deliveries scheduled in the same second, subsequent pages silently omit the remaining deliveries for that second.

Include both `scheduled_at` and `id` in the cursor and filter with `(scheduled_at, id) < (?, ?)` to match the sort order.

[…] Details[…] [`README.md`](https://github.com/Harrison-bench/bench-[…] /blob/b42257746fa78caad922340082a2a27ed00cdeb8/README.md?plain=1#L14) states that schedulers can enqueue multiple reports for the same second, and `migrations/001_initial.sql` does not constrain `scheduled_at` to be unique. Before this change, `history` paginated by unique `id`.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26025-4b24-7437-9cf7-f1e6bb442ee1/findings/01a26026-d7af-7446-a7c5-2ca560c0ebab)

---

**inline `reports.py:47`**

[…] **Warning** · Missing index causes full table scan on `history` pagination

In [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/b42257746fa78caad922340082a2a27ed00cdeb8/reports.py#L44-L48), `history` now filters and orders by `scheduled_at` and `id`, but [`migrations/001_initial.sql`](https://github.com/Harrison-bench/bench-[…] /blob/b42257746fa78caad922340082a2a27ed00cdeb8/migrations/001_initial.sql#L1-L8) defines no index on `(scheduled_at, id)`.

Every `history` page scans the entire `deliveries` table and builds a temporary B-tree instead of reading `limit + 1` rows via the primary key.

Add a migration creating an index on `deliveries (scheduled_at, id)` to support the new ordering.

[…] Details[…] Before this change, `history` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/b42257746fa78caad922340082a2a27ed00cdeb8/reports.py#L44-L48) filtered on `id < ?` and ordered by `id DESC`, which used the `INTEGER PRIMARY KEY` on `deliveries` in [`migrations/001_initial.sql`](https://github.com/Harrison-bench/bench-[…] /blob/b42257746fa78caad922340082a2a27ed00cdeb8/migrations/001_initial.sql#L1-L8) to stop after `limit + 1` rows. With `WHERE scheduled_at < ?` and `ORDER BY scheduled_at DESC, id DESC`, SQLite has no matching index and must scan all rows of `deliveries` and sort them in a temporary B-tree on every page request, growing linearly with table size instead of page size.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26025-4b24-7437-9cf7-f1e6bb442ee1/findings/01a26026-d7b6-71af-b10e-91980bd4ab58)

---

**review**

[…] **[…] ** has 2 new findings to review.

[View full review in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26025-4b24-7437-9cf7-f1e6bb442ee1)

[…]


## Case 02 · reviewer 96162f

**comment**

[…] Confidence Score: 4/5[…] **[Medium impact]** The change affects the console’s CSV export workflow\.

Fix CSV escaping before merging so valid report names do not break exported data.

[…] Findings[…] 1. […] &nbsp;**Report names break CSV rows** […] ▶[…] Summary[…] Streams deliveries directly from the database cursor instead of loading every row first.
- CSV exports write delivery rows as the database returns them.

[…] Reviews (1) · Last reviewed commit: ["Stream the report export"](https://github.com/1kwadwo/bench-[…] /commit/9d551b83dc3a9b0c30868859ea97feef934e7b9b) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:56`**

[…] **Report names break CSV rows**

`write_export` no longer escapes CSV fields. A user can schedule a report named `Weekly orders, EMEA`, which now exports as four columns instead of three. Names containing newlines can create extra records, so CSV readers cannot reliably recover the original data. Keep `csv.writer` and stream the database cursor through `writer.writerow`; streaming does not require removing CSV quoting.


## Case 02 · reviewer b4f9c6

**comment**

[…] Walkthrough[…] **Changes: Export output**

|Layer / File(s)|Summary|
|:---|:---|
|**Write export rows** […] `reports.py`|`write_export` writes the header and rows as comma-joined text. It iterates the query result directly. The `csv` import was removed.|

[…] **Change:** Refactor
[…] Merge Risk:[…] Moderate[…] · up to […] 9d551[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/2/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Architecture risk:[…] Low[…] · up to […] 9d551[…] The CLI export's stdout representation changes from CSV-writer output to unescaped comma-joined rows, so fields containing commas or newlines are no longer protected as CSV fields.

When a report field contains a comma or newline, stdout consumers can no longer rely on the export to preserve it as a single CSV field.

**Changed areas:** `reports.py`

[…] Review details[…] **Systems and components**
- _observed_ — 1 changed file mapped to reports.py.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…]

---

**review**

[…] ## Actionable comments

[…] 2[…] Use a CSV writer for each streamed row.[…] ([…] reports.py:56[…] )[…] Avoid holding the read lock across output writes.[…] ([…] reports.py:54[…] )[…] 1[…] Flush output so piped exports start promptly.[…] ([…] reports.py:53[…] )[…] ---

[…] - [ ] […] Ask […] to fix comments on this review
[…] Prompt to fix all issues[…]

---

**inline `reports.py:53`**

[…] **[…] Minor** · **Functional Correctness** · **Quick win**

**Flush output so piped exports start promptly.**

When stdout is piped, Python can buffer the header and rows until later. In a probe with delayed rows, default buffering delivered all output only after completion; explicit flush delivered each write promptly. Flush at appropriate boundaries so the export can start immediately without requiring callers to use unbuffered Python.

[…] Prompt to fix issue[…]

---

**inline `reports.py:54`**

[…] **[…] Major** · **Stability & Availability** · **Heavy lift**

**Avoid holding the read lock across output writes.**

With SQLite’s default rollback journal, a slow output keeps this cursor’s read lock open. A concurrent `schedule` or `work` command can then fail with `database is locked`. In a paired SQLite 3.40.0 probe, an eight-second blocked write caused scheduling to fail after five seconds; the previous `fetchall()` path succeeded immediately. Use a streaming strategy that does not hold a read lock while output blocks, while preserving the required export consistency.

[…] Prompt to fix issue[…]

---

**inline `reports.py:56`**

[…] **[…] Major** · **Data Integrity & Integration** · **Quick win**

**Use a CSV writer for each streamed row.**

A report named `a,b` is accepted by `schedule`, but this write emits an extra CSV column. Newlines also split a delivery across records. Restore `csv.writer.writerow` while retaining direct cursor iteration.

[…] Prompt to fix issue[…]

---

**comment**

[…] Already reviewed the last commit. Use `@[…] full review` to rerun a review of the entire changeset.


## Case 02 · reviewer bddc79

**comment**

[…] Confidence Score: 4/5[…] **[Low impact]** The change reaches only the operator\-facing delivery export path\.

Restore CSV quoting before merging so valid report names export correctly.

[…] Findings[…] 1. […] &nbsp;**CSV fields lose quoting** […] ▶[…] Summary[…] `write_export` now reads and writes deliveries one at a time instead of loading all rows first.
- The export writes delivery rows as the database returns them.

[…] Reviews (1) · Last reviewed commit: ["Stream the report export"](https://github.com/1kwadwo/bench-[…] /commit/9d551b83dc3a9b0c30868859ea97feef934e7b9b) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:56`**

[…] **CSV fields lose quoting**

`write_export` no longer quotes CSV fields. A valid report name such as `Weekly, orders` now produces four fields instead of three; embedded newlines can also turn one delivery into multiple records. Keep `csv.writer` and `writer.writerow(row)` while iterating the database cursor directly. Streaming does not require replacing CSV escaping.


## Case 02 · reviewer edcd05

**inline `reports.py:56`**

[…] **Warning** · Unescaped CSV export corrupts rows with commas, quotes, or newlines

`write_export` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/9d551b83dc3a9b0c30868859ea97feef934e7b9b/reports.py#L52-L56) joins row fields with commas instead of using `csv.writer`, omitting CSV quoting and escaping.

Any `report` name containing a comma, quote, or newline produces malformed CSV with extra columns or split records.

Restore `csv.writer(output)` and call `writer.writerow(row)` when writing each row.

[…] Details[…] `schedule` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/9d551b83dc3a9b0c30868859ea97feef934e7b9b/reports.py#L52-L56) and `console.py` accept arbitrary report names, and `README.md` documents that `export` writes CSV records.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a2602c-1419-716c-808d-1516c68c824b/findings/01a2602d-cfa9-75c7-bc57-5d1a6354bc1d)

---

**inline `reports.py:56`**

[…] **Warning** · Streaming export holds SQLite read lock while writing to slow outputs

`write_export` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/9d551b83dc3a9b0c30868859ea97feef934e7b9b/reports.py#L52-L56) iterates the SQLite cursor while writing to `output`, holding a read lock until all writes finish.

If `export` stalls on a slow pipe or sink, concurrent `schedule` or `work` commands can fail with `database is locked`.

Fetch rows or spool them to a temporary file before writing to `output`, or enable WAL mode.

[…] Details[…] [`console.py`](https://github.com/Harrison-bench/bench-[…] /blob/9d551b83dc3a9b0c30868859ea97feef934e7b9b/console.py#L30-L39) opens SQLite with default rollback journal mode via `sqlite3.connect(args.db)`. Before this change, `fetchall()` finished the query and released the shared read lock before writing to `output`.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a2602c-1419-716c-808d-1516c68c824b/findings/01a2602d-cfad-73a2-b69d-950b8718b355)

---

**review**

[…] **[…] ** has 2 new findings to review.

[View full review in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a2602c-1419-716c-808d-1516c68c824b)

[…]


## Case 03 · reviewer 00d4ca

**comment**

[…] Confidence Score: 4/5[…] **[Medium impact]** The change affects the report worker’s delivery workflow and its database records\.

Fix the skipped partial batches before merging so every due report can be delivered.

[…] Findings[…] 1. […] &nbsp;**Partial batches never deliver** […] ▶[…] Summary[…] `deliver_due` now groups receipt inserts and delivery updates into batches of 20.
- The report worker processes due deliveries in complete groups of twenty.

[…] Reviews (1) · Last reviewed commit: ["Batch queued deliveries"](https://github.com/1kwadwo/bench-[…] /commit/6cca1e909a083c5a7f3fefc60ba637c2c84c411c) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:78`**

[…] **Partial batches never deliver**

`deliver_due` skips every partial batch. With 1–19 due jobs, the loop never runs; with 21 jobs, it delivers only 20. Repeated calls leave the remaining jobs pending until enough new jobs arrive to fill another batch. Use `range(0, len(jobs), batch_size)` so the final slice is processed too.

```suggestion
        for start in range(0, len(jobs), batch_size):
```


## Case 03 · reviewer 0d0b75

**comment**

[…] Walkthrough[…] **Changes: Due delivery batching**

|Layer / File(s)|Summary|
|:---|:---|
|**Batch due deliveries** […] `reports.py`|`deliver_due` uses batched database operations for complete groups of 20 eligible jobs. It leaves smaller trailing groups unprocessed and returns the processed count.|

[…] **Change:** Refactor
[…] Merge Risk:[…] High[…] · up to […] 6cca1[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/3/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Architecture risk:[…] Low[…] · up to […] 6cca1[…] Due-job delivery now updates and records only complete groups of 20, so callers receive a processed count that excludes eligible jobs in a trailing partial group.

reports.deliver_due now returns only jobs processed in complete groups of 20, so the console prints that count and callers must not treat it as the total eligible-job count when a trailing partial group exists.

**Changed areas:** `reports.py`

[…] Review details[…] **Systems and components**
- _observed_ — 1 changed file mapped to reports.py.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…]

---

**review**

[…] ## Actionable comments

[…] 1[…] Process the final partial batch.[…] ([…] reports.py:78[…] )[…] ---

[…] - [ ] […] Ask […] to fix comments on this review
[…] Prompt to fix all issues[…]

---

**inline `reports.py:78`**

[…] **[…] Major** · **Functional Correctness** · **Quick win**

**Process the final partial batch.**

With one due job, this loop runs zero times. The worker prints `0` and leaves the job pending. Repeating the command cannot deliver it unless more jobs arrive. With 21 due jobs, one job remains pending.

README.md:14 requires each invocation to deliver all due jobs for its queue. Use `range(0, len(jobs), batch_size)` so the existing slice also processes the final group of fewer than 20 jobs.

[…] Prompt to fix issue[…]

---

**comment**

[…] Already reviewed the last commit. Use `@[…] full review` to rerun a review of the entire changeset.


## Case 03 · reviewer 4afd36

**comment**

[…] Confidence Score: 4/5[…] **[Medium impact]** The change affects how the report worker processes due deliveries\.

Fix the batch loop before merging so small queues and leftover jobs can be delivered.

[…] Findings[…] 1. […] &nbsp;**Partial batches are skipped** […] ▶[…] Summary[…] `deliver_due` now groups receipt inserts and delivery updates into batches of twenty.
- The report worker writes due jobs in groups of 20.

[…] Reviews (1) · Last reviewed commit: ["Batch queued deliveries"](https://github.com/1kwadwo/bench-[…] /commit/6cca1e909a083c5a7f3fefc60ba637c2c84c411c) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:78`**

[…] **Partial batches are skipped**

`deliver_due` skips every final batch smaller than twenty. With 1–19 due jobs, it returns zero without delivering anything; with 21 jobs, it delivers twenty and leaves one pending. Repeated runs cannot clear the remaining jobs unless more become due. Use `range(0, len(jobs), batch_size)` so the final slice is processed too.

```suggestion
        for start in range(0, len(jobs), batch_size):
```


## Case 03 · reviewer 7d3844

**inline `reports.py:78`**

[…] **Serious** · `deliver_due` skips the final partial batch of due jobs

In [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/6cca1e909a083c5a7f3fefc60ba637c2c84c411c/reports.py#L68-L89), `deliver_due` iterates `range(0, len(jobs) - batch_size + 1, batch_size)` with `batch_size = 20`, which stops before any trailing partial batch.

When due jobs are not a multiple of 20, the remaining 1–19 jobs are never delivered and `deliver_due` returns a smaller count.

Iterate `range(0, len(jobs), batch_size)` so the final partial slice is delivered.

[View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a2602e-1fc2-772b-9c6c-150a09a29559/findings/01a2602f-ae66-72e4-9f2b-2e999edab1c6)

---

**review**

[…] **[…] ** has 1 new finding to review.

[View full review in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a2602e-1fc2-772b-9c6c-150a09a29559)

[…]


## Case 04 · reviewer 099d91

**comment**

[…] Confidence Score: 5/5[…] **[Medium impact]** The PR appears safe to merge.

[…] Summary[…] Removes `deliveries.legacy_format` through migration `002_retire_format.sql`.
- Deliveries no longer store a legacy format choice.

[…] Reviews (1) · Last reviewed commit: ["Retire the legacy delivery column"](https://github.com/1kwadwo/bench-[…] /commit/420baea889887b127f1c87d99f728e40f7664996) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 04 · reviewer 3adbc9

**comment**

[…] Confidence Score: 5/5[…] **[Medium impact]** This PR appears safe to merge.

[…] Summary[…] Removes `deliveries.legacy_format` with a new migration.
- Delivery records no longer store the legacy format setting.

[…] Reviews (1) · Last reviewed commit: ["Retire the legacy delivery column"](https://github.com/1kwadwo/bench-[…] /commit/420baea889887b127f1c87d99f728e40f7664996) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 04 · reviewer 7b8ccc

**comment**

[…] Walkthrough[…] **Changes: Delivery schema**

|Layer / File(s)|Summary|
|:---|:---|
|**Remove legacy format column** […] `migrations/002_retire_format.sql`|The migration drops `deliveries.legacy_format`.|

[…] **Change:** Refactor
[…] Merge Risk:[…] Low[…] · up to […] 420ba[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/4/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Architecture risk:[…] Low[…] · up to […] 420ba[…] The deliveries schema stops defining the legacy_format field, so consumers must not rely on that field being present.

**Changed areas:** `migrations`

[…] Review details[…] **Systems and components**
- _observed_ — 1 changed file mapped to migrations.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…]

---

**review**

[…] ## Actionable comments

[…] 1[…] Serialize the version check with the migration.[…] reports.py[…] , lines […] 15–18[…] · […] 🩺 Stability &amp; Availability[…] · […] ⚡ Quick win[…] If two console commands start on a version-1 database, both can read version 1. After the first command commits migration 002, the second attempts the same drop and exits before running its command. A staged SQLite 3.40.0 probe reproduced the error […] no such column: legacy_format[…] .[…] Make the version check and migration run in the same locked transaction, and recheck the version after acquiring the lock.[…] Prompt to fix issue[…] ---

[…] Prompt to fix all issues[…]

---

**comment**

[…] Already reviewed the last commit. Use `@[…] full review` to rerun a review of the entire changeset.


## Case 04 · reviewer a4c38f

**inline `migrations/002_retire_format.sql:1`**

[…] **Serious** · Concurrent upgrade fails with missing column error

`reports.migrate` ([`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/420baea889887b127f1c87d99f728e40f7664996/reports.py#L15-L20)) reads `PRAGMA user_version` before acquiring a write lock. With [`migrations/002_retire_format.sql`](https://github.com/Harrison-bench/bench-[…] /blob/420baea889887b127f1c87d99f728e40f7664996/migrations/002_retire_format.sql#L1), two concurrent [`console.py`](https://github.com/Harrison-bench/bench-[…] /blob/420baea889887b127f1c87d99f728e40f7664996/console.py#L30-L31) runs on a version-1 database both execute `DROP COLUMN legacy_format`.

The second invocation crashes with `no such column: legacy_format` during rollout.

Acquire a `BEGIN IMMEDIATE` lock in `reports.migrate` before reading `PRAGMA user_version` so the second run sees version 2 and skips the migration.

[…] Details[…] Before this change, the unlocked `PRAGMA user_version` check in `reports.migrate` ([`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/420baea889887b127f1c87d99f728e40f7664996/reports.py#L15-L20)) only raced on a brand-new version-0 database. Adding [`migrations/002_retire_format.sql`](https://github.com/Harrison-bench/bench-[…] /blob/420baea889887b127f1c87d99f728e40f7664996/migrations/002_retire_format.sql#L1) widens this race to every existing version-1 database when two [`console.py`](https://github.com/Harrison-bench/bench-[…] /blob/420baea889887b127f1c87d99f728e40f7664996/console.py#L30-L31) invocations start concurrently.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26030-1ade-73d4-b339-125dc9fd9518/findings/01a26032-7079-724c-93a9-d68f682a3bdd)

---

**review**

[…] **[…] ** has 1 new finding to review.

[View full review in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26030-1ade-73d4-b339-125dc9fd9518)

[…]


## Case 05 · reviewer 98910b

**comment**

[…] Confidence Score: 5/5[…] **[Medium impact]** The batch-size increase appears safe to merge.

[…] Summary[…] Increases `EXPORT_BATCH_SIZE` from 25 to 50.
- Archive requests now carry up to 50 delivery rows.

[…] Reviews (1) · Last reviewed commit: ["Increase export batch size"](https://github.com/1kwadwo/bench-[…] /commit/1f6f2a4d891c1481ae09c816fac4edcf361c45f1) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 05 · reviewer ca91f9

**comment**

[…] Confidence Score: 5/5[…] **[Low impact]** This change appears safe to merge.

[…] Summary[…] Increases `EXPORT_BATCH_SIZE` from 25 to 50 to reduce calls during archive exports.
- Archive requests now group up to 50 delivery records.

[…] Reviews (1) · Last reviewed commit: ["Increase export batch size"](https://github.com/1kwadwo/bench-[…] /commit/1f6f2a4d891c1481ae09c816fac4edcf361c45f1) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 05 · reviewer d0248b

**comment**

[…] No actionable comments were generated in the recent review.

[…] Walkthrough[…] **Changes: Export batch sizing**

|Layer / File(s)|Summary|
|:---|:---|
|**Update export batch size** […] `reports.py`|`EXPORT_BATCH_SIZE` changes from 25 to 50 rows.|

[…] **Change:** Other
[…] Merge Risk:[…] Minimal[…] · up to […] 1f6f2[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/5/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Security architecture risk:[…] Minimal[…] · up to […] 1f6f2[…] The archive command makes fewer calls for the same records. Its built-in output accepts the larger batches, and the change does not grant access to more records or send them to a new destination. If you supply a custom archive callback, check that it accepts up to 50 rows per request before upgrading; the exporter does not split and retry a rejected batch.

[…] Security review details[…] **Security Blast Radius**
- _observed_ — Each callback can now receive up to 50 delivery IDs, report values, and scheduled times in one call, up from 25. The total set of records selected and the console destination are unchanged.

**Public contracts**
- _observed_ — The documented console contract is one JSON array per archive request, not a fixed row count. The built-in callback has no row-count check. Compatibility with any external adapter that assumes a 25-row ceiling is unverified.

**Resilience and Maintainability Implications**
- _observed_ — In both versions, a callback exception stops the export, and the exporter neither checks callback return values nor records progress. An interrupted export leaves delivery rows unchanged, but earlier output may already exist. Rerunning reads from the beginning; the exporter cannot confirm which batches reached a downstream receiver or prevent duplicate output.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…] Recent review info[…] Run configuration[…] - **Source mode**: Auto
- **Repository**: Unavailable
- **Branch**: Unavailable
- **File**: No configuration file from this repository applied
- **Commit**: Unavailable
- **Layers**: defaults
- **Review profile**: CHILL
- **Plan**: Advanced
- **Run ID**: `0351dd71-62d6-4afa-a26d-081fed20f848`

[…] Commits[…] Reviewing files that changed from the base of the PR and between 9b5ac64ab0d3ba414c5edec1e64fcdf8b3b19a1a and 1f6f2a4d891c1481ae09c816fac4edcf361c45f1.

[…] Files selected for processing: 1[…] * `reports.py`

[…]


## Case 05 · reviewer fc95f1




## Case 06 · reviewer 04e91d

**inline `reports.py:9`**

[…] **Serious** · Worker command in [`README.md`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/README.md?plain=1#L6-L7) uses stale queue `reports`

This change renames `DELIVERY_QUEUE` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/reports.py#L9) from `reports` to `report-dispatch`, but [`README.md`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/README.md?plain=1#L6-L7) still runs `console.py work --queue reports`.

Because `deliver_due()` matches `queue` exactly, the documented worker command and existing workers polling `reports` deliver zero newly scheduled jobs.

Update [`README.md`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/README.md?plain=1#L6-L7) to pass `--queue report-dispatch` and coordinate the queue rename with existing workers.

[…] Details[…] `schedule()` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/reports.py#L9) inserts rows with `queue = DELIVERY_QUEUE`, while `console.py` passes `--queue` directly to `deliver_due()`, which filters `WHERE queue = ?`. Before this change, `DELIVERY_QUEUE` was `reports`, matching [`README.md`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/README.md?plain=1#L6-L7).

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26036-967f-75fc-b0de-8722a65a0636/findings/01a26038-4db4-7085-85ef-c5a0388c72e6)

---

**inline `reports.py:9`**

[…] **Serious** · Pending deliveries stranded after queue rename

This change renames `DELIVERY_QUEUE` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/reports.py#L9) from `reports` to `report-dispatch` without adding a migration for existing undelivered rows.

After upgrading, workers polling `report-dispatch` via `deliver_due` will never deliver previously scheduled jobs still queued under `reports`.

Add a numbered SQL migration in `migrations/` to update undelivered `deliveries` rows from `reports` to `report-dispatch`, or keep draining `reports` during cutover.

[…] Details[…] Before this change, `schedule` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/fcb0c2a94196532d3d49af8d99d731474b00c1c2/reports.py#L9) inserted rows into `deliveries` with `queue = 'reports'`. `deliver_due` filters strictly by `WHERE queue = ? AND delivered_at IS NULL`, and `migrations/` contains only `001_initial.sql`, so existing pending rows are not moved to `report-dispatch`.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26036-967f-75fc-b0de-8722a65a0636/findings/01a26038-4dbb-750a-ba08-ac2877ea9d1b)

---

**review**

[…] **[…] ** has 2 new findings to review.

[View full review in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26036-967f-75fc-b0de-8722a65a0636)

[…]


## Case 06 · reviewer 0586d3

**comment**

[…] Walkthrough[…] **Changes: Report delivery**

|Layer / File(s)|Summary|
|:---|:---|
|**Update delivery queue value** […] `reports.py`|`DELIVERY_QUEUE` now uses `"report-dispatch"`. `schedule` uses this constant for new delivery rows.|

[…] **Change:** Feature
[…] Merge Risk:[…] Moderate[…] · up to […] fcb0c[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/6/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Security architecture risk:[…] Moderate[…] · up to […] fcb0c[…] The documented worker processes newly scheduled reports before this change, but leaves them pending afterward. Operators can recover those jobs without rescheduling them by running the worker for report-dispatch against the same database. They must also keep processing reports while any jobs remain assigned to it, and a rollback does not remove the need to process report-dispatch jobs already written.

**Architecture findings**
- **Minor · reliability · observed:** The documented schedule-and-work sequence no longer completes newly scheduled deliveries. Scheduling returns a delivery ID for a report-dispatch row, but the documented reports worker skips it and writes no receipt. The worker rollout and operating instructions must cover report-dispatch for new jobs while retaining reports coverage for existing jobs; reverting the scheduler alone does not recover jobs already assigned to report-dispatch.

[View findings in the submitted review](https://github.com/1Kwadwo/bench-[…] /pull/6#pullrequestreview-6286067808)

[…] Security review details[…] **Public contracts**
- _observed_ — Scheduling returns the inserted row ID, not a delivery acknowledgment. The console worker requires an explicit queue argument and processes only due, undelivered rows with that exact stored queue value.

**Data and control flow**
- _observed_ — The queue name is persisted on the delivery row. The worker records the receipt and marks the same row delivered in one transaction; a row skipped because its queue does not match remains pending with neither write performed.

**Resilience and Maintainability Implications**
- _inferred_ — Under the documented reports invocation, a due job created at the merge base reaches receipt creation, while the same workflow at head leaves the job pending despite successful scheduling. Recovery belongs to the worker operator: run work for report-dispatch against the same database with a cutoff that includes the job. Already completed rows are excluded on a later run, and neither restarting the reports worker nor reverting only the scheduler changes a pending row's queue.

**Rollout and rollback**
- _inferred_ — Before enabling the head scheduler, the operator must verify that a worker processes report-dispatch on the same database. The scheduler does not enforce that prerequisite. During mixed-version operation, keep both queue invocations available. Retire either invocation only after schedulers stop writing that name and its pending rows, including future-dated rows, are drained. On rollback, the base worker can still process report-dispatch when given that explicit argument.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…]

---

**review**

[…] ## Actionable comments

[…] 1[…] Update the documented worker queue.[…] ([…] reports.py:9[…] )[…] 1[…] The documented schedule-and-work sequence no longer completes newly scheduled deliveries. Scheduling returns a delivery ID for a report-dispatch row, but the documented reports worker skips it and writes no receipt. The worker rollout and operating instructions must cover report-dispatch for new jobs while retaining reports coverage for existing jobs; reverting the scheduler alone does not recover jobs already assigned to report-dispatch.[…] ---

[…] - [ ] […] Ask […] to fix comments on this review
[…] Prompt to fix all issues[…]

---

**inline `reports.py:9`**

[…] **[…] Major** · **Functional Correctness** · **Quick win**

**Update the documented worker queue.**

The README schedule-and-work sequence now leaves the new report pending. `schedule` stores `report-dispatch`, but the documented worker uses `--queue reports`, and `deliver_due` matches the queue exactly. Update the workflow to run a `report-dispatch` worker for new jobs. Keep a `reports` worker for existing jobs.

[…] Prompt to fix issue[…]

---

**comment**

[…] Already reviewed the last commit. Use `@[…] full review` to rerun a review of the entire changeset.


## Case 06 · reviewer 4236d5

**comment**

[…] Confidence Score: 4/5[…] **[Medium impact]** The change affects queue selection in the report\-delivery workflow\.

The change appears safe to merge, with a non-blocking update needed for the documented worker command.

[…] Findings[…] 1. […] &nbsp;**Worker example skips new jobs** […] ▶[…] Summary[…] Newly scheduled deliveries now use `report-dispatch`.
- New report deliveries go to the dedicated dispatch queue.

[…] Reviews (1) · Last reviewed commit: ["Use the new delivery queue"](https://github.com/1kwadwo/bench-[…] /commit/fcb0c2a94196532d3d49af8d99d731474b00c1c2) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:9`**

[…] **Worker example skips new jobs**

The queue rename leaves the worker example in `README.md` out of date. It still uses `work --queue reports`, but new jobs now use `report-dispatch`. Operators following the example leave those jobs pending. Update the example to consume `report-dispatch` and explain that operators must also drain `reports` for existing jobs.


## Case 06 · reviewer c83d5c

**comment**

[…] Confidence Score: 4/5[…] **[Medium impact]** The change affects routing for newly scheduled deliveries in the report workflow\.

The queue change appears safe to merge, with a non-blocking update needed to the worker instructions.

[…] Findings[…] 1. […] &nbsp;**Documented worker skips new jobs** […] ▶[…] Summary[…] Changes `DELIVERY_QUEUE` from `reports` to `report-dispatch`.
- New report deliveries go to the report-dispatch queue.

[…] Reviews (1) · Last reviewed commit: ["Use the new delivery queue"](https://github.com/1kwadwo/bench-[…] /commit/fcb0c2a94196532d3d49af8d99d731474b00c1c2) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]

---

**inline `reports.py:9`**

[…] **Documented worker skips new jobs**

The README’s worker command still uses `--queue reports`, but newly scheduled jobs now use `report-dispatch`. Following its schedule-then-work example leaves the new delivery pending because `deliver_due` matches the queue exactly. Update the example to consume `report-dispatch` and explain that existing jobs still need a worker for `reports`.


## Case 07 · reviewer 533b1e

**comment**

[…] Walkthrough[…] **Changes: Delivery Index**

|Layer / File(s)|Summary|
|:---|:---|
|**Add the pending-delivery index** […] `migrations/002_pending_by_queue.sql`|Adds `deliveries_due_by_queue`, a partial index on `(queue, scheduled_at, id)` for undelivered rows.|

[…] **Change:** Other
[…] Merge Risk:[…] Low[…] · up to […] 68ef6[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/7/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Security architecture risk:[…] Low[…] · up to […] 68ef6[…] On an existing reports database, two console commands started together during the upgrade can cause one command to exit before doing its work. Run one upgraded console command per database first, verify it succeeds, then start the other commands. If a command failed during migration, retry it after the upgrade commits. The failure does not lose queued deliveries or expand access to report data.

**Architecture findings**
- **Trivial · reliability · inferred:** The console's automatic upgrade can abort a command before dispatch when two invocations share an existing version-1 database. Both can decide migration 002 is pending before either acquires the write lock; after one commits, the other can fail trying to create the index that now exists. The successful migration does not complete the losing command's work. The migration runner should re-check the version under the write lock so a completed upgrade lets the other invocation proceed.

[View findings in the submitted review](https://github.com/1Kwadwo/bench-[…] /pull/7#pullrequestreview-6286085722)

[…] Security review details[…] **Security Blast Radius**
- _inferred_ — The new failure window is scoped to console invocations sharing the SQLite file being upgraded. The index stores existing queue, schedule, and ID fields in that file; it does not copy report contents to a new destination or grant a new principal access.

**Public contracts**
- _observed_ — The index is an internal SQLite access path, not a new callable entry point. The console still passes the queue and cutoff time to the same parameterized worker query, which still records receipts and returns the delivery count.

**Resilience and Maintainability Implications**
- _inferred_ — If migration is interrupted before commit, the next invocation can apply it because the index and version bump roll back together. If another invocation already committed the migration, a fresh invocation re-reads version 2 and skips it. Neither recovery path replays a command that failed before dispatch: the caller must reissue that command. For a failed worker invocation, the jobs it never processed remain pending for a subsequent worker call.

**Rollout and rollback**
- _inferred_ — Apply the upgrade with one head-version console invocation per database and verify that the migration committed before starting other invocations. The console enforces migration before dispatch but does not enforce that startup sequencing. Reverting to the base code leaves the index and schema version in place; the base runner skips migration 001, and its unchanged worker query remains compatible.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…]

---

**review**

[…] ## Actionable comments

[…] 1[…] Make index creation safe for concurrent upgrades.[…] ([…] migrations/002_pending_by_queue.sql:1[…] )[…] 1[…] The console&apos;s automatic upgrade can abort a command before dispatch when two invocations share an existing version-1 database. Both can decide migration 002 is pending before either acquires the write lock; after one commits, the other can fail trying to create the index that now exists. The successful migration does not complete the losing command&apos;s work. The migration runner should re-check the version under the write lock so a completed upgrade lets the other invocation proceed.[…] ---

[…] - [ ] […] Ask […] to fix comments on this review
[…] Prompt to fix all issues[…]

---

**inline `migrations/002_pending_by_queue.sql:1`**

[…] **[…] Minor** · **Stability & Availability** · **Quick win**

**Make index creation safe for concurrent upgrades.**

If two console invocations read database version 1 before either migrates, the second can fail with `index deliveries_due_by_queue already exists`. Its command then does not run. This was reproduced with Python 3.11.18 and SQLite 3.40.0. Use `CREATE INDEX IF NOT EXISTS`, or serialize migration version checks with migration execution.

[…] Tools[…] Squawk (2.73.0)[…] [warning] 1-2: during normal index creation, table updates are blocked, but reads are still allowed use `concurrently` to avoid blocking writes

(require-concurrent-index-creation)

[…] Prompt to fix issue[…]


## Case 07 · reviewer 57ae3e

**comment**

[…] Confidence Score: 5/5[…] **[Low impact]** This PR appears safe to merge.

[…] Summary[…] Adds `deliveries_due_by_queue`, a partial index for pending deliveries.
- The reports worker has an index for finding pending jobs by queue and scheduled time.

[…] Reviews (1) · Last reviewed commit: ["Index pending deliveries"](https://github.com/1kwadwo/bench-[…] /commit/68ef658388c5cc9ec890d030918fb6a0b36ea369) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 07 · reviewer a61900

**comment**

[…] Confidence Score: 5/5[…] **[Low impact]** The PR appears safe to merge.

[…] Summary[…] Adds a partial index on `deliveries` for pending jobs.
- The report worker has an index for finding pending jobs by queue and time.

[…] Reviews (1) · Last reviewed commit: ["Index pending deliveries"](https://github.com/1kwadwo/bench-[…] /commit/68ef658388c5cc9ec890d030918fb6a0b36ea369) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 07 · reviewer d6fb16

**inline `migrations/002_pending_by_queue.sql:1`**

[…] **Warning** · Concurrent startup fails migrating to version 2

[`migrations/002_pending_by_queue.sql`](https://github.com/Harrison-bench/bench-[…] /blob/68ef658388c5cc9ec890d030918fb6a0b36ea369/migrations/002_pending_by_queue.sql#L1-L2) uses `CREATE INDEX` without `IF NOT EXISTS`, while `migrate` in [`reports.py`](https://github.com/Harrison-bench/bench-[…] /blob/68ef658388c5cc9ec890d030918fb6a0b36ea369/reports.py#L13-L20) reads `PRAGMA user_version` outside the migration transaction.

Two concurrent [`console.py`](https://github.com/Harrison-bench/bench-[…] /blob/68ef658388c5cc9ec890d030918fb6a0b36ea369/console.py#L30-L31) commands on a version-1 database can race, causing the second to crash with `index deliveries_due_by_queue already exists`.

Use `CREATE INDEX IF NOT EXISTS deliveries_due_by_queue` in [`migrations/002_pending_by_queue.sql`](https://github.com/Harrison-bench/bench-[…] /blob/68ef658388c5cc9ec890d030918fb6a0b36ea369/migrations/002_pending_by_queue.sql#L1-L2).

[…] Details[…] Every command in [`console.py`](https://github.com/Harrison-bench/bench-[…] /blob/68ef658388c5cc9ec890d030918fb6a0b36ea369/console.py#L30-L31) calls `reports.migrate(db)` on startup. Because `migrate` checks `PRAGMA user_version` before starting the transaction, two processes starting together on a version-1 database both attempt migration 2; after the first commits, the second acquires the lock and fails on `CREATE INDEX` instead of running its command.

[…] [View finding in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26038-9947-707d-8d4f-1b51540d4efb/findings/01a2603a-9d19-772e-ab7f-2536df370975)

---

**review**

[…] **[…] ** has 1 new finding to review.

[View full review in […] ](https://[…] .sh/orgs/by-id/01a2601f-8ea3-7215-8822-ab405c53d8d4/reviews/01a26038-9947-707d-8d4f-1b51540d4efb)

[…]


## Case 08 · reviewer 6f5969

**comment**

[…] Confidence Score: 5/5[…] **[Low impact]** The change appears safe to merge.

[…] Summary[…] Adds `total` to the activity summary.
- The summary output now includes all report deliveries.

[…] Reviews (1) · Last reviewed commit: ["Include a total in the activity summary"](https://github.com/1kwadwo/bench-[…] /commit/f869d7c350ead2a39bbb37b1e5b24aa4cbaa790a) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 08 · reviewer 7da735

**comment**

[…] No actionable comments were generated in the recent review.

[…] Walkthrough[…] **Changes: Summary total**

|Layer / File(s)|Summary|
|:---|:---|
|**Add total to summary** […] `reports.py`|The returned dictionary now includes `total`, calculated from the delivered and pending counts.|

[…] **Change:** Feature
[…] Merge Risk:[…] Minimal[…] · up to […] f869d[…] [View Merge Risk details in Change Stack](https://app.[…] .ai/change-stack/1Kwadwo/bench-[…] /pull/8/overview?scope=ghh_OusAJGA4HG8ljoOV0wJvVx8NmnZIjc2DdjmxOu0xZWA)
[…] Architecture risk:[…] Low[…] · up to […] f869d[…] The summary result contract now includes a total count, which the CLI exposes in its JSON output because it serializes the complete result.

The summary producer now provides total as delivered plus pending, and the CLI exposes that field in summary JSON because it serializes the full result.

**Changed areas:** `reports.py`

[…] Review details[…] **Systems and components**
- _observed_ — 1 changed file mapped to reports.py.

[…] Finishing Touches[…] Generate unit tests[…] - [ ] […] Commit to this branch
- [ ] […] Create a new PR

[…] - [ ] […] Autofix[…] · Keep fixing […] findings and required CI, and resolving merge conflicts
[…] Recent review info[…] Run configuration[…] - **Source mode**: Auto
- **Repository**: Unavailable
- **Branch**: Unavailable
- **File**: No configuration file from this repository applied
- **Commit**: Unavailable
- **Layers**: defaults
- **Review profile**: CHILL
- **Plan**: Advanced
- **Run ID**: `52d6f535-b653-4574-b208-387874c00181`

[…] Commits[…] Reviewing files that changed from the base of the PR and between 9b5ac64ab0d3ba414c5edec1e64fcdf8b3b19a1a and f869d7c350ead2a39bbb37b1e5b24aa4cbaa790a.

[…] Files selected for processing: 1[…] * `reports.py`

[…]


## Case 08 · reviewer d31be1

**comment**

[…] Confidence Score: 5/5[…] **[Low impact]** The PR appears safe to merge.

[…] Summary[…] `summary()` now returns `total` alongside `delivered` and `pending`.
- The summary response includes the total number of deliveries.

[…] Reviews (1) · Last reviewed commit: ["Include a total in the activity summary"](https://github.com/1kwadwo/bench-[…] /commit/f869d7c350ead2a39bbb37b1e5b24aa4cbaa790a) · [Reviewed by […] ](https://www.[…] .com/?utm_source=[…] &utm_medium=github&utm_campaign=review_private)[…]


## Case 08 · reviewer f87daa



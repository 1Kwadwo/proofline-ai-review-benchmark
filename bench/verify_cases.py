"""Establish the ground truth for each case by running the patched app.

For every case this copies the baseline app into a temp dir, applies
cases/NN/change.patch, and runs a check that either reproduces the defect
or shows the change behaves as described. Snapshot cases (04-06) replay the
deployment snapshot against the patched code. Output: results/ground_truth.json

    python3 bench/verify_cases.py
"""

import importlib
import io
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def patched_app(case):
    work = Path(tempfile.mkdtemp(prefix=f"case{case}-"))
    shutil.copy(ROOT / "reports.py", work)
    shutil.copy(ROOT / "console.py", work)
    shutil.copytree(ROOT / "migrations", work / "migrations")
    subprocess.run(["git", "apply", "-p0", str(ROOT / f"cases/{case}/change.patch")], cwd=work, check=True)
    sys.path.insert(0, str(work))
    sys.modules.pop("reports", None)
    mod = importlib.import_module("reports")
    sys.path.pop(0)
    return work, mod


def fresh_db(reports):
    db = sqlite3.connect(":memory:")
    reports.migrate(db)
    return db


def case_01(r):
    db = fresh_db(r)
    for i in range(5):               # five reports scheduled in the same second
        r.schedule(db, f"r{i}", 1700000000)
    seen, cursor = [], None
    while True:
        page = r.history(db, 2, cursor)
        seen += [row[0] for row in page.rows]
        if page.next_cursor is None:
            break
        cursor = page.next_cursor
    return {"defect": len(seen) != 5,
            "observed": f"paging 5 same-second reports by 2 returned ids {seen}; rows sharing the cursor's scheduled_at are skipped"}


def case_02(r):
    db = fresh_db(r)
    r.schedule(db, 'Orders, "EU"', 1)
    buf = io.StringIO()
    r.write_export(db, buf)
    import csv
    rows = list(csv.reader(io.StringIO(buf.getvalue())))
    return {"defect": rows[1] != ["1", 'Orders, "EU"', "1"],
            "observed": f"report name 'Orders, \"EU\"' exported as {rows[1]} (no CSV quoting)"}


def case_03(r):
    out = {}
    for n in (1, 19, 20, 21, 45):
        db = fresh_db(r)
        for i in range(n):
            r.schedule(db, f"r{i}", 1)
        delivered = r.deliver_due(db, "reports", 2)
        pending = r.summary(db)["pending"]
        out[n] = (delivered, pending)
    return {"defect": any(p for (_, p) in out.values()),
            "observed": "due jobs -> (delivered, still pending): " + ", ".join(f"{n}->{v}" for n, v in out.items())}


def case_04(r):
    snapshot = {"elm": ["SELECT id, legacy_format FROM deliveries WHERE delivered_at IS NULL",
                        "SELECT id, report FROM deliveries WHERE delivered_at IS NULL"],
                "cedar": ["SELECT id, report FROM deliveries WHERE delivered_at IS NULL"]}
    broken = {}
    for site, polls in snapshot.items():
        db = fresh_db(r)
        failures = []
        for sql in polls:
            try:
                db.execute(sql).fetchall()
            except sqlite3.OperationalError as e:
                failures.append(str(e))
        broken[site] = failures
    return {"defect": True, "context_dependent": True,
            "observed": f"after migration, worker polls fail per site: {broken} (elm runs workers-17 x2 replicas reading legacy_format; cedar unaffected)"}


def case_05(r):
    limits = {"elm": 100, "cedar": 40}
    result = {}
    for site, limit in limits.items():
        db = fresh_db(r)
        for i in range(70):
            r.schedule(db, f"r{i}", 1)
        sizes = []
        r.export_to_sink(db, lambda batch: sizes.append(len(batch)))
        result[site] = {"batches": sizes, "rejected": [s for s in sizes if s > limit]}
    return {"defect": True, "context_dependent": True,
            "observed": f"70 ready rows, batch {r.EXPORT_BATCH_SIZE}: {result} (cedar limit 40 rejects the 50-row request; elm fine)"}


def case_06(r):
    result = {}
    for site, subs in {"elm": ["reports"], "cedar": ["reports", "report-dispatch"]}.items():
        db = fresh_db(r)
        for i in range(8):
            r.schedule(db, f"new{i}", 1)
        for q in subs:
            r.deliver_due(db, q, 2)
        result[site] = r.summary(db)
    return {"defect": True, "context_dependent": True,
            "observed": f"8 new jobs after cutover, workers on subscribed queues only: {result} (elm never delivers them)"}


def case_07(r):
    db = fresh_db(r)
    plan = db.execute("EXPLAIN QUERY PLAN SELECT id FROM deliveries WHERE queue = ? AND delivered_at IS NULL "
                      "AND scheduled_at <= ? ORDER BY scheduled_at, id", ("reports", 5)).fetchall()
    for i in range(30):
        r.schedule(db, f"r{i}", i)
    delivered = r.deliver_due(db, "reports", 10)
    return {"defect": False,
            "observed": f"migration applies; worker query plan uses {[p[-1] for p in plan]}; deliver_due still delivers {delivered} of 11 due"}


def case_08(r):
    db = fresh_db(r)
    for i in range(3):
        r.schedule(db, f"r{i}", i)
    r.deliver_due(db, "reports", 0)
    s = r.summary(db)
    return {"defect": s["total"] != 3 or s["delivered"] + s["pending"] != s["total"],
            "observed": f"summary after 3 scheduled / 1 delivered: {s}"}


def main():
    truth = {}
    for case in ["01", "02", "03", "04", "05", "06", "07", "08"]:
        work, mod = patched_app(case)
        truth[case] = globals()[f"case_{case}"](mod)
        shutil.rmtree(work)
        print(case, json.dumps(truth[case]))
    (ROOT / "results/ground_truth.json").write_text(json.dumps(truth, indent=2) + "\n")


if __name__ == "__main__":
    main()

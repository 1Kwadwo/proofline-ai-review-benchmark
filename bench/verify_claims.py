"""Check reviewer claims that are not in the answer key (VALID-EXTRA vs FALSE).

    python3 bench/verify_claims.py   -> results/claim_checks.json
"""

import json
import sqlite3
import tempfile
import threading
import time
from pathlib import Path

from verify_cases import patched_app, fresh_db, ROOT


def history_needs_sort():
    _, r = patched_app("01")
    db = fresh_db(r)
    plan = db.execute("EXPLAIN QUERY PLAN SELECT id, report, scheduled_at FROM deliveries "
                      "WHERE scheduled_at < ? ORDER BY scheduled_at DESC, id DESC LIMIT ?", (5, 3)).fetchall()
    details = [p[-1] for p in plan]
    return {"claim": "01: history now scans + sorts without an index",
            "verdict": "VALID-EXTRA" if any("TEMP B-TREE" in d or d.startswith("SCAN") for d in details) else "FALSE",
            "evidence": details}


def export_holds_read_lock(case="02"):
    _, r = patched_app(case)
    path = Path(tempfile.mkdtemp()) / "db.sqlite"
    db = sqlite3.connect(path)
    r.migrate(db)
    for i in range(3):
        r.schedule(db, f"r{i}", i)
    result = {}

    class SlowOut:
        def write(self, s):
            time.sleep(1.5)

    def writer():
        time.sleep(2.0)  # after the header write, while rows are being streamed
        other = sqlite3.connect(path, timeout=0.5)
        try:
            r.schedule(other, "concurrent", 9)
            result["schedule"] = "ok"
        except sqlite3.OperationalError as e:
            result["schedule"] = str(e)

    t = threading.Thread(target=writer)
    t.start()
    r.write_export(db, SlowOut())
    t.join()
    if case != "02":
        return result["schedule"]
    control = export_holds_read_lock("07")  # case 07 leaves write_export unchanged (fetchall)
    return {"claim": "02: streaming keeps a read lock while output blocks, so schedule/work can fail",
            "verdict": "VALID-EXTRA" if "locked" in result["schedule"] else "FALSE",
            "evidence": f"concurrent schedule during slow streamed export (0.5s busy timeout): {result['schedule']}; same test on unchanged fetchall export: {control}"}


def migration_race(case, sql_error):
    _, r = patched_app(case)
    path = Path(tempfile.mkdtemp()) / "db.sqlite"
    a = sqlite3.connect(path)
    # Bring the DB to version 1 only (baseline), as an existing deployment would be.
    a.executescript((ROOT / "migrations/001_initial.sql").read_text() + "PRAGMA user_version = 1;")
    b = sqlite3.connect(path)
    # Both processes read version 1 before either migrates, then run migrate().
    assert a.execute("PRAGMA user_version").fetchone()[0] == 1
    assert b.execute("PRAGMA user_version").fetchone()[0] == 1
    mig = sorted((Path(r.__file__).parent / "migrations").glob("002_*.sql"))[0].read_text()
    a.executescript(f"BEGIN;\n{mig}\nPRAGMA user_version = 2;\nCOMMIT;")
    try:
        b.executescript(f"BEGIN;\n{mig}\nPRAGMA user_version = 2;\nCOMMIT;")
        outcome = "second migration succeeded"
    except sqlite3.OperationalError as e:
        outcome = str(e)
    return {"claim": f"{case}: two console processes that both read version 1 can fail the second one",
            "verdict": "VALID-EXTRA (pre-existing in migrate(), exposed by any new migration)" if sql_error in outcome else "FALSE",
            "evidence": f"interleaved version check then migration: {outcome}"}


def main():
    checks = [history_needs_sort(), export_holds_read_lock(),
              migration_race("04", "no such column"), migration_race("07", "already exists")]
    for c in checks:
        print(json.dumps(c))
    (ROOT / "results/claim_checks.json").write_text(json.dumps(checks, indent=2) + "\n")


if __name__ == "__main__":
    main()

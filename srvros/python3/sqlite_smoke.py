"""Write a new fixture or verify it from a fresh interpreter after a remount."""
import os
import sqlite3
import sys


def check(db):
    assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    assert db.execute("SELECT id, name, data FROM sources ORDER BY id").fetchall() == [
        (1, "samurai", b"src\0one"), (2, "pkgconf", bytes(range(256)) * 32)]


def run(mode, path):
    assert "_sqlite3" in sys.builtin_module_names
    assert sqlite3.sqlite_version == "3.53.1"
    assert sqlite3.threadsafety == 0
    if mode == "write" and os.path.exists(path):
        raise SystemExit("use a new database for the write check")
    if mode == "read" and not os.path.isfile(path):
        raise SystemExit("missing database after remount")
    db = sqlite3.connect(path)
    try:
        assert not hasattr(db, "load_extension")
        assert db.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        assert db.execute("PRAGMA synchronous").fetchone() == (2,)
        if mode == "write":
            db.execute("CREATE TABLE sources(id INTEGER PRIMARY KEY, name TEXT, data BLOB)")
            db.executemany("INSERT INTO sources(name, data) VALUES (?, ?)",
                           [("samurai", b"src\0one"), ("pkgconf", bytes(range(256)) * 32)])
            db.commit()
            db.execute("DELETE FROM sources")
            db.rollback()
        check(db)
    finally:
        db.close()
    print("CPYTHON_SQLITE_" + mode.upper() + "_OK")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("write", "read"):
        raise SystemExit("usage: sqlite_smoke.py write|read DATABASE")
    run(sys.argv[1], sys.argv[2])

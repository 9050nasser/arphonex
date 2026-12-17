"""Verify PostgreSQL arphonex_encode against test_vectors.json & benchmark B-Tree search."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL_FILE = ROOT / "sql" / "arphonex_postgres.sql"
VECTORS_FILE = ROOT / "test_vectors.json"

CONTAINER = "nx-postgres"
PG_USER = "postgres"
TEST_DB = "arphonex_test"


def run_psql(sql: str, db: str = TEST_DB) -> str:
    proc = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            CONTAINER,
            "psql",
            "-U",
            PG_USER,
            "-d",
            db,
            "-v",
            "ON_ERROR_STOP=1",
            "-t",
            "-A",
        ],
        input=sql,
        text=True,
        encoding="utf-8",
        capture_output=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"psql failed:\n{proc.stderr}")
    return proc.stdout.strip()


def sql_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def main() -> None:
    vectors = json.loads(VECTORS_FILE.read_text(encoding="utf-8"))

    # 1. Create clean temporary database
    run_psql(f"DROP DATABASE IF EXISTS {TEST_DB};", db="postgres")
    run_psql(f"CREATE DATABASE {TEST_DB};", db="postgres")

    try:
        # 2. Install ArPhonex SQL functions
        run_psql(SQL_FILE.read_text(encoding="utf-8"))
        print("[OK] Installed arphonex_encode() in PostgreSQL 16")

        # 3. Build batch verification query for all test_vectors.json cases
        checks: list[tuple[str, str, int, bool, str]] = []
        for c in vectors["equivalent_pairs"]:
            checks.append((c["a"], c["expected"], 8, True, f"equiv_a:{c['category']}"))
            checks.append((c["b"], c["expected"], 8, True, f"equiv_b:{c['category']}"))
        for c in vectors["negative_pairs"]:
            checks.append((c["a"], c["expected_a"], 8, True, f"neg_a:{c['category']}"))
            checks.append((c["b"], c["expected_b"], 8, True, f"neg_b:{c['category']}"))
        for c in vectors["single_cases"]:
            checks.append(
                (
                    c["input"],
                    c["expected"],
                    c["max_length"],
                    c["per_word"],
                    f"single:{c['category']}",
                )
            )

        rows_sql = ",\n".join(
            f"({idx}, {sql_quote(inp)}, {sql_quote(exp)}, {ml}, {'true' if pw else 'false'}, {sql_quote(lbl)})"
            for idx, (inp, exp, ml, pw, lbl) in enumerate(checks, start=1)
        )
        verify_sql = f"""
        WITH cases(id, inp, expected, max_len, pw, label) AS (
            VALUES
            {rows_sql}
        ),
        results AS (
            SELECT
                id, label, inp, expected,
                arphonex_encode(inp, max_len, pw) AS actual
            FROM cases
        )
        SELECT id || '|' || label || '|' || expected || '|' || actual
        FROM results
        WHERE actual IS DISTINCT FROM expected;
        """
        mismatches = run_psql(verify_sql)
        if mismatches:
            print("[FAIL] PostgreSQL mismatches found:")
            print(mismatches)
            sys.exit(1)
        print(f"[OK] PostgreSQL passed 100% of Golden Test Suite ({len(checks)} assertions)")

        # 4. Live B-Tree Index & Two-Stage Search demo on 100,000 Arabic rows
        bench_sql = """
        CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;

        CREATE TABLE citizens (
            id serial PRIMARY KEY,
            full_name text NOT NULL,
            name_phonex text GENERATED ALWAYS AS (arphonex_encode(full_name)) STORED
        );

        INSERT INTO citizens (full_name)
        SELECT
            (ARRAY['محمد','أحمد','إبراهيم','مصطفى','عبد الله','عبد الرحمن','السيد','يوسف','رمضان','قاسم','فاطمة','إلهام','فؤاد','وائل','خالد','حامد','جمال','أبو بكر'])[1 + (g % 18)]
            || ' ' ||
            (ARRAY['الشافعي','المصري','الحسيني','عبد العزيز','منصور','سليمان','العربي','عبد الفتاح','إسماعيل','محمود'])[1 + ((g / 18) % 10)]
        FROM generate_series(1, 100000) AS g;

        CREATE INDEX idx_citizens_phonex ON citizens (name_phonex);
        ANALYZE citizens;
        """
        run_psql(bench_sql)
        print("[OK] Populated 100,000 rows with GENERATED column + B-Tree index")

        # Run EXPLAIN ANALYZE on a misspelled query: "ابرهيم شافعي" -> matches "إبراهيم الشافعي"
        explain = run_psql(
            """
            EXPLAIN (ANALYZE, BUFFERS false, TIMING true)
            SELECT full_name, levenshtein(full_name, 'ابرهيم شافعي') AS edit_dist
            FROM citizens
            WHERE name_phonex = arphonex_encode('ابرهيم شافعي')
            ORDER BY edit_dist ASC
            LIMIT 5;
            """
        )
        print("\n--- PostgreSQL Two-Stage Search (100,000 rows) ---")
        print(explain)

    finally:
        run_psql(f"DROP DATABASE IF EXISTS {TEST_DB};", db="postgres")
        print(f"\n[OK] Cleaned up temporary database '{TEST_DB}'")


if __name__ == "__main__":
    main()

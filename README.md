# ArPhonex

[![CI](https://github.com/9050nasser/arphonex/actions/workflows/ci.yml/badge.svg)](https://github.com/9050nasser/arphonex/actions/workflows/ci.yml)
[![Live Playground](https://img.shields.io/badge/Playground-Live%20Demo-0f766e)](https://9050nasser.github.io/arphonex/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Parity](https://img.shields.io/badge/Parity-Python%20%7C%20PG16%20%7C%20MySQL%20%7C%20JS%20%7C%20PHP%20%7C%20Go%20%7C%20C%23-4338ca)](test_vectors.json)

**Lightweight, deterministic, $O(n)$ Arabic phonetic encoding for database indexing and fuzzy search.**

ArPhonex converts Arabic names and words into compact uppercase ASCII phonetic keys (`إبراهيم` / `ابرهيم` → `ABRHM`, `عبد الله` / `عبدالله` → `ABDLH`, `فؤاد` / `فواد` → `FD`) so you can index millions of Arabic records with a standard **B-Tree index** in PostgreSQL, MariaDB, or SQLite — with **zero external dependencies**.

> **Cross-language parity:** Python, PostgreSQL 16 (PL/pgSQL), JavaScript, and PHP all pass 100% of the same language-agnostic Golden Test Suite ([`test_vectors.json`](test_vectors.json) — 127 assertions).

---

## Why ArPhonex?

Searching Arabic names in production databases is notoriously fragile:
- Hamza & orthographic variants (`أحمد`/`احمد`, `مصطفى`/`مصطفي`, `فاطمة`/`فاطمه`)
- Compound name spacing (`عبد الله`/`عبدالله`, `أبو بكر`/`ابوبكر`)
- Definite articles (`السيد`/`سيد`, `الشافعي`/`شافعي`)
- Phonetic & dialectal typos (`قاسم`/`كاسم`, `رمضان`/`رمدان`, `منذر`/`منزر`, `ناصر`/`ناسر`)

Classic Soundex/Metaphone were designed for English, while full-table Levenshtein scans are too slow and LLM/embedding pipelines are overkill for name matching. ArPhonex gives you **sub-millisecond B-Tree candidate generation** that pairs cleanly with Levenshtein re-ranking (**Two-Stage Search**).

---

## Benchmarks

### Accuracy vs. Baselines (`python evaluate.py`)
Evaluated on 90 labeled Arabic name pairs (45 true phonetic/orthographic variants + 45 hard negative pairs):

| Algorithm | Precision | Recall | F1-Score | False Positive Rate |
| :--- | :---: | :---: | :---: | :---: |
| Simple Normalization | 100.00% | 17.78% | 30.19% | 0.00% (0/45) |
| Classic Arabic Soundex | 70.97% | 48.89% | 57.89% | 20.00% (9/45) |
| **ArPhonex v0.2** | **97.83%** | **100.00%** | **98.90%** | **2.22% (1/45)** |

### Large-Scale Real-World Evaluation (`python benchmarks/large_scale_eval.py`)
Evaluated on **52,154 unique real Arabic names** ([`datasets/arabic_names_52k.txt`](datasets/arabic_names_52k.txt)) with **50,000 noisy realistic queries** (missing hamzas/diacritics, `ة`/`ه`, `ى`/`ي`, `ق`/`ك`, `ص`/`س`, `ذ`/`ز`, `ض`/`د`, `ط`/`ت`, compound spacing & `ال` variations):

| Algorithm | Recall (50k queries) | Avg Candidates | P99 Bucket | Max Bucket | Scan Skipped | Throughput (Python) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| Simple Normalization | 79.68% | 1.3 | 3 | 10 | 99.998% | 753,110 names/s |
| Classic Arabic Soundex | 89.89% | 53.1 | 64 | 323 | 99.992% | 258,107 names/s |
| **ArPhonex v0.2** | **99.86%** | **13.6** | **29** | **96** | **99.995%** | **317,695 names/s** |

### Performance
- **Python (`python benchmark.py`):** **162,171 full 3-word Arabic names/sec** (`6.17 µs/name`), verified linear $O(n)$ scaling up to 300,000-char strings.
- **PostgreSQL 16 (`python sql/test_postgres.py`):** Two-Stage Search (`arphonex_encode` B-Tree index + `levenshtein` ranking) across **100,000 Arabic full names** executes in **1.55 ms** (`0.11 ms` index lookup).

---

## Quick Start

### Python (`pip install arphonex`)
```python
from arphonex import encode, match, similarity, search

encode("إبراهيم")                                # "ABRHM"
encode("Ibrahim", cross_script=True)             # "ABRHM" (Cross-Script!)
match("عبد الرحمن", "Abdelrahman", cross_script=True)  # True
similarity("إبراهيم", "ابرهيم")                  # 0.9143
search("Nasser", ["ناصر محمد", "خالد علي"], cross_script=True)
```

### CLI (included with `pip install arphonex`)
```bash
arphonex "عبد الله الشافعي"              # ABDLH XFA
arphonex -x -c "إبراهيم" "Ibrahim"       # MATCH | A=ABRHM | B=ABRHM | similarity=0.7000
```

### PostgreSQL (Two-Stage Search with B-Tree Index)
Load [`sql/arphonex_postgres.sql`](sql/arphonex_postgres.sql) into your database:

```sql
CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;

CREATE TABLE citizens (
    id serial PRIMARY KEY,
    full_name text NOT NULL,
    name_phonex text GENERATED ALWAYS AS (arphonex_encode(full_name)) STORED
);

CREATE INDEX idx_citizens_phonex ON citizens (name_phonex);

-- Stage 1: Fast B-Tree lookup on phonetic key
-- Stage 2: Exact ranking with Levenshtein distance
SELECT full_name, levenshtein(full_name, 'ابرهيم شافعي') AS edit_dist
FROM citizens
WHERE name_phonex = arphonex_encode('ابرهيم شافعي')
ORDER BY edit_dist ASC
LIMIT 5;
```

### JavaScript / Browser
```js
const { encode } = require("./web/arphonex.js");

console.log(encode("ناصر")); // "NSR"
console.log(encode("ناسر")); // "NSR"
```

### PHP (Laravel / Composer)
```php
use ArPhonex\ArPhonex;

ArPhonex::encode("إبراهيم"); // "ABRHM"
ArPhonex::encode("ابرهيم");  // "ABRHM"
```

### PostgreSQL Extension Installation (PGXS)
```bash
cd sql && make && sudo make install
```
Then inside PostgreSQL:
```sql
CREATE EXTENSION arphonex;
```

### Interactive Web Playground
Try it live at **https://9050nasser.github.io/arphonex/** (or open [`web/index.html`](web/index.html) locally) to visualize the 4-stage pipeline, compare two names, and test Two-Stage Search live.

---

## Repository Structure

| Path | Description |
| :--- | :--- |
| [`SPEC.md`](SPEC.md) | Language-agnostic ArPhonex v0.2 algorithm specification |
| [`test_vectors.json`](test_vectors.json) | Golden Test Suite shared across all implementations |
| [`arphonex.py`](arphonex.py) | Reference Python implementation (zero dependencies) |
| [`test_arphonex.py`](test_arphonex.py) | Pytest suite driven by `test_vectors.json` |
| [`sql/arphonex_postgres.sql`](sql/arphonex_postgres.sql) | Pure PL/pgSQL PostgreSQL implementation (`IMMUTABLE PARALLEL SAFE`) |
| [`sql/test_postgres.py`](sql/test_postgres.py) | Live PostgreSQL parity & 100k-row B-Tree benchmark |
| [`web/arphonex.js`](web/arphonex.js) | Universal JavaScript implementation (Browser + Node.js) |
| [`web/index.html`](web/index.html) | Interactive RTL Arabic Web Playground |
| [`benchmark.py`](benchmark.py) | 100,000-name throughput & $O(n)$ linearity benchmark |
| [`evaluate.py`](evaluate.py) | Precision / Recall / F1 evaluation vs. Arabic Soundex |

---

## License

MIT — see [`LICENSE`](LICENSE).

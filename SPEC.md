# ArPhonex v0.2 — Arabic Phonetic Matching Algorithm Specification

## 1. Objective
Implement **ArPhonex**, a lightweight, deterministic, language-agnostic phonetic encoding algorithm for Arabic names and words. It converts Arabic text into a compact ASCII phonetic key suitable for database indexing (PostgreSQL, MariaDB, SQLite) and fuzzy search candidate generation.

## 2. Design Constraints
- **Time Complexity:** Strict $O(n)$ per input string.
- **Dependencies:** Zero external dependencies (Python standard library only).
- **Output Format:** Uppercase ASCII string, maximum length `8` characters per word by default (configurable via `max_length: int = 8`).
- **Determinism:** Identical phonetic variants must always produce the exact same key.

---

## 3. Algorithm Pipeline (4 Stages)

### Stage 1: Cleaning & Orthographic Normalization
1. **Remove Diacritics & Tatweel:** Strip all Arabic diacritical marks (Unicode `U+064B` to `U+065F`, `U+0670`) and Tatweel (`ـ`, `U+0640`).
2. **Orthographic & Extended Variant Normalization:** Apply exact character replacements *before* prefix/article processing to guarantee determinism:
   - `أ`, `إ`, `آ`, `ٱ` -> `ا`
   - `ة`, `ہ` (`U+06C1`), `ھ` (`U+06BE`) -> `ه`
   - `ى`, `ی` (`U+06CC`) -> `ي`
   - `ؤ`, `ئ` -> `ء`
   - `ک` (`U+06A9`) -> `ك`
3. **Remove Non-Arabic Characters & Normalize Whitespace:** Replace all non-Arabic characters (punctuation, Latin text, ASCII and Arabic-Indic digits `٠-٩`, symbols) with a space, then split into normalized tokens.

### Stage 2: Compound Prefix Merging & Definite Article (`ال`) Stripping
1. **Merge Compound Prefixes:** Combine common compound prefixes with the immediately following word (after normalization):
   - `عبد` + next -> `عبد<next>`
   - `ابو` / `ابي` + next -> `ابو<next>`
   - `ام` + next -> `ام<next>`
   - `ذو` / `ذي` + next -> `ذو<next>`
2. **Strip Definite Article (`ال`):** For each word, if it starts with `ال`, has length `> 3`, and is not `"الله"`, remove the leading `ال`.

### Stage 3: Phonetic Mapping
Map each normalized Arabic character to its phonetic ASCII group:

| Code | Arabic Characters | Notes |
| :--- | :--- | :--- |
| `A` | `ا`, `ع`, `ء` | Glottal / pharyngeal |
| `B` | `ب` | Bilabial |
| `T` | `ت`, `ط` | Dental / emphatic T |
| `S` | `س`, `ص`, `ث` | Sibilants |
| `J` | `ج` | Soft/hard J |
| `X` | `ش` | Separated from `ج` to avoid false positives |
| `H` | `ح`, `ه` | Pharyngeal / glottal H |
| `G` | `خ`, `غ` | Velar / uvular (separated from `ح`/`ه`) |
| `D` | `د`, `ض` | Dental / emphatic D |
| `Z` | `ز`, `ذ`, `ظ` | Voiced sibilants / interdentals |
| `R` | `ر` | Trill |
| `F` | `ف` | Labiodental |
| `K` | `ك`, `ق` | Velar / uvular stops |
| `L` | `ل` | Lateral |
| `M` | `م` | Bilabial nasal |
| `N` | `ن` | Alveolar nasal |
| `W` | `و` | Retained only if first character |
| `Y` | `ي` | Retained only if first character |

### Stage 4: Compression & Truncation
1. **Preserve First Character:** Encode the first character using the Stage 3 table and keep it unconditionally (even if it is `ا`, `و`, `ي`, or `ء`).
2. **Drop Internal Vowels/Longs & Internal Hamza:** For all subsequent characters (`index >= 1`), skip `ا`, `و`, `ي`, and `ء`.
3. **Deduplicate Adjacent Codes:** Collapse consecutive identical phonetic codes into a single character (e.g., `MM` -> `M`).
4. **Truncate:** Slice the resulting key to `max_length` (default: `8`).
5. **Multi-word Handling:** Controlled by `per_word: bool = True`:
   - `True`: Encode each word independently and join with a single space (`" "`).
   - `False`: Concatenate words and encode as a single phonetic key truncated to `max_length`.

---

## 4. Test Vectors

| Input A | Input B | Expected Output (Both) |
| :--- | :--- | :--- |
| `إبراهيم` | `ابرهيم` | `ABRHM` |
| `مصطفى` | `مصطفي` | `MSTF` |
| `عبد الله` | `عبدالله` | `ABDLH` |
| `السيد` | `سيد` | `SD` |
| `محممد` | `مُحَمَّد` | `MHMD` |
| `يوسف` | `يسف` | `YSF` |
| `رمضان` | `رمدان` | `RMDN` |
| `قاسم` | `كاسم` | `KSM` |
| `منذر` | `منزر` | `MNZR` |
| `إلهام` | `الهام` | `HM` |
| `فؤاد` | `فواد` | `FD` |
| `وائل` | `وايل` | `WL` |
| `علاء` | `علا` | `AL` |

### Negative Test Vectors (Must NOT Match)
- `حامد` (`HMD`) != `خالد` (`GLD`)
- `جمال` (`JML`) != `شمال` (`XML`)
- `عبد الرحمن` (`ABDLRHMN`) != `عبد الرحيم` (`ABDLRHM`)

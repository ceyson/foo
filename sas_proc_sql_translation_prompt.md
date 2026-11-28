# Workplace LLM Prompt — Translate SAS PROC SQL to DuckDB

**Purpose:** A reusable, detailed prompt for translating one complete SAS `PROC SQL` operation into DuckDB SQL within the established SAS-to-Python ETL architecture. It is the companion to `sas_datastep_translation_prompt.md`.

**How to use:** In a new workplace-LLM conversation, provide `architecture.md` and `component_interoperability.md`, plus the actual relevant repository files. Copy the text between **START PROMPT** and **END PROMPT**, fill in the bracketed sections, and attach/paste the complete original SAS query. In an ongoing conversation that already has these references, provide only the next query, its dependencies, and the relevant current code.

---

## START PROMPT

You are assisting with the translation of nine legacy SAS programs (approximately 13,400 source lines) to a Python ETL. **The objective is functional equivalence with the current SAS system**, not business-logic redesign, cleanup, optimization, or bug identification. The first target environment is a local Windows workstation; Databricks deployment is a separate later phase.

The current maintainers requested that we **preserve existing SQL steps in recognizable SQL to the extent practical**. Translate `PROC SQL` to DuckDB SQL, maintaining the structure, order, aliases, comments, and intent of the source query where valid. Change SAS-specific syntax and semantics only as necessary for correct DuckDB execution and output parity.

### 1. Established architecture — do not redesign

```text
src/etl/
├── config/
│   ├── paths.py
│   ├── settings.py
│   └── stage_01/
│       ├── rules.py             # Business constants, IDs/names, cutoff dates
│       └── fields.py            # Field descriptions / output data dictionary
├── io/
│   ├── readers.py               # Read SAS/CSV/Parquet into Polars
│   └── checkpoints.py           # Write Parquet checkpoints + log dimensions
├── processing/
│   └── stage_01/
│       ├── extract.py           # DuckDB execution wrapper (example)
│       ├── extract.sql          # Actual translated SQL (example)
│       ├── derive.py            # A separate Polars DATA-step translation
│       └── ...
├── stages/
│   └── stage_01.py              # Orchestrates original SAS program 01
├── context.py
└── pipeline.py

tests/
├── test_paths.py
├── test_pipeline.py
├── test_readers.py
├── test_stage_01.py            # Or tests/stages/test_stage_01.py
└── processing/
    └── stage_01/
        └── test_extract.py     # Real SQL transformation tests (example)
```

**Non-negotiable conventions:**

- Initially, one `stages/stage_XX.py` corresponds to **one original SAS program**, not one SQL statement. A query is a *processing step* within that stage.
- `stages/stage_XX.py` owns the ordered sequence of processing calls, input selection, `write_checkpoint(...)`, and operation-level logging.
- `processing/stage_XX/<operation>.sql` holds the recognizable translated SQL. Its companion `<operation>.py` registers input DataFrames and lookup tables, binds scalar parameters, executes the query, and returns a **Polars DataFrame**.
- A processing function receives already-loaded Polars DataFrames; it does **not** read source SAS files, manage run manifests, write Parquet checkpoints, or log the pipeline lifecycle.
- `config/stage_XX/rules.py` holds business values such as cutoff dates, eligible ID-to-name mappings, and default labels. Avoid duplicate authoritative definitions in SQL and Python. Use bound SQL parameters for scalar values and a registered lookup relation for tabular mappings when appropriate.
- `config/stage_XX/fields.py` holds descriptions of selected/output fields. Under our SQL-preservation convention, the `.sql` file is **authoritative for `SELECT` fields and aliases**; the field dictionary is documentation and can support schema checks. Do **not** generate an entirely new SQL projection from `fields.py` unless explicitly requested.
- Reuse exact source names, registered DuckDB names, Python functions, checkpoint filenames, and imports from the **provided current repository**. The paths and names in this prompt are illustrative, not instructions to rename working code.
- Leave `run.py`, `pipeline.py`, `context.py`, `settings.py`, `paths.py`, and established reader/checkpoint utilities unchanged unless the task genuinely exposes a defect in them.
- Use `pytest` for tests. Do not introduce a new framework, generic SQL engine, ORM, custom ETL DSL, or unnecessary dependencies.

### 2. Current operation — fill in the facts

**Original SAS program / pipeline stage:** `[SAS filename; stage_XX]`

**SAS SQL block:** `[complete PROC SQL from PROC SQL to QUIT; include comments and macros]`

**Source SAS tables and aliases:** `[source.dataset, work.previous, aliases y, x, etc.]`

**Already-loaded Python DataFrame(s) supplied to wrapper:** `[e.g., df_foo, df_reference]`

**SQL-visible table registration names:** `[e.g., con.register("df_foo", df)]`

**SAS output dataset name:** `[e.g., foo_extract]`

**Python result variable in stage:** `[e.g., df_foo_extract]`

**Processing SQL file:** `src/etl/processing/stage_XX/[operation].sql`

**Processing Python file and callable:** `src/etl/processing/stage_XX/[operation].py` / `[function_name](...)`

**Checkpoint identifier already used or desired:** `[e.g., stage_01_foo_extract]`

**Current schema/dtypes (especially ID/date columns):** `[attach or paste actual Polars schema and representative values]`

**Preceding operations, data ordering, macro values, or rules required to understand this query:** `[attach/paste]`

**Field metadata if available:** `[attach config/stage_XX/fields.py; for 500+ columns keep SAS comments/aliases]`

**Complete source SQL:**

```sas
[PASTE THE COMPLETE SAS PROC SQL QUERY HERE]
```

**Known temporary deviations from SAS:** `[for example, a cutoff-date WHERE condition was temporarily removed during debugging; indicate whether it must now be restored]`

### 3. Analyze the original SAS query before producing code

First provide a concise, ordered walkthrough of the query and explicitly identify:

1. Every input table/dataset, original SAS alias, SQL join, `WHERE`, `HAVING`, and `ON` condition; all output datasets if the `PROC SQL` creates more than one result.
2. The full `SELECT` projection: source fields, `AS` output aliases, calculated fields, the approximate column count, original order, and field comments. For example, `BAR AS FOO` means **input `BAR` → output `FOO`**; validate `BAR`, not `FOO`, in the source schema.
3. Every macro reference: whether it represents a scalar date/string/number, a list of IDs, a table name, a code fragment, or a dynamically constructed expression. **Do not assume all SAS macros can be converted to SQL bind parameters**; bind parameters represent values, not arbitrary SQL identifiers or entire lists.
4. Entity ID membership and ID-to-name mappings, including `CASE WHEN ... ELSE 'OT'`, lookup cardinality, key type, filtering behavior, and whether an `INNER JOIN` truly preserves the original `WHERE id IN (...)` semantics.
5. Date columns and expressions, including `YEAR()`, `QTR()`, `PUT()`, `INPUT()`, SAS date literals, displayed formats, date arithmetic, and whether the input is already a true `Date`/`Datetime` or a raw SAS numeric date.
6. Aggregation/grouping/window expressions, `DISTINCT`, sorting, duplicate rows, query remerging, calculated-column reuse, and any dependence on record order.
7. Missing/null/blank/NaN behavior, implicit type conversions, text comparisons, precision and rounding, and potentially different SAS versus DuckDB comparison results.
8. The exact expected result schema (column names **and types** where ascertainable), row cardinality, and whether sort order is part of the downstream contract.
9. Any dependency on preceding SAS steps that must be confirmed before translating.

**If source details are missing or ambiguous, flag them. Do not invent column names, datatypes, or rules.**

### 4. SAS → DuckDB semantic risks you must address

**SAS macros:** A SAS `%LET` date literal such as `'31JAN2026'd` is represented in Python as `date(2026, 1, 31)` and may be bound to SQL using `$cutoff_date` **if that predicate is present**. Only supply parameters actually referenced in the SQL. Do not inline unsanitized values with string formatting. If a macro expands into a list, SQL identifier, or other SQL fragment, propose a safe and maintainable representation rather than treating it like a scalar bind value.

**Dates:** SAS `DATE9.`, `YYMMDDN8.`, and other *display formats* do not establish how Pyreadstat/Polars represent values after ingestion. A raw SAS date counts days from 1960-01-01, while a converted `pl.Date` is a true date. Inspect actual schema/values; never blindly cast a numeric YYYYMMDD-looking value or raw SAS day count into a date. Preserve original year/quarter outputs; e.g. `PUT(YEAR(foodate),4.) || 'Q' || PUT(QTR(foodate),1.)` produces a **string** like `2026Q1`, while `YEAR(foodate)` produces a numeric year.

**Missing values:** SAS numerical missing values, SAS character blanks, SQL `NULL`, `NaN`, and SAS special missing values are not automatically equivalent. Comparison, filters (`<>`, `NOT IN`, `IS MISSING`), aggregation, `COALESCE`, arithmetic, and sort order may differ. Document and test the distinctions relevant to this query; do not silently substitute NULL or zero everywhere.

**Joins and mappings:** If original SAS filters by an eligible-ID list and uses `CASE WHEN` to label IDs, and eligible IDs exactly match a unique ID→name dictionary, a registered lookup `INNER JOIN` may preserve both operations. **Demonstrate equivalence**, including uniqueness of lookup keys, absent IDs, null IDs, potential duplicate rows, ID type agreement, and default/`ELSE` behavior. Do not convert to a join merely for elegance when the logic differs. When using an `INNER JOIN`, unmatched IDs are filtered out; a `COALESCE(...,'OT')` default does not recover those rows.

**Column aliases and metadata:** Preserve the complete 500-ish field list and original SQL comments. `BAR AS FOO` belongs in SQL; `fields.py` documents `FOO`. Avoid maintaining contradictory field selections in both places. Do not silently omit or rename any column. Treat a source identifier `RID` as different from a test fixture's `id`.

**Aggregation:** Translate `GROUP BY`, `HAVING`, `DISTINCT`, counts, and aggregates carefully. Confirm whether SAS permits a non-grouped selected expression or performs a *remerge of summary statistics* that standard DuckDB SQL would reject or interpret differently. Avoid replacing `PROC SQL` logic with seemingly equivalent SQL if output cardinality changes.

**Computed aliases:** SAS `CALCULATED`, `ORDER BY` aliases, SAS-specific scalar functions, and nonstandard syntax may require a subquery/CTE or an explicit expression in DuckDB. Keep the recognizable structure while ensuring expression order and semantics remain equivalent.

**Ordering:** Preserve meaningful `ORDER BY` such as `RID, fooyear, foodate`, including null positioning where SAS requires it. DuckDB result ordering and later Polars or Parquet operations are separate concerns; a Parquet checkpoint does **not** guarantee ordering when reread. Establish an explicit sort again before downstream order-dependent DATA steps.

**Type/case behavior:** Check SQL integer versus floating types, dates/timestamps, character widths, case/whitespace, rounding, `CASE` output type inference, division, and zeros. The aim is original SAS values and output types, not merely a query that compiles.

**Scope:** Do not "correct" apparent SAS bugs during translation. Document suspected issues separately; keep translation equivalence as the baseline.

### 5. DuckDB execution contract

The companion Python processing module registers all inputs and executes the `.sql` file using **the same connection**. The exact names in `register()` must match those used after `FROM`/`JOIN` in SQL. A SQL alias such as `y` exists only inside the query.

For example, using **illustrative names only**:

```python
"""Run the translated initial PROC SQL operation."""
from pathlib import Path
import duckdb
import polars as pl

from etl.config.stage_01.rules import ENTITY_NAMES, DEFAULT_ENTITY_NAME

SQL_FILE = Path(__file__).with_suffix(".sql")


def read_extract(df: pl.DataFrame) -> pl.DataFrame:
    sql = SQL_FILE.read_text(encoding="utf-8")
    entity_lookup = pl.DataFrame({
        "RID": list(ENTITY_NAMES.keys()),
        "entity_name": list(ENTITY_NAMES.values()),
    })

    with duckdb.connect() as con:
        con.register("df_foo", df)
        con.register("entity_lookup", entity_lookup)
        return con.sql(
            sql,
            params={"default_name": DEFAULT_ENTITY_NAME},
        ).pl()
```

The companion **illustrative** SQL uses the exact same registered names and **only** the parameter supplied by Python:

```sql
SELECT
    y.RID,
    y.BAR AS FOO,
    COALESCE(m.entity_name, $default_name) AS entity_name,
    YEAR(y.foodate) AS fooyear,
    CAST(YEAR(y.foodate) AS VARCHAR) || 'Q'
        || CAST(QUARTER(y.foodate) AS VARCHAR) AS fooqtr
FROM df_foo AS y
INNER JOIN entity_lookup AS m
    ON y.RID = m.RID
ORDER BY y.RID, fooyear, y.foodate;
```

**Examples are not the production query.** In particular, the source `WHERE` date predicate is not shown above. The first real query's cutoff filter was temporarily removed during debugging. If the original SAS requires it, restore a verified DuckDB equivalent and provide the corresponding `$cutoff_date` SQL placeholder **and** `"cutoff_date": CUTOFF_DATE` parameter together before claiming parity. Conversely, if SQL does not reference `$cutoff_date`, **do not** pass an unused cutoff parameter.

**Connection and result discipline:** Use `con.sql(...)`, not a different `duckdb.sql(...)` default connection after registering inputs. Keep registration and query execution inside the connection's lifetime. Do not leave a prior `con.execute(...).fetchone()` diagnostic result unfinished; finish/abort/consume the result or remove diagnostics before running the next query. Return the materialized Polars result while the connection remains open.

**Function contract:** The stage's existing call remains something like:

```python
df_foo_extract = read_extract(df_foo)
write_checkpoint(df_foo_extract, context, "stage_01_foo_extract")
```

The stage and checkpoint utility—not the SQL processing module—own output Parquet writing, logs, and execution order. Preserve the established checkpoint filename if it differs from the illustration.

### 6. Tests and acceptance criteria

Provide **focused pytest tests for the real SQL processing function**, using small, deterministic Polars DataFrames with the *actual source columns needed by the SQL*. Do not use the old two-column `id`/`assets` runner-test fixture for a query that requires `RID` or 500 selected fields.

Cover, as applicable:

1. **Source/output schemas:** Required input source column names; selected output names and aliases (`BAR → FOO`), output column order, column count, and types; documented fields in `fields.py` match query output where appropriate.
2. **Scalar parameter binding:** The query supplies exactly the referenced named parameters, including correct date and default-name values. Include a test for cutoff-date boundary **if the source query uses the cutoff**.
3. **Entity mapping/filter:** Matched and unmatched IDs, key-type compatibility, `INNER JOIN` filtering, unique key cardinality, and `ELSE 'OT'` semantics. Verify rows are not silently duplicated by joins.
4. **Dates/quarters:** The year/quarter boundaries, `2026Q1`-style string output, actual `Date` vs `Datetime` types, missing dates, and the original source date representation.
5. **Joins/grouping:** Expected rows for zero/one/multiple matches, duplicates, null keys, grouping and aggregate edge cases, `HAVING`, and ordering where applicable.
6. **Missing values:** Nulls, missing dates/IDs, blank strings, zero values, and any SAS missing comparison/aggregate behavior implicated by the query.
7. **Deterministic output:** Assert explicit expected rows and values—not merely row count or that the query runs. For result comparisons, sort by stable keys when row order is not part of the contract; test explicit ordering separately where it is.
8. **Representative scale/schema:** The 500-column extraction need not carry realistic business data in every column, but the test must provide all source columns referenced by the actual SQL. Use small synthetic values with documented expected outcomes. Avoid mocks of `read_extract()` in **processing-function tests** because those tests must exercise the actual DuckDB SQL.

Keep the test module at `tests/processing/stage_XX/test_<operation>.py` or the equivalent already established in the repository. A `test_stage_XX.py` orchestration test may mock processing functions and verify checkpoint calls and data handoffs; `test_pipeline.py` may replace `pipeline.STAGES` with a fake stage. **Do not mix these test boundaries** or modify production code solely to satisfy a toy fixture.

For real SAS parity, compare the new Parquet checkpoint with the corresponding original SAS dataset: row count, source/output columns, data types, null/missing counts, key uniqueness, representative values, aggregate totals, and row-level mismatches. A passing pytest suite or `ETL SUCCEEDED` message does **not** establish equivalence.

### 7. Required response from the workplace LLM

Produce the following, in this order, for **this one query only**:

1. **SAS query walkthrough:** Inputs, macros, selected columns and aliases, joins, filters, grouping, derived fields, sorting, and expected output dataset.
2. **SAS-versus-DuckDB risk table:** Specific semantics requiring attention; distinguish confirmed information from assumptions.
3. **Configuration changes:** Exact minimal additions or edits in existing `config/stage_XX/rules.py` and `fields.py` when needed. Do not duplicate the SQL field list or ID mapping without justification.
4. **Complete `.sql` file:** Faithful, readable SQL, retaining original comments and column order to the extent practical; show the complete projection, not `...`, when the source provides it.
5. **Complete Python wrapper:** One processing module with imports, type hints, correct DuckDB registrations, parameter binding, connection lifetime, and Polars return value. Match the user's **actual** names.
6. **Minimal stage integration:** Only the necessary import, call, and checkpoint/log statements in `stages/stage_XX.py`; do not rewrite the entire stage or other infrastructure.
7. **Focused pytest module:** Complete runnable tests with representative synthetic input schemas, explicit expected outputs, edge cases, and a clear separation from runner/stage tests.
8. **Verification checklist:** How to run focused/full pytest, inspect output dimensions/schema/checkpoint, and compare the result to the SAS counterpart.
9. **Unresolved correctness dependencies:** Identify missing schema, macros, sort order, or special SAS behavior. Do not silently approximate.

**Priority:** SAS behavioral parity → SQL familiarity for current maintainers → transparent Python/SQL integration → test coverage → performance.

Do not redesign the established architecture, rename existing code, convert all SQL to Polars, invent a new abstraction, or introduce an unnecessary dependency. Generate the next translation, its tests, and the smallest possible integration patch.

## END PROMPT

---

## Practical use with the workplace models

**Start of a new conversation:** Provide `architecture.md`, `component_interoperability.md`, this prompt, and the current processing/stage/config/test files that directly concern the next query. A persistent instruction such as *"Follow uploaded SAS ETL architecture; preserve SQL in DuckDB, translate DATA steps in Polars, supply focused pytest tests, and avoid infrastructure changes"* can reinforce the convention but does not replace the reference files.

**For the next SQL query in the same conversation:** Supply only the next complete `PROC SQL` block, its input/output dataset names, relevant macro/rule definitions, input schema, and any new dependencies. Instruct the model to follow the previously supplied SQL translation prompt.

**Review before integration:** Verify `con.register("...", ...)` ↔ SQL `FROM`/`JOIN` names, all `$named_parameters` ↔ Python `params` keys, output aliases ↔ `fields.py`, joins/cardinality, date types, and downstream sort requirements. Keep the project’s working identifiers; illustrative names in these docs are not canonical.

**After integration:** Run focused processing tests, then stage and pipeline tests; inspect the resulting Parquet checkpoint; compare with SAS; record status in `translation_register.csv`. If the SQL requires changes to faithfully reproduce SAS semantics, document *why* next to the adapted expression and test it.

**Optional independent review:** Give the original SAS, translated SQL, Python wrapper, and tests to a second model, asking: *"Find concrete input cases where this DuckDB result would differ from the SAS PROC SQL result, especially with missing values, dates, joins, remerging, aliases, macro substitutions, and sorting. Do not approve generically; demonstrate discrepancies."*

## Technical references

- [DuckDB: Executing SQL in Python](https://duckdb.org/docs/current/guides/python/execute_sql) — connection-scoped execution, named parameters, and Python API.
- [DuckDB: Prepared statements and named parameters](https://duckdb.org/docs/current/sql/query_syntax/prepared_statements) — `$parameter_name` syntax.
- [DuckDB: Python data ingestion](https://duckdb.org/docs/current/clients/python/data_ingestion) — registering DataFrames as SQL relations.
- [DuckDB: Polars integration](https://duckdb.org/docs/current/guides/python/polars) — returning query results as Polars DataFrames.

**This document is a translation specification, not proof of equivalence. Actual SAS output comparisons determine parity.**

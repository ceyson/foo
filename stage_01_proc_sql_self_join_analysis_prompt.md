# Stage 1 SAS `PROC SQL` Self-Join — Analyze Before Translation

## Context

We are continuing the established SAS-to-Python ETL migration. Use the **latest attached `architecture.txt` and `component_interoperability.txt`** as governing instructions. The current Stage 1 DATA-step translation and its tests are working. The next operation is an approximately 300-line SAS `PROC SQL` query involving a self-join based on an entity identifier and a sequential count field.

**Do not redesign the architecture or change earlier working operations.** Substantial SAS `PROC SQL` is implemented as recognizable **DuckDB SQL** in the existing Stage 1 processing structure, with a small Python executor; the stage orchestrator calls the processing function and writes the established Parquet checkpoint.

## Mandatory two-pass workflow

**PHASE 1 — ANALYSIS ONLY.** Read the *entire* SAS SQL query and relevant surrounding context. Explain its semantics, dependencies, ambiguities, and proposed integration. **Do not generate or modify SQL, Python, configuration, or tests yet. Stop and await my approval.**

**PHASE 2 — IMPLEMENTATION ONLY AFTER APPROVAL.** Produce the minimally necessary DuckDB SQL, Python executor, Stage 1 integration, configuration changes, and focused pytest tests, preserving the approved analysis and existing code conventions.

## Critical requirement A — Resolve fully qualified SAS tables

This SAS program uses **multiple `LIBNAME` declarations**, and different libraries may have members with the **same basename**. Python DataFrame variables, input aliases, and DuckDB registration names do **not** necessarily match SAS `LIBREF.MEMBER` names.

For **every** table reference in `FROM`, `JOIN`, subqueries, and common derived tables:

1. Record its **exact SAS `LIBREF.MEMBER` reference** (or one-level reference, if applicable) and its **SQL alias**.
2. Trace it to the **actual upstream SAS output** and, where supplied, the **existing Python DataFrame variable** and **DuckDB registered table name**.
3. Distinguish two aliases of the **same dataset** from two **different datasets with identical member names**.
4. Show a mapping table: `SAS reference | SQL alias | upstream producer | Python DataFrame | DuckDB registration | verified / unresolved`.
5. **Do not guess, invent, silently rename, or conflate mappings.** Explicitly flag unresolved identities and what evidence would resolve them.

Preserve existing Python function names, variables, checkpoint names, and DuckDB table-registration names unless an essential correction is identified and approved.

## Critical requirement B — Preserve the self-join precisely

The query appears to join a dataset to itself on entity ID and an offset count, with a condition resembling:

```sql
A.RID = B.RID
AND A.COUNT = B.COUNT + 1
```

**Treat this as illustrative; determine the actual aliases, fields, and predicate from the source.** Explain which side represents the earlier versus later observation and verify the **direction** of the `+ 1` relationship. Check:

- Actual join type (`INNER`, `LEFT`, etc.) and preservation of unmatched records.
- The complete `ON`, `WHERE`, and `HAVING` logic and how those predicates affect join results.
- Whether `(ID, COUNT)` is unique on each side or duplicates can multiply joined rows.
- Gaps in counts, first/last observations, multiple entities, missing keys, and any reliance on previous sorting or counting logic.
- Which alias supplies each selected field, including fields with the same name in both table instances.

**Do not reverse the offset condition or replace the join with `LAG`, `LEAD`, `shift`, or a window operation.** A change in implementation strategy requires separate justification and my explicit approval.

## Critical requirement C — Column naming across SQL and Polars

Our project convention is **UPPERCASE for every internal DataFrame column identifier**:

- In DuckDB SQL: source-column references, selected output names, explicit aliases, calculated features, join/filter/group/order/window column references, and temporary feature names.
- In Polars: `pl.col()` references, aliases, keys, derived features, and temporary columns.
- In column-name lists/maps in `fields.py`, `rules.py`, and tests **when the strings denote DataFrame columns**.

Preserve the existing capitalization of Python identifiers, SQL **table names and table aliases**, DuckDB registration names, filenames, checkpoint names, parameter names, and business string values. The existing `normalize_column_names()` helper is already implemented in `src/etl/io/column_names.py`; use it at established ingestion/DuckDB output boundaries, not repeatedly inside each operation. Do not recreate it.

## Semantic analysis checklist

Review the entire query, including nested expressions, and report:

- Input datasets and their producer/dependency chain; output dataset and all expected output fields.
- Join structure, predicates, filters, grouping, sorting, calculated expressions, CASE logic, aggregates, and macro-variable dependencies.
- SAS-to-DuckDB differences that could change values or rows: numeric missing values versus SQL `NULL`, equality and arithmetic with missing values, SAS special missing values if relevant, dates, strings, implicit conversions, rounding, aggregate behavior, duplicate column names, and ordering assumptions.
- Any SAS `PROC SQL` features that may need special treatment (e.g., summary-statistic remerging, `CALCULATED`, SAS functions/formats), **only if actually present**.
- Ambiguities that could affect parity; separate **confirmed findings** from **hypotheses requiring verification**.

**Do not change business logic to make the query executable.** Prioritize SAS functional equivalence over optimization.

## Phase 1 response format — no implementation code

Provide, in order:

1. **Query purpose and inputs/outputs** — concise explanation of what the operation computes.
2. **SAS-to-Python table-resolution matrix** — fully qualified datasets, aliases, upstream producers, Python objects, DuckDB registrations, and verification status.
3. **Self-join semantics** — join type, exact direction of count-offset matching, edge cases, and possible row multiplication.
4. **Major calculations and output schema** — note the source alias for fields and any potential duplicate names.
5. **Semantic compatibility risks** — ordered by risk; distinguish confirmed from uncertain.
6. **Implementation plan** — proposed `.sql` and executor placement within existing `processing/stage_01/`, minimum stage integration, existing config references, and checkpoint (use actual project names, not invented ones).
7. **Focused test plan** — small explicit cases for offset direction, different IDs, gaps, duplicates, join type/unmatched rows, missing values, derived values, output column names, and row counts.
8. **Blocking questions** — only where the provided context cannot establish correct table resolution or behavior.

**Stop at the end of Phase 1. Wait for explicit approval before writing implementation code.**

## Materials supplied with this request

I will paste the complete ~300-line original `PROC SQL` block below. I may also provide the applicable `LIBNAME` declarations, preceding DATA-step output and field schema, current `stages/stage_01.py`, and relevant existing DuckDB registration code. Work with those actual inputs, not imagined names or schemas.

### Original SAS `PROC SQL`

```sas
[PASTE COMPLETE PROC SQL BLOCK HERE]
```

# Task: Enforce Uppercase Column Names Across the Existing Translation

I have attached an updated `architecture.txt` containing our revised column-naming policy.

Review the document and apply the policy to the SAS DATA-step translation and associated code you have already generated in this conversation.

**This is a targeted column-naming refactor, not a new SAS translation.**

## Required changes

All DataFrame column identifiers must be uppercase, regardless of the capitalization in the original SAS source.

This applies to:

1. **DuckDB SQL:** Uppercase all source-column references, calculated-column aliases, derived features, temporary columns, JOIN conditions, WHERE conditions, GROUP BY columns, ORDER BY columns, and window-function column references.

2. **Polars:** Uppercase all column references, aliases, derived features, temporary columns, sorting keys, grouping keys, window expressions, and other column identifiers.

3. **Configuration:** Update column-name references in `rules.py`, `fields.py`, and other existing field definitions where applicable.

4. **Stage orchestration:** Confirm that input DataFrames are normalized immediately after reading SAS datasets.

5. **DuckDB wrappers:** Confirm that results returned to Polars are normalized before leaving the processing function.

6. **Pytest:** Update existing fixtures, column references, and assertions to follow the uppercase convention.

## Existing normalization infrastructure

The following utility already exists:

`src/etl/io/column_names.py`

Function:

`normalize_column_names(df: pl.DataFrame) -> pl.DataFrame`

Associated tests:

`tests/test_column_names.py`

Do not recreate, rename, or replace this utility.

Use it at the established SAS-ingestion and DuckDB-output boundaries.

All internal processing code must independently follow the uppercase column-naming convention. Do not rely on normalization to compensate for inconsistent column references written in SQL or Polars.

## Preserve existing implementation

Do not change:

- SAS business logic or processing semantics.
- Numerical calculations or formulas.
- Filtering, grouping, sorting, or joining behavior.
- SAS `LAG`, `RETAIN`, `FIRST.`/`LAST.`, or missing-value handling.
- Python variable names or function names.
- SQL table-registration names or table aliases.
- Configuration constants or business values.
- Checkpoint filenames or dataset identifiers.
- Project structure, interfaces, or execution order.

Do not introduce optimizations or redesign processing functions.

Only modify what is necessary to establish uppercase DataFrame column identifiers.

## Required output

1. Identify existing column-capitalization inconsistencies.
2. Provide the revised DuckDB SQL, where applicable.
3. Provide the revised Polars processing module.
4. Identify required changes to configuration and stage orchestration.
5. Provide updated pytest tests, preserving existing behavioral assertions.
6. Summarize changes by file.
7. Explicitly identify any unresolved column-name or schema mismatches.

**Do not regenerate or reinterpret the original SAS processing logic.**

The objective is to eliminate capitalization-related column errors while preserving the functional behavior of the existing implementation.

Going forward, apply this uppercase naming convention automatically to every new SAS-to-Python translation.

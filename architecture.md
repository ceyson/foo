# SAS-to-Python ETL Architecture and Maintainer Guide

**Purpose.** This project translates nine legacy SAS programs (approximately 13,400 source lines) into a reproducible, testable Python ETL. The initial execution environment is a local Windows workstation; deployment to Databricks is a later phase. The near-term goal is **functional equivalence with SAS**, not redesigning business logic or correcting legacy behavior during translation.

> **Scope note:** Names below such as `foo_source`, `read_extract`, and `stage_01_foo_extract` are concrete examples of our conventions. Use the exact names in the checked-in project as the source of truth. The date filter was temporarily removed from the first SQL query during debugging; it must be reconciled with the original SAS before claiming parity.

**Companion documents:** [`component_interoperability.md`](component_interoperability.md) explains runtime handoffs and troubleshooting. Use [`sas_datastep_translation_prompt.md`](sas_datastep_translation_prompt.md) for DATA steps, [`sas_proc_sql_translation_prompt.md`](sas_proc_sql_translation_prompt.md) for SQL queries, and [`sas_macro_proc_translation_prompt.md`](sas_macro_proc_translation_prompt.md) for macros/mixed procedures. [`HOW_TO_USE.md`](HOW_TO_USE.md) explains when and how to supply these to the workplace LLM. [`translation_register.csv`](translation_register.csv) tracks SAS outputs to Python implementations and parity.

## 1. The architecture in one minute

- `run.py` starts the application and selects the workstation configuration and run directory.
- `settings.py` holds application/run settings; `paths.py` defines logical **dataset aliases**; `settings/workstation.json` maps **source-root aliases** to real directories.
- `pipeline.py` creates a unique run, resolves inputs, logs execution, maintains a manifest, and invokes the stages in order.
- `stages/stage_01.py` orchestrates the **first original SAS program**: reading inputs, calling processing functions in sequence, and writing checkpoints.
- `processing/stage_01/` contains individual transformations. DuckDB executes translated `PROC SQL`; Polars/Python implements appropriate SAS DATA-step logic.
- `config/stage_01/` contains field documentation and business rules used by those operations.
- `io/readers.py` reads source data; `io/checkpoints.py` writes intermediate Parquet outputs and logs their dimensions.
- `tests/` tests configuration, infrastructure, orchestration, and each real transformation **separately**.

**Names we use:** *pipeline stage* = one original SAS program; *processing step* = a query/DATA step or other meaningful operation within that program; *dataset* = an intermediate input or output (usually a Polars DataFrame).

## 2. Directory layout

```text
project/
├── run.py
├── pyproject.toml
├── settings/
│   └── workstation.json           # Where source-root directories live on this machine
├── dev_data/                      # Local simulation of multiple production source folders
│   ├── abc-data-foo/
│   │   └── foo.sas7bdat
│   └── other-source/
│       └── ...
├── src/etl/
│   ├── context.py                 # RunContext: run_id, run_dir, inputs, logger, work_dir
│   ├── pipeline.py                # Run lifecycle, ordered STAGES, manifest and logging
│   ├── config/
│   │   ├── settings.py            # Settings object
│   │   ├── paths.py               # DATASETS alias mapping and input-path resolution
│   │   └── stage_01/
│   │       ├── rules.py           # Cutoff date, ID/name lookup, categories, other rules
│   │       └── fields.py          # Approx. 500 field descriptions / output metadata
│   ├── io/
│   │   ├── readers.py             # SAS, CSV, Parquet readers
│   │   └── checkpoints.py         # write_checkpoint(...)
│   ├── stages/
│   │   ├── stage_01.py            # SAS program 1: orchestration, no complex transforms
│   │   └── stage_02.py            # SAS program 2, later
│   └── processing/
│       └── stage_01/
│           ├── extract.py         # Python wrapper registering data and executing SQL
│           ├── extract.sql        # Translated PROC SQL: SELECT / JOIN / WHERE / ORDER BY
│           ├── derive.py          # Polars translation of a DATA step
│           └── features.py        # Additional feature engineering
├── tests/
│   ├── test_paths.py
│   ├── test_readers.py
│   ├── test_pipeline.py
│   ├── test_checkpoints.py
│   ├── stages/
│   │   └── test_stage_01.py
│   └── processing/
│       └── stage_01/
│           ├── test_extract.py
│           ├── test_derive.py
│           └── test_features.py
├── runs/                           # Created at runtime; separate folder per run
└── docs/
    ├── architecture.md
    └── translation_register.csv
```

Files for not-yet-translated operations are **examples of locations**, not a requirement to create empty placeholders. Existing test files at `tests/test_stage_01.py` can stay there until deliberately moved; pytest can discover either layout.

## 3. Input path resolution: three different names

A typical `config/paths.py` entry:

```python
from pathlib import Path

DATASETS = {
    "foo_source": ("foo_alias", Path("foo.sas7bdat")),
}
```

The corresponding `settings/workstation.json` entry:

```json
{
  "source_roots": {
    "foo_alias": "dev_data/abc-data-foo"
  }
}
```

These concepts are **not interchangeable**:

| Name | Example | Meaning |
|---|---|---|
| Dataset alias | `foo_source` | Logical key used by a stage: `context.inputs["foo_source"]` |
| Source-root alias | `foo_alias` | Key linking `paths.py` to `workstation.json` |
| Source filename | `foo.sas7bdat` | Relative path within that source root |
| SQL table registration name | `df_foo` | Name registered on a particular DuckDB connection |
| SQL table alias | `y` | Query-local alias from `FROM df_foo AS y` |

The path resolver combines the configured source root and the relative filename into a concrete path. Multiple `dev_data/` subdirectories are expected; the source-root aliases need not equal the directory names.

**Critical Python pitfall:** `("foo_alias", Path("foo.sas7bdat"))` is an ordered tuple. `{ "foo_alias", Path("foo.sas7bdat") }` is an **unordered set**, which can intermittently reverse unpacking order across processes and cause misleading `missing source root` errors.

## 4. Execution flow and who owns what

```text
python run.py
  └─ run.py → Settings
       └─ pipeline.run_pipeline(settings)
            ├─ load/resolve DATASETS + workstation.json paths
            ├─ create runs/<run_id>/{logs,work,outputs}
            ├─ create RunContext and run_manifest.json
            └─ STAGES in execution order
                 └─ stages/stage_01.py (original SAS program 1)
                      ├─ read_dataset(source_path) → df_foo
                      ├─ write_checkpoint(df_foo, ...) → source Parquet
                      ├─ read_extract(df_foo) → df_foo_extract [DuckDB]
                      ├─ write_checkpoint(df_foo_extract, ...)
                      ├─ derive_foo(df_foo_extract) → df_foo_deriv [Polars]
                      ├─ write_checkpoint(df_foo_deriv, ...)
                      └─ subsequent transformations + checkpoints
```

The **pipeline** decides *which SAS programs run*. A **stage** decides *which operations run within its SAS program and in what order*. **Processing functions** implement transformations without reading input paths, writing checkpoints, or managing run manifests.

A stage-specific constant belongs near the stage code:

```python
SOURCE_NAME = "foo_source"


def run(context: RunContext) -> None:
    source_path = context.inputs[SOURCE_NAME]
    context.logger.info("Reading %s from %s", SOURCE_NAME, source_path)
    df_foo = read_dataset(source_path)
    write_checkpoint(df_foo, context, "stage_01_foo")

    df_foo_extract = read_extract(df_foo)
    write_checkpoint(df_foo_extract, context, "stage_01_foo_extract")

    # Continue with the next DATA step, SQL query, etc.
```

This is **illustrative**, not a replacement for the existing working stage. Preserve actual function names and checkpoint names already in use.

## 5. Processing contracts: DuckDB and Polars

**Standard interface:** a processing function receives a Polars DataFrame and returns a Polars DataFrame. This allows one stage to alternate DuckDB SQL and Polars DATA-step translations without changing its orchestration model.

For SQL:

1. `extract.py` reads its adjacent `extract.sql`.
2. It converts any rule dictionaries to a small lookup DataFrame if needed.
3. It registers the input DataFrame and lookup with **the same DuckDB connection** that executes the SQL.
4. It passes only the named parameters actually referenced by the SQL.
5. It returns the query result to the stage as Polars.

Representative wrapper pattern:

```python
with duckdb.connect() as con:
    con.register("df_foo", df)
    con.register("entity_lookup", entity_lookup)
    return con.sql(
        sql,
        params={"default_name": DEFAULT_ENTITY_NAME},
    ).pl()
```

`FROM df_foo AS y` in SQL refers to the **registered** table name, not necessarily the Python variable name in the caller. `y.RID` requires an input column named `RID`. `BAR AS FOO` selects source column `BAR` and names the output `FOO`.

**Rules:** `config/stage_01/rules.py` owns values such as the cutoff date, eligible ID-to-entity-name mapping, default label (`"OT"`), and category membership. If SQL needs the mapping, the wrapper registers it as `entity_lookup`; if SQL needs a scalar, use a named parameter such as `$default_name`. Do not define two independent authoritative copies of the same mapping. If the date-filter `WHERE` is removed, remove the unused cutoff parameter from the query invocation as well.

**Fields:** `config/stage_01/fields.py` preserves field descriptions/data-dictionary metadata. Under the SQL-preservation convention, **`extract.sql` is authoritative for its SELECT projection and aliases**; `fields.py` does not silently generate the SQL list. Validate that its documented output names agree with the actual result schema.

**DATA steps:** use Polars/Python for expressive transformations. Preserve SAS behavior in `BY` / `FIRST.` / `LAST.` groups, `LAG` queues, `RETAIN`, counters, and missing-value arithmetic. A Polars `shift()` is not automatically equivalent to every SAS `LAG()` call. Test representative edge cases independently before claiming parity.

## 6. Checkpoints and traceability

During migration and reconciliation, **checkpoint every meaningful SAS dataset output**, including original inputs, intermediate SQL results, DATA-step results, and final outputs. This provides a comparison point against SAS at every processing boundary.

Convention: `stage_XX_<SAS_dataset_name>.parquet`, for example:

```text
runs/<run_id>/work/
    stage_01_foo.parquet
    stage_01_foo_extract.parquet
    stage_01_foo_deriv.parquet
```

If a SAS dataset is overwritten repeatedly in the same program, use distinct suffixes (`_01`, `_02`) rather than overwriting the reconciliation checkpoints. **Existing established checkpoint filenames should not be renamed casually** because tests and comparisons reference them.

`io/checkpoints.py` owns the repeated mechanics:

```python
from pathlib import Path
import polars as pl
from etl.context import RunContext


def write_checkpoint(df: pl.DataFrame, context: RunContext, name: str) -> Path:
    path = context.work_dir / f"{name}.parquet"
    df.write_parquet(path)
    context.logger.info(
        "Checkpoint %s: %s rows, %s columns -> %s",
        name, f"{df.height:,}", f"{df.width:,}", path,
    )
    return path
```

Transformations should return DataFrames directly to the next operation; **do not read back a checkpoint just to continue processing**. Parquet persists data for inspection and parity checks; it does not guarantee downstream row order. Re-establish sorting explicitly when an operation relies on it. Checkpointing everything costs disk and I/O; make it optional after equivalence is established, rather than optimizing prematurely.

Record the mapping from original SAS datasets to Python functions and checkpoints in `docs/translation_register.csv` (template supplied separately). Prefer descriptive processing function names while retaining recognizable SAS dataset names in intermediate variables and checkpoints during migration.

## 7. Logging and run artifacts

Every execution creates a fresh directory under `runs/<run_id>/`. The pipeline records the manifest and logs; stages use `context.logger` and may log the start of significant operations. The checkpoint utility logs output names and dimensions. There is no need to duplicate ordinary log messages with `print()` if console logging is enabled.

A `SUCCESS` run means the Python pipeline finished; **it does not establish output parity with SAS**. A failed run can still have useful checkpoints. When troubleshooting, inspect the *first* exception in logs; a later manifest-write error can obscure it.

## 8. Tests: boundaries and ownership

| Location | Test responsibility | Uses real processing? |
|---|---|---|
| `tests/test_paths.py` | Alias / path resolution, missing source roots | No |
| `tests/test_readers.py` | SAS / CSV / Parquet reader behavior | Reader under test |
| `tests/test_pipeline.py` | Run creation, logs, manifest, failure propagation | **No**: replace `pipeline.STAGES` with a fake test stage |
| `tests/stages/test_stage_01.py` (or existing `tests/test_stage_01.py`) | Stage reads inputs, orders operations, writes checkpoints | Mock downstream transformations as appropriate |
| `tests/processing/stage_01/test_extract.py` | Actual DuckDB join, filters, aliasing, schema | **Yes**: realistic synthetic schema including `RID` and other referenced fields |
| `tests/processing/stage_01/test_derive.py` | Actual Polars DATA-step behavior | **Yes** |
| `tests/processing/stage_01/test_features.py` | BY groups, LAG, counts, categories, missing values | **Yes** |
| `tests/test_checkpoints.py` | Parquet write path, content, dimensions logging | **Yes**: utility under test |

The pipeline infrastructure test must not execute the approximately 500-column real SQL with its old `id`/`assets` two-column fixture. For pipeline tests, `monkeypatch.setattr(pipeline, "STAGES", ((stage_name, fake_stage),))` isolates the runner **inside the test only**. A stage-ingestion test should expect the **actual** checkpoint filename and ensure its checkpoint is written before any mocked downstream operation that intentionally raises an exception. These test fixes do not require production test code.

Run from the project root with the project's virtual environment:

```powershell
python -m pytest -v --tb=short
python -m pytest tests/test_pipeline.py -v
python -m pytest tests/processing/stage_01/ -v
```

The last command assumes that optional test subdirectory has been created. `pytest` passing only proves the cases covered by the tests. Use SAS-to-Python dataset comparisons to establish functional equivalence.

## 9. Day-to-day operations (Windows / VS Code)

From the project root:

```powershell
.\.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"
python -c "import etl; print(etl.__file__)"
python run.py
python -m pytest -v --tb=short
```

With a `src/` layout, a normal `python run.py` requires the `etl` package installed into that interpreter. If imports fail after an interpreter or environment change, from the project root use `python -m pip install -e . --no-deps` in the intended virtual environment. Pytest's `pythonpath = ["src"]` (if configured in `pyproject.toml`) can make tests pass even when the runner's interpreter cannot import `etl`.

Search for a renamed alias across the project using **VS Code `Ctrl+Shift+F`**. Check `config/paths.py`, `settings/workstation.json`, the relevant stage, and test fixtures. Be careful not to conflate dataset aliases, root aliases, Python variable names, DuckDB registration names, or SQL aliases.

## 10. Where do I make a change?

| Need to change… | Edit… | Verify… |
|---|---|---|
| The physical location of input files on this workstation | `settings/workstation.json` | `test_paths.py`; `python run.py` |
| A logical dataset alias or its relative source filename | `config/paths.py` and all references | Path tests, stage tests |
| Which input dataset a stage reads | `stages/stage_XX.py` (`SOURCE_NAME`) | Stage test |
| The order of operations inside one SAS program | `stages/stage_XX.py` | Stage orchestration test |
| Business cutoff dates, ID/name maps, category membership | `config/stage_XX/rules.py` | Tests for affected processing operations |
| SQL projection, alias, join, filter, or calculation | `processing/stage_XX/<operation>.sql` | Corresponding SQL processing test, SAS parity |
| How SQL is registered or parameterized | `processing/stage_XX/<operation>.py` | Corresponding SQL processing test |
| A DATA-step transformation | `processing/stage_XX/<operation>.py` | Corresponding Polars processing test, SAS parity |
| The definition of an output column | SQL/processing code; update `fields.py` documentation | Schema tests |
| Checkpoint mechanics | `io/checkpoints.py` | `test_checkpoints.py` |
| A checkpoint's dataset identifier | The stage's `write_checkpoint(...)` call | Stage test; translation register |
| Run setup, manifest, or logging | `pipeline.py`, `context.py`, related utilities | `test_pipeline.py` |

## 11. Common failure signatures

| Error / symptom | First thing to check |
|---|---|
| `ModuleNotFoundError: No module named etl` | Active Python interpreter and editable install (`pip install -e .`) |
| `missing source root: foo.sas7bdat` | A `{...}` set used instead of `(...)` tuple in `DATASETS`, or unpacking order |
| DuckDB `CatalogException: Table ... does not exist` | `con.register("name", df)` matches `FROM name` **on the same connection** |
| DuckDB `BinderException: y.RID ...` | Does the registered input have a `RID` column? An old `id`/`assets` fixture may be reaching real SQL |
| DuckDB missing parameter / excess parameter | Every `$name` in SQL has exactly a matching Python parameter and no unused extras |
| DuckDB `ResourceInUseException` | A previous query result may remain open; don't leave `fetchone()` diagnostics unfinished |
| `Checkpoint not found` in a test | Verify the exact checkpoint name and whether an intentional mock exception occurs before it is written |
| Windows `PermissionError` updating `run_manifest.json` | Check file handles/permissions and inspect earlier log errors before assuming processing failed |
| Successful run, wrong output | Check date types, removed filters, join cardinality, field aliases, sort-dependent semantics, and SAS missing values |

## 12. Validation and migration convention

For each SAS output dataset: identify the original producer and inputs; name the Python processing function descriptively; preserve its output as a named Polars DataFrame and checkpoint; create targeted pytest tests; compare the resulting Parquet against the original SAS result; record the parity status in the translation register. Preserve functional equivalence first; separately track opportunities to simplify or refactor once parity is demonstrated.

**Core rule: the pipeline manages runs; stages orchestrate SAS programs; processing functions transform datasets; config holds source mappings and business definitions; I/O utilities read and persist data; tests verify each layer independently.**

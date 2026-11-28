# SAS-to-Python ETL — How the Components Work Together

**Audience:** The developer translating the legacy SAS programs, and the SAS/Python maintainers who will inherit the result.

**Goal:** Explain the actual **data and control handoffs** between configuration, path resolution, the runner, stages, DuckDB, Polars, checkpoints, and tests. This is a practical companion to [`architecture.md`](architecture.md), which describes the overall directory structure and conventions.

> **Source of truth:** File/function/dataset names in the checked-in project override illustrative `foo` names in this document. Do not rename working code just to match an example.

For the workplace-LLM workflow, see [`HOW_TO_USE.md`](HOW_TO_USE.md) and the appropriate DATA-step, PROC SQL, or macro/mixed-procedure translation prompt.

## 1. The entire flow on one screen

```text
Developer at project root
    |
    | python run.py
    v
run.py --------------------------------------------- CLI entry point
    | creates Settings
    v
pipeline.py ---------------------------------------- run orchestration
    | loads DATASETS from config/paths.py
    | reads source_roots from settings/workstation.json
    | resolves actual input paths
    | creates runs/<run_id>/{logs,work,outputs}
    | creates RunContext and run_manifest.json
    v
pipeline.STAGES ------------------------------------ ordered SAS programs
    |
    v
stages/stage_01.py -------------------------------- SAS program 1 controller
    |
    | context.inputs["foo_source"] -> actual foo.sas7bdat path
    | read_dataset(path) [io/readers.py]
    v
 df_foo: Polars DataFrame -------------------------- original SAS input
    | write_checkpoint(df_foo, context, ...)
    |
    | foo_extract(df_foo) [processing/stage_01/extract.py]
    |   | loads extract.sql
    |   | reads rules.py
    |   | builds entity_lookup from ID/name rules
    |   | DuckDB connection:
    |   |   register("df_foo", df_foo)
    |   |   register("entity_lookup", lookup)
    |   |   execute SQL with matching named params
    |   |   return .pl()
    v
 df_foo_extract: Polars DataFrame ------------------ PROC SQL output
    | write_checkpoint(df_foo_extract, context, ...)
    |
    | derive_foo(df_foo_extract) [processing/stage_01/derive.py]
    v
 df_foo_deriv: Polars DataFrame -------------------- DATA-step output
    | write_checkpoint(df_foo_deriv, context, ...)
    |
    | calculate_features(df_foo_deriv) [processing/stage_01/features.py]
    v
 df_foo_features: Polars DataFrame ----------------- next SAS dataset
    | write_checkpoint(df_foo_features, context, ...)
    v
 Next operations / stage_02 / final outputs

Logging and manifest: pipeline + context.logger
Regression tests: tests/test_pipeline.py, tests/stages/, tests/processing/
Parity comparison: checkpoints against their corresponding SAS datasets
```

**Two independent flows:** The **control flow** is `run.py` → `pipeline.py` → stage functions → processing functions. The **data flow** is input file → Polars DataFrame → a sequence of derived DataFrames → optional Parquet checkpoints. Checkpoint files do not need to be reloaded between steps.

## 2. What happens when `python run.py` starts?

### 2.1 `run.py` — starts the application

Its purpose is to parse available command-line options, build `Settings`, and invoke the pipeline. It does **not** implement business transformations.

The script must have a working entry point:

```python
if __name__ == "__main__":
    raise SystemExit(main())
```

If `python run.py` silently exits, verify this exact guard (including both trailing underscores in `"__main__"`).

### 2.2 `config/settings.py` — where this run's configuration lives

`Settings` holds the project root, workstation configuration file, and run output root. It does not list or process the 500 fields of a SQL extract. It is not a replacement for the business rules.

Typical roles:

```text
Settings.project_root        -> project directory
Settings.workstation_config  -> settings/workstation.json
Settings.run_root            -> runs/
```

### 2.3 `config/paths.py` + `workstation.json` — resolve sources

These two files cooperate; neither replaces the other.

`config/paths.py` describes the **logical input** and the file name *relative to a source directory*:

```python
from pathlib import Path

DATASETS = {
    "foo_source": ("foo_alias", Path("foo.sas7bdat")),
    "quarterly_source": ("quarterly_alias", Path("reports/quarterly.sas7bdat")),
}
```

`settings/workstation.json` provides the actual directories on this workstation:

```json
{
  "source_roots": {
    "foo_alias": "dev_data/abc-data-foo",
    "quarterly_alias": "dev_data/other-source"
  }
}
```

The resolver combines them:

```text
DATASETS key       "foo_source"
  -> root alias    "foo_alias"
  -> root path     "dev_data/abc-data-foo"
  -> file          "foo.sas7bdat"
  -> resolved path <project>/dev_data/abc-data-foo/foo.sas7bdat
  -> context.inputs["foo_source"]
```

**Do not conflate:** `foo_source` (dataset alias), `foo_alias` (source-root alias), `df_foo` (Python variable), `df_foo` (independently chosen DuckDB registration name), or `y` (SQL alias). They serve different roles even if names look similar.

**Watch for a real Python bug we encountered:** `("foo_alias", Path("foo.sas7bdat"))` is an ordered tuple. `{"foo_alias", Path("foo.sas7bdat")}` is an unordered **set**, and unpacking that set can change order between runs.

### 2.4 `pipeline.py` — creates and tracks the execution

`run_pipeline(settings)` resolves source paths, creates a uniquely named run directory, builds `RunContext`, configures logging, writes run-manifest status, and invokes `STAGES` in its defined order. Each item in `STAGES` represents an original SAS program initially, **not** each SQL/DATA processing step.

Example directory (generated by a run):

```text
runs/<run_id>/
├── logs/
├── work/
│   ├── stage_01_foo.parquet
│   ├── stage_01_foo_extract.parquet
│   └── stage_01_foo_deriv.parquet
├── outputs/
└── run_manifest.json
```

Checkpoints above are examples; retain filenames actually in your repository.

### 2.5 `context.py` — information passed to each stage

`RunContext` carries the runtime state that stages need:

```text
context.run_id       identifier for this execution
context.run_dir      directory for this execution's artifacts
context.work_dir     intermediate Parquet checkpoints
context.outputs_dir  final/published-stage outputs (where implemented)
context.inputs       dict of resolved source dataset paths
context.logger       stage/pipeline logger
```

The context is **not** a container for in-memory business DataFrames. A stage passes DataFrames to processing functions as ordinary Python arguments.

## 3. What exactly does a stage orchestrate?

**Convention:** `stages/stage_01.py` corresponds to SAS program 1. It can implement many processing steps in the original program's order, including SQL → DATA step → SQL → feature engineering.

Illustrative orchestration:

```python
from etl.context import RunContext
from etl.io.readers import read_dataset
from etl.io.checkpoints import write_checkpoint
from etl.processing.stage_01.extract import foo_extract
from etl.processing.stage_01.derive import derive_foo

SOURCE_NAME = "foo_source"


def run(context: RunContext) -> None:
    source_path = context.inputs[SOURCE_NAME]
    context.logger.info("Reading %s from %s", SOURCE_NAME, source_path)

    df_foo = read_dataset(source_path)
    write_checkpoint(df_foo, context, "stage_01_foo")

    df_foo_extract = foo_extract(df_foo)
    write_checkpoint(df_foo_extract, context, "stage_01_foo_extract")

    df_foo_deriv = derive_foo(df_foo_extract)
    write_checkpoint(df_foo_deriv, context, "stage_01_foo_deriv")

    # Next SQL, DATA, or feature processing operation goes here.
```

The stage controls **which** operation runs next; the processing function controls **how** that operation transforms data. `SOURCE_NAME` is a sensible stage-local constant because it identifies a stage dependency, not a business rule.

### Why checkpoint immediately after producing a dataset?

- The file identifies the result of one original SAS operation, facilitating parity comparisons.
- If the next operation fails, earlier artifacts can still be inspected.
- It avoids accidentally writing the wrong DataFrame to a checkpoint. For example, `df_foo.write_parquet(...)` stores the original input, **not** `df_foo_extract`.
- The processing function remains pure with respect to filesystem I/O.

For the migration, writing a checkpoint for **each original, interim, or final SAS output** is reasonable even if it temporarily increases disk use. You can make this optional after parity is proven.

## 4. What does a SQL processing module do?

For `PROC SQL`, retain the query in `processing/stage_01/extract.sql`. The adjacent `extract.py` connects the query to input DataFrames and rules.

### 4.1 `rules.py` — the canonical business values

```python
from datetime import date

CUTOFF_DATE = date(2026, 1, 31)  # SAS: '31JAN2026'd
ENTITY_NAMES = {
    123: "Example Entity A",
    567: "Example Entity B",
}
DEFAULT_ENTITY_NAME = "OT"

# Other rules, such as remapped historical IDs or category members, go here
# when they are genuinely used by processing in stage_01.
```

Values above are examples. If eligible IDs equal the mapping keys, derive them from `ENTITY_NAMES` rather than maintaining a second independent list. Keep values centralized and test them through the processing that uses them.

### 4.2 `extract.py` — a small executor and bridge to DuckDB

An illustrative wrapper using the same registration convention you established:

```python
from pathlib import Path

import duckdb
import polars as pl

from etl.config.stage_01.rules import ENTITY_NAMES, DEFAULT_ENTITY_NAME

SQL_FILE = Path(__file__).with_suffix(".sql")


def foo_extract(df: pl.DataFrame) -> pl.DataFrame:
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

**Interpretation:** `df` is the Python function argument. `"df_foo"` is the SQL-visible name chosen during registration. Both `con.register(...)` calls and `con.sql(...)` execute on the **same** connection, inside its lifetime. `.pl()` returns the SQL result as a Polars DataFrame.

Only send parameters that actually occur in SQL. If the query contains `$cutoff_date`, add `"cutoff_date": CUTOFF_DATE` to the parameter dictionary; if it does not, **do not pass** that key.

### 4.3 `extract.sql` — recognizable relational logic

Illustrative abbreviated SQL:

```sql
SELECT
    y.RID,
    y.BAR AS FOO,
    COALESCE(m.entity_name, $default_name) AS entity_name,
    YEAR(y.foodate) AS fooyear,
    CAST(YEAR(y.foodate) AS VARCHAR) || 'Q' ||
        CAST(QUARTER(y.foodate) AS VARCHAR) AS fooqtr
    -- Plus the remaining source columns / comments from the real query
FROM df_foo AS y
INNER JOIN entity_lookup AS m
    ON y.RID = m.RID
ORDER BY y.RID, fooyear, y.foodate
```

**Interpretation:**

- `FROM df_foo AS y` means *read the DataFrame registered as* `df_foo` *and call it* `y` *within this query*.
- `y.RID` must exist in the **registered source DataFrame**. If a two-column test fixture has only `id` and `assets`, this query cannot bind; that is a test fixture issue if production truly has `RID`.
- `BAR AS FOO` reads source field `BAR` and creates output field `FOO`.
- If `ENTITY_NAMES` contains the exact eligible IDs, the `INNER JOIN` both filters to eligible IDs and supplies their names. Confirm matching key types and uniqueness; **a join can change cardinality** if the lookup contains duplicate keys.
- `DEFAULT_ENTITY_NAME = "OT"` is only useful if the SQL actually references `$default_name` (for example through `COALESCE(...)`). With a complete non-null lookup and inner join, an unmatched ID never survives, so an `ELSE` default may be unreachable.
- The source SAS date literal is a real date value, not necessarily a `YYYYMMDD` integer. Verify `foodate` and any cutoff-filter column types before applying `YEAR`, `QUARTER`, or SQL date comparisons.

**Equivalence reminder:** The original SQL cutoff filter was temporarily removed while debugging. Before claiming SAS parity, determine whether it belongs in the final query and restore/test it as required by the original SAS. The SQL shown above is a *demonstration of interoperability*, **not** a complete, validated production query.

### 4.4 `fields.py` — what it is and is not

You created a roughly 500-field description dictionary in `config/stage_01/fields.py`. It is valuable **documentation/metadata** for reviewers and schema checks.

Under the current SQL-preservation approach, the `SELECT` projection and source-to-output aliases live in **`extract.sql`**. Do not assume adding a field to `fields.py` automatically adds it to SQL. If field definitions change, reconcile the dictionary against the actual SQL result schema.

## 5. How does Polars DATA-step processing fit in?

A Polars processing module receives the SQL output DataFrame and returns a new DataFrame:

```python
import polars as pl
from etl.config.stage_01.rules import CUTOFF_DATE, ID_REMAP


def derive_foo(df: pl.DataFrame) -> pl.DataFrame:
    return (
        df
        .filter(pl.col("date") <= CUTOFF_DATE)
        .with_columns(pl.col("RID").replace(ID_REMAP).alias("RID"))
        .sort(["RID", "fooyear", "date"])
    )
```

This is illustrative. It assumes a decoded `Date` column, numeric `RID`, and a defined `ID_REMAP`; match the actual source columns and SAS semantics. The stage obtains its output by `df_foo_deriv = derive_foo(df_foo_extract)` and writes a checkpoint separately.

**For complex DATA steps:** `BY id qtr`, `FIRST.qtr`, conditional `LAG`, retained counters, and `SUM()` with missing inputs require special care. Refer to [`sas_datastep_translation_prompt.md`](sas_datastep_translation_prompt.md) for the detailed semantic requirements to give the internal LLM.

## 6. `write_checkpoint()` — repeated mechanics, not a processing engine

The agreed helper lives under `io/checkpoints.py` and typically:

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

Call it from the stage after producing each named SAS dataset. During translation, naming by `stage_XX_<SAS_dataset_name>` makes files easy to match to SAS. Keep any pre-existing checkpoint names that tests and reconciliations already depend on.

A checkpoint is a **serialized snapshot**, not the live DataFrame. When Python exits, `df_foo` and its derivatives disappear from memory; the Parquet files remain for inspection.

## 7. Where do tests attach, without invoking unrelated code?

| Layer | Tests | Scope |
|---|---|---|
| Input aliases and directory resolution | `tests/test_paths.py` | Test `DATASETS`, roots, nonexistent files and invalid mappings |
| Readers | `tests/test_readers.py` | Test the reader with controlled inputs/mocks |
| Runner | `tests/test_pipeline.py` | Test manifests, unique run directories, logging, and failure paths using a **fake stage** via `monkeypatch` |
| Stage orchestration | `tests/test_stage_01.py` or `tests/stages/test_stage_01.py` | Test reads, call order, checkpoint names, DataFrame handoff with processing functions mocked |
| Real SQL | `tests/processing/stage_01/test_extract.py` | Execute DuckDB against synthetic data with the **actual required columns**, including `RID` |
| Real DATA steps | `tests/processing/stage_01/test_derive.py`, `test_features.py` | Test Polars operations, edge cases, and SAS-specific semantics |
| Checkpoint helper | `tests/test_checkpoints.py` | Test file creation, exact filename, content, and logging |

**Mocking belongs under `tests/`, not `src/etl/`.** For runner tests, patch `pipeline.STAGES`, not only `stage_01.read_dataset`, because patching the reader alone allows real downstream SQL to run on a toy DataFrame that lacks `RID`. For stage tests, make sure a mocked downstream failure doesn't occur *before* the particular checkpoint you expect is written. A `Checkpoint not found` error often means the test uses an outdated filename.

Run from the project root, with the intended virtual environment:

```powershell
python -m pytest -v --tb=short
python -m pytest tests/test_pipeline.py -v
python -m pytest tests/processing/stage_01/test_features.py -v
```

The third command applies once that test file exists. The tests may pass while a SAS-vs-Python discrepancy remains; SAS parity is a separate validation task.

## 8. Common changes: where should a maintainer look?

| Desired change | Primary location | Why |
|---|---|---|
| Move a source directory on a workstation | `settings/workstation.json` | Maps root aliases to filesystem directories |
| Change the required input filename or dataset alias | `config/paths.py` and stage references | Defines logical dataset requirements |
| Choose a different source dataset for program 1 | `stages/stage_01.py`, stage-local `SOURCE_NAME` | Stage dependency |
| Change the order of transformations | `stages/stage_01.py` | Stage orchestrates program execution |
| Change the cutoff date, category members, ID mapping | `config/stage_01/rules.py` | Business values |
| Change selected SQL fields, joins, aliases, calculations | `processing/stage_01/extract.sql` | SQL is authoritative for transformation logic |
| Change SQL table registration or bindings | `processing/stage_01/extract.py` | DuckDB/Python boundary |
| Change a DATA-step calculation | Relevant `processing/stage_01/*.py` | Polars/Python transformation implementation |
| Change field definitions/comments | `config/stage_01/fields.py` | Documentation and metadata |
| Change checkpoint writing mechanics | `io/checkpoints.py` | Shared I/O helper |
| Change filename for one checkpoint | Stage's `write_checkpoint()` call and corresponding tests/register | Output identification |
| Change runner lifecycle or manifest behavior | `pipeline.py` | Execution infrastructure |

## 9. Debugging sequence: isolate the layer first

1. **Package import error (`No module named etl`)**: Check `python -c "import sys; print(sys.executable)"` and the editable install (`python -m pip install -e . --no-deps` from the root with the intended `.venv`). Running pytest can conceal an uninstalled package if pytest adds `src` to its import path.
2. **`missing source root`**: Compare `(root_alias, relative_file)` order in `DATASETS` with `source_roots` in `workstation.json`; ensure the inner mapping value is a tuple, not a set.
3. **DuckDB table not found**: Ensure `con.register("df_foo", df)` and `FROM df_foo` match **on the connection executing the SQL**.
4. **DuckDB `BinderException: y.RID`**: Print/check the input DataFrame schema. The `y` alias exists, but its registered table lacks source column `RID`; in a test, check whether a two-column mocked reader was allowed to reach real SQL.
5. **DuckDB missing/excess SQL parameters**: Compare `$parameter_name` occurrences in `.sql` with keys supplied to `con.sql(..., params={...})`. Do not pass unused keys.
6. **DuckDB connection/result in use**: A diagnostic query that only partially consumes its result can block the next command. Remove the diagnostic or fully consume/complete the result before reuse.
7. **Checkpoint absent in pytest**: Check the stage's actual `write_checkpoint` filename, output path, and whether a mocked function raises before the write.
8. **Windows manifest permission failure**: Look for another handle accessing the manifest and inspect the *first* exception in logs; the manifest write could be masking an earlier processing exception.
9. **Success but wrong values**: Check SAS date conversion, omitted temporary filters, sort- and BY-dependent logic, conditional `LAG`, null/NaN handling, lookup cardinality, and output aliases. **Only SAS-parity comparison establishes equivalence.**

## 10. Practical handoff procedure for the workplace LLM

For each new SAS operation, provide:

1. `architecture.md` plus this guide, or the relevant sections.
2. The actual `stages/stage_XX.py`, relevant `processing/` and `config/` modules, and their current names (so the model won't invent replacements).
3. The **complete SAS operation**, including macro definitions, relevant `PROC SORT`, previous outputs, and input schema.
4. The desired output SAS dataset name, descriptive processing-function name, checkpoint name, and focused test location.
5. The requirement: **do not redesign the architecture; translate one operation faithfully, produce tests, and show minimal stage integration.**

For SAS DATA steps, use the companion [`sas_datastep_translation_prompt.md`](sas_datastep_translation_prompt.md). After implementing, run focused tests and the full suite, preserve the new checkpoint, compare against SAS output, and update `translation_register.csv` with the parity status.

**Summary:** The project is an **ordered series of explicit DataFrame transformations**. Configuration identifies inputs and business values; readers create DataFrames; SQL/Polars processing transforms them; stages coordinate and checkpoint them; the pipeline manages execution artifacts; tests verify each layer; SAS comparisons verify equivalence.

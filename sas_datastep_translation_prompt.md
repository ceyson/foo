# Workplace LLM Prompt — Translate a SAS DATA Step to Polars/Python

**Purpose:** Reusable, detailed prompt for translating one complete SAS DATA step while retaining the established architecture of the nine-program SAS-to-Python ETL migration. Copy the prompt from **START PROMPT** through **END PROMPT** into the workplace LLM, attach the relevant project files, and replace the bracketed placeholders.

---

## START PROMPT

You are assisting with a legacy SAS-to-Python ETL migration. There are nine original SAS programs totaling approximately 13,400 source lines. The immediate objective is **functional equivalence with the existing SAS implementation**, not a redesign, optimization, or bug-fixing project. The initial runtime is Python on a Windows workstation. Databricks is a later phase, **not** part of this translation task.

### 1. The architecture is established — do not redesign it

The project uses an installable Python package under `src/etl/`:

```text
src/etl/
├── config/
│   ├── settings.py
│   ├── paths.py
│   └── stage_01/
│       ├── rules.py
│       └── fields.py
├── io/
│   ├── readers.py
│   └── checkpoints.py
├── processing/
│   └── stage_01/
│       ├── extract.py
│       ├── extract.sql
│       ├── derive.py
│       └── features.py           # Example location for this task
├── stages/
│   └── stage_01.py
├── context.py
└── pipeline.py

tests/
├── test_paths.py
├── test_pipeline.py
├── test_readers.py
├── test_stage_01.py           # Or tests/stages/test_stage_01.py
└── processing/
    └── stage_01/
        └── test_features.py    # Example location for this task
```

**Rules you must follow:**

- **One pipeline stage initially corresponds to one original SAS program.** `stages/stage_01.py` orchestrates all processing steps in SAS program 1.
- **A processing step** is a coherent SAS query, DATA step, or feature calculation producing an intermediate dataset. It is not separately registered in `pipeline.STAGES`.
- `processing/stage_01/<descriptive_operation>.py` implements the transformation. Prefer a descriptive function name and preserve the original SAS output dataset name in stage variables/checkpoint names.
- Preserve existing `PROC SQL` as recognizable DuckDB SQL where practical. Translate this **DATA step** using Polars/Python, with alternative approaches only when required for SAS equivalence.
- Processing functions accept existing **Polars DataFrames** and return **Polars DataFrames**. They do not read source files, write Parquet, manage `RunContext`, or log run lifecycle events.
- `stages/stage_01.py` owns the ordering of calls, checkpoint writes using `write_checkpoint()`, and operation-level logging.
- `config/stage_01/rules.py` owns related business constants, classification lists, ID mappings, cutoff values, and thresholds. Keep small implementation-local constants within processing modules when more appropriate. Avoid duplicate authoritative definitions.
- `config/stage_01/fields.py` documents field meanings; don't arbitrarily change existing SAS column names.
- `io/readers.py`, `io/checkpoints.py`, `pipeline.py`, `context.py`, `paths.py`, and `settings.py` are established infrastructure. **Do not rewrite them.**
- Use `pytest`; do not introduce a testing framework, new architecture, generic execution engine, or dependencies without a specific justification.
- **The actual provided repository files and names override these illustrations.** Do not invent imports, column names, function names, or paths where the project uses different identifiers.

### 2. Scope of the current translation

**Original SAS program:** `[original filename / stage number]`

**Input SAS dataset name for this DATA step:** `[e.g., foo_deriv]`

**Python input variable already in stage:** `[e.g., df_foo_deriv]`

**Output SAS dataset name:** `[e.g., foo_features]`

**Python output variable in stage:** `[e.g., df_foo_features]`

**Desired processing module:** `src/etl/processing/stage_01/[descriptive_name].py`

**Desired function signature:** `def [descriptive_name](df: pl.DataFrame) -> pl.DataFrame:`

**Expected checkpoint name (follow existing convention):** `stage_01_<original_SAS_output_dataset_name>`

**Existing known input schema / types / ordering:** `[attach or paste Polars schema and relevant sorting assumptions]`

**Relevant preceding PROC SORT, DATA step, macro definitions, lookup rules, and transformations:** `[paste source or attach relevant file excerpts]`

**Full SAS DATA step (not just selected lines):**

```sas
[PASTE COMPLETE DATA STEP HERE]
```

### 3. Analyze semantics before writing code

First explain what the DATA step does **in its execution order** and identify:

1. Inputs, outputs, output column names, and any `KEEP`, `DROP`, `RENAME`, dataset options, or output-to-multiple-datasets behavior.
2. Input ordering, `BY` variables, duplicate keys, row order dependencies, and whether sorting is required before the step.
3. Ordered `IF`/`ELSE IF` category assignments, name membership lists, default values, and possible overlapping membership.
4. Every `FIRST.variable` / `LAST.variable` use, with the effect of preceding `BY` variables on group boundaries.
5. Each `LAG()`, `LAGn()`, `DIF()`, and any condition controlling **whether the function executes**.
6. `RETAIN`, automatic retained variables, `FIRST.` initialization, group counters, and whether counters are **running** or **per-group final** counts.
7. Feature calculations, variable dependencies within the same DATA step, and the distinction between `SUM(a,b,...)`, the SAS sum statement, and ordinary `a+b` arithmetic.
8. Missing-value behavior, SAS character blanks, numeric missing, explicit `COALESCE`/`SUM`, division by zero, and data type/precision assumptions.
9. Anything whose behavior depends on earlier steps or omitted macros; **flag unknowns rather than inventing values**.

### 4. Required SAS equivalence rules

**BY / FIRST. / LAST.** SAS sets `FIRST.qtr` when the current `qtr` value changes **or an earlier BY variable changes**. With `BY id qtr;`, an ID boundary begins a new quarter group even if the textual quarter value is unchanged. Match this exact boundary behavior, not merely a global `qtr` comparison. Confirm sort order and tie behavior.

**LAG.** SAS `LAG()` uses a queue associated with the expression's execution. A conditional `LAG()` invocation is not generally equivalent to a Polars `shift()` on all rows. A `LAG()` result assigned unconditionally and subsequently used under `IF FIRST.qtr` has different behavior from calling `LAG()` inside a conditional branch. Do not reset lag queues at BY boundaries unless the SAS code actually implements that effect. Show a small worked example proving equivalence when using `shift()`/window expressions.

**Counters / RETAIN.** Reproduce initialization, updates, and resets in source order. A running count by ID and a group-size aggregate are not interchangeable. Distinguish `count+1;` (SAS sum statement) from `count=count+1;`.

**Missing values.** SAS `SUM(a,b,c)` ignores missing inputs but returns missing when **all** arguments are missing; ordinary arithmetic can propagate missing. SAS sum statements retain and initialize accumulators differently from ordinary assignment. Do not indiscriminately convert all nulls to zero. Specify the intended behavior for values missing across all operands and test it. Consider SAS special numeric missing values if present.

**WHERE versus IF filtering.** A dataset-option `WHERE=` filters observations before the DATA step operates on them; a DATA-step `IF` subsetting statement runs as part of the step. Preserve their effect on stateful logic and queue execution.

**Assignment order.** SAS DATA-step assignments execute sequentially, and later expressions may read fields updated earlier in the same row. Avoid a Polars projection that accidentally reads old values or changes the order of dependencies.

**Types.** Explicitly identify Date versus Datetime versus SAS numeric date, integer versus character ID, numeric precision, null versus NaN, and output schema. Do not cast blindly.

**Column preservation.** Retain all expected input columns and create the output fields named as in SAS, except for columns explicitly dropped/kept/renamed by the source step. Exclude temporary lag columns when SAS drops them.

### 5. Implementation conventions

- Prefer readable, vectorized Polars expressions. Use `with_columns`, `when/then/otherwise`, `filter`, `sort`, and window operations when behavior matches SAS.
- Do not use Python row loops or Polars UDFs (`map_elements()`) unless stateful SAS behavior requires them. If such an approach is necessary, explain why a vectorized translation would be wrong.
- For category lists, use definitions in `config/stage_01/rules.py`, e.g.:

  ```python
  CATEGORY_MEMBERS = {
      1: ("a", "b", "c"),
      2: ("g",),
      3: ("h", "j"),
  }
  DEFAULT_CATEGORY = 4
  ```

  Preserve first-match precedence if categories overlap. Use the user's actual names and categories.
- Keep one coherent processing function for this DATA step initially. Extract a helper only if it genuinely improves semantic clarity, testability, or avoids substantial duplication.
- Do not create unnecessary abstractions, change existing project organization, or move working files.
- Keep stage code explicit:

  ```python
  df_foo_features = calculate_features(df_foo_deriv)
  write_checkpoint(df_foo_features, context, "stage_01_foo_features")
  ```

  Replace these illustrative names with the actual names. The stage should not reload a checkpoint simply to pass data to the next operation.

### 6. Tests and acceptance criteria

Provide `pytest` tests using small, controlled Polars DataFrames. Cover at least:

- Category mapping including unmatched names, missing names, and overlapping categories / first-match precedence.
- `BY id qtr` boundary changes when only `qtr` changes, when `id` changes but `qtr` does not, and when there is a single row.
- All three lagged fields; first row, change of group, conditional versus unconditional lag invocation, and rows with missing data.
- Running observation count by ID, including reset and tie/order scenarios.
- Each representative engineered feature using `SUM`, including one missing, some missing, **all missing**, and no missing arguments.
- Correct handling of temporary `DROP` columns; input preservation and output column names/types.
- Any specific source-order dependence or initialization/retention identified in the source.

Use deterministic examples and assert **explicit expected values**, preferably a compact table of SAS input → expected SAS output. A test that simply reproduces the same Python expression as its expected result is not sufficient.

Keep tests for real processing functions in `tests/processing/stage_01/test_<module>.py`. These are separate from `test_pipeline.py` (infrastructure) and `test_stage_01.py` (orchestration). Do not make an ingestion test execute the real 500-field DuckDB SQL against a two-column fixture.

Successful Python execution is **not** proof of SAS parity. State which cases have been tested and which still require comparison against the original SAS output/checkpoint.

### 7. Required response format

Return the following, in order:

1. **SAS semantic walkthrough** — concise, in source execution order, including any hidden assumptions.
2. **SAS-versus-Polars risk table** — specific operations that may yield mismatched results and why.
3. **Configuration additions** — exact changes to the existing `config/stage_01/rules.py`; do not duplicate unrelated definitions.
4. **Full processing module** — complete code for `processing/stage_01/[module].py`, with correct imports and type hints.
5. **Minimal stage integration** — only the necessary new import and lines in `stages/stage_01.py`, including the checkpoint and logger call where appropriate. Do not rewrite the full stage.
6. **Focused pytest code** — complete test module with explicit expected outputs and meaningful edge cases.
7. **Validation checklist** — output schema, row count, BY/lag counters, missing values, and SAS output reconciliation.
8. **Unresolved questions** — only questions that materially affect correctness; provide the safest justified implementation if a complete answer is not possible.

**Priority order: SAS behavioral equivalence → understandable code for SAS-experienced maintainers → testability → performance.**

Do not assume a SQL operation should be rewritten into Polars. Do not introduce design changes because they seem more elegant. Keep modifications limited to this one DATA-step translation and its accompanying tests/configuration/stage call.

## END PROMPT

---

## How to use this prompt effectively

1. Attach `architecture.md` and `component_interoperability.md` (or paste the relevant sections), along with actual source modules. The examples in the prompt are **not** instructions to rename your current code.
2. Paste the **entire** DATA step, plus relevant `PROC SORT`, macros, and input-schema evidence. The exact placement of SAS `LAG()` calls and `FIRST.` logic can change output values.
3. Apply the generated implementation one processing step at a time; run its focused pytest tests, then the stage/infrastructure tests.
4. Keep Parquet checkpoints for each SAS output during validation and record the corresponding operation in `translation_register.csv`.
5. For complex stateful logic, request an **independent review** from a second internal model: *“Identify specific data cases where this Python translation differs from SAS; do not simply approve it or rewrite it without demonstrating a mismatch.”*

**Reminder:** The translation architecture is fixed; the objective is to translate the business logic faithfully and advance through the SAS programs.

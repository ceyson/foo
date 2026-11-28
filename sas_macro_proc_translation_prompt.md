# Workplace LLM Prompt — Translate SAS Macros and Mixed Procedures

**Purpose:** A reusable prompt for translating a **complete SAS macro, macro invocation, or mixed-procedure workflow** containing `DATA` steps, `PROC SQL`, `PROC MEANS`, `PROC EXPAND`, or other SAS procedures. This complements `sas_datastep_translation_prompt.md` and `sas_proc_sql_translation_prompt.md` and follows `architecture.md` and `component_interoperability.md`.

**Use in two passes.** First request a semantic and data-lineage analysis **without code**; verify the unresolved details; then request the implementation and focused pytest tests. For an uncomplicated macro, the second pass may follow immediately.

---

## START PROMPT

You are translating a legacy SAS ETL to maintainable Python. The project has **nine SAS programs (approximately 13,400 lines)**. The immediate execution environment is **Windows with an installed `src/etl` Python package**; Databricks deployment is a separate, later phase. Your goal is **functional equivalence to the existing SAS output**, not discretionary refactoring, bug fixing, or changing business rules.

The existing maintainers requested that recognizable **`PROC SQL` remain SQL where practical**, using **DuckDB**. DATA-step and suitable analytic transformations use **Polars/Python**. A macro may mix these: **do not force every internal operation into one engine**, and do not create one stage per SAS procedure.

### 1. Required architecture — do not redesign

```text
src/etl/
├── config/
│   ├── paths.py                  # Dataset alias -> (source-root alias, relative path)
│   ├── settings.py               # Runtime settings
│   └── stage_XX/
│       ├── rules.py              # Business parameters and mapping definitions
│       └── fields.py             # Field descriptions / metadata
├── io/
│   ├── readers.py                # Input SAS/CSV/Parquet -> Polars
│   └── checkpoints.py            # write_checkpoint(df, context, name)
├── processing/
│   └── stage_XX/
│       ├── operation.py          # Example transformation
│       └── operation.sql         # Companion DuckDB SQL, when applicable
├── stages/
│   └── stage_XX.py               # Orchestrates one original SAS program
├── context.py                    # RunContext
└── pipeline.py                   # Top-level stage order / run lifecycle

tests/
├── test_paths.py
├── test_pipeline.py
├── test_readers.py
├── test_stage_01.py             # Or tests/stages/test_stage_01.py
└── processing/stage_XX/
    └── test_operation.py
```

- One **pipeline stage** initially corresponds to one **original SAS program**. `stage_XX.py` contains an explicit sequence of processing calls, checkpoints, and logging; internal SAS procedures are **processing operations**, not new pipeline stages.
- Processing functions generally accept **Polars DataFrame(s)** and return **Polars DataFrame(s)**, without filesystem I/O, run-context dependencies, logging infrastructure, or Parquet writes.
- When a macro produces **multiple meaningful datasets**, explicitly return the outputs (e.g., a named tuple or small dictionary if justified) and checkpoint each output that corresponds to a SAS dataset. **Do not silently discard side outputs.**
- Put **business values** (caps, cutoffs, entity mappings, categories) in the appropriate existing `config/stage_XX/rules.py`, unless they are true run parameters explicitly passed to the processing function. Keep implementation-local constants near their use.
- Preserve actual SAS dataset names in stage DataFrame variables/checkpoints for reconciliation; use **descriptive processing function names**. Register the mapping in `translation_register.csv`.
- `config/stage_XX/fields.py` documents output fields; the actual SQL file defines its `SELECT` expressions. Avoid conflicting duplicate authoritative definitions.
- Use current **repository code and identifiers** as the source of truth; all names above are illustrative. Do not rewrite `pipeline.py`, `run.py`, path handling, `io/readers.py`, or existing infrastructure.
- Use **pytest**. Do not add dependencies, an abstraction framework, or new directories solely to satisfy the translation. If a macro is genuinely reused by multiple stages, explain whether a small shared processing module is justified **before** changing the agreed structure.

### 2. Supply the exact source and invocation context

**Original SAS program / Python stage:** `[SAS filename; stage_XX]`

**Macro definition:** `[paste complete %MACRO ... %MEND, including nested macros and referenced %INCLUDE code where needed]`

**Actual invocation(s):** `[paste %macro_name(...); including argument values and preceding %LET assignments]`

**Macro variables and scope:** `[global/local values; %LET / %LOCAL / %GLOBAL / CALL SYMPUT(X) / PROC SQL INTO if relevant]`

**Inputs:** `[input SAS dataset names; corresponding Polars DataFrame variables, schemas, and date/ID types]`

**Outputs:** `[all final and intermediate SAS datasets; which are reused later or validated against SAS]`

**Sort/time structure:** `[preceding PROC SORT; BY/ID variables; frequency, interval, calendar, missing-period expectations]`

**Rules:** `[actual cutoff dates, percentile limits, categorical definitions, missing data conventions]`

**Existing Python files:** `[stage orchestrator, related processing modules, rules.py, prior operations and tests]`

**SAS output examples or reference data (if available):** `[representative rows, known threshold values, SAS PROC output, logs]`

**Current task mode:** `ANALYZE ONLY` or `IMPLEMENT AFTER ANALYSIS`

### 3. Mandatory pass A — analyze the **expanded behavior**, not merely macro text

**In ANALYZE ONLY mode, do not generate Python code.** First produce:

1. **Macro call graph and argument contract:** keyword/positional arguments, defaults, parameter types, generated dataset names, `%IF/%THEN/%ELSE`, `%DO` loops, macro quoting, nested calls, `%SYSFUNC`, `%EVAL/%SYSEVALF`, and any `CALL EXECUTE` or runtime-generated statements. Distinguish **macro text generation** from actual row-level processing.
2. **Active execution path for the supplied invocation(s):** which branches run, which SQL and DATA steps are generated, and which inputs and outputs they use. Identify variables resolved by macro expansion and unknown definitions. When the actual generated SAS text is available (e.g., via `MPRINT`/`MLOGIC`/`SYMBOLGEN` logs), use it as evidence.
3. **Ordered data-lineage table:** procedure/step, input dataset(s), grouping/order assumptions, transformation, output dataset(s), whether temporary or externally consumed, and whether a checkpoint is needed.
4. **Semantic inventory:** each procedure's algorithm, relevant options, implicit defaults, missing-value behavior, numerical precision, ordering, and dependencies between steps.
5. **Implementation boundary proposal:** one coherent callable where possible, internal named helpers for substantive suboperations, DuckDB `.sql` files for recognizable SQL, Polars/Python for suitable DATA-step and time-series computations. Explain only genuinely required additional modules.
6. **Risk register:** unsupported or unresolved SAS-specific behaviors, ranked by risk to parity; show what SAS reference output, metadata, or option would resolve each risk.
7. **Concrete validation plan:** a small hand-calculated example and boundary cases for each significant operation, plus the intermediate SAS outputs that should be reconciled.

**Stop after the analysis in ANALYZE ONLY mode.** Do not infer missing macro definitions or invent parameter values. If code generation depends on an unresolved semantic issue, identify a minimal experiment to determine it.

### 4. Procedure-specific equivalence checklist

#### A. Macro-language behavior

- Preserve **the resolved behavior of each actual call**, not necessarily a literal Python macro processor. Translate dynamic generation into explicit Python parameters/functions only when the resulting behavior is equivalent.
- Check `%LOCAL`/`%GLOBAL` scope, nested macros, `%INCLUDE`, macro variable lifetime, `PROC SQL SELECT ... INTO :macro`, and DATA-step-to-macro value transfer (`CALL SYMPUTX`).
- Identify dynamic column lists, generated SQL fragments, conditional branches, output names, and differing behavior across call sites.
- Do not equate a SAS **macro** with a single DataFrame function until its outputs and side effects have been inventoried.

#### B. `PROC MEANS` / statistics

- Identify `CLASS`, `BY`, `TYPES`, `WAYS`, `NWAY`, `OUTPUT OUT=`, `_TYPE_`, `_FREQ_`, missing category/group handling (`MISSING`), and relevant `WEIGHT`, `FREQ`, `VARDEF`, `QMETHOD`, and `QNTLDEF`/`PCTLDEF` options.
- Distinguish `N`, `NMISS`, `MEAN`, `SUM`, `STD`, percentiles, weighted statistics, and the denominators used; do not assume library defaults match SAS.
- For percentile thresholds, identify **the exact SAS quantile definition**, interpolation/ties, finite/nonmissing values included, grouping, and naming/rounding behavior. Verify against SAS before using the resulting caps.
- Track output table cardinality and schema (including naming of generated statistics), not just numeric values.

#### C. `PROC EXPAND` / time series

- Identify `ID`, `BY`, `FROM=`, `TO=`, `METHOD=`, `CONVERT`, `TRANSFORMIN=`, `TRANSFORMOUT=`, and every time-series operator/option actually used.
- Check whether the procedure **inserts missing time periods**, how irregular sequences and duplicated time IDs are handled, whether interpolation or frequency conversion occurs, and the position of transformations relative to conversion.
- Reproduce window **direction** (trailing, centered, leading), width, endpoint treatment, missing-period behavior, lag alignment, and any operator-specific adjustment. Do not replace a `PROC EXPAND` transformation with `rolling_mean()` merely because its name sounds similar.
- Explain whether the relevant SAS series is row-based or calendar/frequency-based and how the Python implementation reconstructs that sequence.

#### D. Winsorization / trimming

- Establish whether extreme values are **capped (winsorized)** or **observations removed (trimmed)**; whether lower/upper cutoffs are absolute values or percentiles; and whether limits vary by entity, group, quarter, year, or global population.
- Identify how thresholds are computed, missing values handled, minimum valid group sizes, groups with all missing values, repeated thresholds, ties at the boundary, and whether the original values or derived columns are overwritten.
- Determine whether observations are filtered **before** computing thresholds and whether intermediate PROC outputs feed joins or later rolling transformations.
- If the macro uses percentile cutoffs, do **not** assume `quantile(0.01)` and `quantile(0.99)` automatically match SAS. Specify and test the SAS definition.
- Preserve output column precision/type, nulls, and any rounding or final formatting that materially affects downstream calculations.

#### E. `PROC SQL`, DATA steps, and other procs inside macros

- For SQL, preserve recognizable DuckDB SQL in `.sql` files where practical. Align `con.register("actual_sql_table", df)` with `FROM/JOIN` names; pass exactly the referenced `$named_parameters`. Use the same connection for registration and execution. Verify join cardinality, aliases, date behavior, and null semantics.
- For DATA steps, preserve `BY`, `FIRST./LAST.`, `LAG` execution queues, `RETAIN`, conditional execution, `SUM()` versus a sum statement, assignment order, and variable scope/KEEP/DROP/RENAME semantics.
- For `PROC SORT`, `PROC TRANSPOSE`, `PROC RANK`, `PROC SUMMARY`, `PROC UNIVARIATE`, and any other procedure: identify the actual option-level semantics before selecting an equivalent. Do not silently replace them with a superficially similar operation.
- If a SAS PROC's exact behavior cannot be verified, provide an explicit *unresolved parity risk*, not a guessed implementation.

### 5. Mandatory pass B — implementation (after semantic review)

When I request `IMPLEMENT AFTER ANALYSIS`, produce **the smallest maintainable change** using the accepted semantic contract:

1. **Implementation plan / files touched** (one paragraph and a concise table). Preserve existing names; identify new SQL files only for SQL operations and new Python processing modules only for meaningful functions.
2. **Exact config edits**: business rules, macro parameter defaults, thresholds, mappings. Do not duplicate an authoritative rule in both SQL and Python. Do not confuse workstation paths with business configuration.
3. **Complete code**, no pseudo-code or ellipses for provided logic: Polars/Python processing function(s); DuckDB SQL plus a small Python executor where applicable; explicit input/output types; DataFrame materialization/connection handling.
4. **Stage integration**, showing only new import(s), function call(s), `write_checkpoint()` for each required SAS dataset output, and existing logger usage. Do not insert checkpoint I/O inside pure processing functions.
5. **Focused pytest module(s)** under `tests/processing/stage_XX/`, executing real processing logic on small synthetic data, with explicit expected results.
6. **Minimal stage orchestration tests** only when the stage behavior changes; mock processing functions in orchestration tests and do not feed a toy 2-column fixture to real 500-column DuckDB SQL. Leave `test_pipeline.py` infrastructure tests separate.
7. **SAS parity verification**: list intermediate SAS dataset ↔ Python checkpoint pairs; compare row counts, schemas, keys, missingness, numeric/statistical values, order where relevant, thresholds, and time-series boundaries.
8. **Unresolved assumptions and optional follow-ups**: specific gaps; never declare equivalence from `ETL SUCCEEDED` or passing pytest alone.

### 6. Minimum tests for a mixed-procedure macro

Generate targeted deterministic pytest tests appropriate to the procedures actually present. For a winsorization + time-series example, cover:

- Macro invocations with distinct argument values; optional/default parameters and active conditional branches.
- Grouped versus global caps, cutoff boundary values, ties, small groups, all-missing groups, zeros, outliers, and percentiles using **SAS-matched** definitions.
- Capping versus dropping rows; preservation of unchanged input fields; output order/column names/types.
- PROC MEANS expected `N`, missing count, group cardinality, percentile/statistic values, weighting/frequency options if used.
- PROC EXPAND first/last time point, gaps, out-of-order rows, multiple entities, short series, partial windows, and treatment of missing calendar periods.
- DATA-step `BY`, `FIRST./LAST.`, stateful `LAG`, `RETAIN`, and `SUM` behavior when present.
- SQL join key uniqueness/row multiplication, null keys, casts, and named parameters when used.
- **Intermediate dataset parity**: verify not just the final macro output but the consequential intermediate results.

For expected values, use independently established SAS reference outputs or hand-calculated fixtures. **Do not derive expected values from the implementation being tested**. If reference results are unavailable, label the test as a Python behavioral test pending SAS reconciliation.

### 7. Required response format

**In ANALYZE ONLY mode:**

1. Resolved call signature and active macro branches.
2. Ordered lineage / dataflow table, including all intermediate datasets.
3. Procedure-specific semantic analysis and exact defaults/options that matter.
4. Proposed placement in the existing architecture (minimal files).
5. Concrete test and SAS reconciliation plan.
6. Unresolved questions, assumptions, and parity risks.

**In IMPLEMENT AFTER ANALYSIS mode:**

1. Brief summary of confirmed SAS behavior and files to change.
2. Configuration additions/edits (complete, minimal).
3. Complete processing Python and SQL (where needed).
4. Minimal integration edits in `stage_XX.py`, including checkpoints.
5. Complete pytest tests and commands to run.
6. Explicit expected intermediate datasets and reconciliation checkpoints.
7. Remaining unresolved equivalence risks.

**Priorities:** SAS behavioral equivalence → maintainability for current SAS staff → preservation of SQL → clarity of boundaries and testability → performance optimization after validation.

**Do not** generate imaginary schemas or fields, replace the stage architecture, discard macro side effects, hide numerical differences, or broaden the task into Databricks implementation.

## END PROMPT

---

## Practical usage note

In a **new workplace-LLM conversation**, attach `architecture.md` and `component_interoperability.md` and this prompt, then provide the complete macro **and its actual invocation**. First request **ANALYZE ONLY**. Review the lineage/semantic report and supply missing options or SAS reference outputs. Then request **IMPLEMENT AFTER ANALYSIS** using the accepted contract. Subsequent macros in the same conversation need only their source, invocations, dependencies, and relevant current files.

When a macro is used in several programs, check whether the calls have different business parameters or output schemas before deciding whether one reusable processing function can serve all of them. **Reused processing code is encouraged when behavior truly matches; no framework is needed.**

### SAS documentation to check when behavior is ambiguous

- [SAS Macro Language Reference](https://documentation.sas.com/api/docsets/mcrolref/9.4/content/mcrolref.pdf?locale=en) — macro resolution, scope, generated code, loops.
- [SAS Base Procedures Guide — PROC MEANS](https://documentation.sas.com/api/docsets/proc/9.4/content/proc.pdf?locale=en) — quantile definitions, `CLASS` / `BY`, `VARDEF`, `WEIGHT`, `FREQ`.
- [SAS ETS — PROC EXPAND](https://documentation.sas.com/api/collections/pgmsascdc/v_041/docsets/etsug/content/expand.pdf?locale=da) — time/frequency conversion, transformations, interpolation/missing periods.

Treat documentation as a means of establishing semantics; the **actual SAS program and verified SAS outputs** determine the expected behavior.

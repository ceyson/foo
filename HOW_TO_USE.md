# How to Use This SAS-to-Python Translation Kit

**For:** A nine-program, approximately 13,400-line SAS migration to Python running first on Windows. You have access to a workplace LLM with document uploads, a short custom-instructions field, and several GPT models, but **no Projects workspace**.

**This ZIP is reference material, not executable ETL code.** Put these documents in your repository's `docs/` folder. Keep the actual working repository files as the authoritative source of names, APIs, schemas, and checkpoint filenames.

## 1. Contents and what each file is for

| File | Use |
|---|---|
| `architecture.md` | Stable rules: one original SAS program per stage; `config/`, `processing/`, `stages/`, `io/`, checkpoint and test organization. |
| `component_interoperability.md` | Runtime handoffs: `run.py` → settings/paths → pipeline/context → stage → Polars/DuckDB → checkpoints/logs. |
| `sas_datastep_translation_prompt.md` | Translate a complete SAS DATA step with Polars/Python, including stateful `BY`/`LAG`/`RETAIN` and focused pytest tests. |
| `sas_proc_sql_translation_prompt.md` | Preserve recognizable `PROC SQL` in DuckDB `.sql` files with a Python wrapper, parameter registration, joins, and tests. |
| `sas_macro_proc_translation_prompt.md` | Analyze and translate custom macros and mixed procedures such as winsorization with DATA steps, SQL, `PROC MEANS`, `PROC EXPAND`. **Use two passes for complex workflows.** |
| `translation_register.csv` | Track original program, input/output SAS datasets, Python module/function, checkpoint, tests, and SAS parity status. |
| `HOW_TO_USE.md` | This guide: uploads, prompt selection, validation, model review, and restart/handoff instructions. |

## 2. First time in a new workplace-LLM conversation

1. Upload or attach `architecture.md` and `component_interoperability.md`. They set the non-negotiable conventions.
2. Upload **only the appropriate translation prompt** for the operation you will work on. Use the macro prompt for mixed workflows even when they contain SQL and DATA steps; it can refer to the other prompt when needed.
3. Supply the **current actual repository files** relevant to this operation—e.g., `stages/stage_01.py`, `config/stage_01/rules.py`, prior processing modules, relevant tests, and input schema. Supply the full SAS block and macro definitions/invocations/dependencies.
4. Ask the model to follow the conventions but **favor real code over illustrative names in the documents**. Never expect it to infer the rest of your local repository.
5. For complex macros, explicitly start with `ANALYZE ONLY`. Do not ask for code before the semantic and lineage analysis is acceptable.

**Uploads are not necessarily persistent context.** Having files stored in the workplace application does not guarantee that every new conversation or selected model can read them. Reattach the relevant documents at the beginning of a new conversation unless your particular application explicitly confirms they are available to that session.

## 3. Operation-by-operation workflow

| Step | What you supply / do | What the LLM returns |
|---|---|---|
| A. Establish inputs | Complete SAS unit, preceding sort and macro definitions, actual input DataFrame names/schema, output SAS dataset(s). | Semantic analysis; all inputs/outputs and dependencies. |
| B. Pick prompt | DATA step → DATA-step prompt; `PROC SQL` → SQL prompt; custom macro or multi-procedure sequence → macro prompt. | Exact changes conforming to architecture. |
| C. Implement | Actual stage/config/processing modules and naming conventions. | Processing `.py` and `.sql` if relevant, targeted configuration edits, minimal stage integration. |
| D. Test | Run targeted pytest; send tracebacks and relevant files back to the same chat if needed. | Focused tests with independently specified expected values. |
| E. Reconcile | Run the local ETL; compare each Parquet checkpoint with its original SAS dataset. | Identified parity risks; focused corrections. |
| F. Record | Update `translation_register.csv` with checkpoint/test and parity status. | Next operation ready. |

### Essential execution examples (Windows PowerShell, project root)

```powershell
# Activate your already-established venv if needed
.\.venv\Scripts\Activate.ps1

# Test one new processing operation
python -m pytest tests/processing/stage_01/test_features.py -v --tb=short

# Run all tests
python -m pytest -v --tb=short

# Execute the actual ETL
python run.py
```

**Do not equate** `ETL SUCCEEDED` or green pytest with SAS equivalence. Verify row counts, column names/types, null/missing counts, key cardinality, numeric results, date/quarter boundaries, and the relevant sequential/time-series semantics against SAS checkpoints.

## 4. Reusable per-task instruction for an existing conversation

> Follow the uploaded architecture and interoperability guides and the relevant translation prompt. Translate **only** the SAS operation below. Use the real file names and DataFrame names I supply, preserve SAS behavior, return minimal code edits and focused pytest tests, and identify unresolved parity risks. Do not redesign infrastructure. **[Paste complete SAS operation + inputs + outputs + dependencies.]**

For a macro, use:

> **ANALYZE ONLY:** For the complete macro definition and the specific invocation below, resolve active branches, list all intermediate and final datasets in order, identify exact PROC options and defaults relevant to equivalence, explain where it fits the existing modules, and propose tests. Do not generate Python yet. **[Paste macro and call.]**

Then, after reviewing the analysis:

> **IMPLEMENT AFTER ANALYSIS:** Using the accepted analysis, produce the complete minimal processing implementation, exact configuration edits, minimal `stage_XX.py` integration with checkpoints, focused pytest tests, and SAS parity verification steps. Preserve all supplied existing identifiers.

## 5. Short AI preferences / custom instructions (within 240 characters)

Copy this into the persistent **custom instructions** field if your workplace system applies that field to all conversations:

> Follow uploaded SAS ETL architecture. Preserve SAS behavior and names. Keep PROC SQL in DuckDB; use Polars/Python for DATA steps. Supply minimal integration edits and focused pytest tests. Flag assumptions. Don't redesign infrastructure.

The detailed prompt documents carry the rules that cannot fit in the short field. Select response length **detailed** when you need complete code and tests; a concise tone can still be technical and professional.

## 6. How to choose among your models

Do **not** assume the workplace labels Terra, Sol, or Luna imply a universal quality order; implementations and configurations may differ. Start with the available model that performs best on your own small representative tasks. Coding-focused models (such as your available Codex option) may be useful for implementation; use a capable reasoning model for SAS semantic analysis and **a different pass/model for independent parity review** of difficult `LAG`, `RETAIN`, `PROC MEANS`, or `PROC EXPAND` logic.

For a code review prompt, ask:

> Given the original SAS, translated Python/SQL, and tests, find **specific input cases** where the results differ. Focus on queues, group boundaries, quantile definitions, missingness, time frequency, joins, and numeric precision. Give a minimal failing fixture for each discrepancy. Don't simply assert that the code looks correct.

## 7. Reuse, handoff, and file management

- **Within the same conversation:** Keep referencing the attached documents. For the next operation, send only its complete source, required dependencies, schema, and current affected files. If the model stops following a rule, point it back to the relevant document section.
- **At a new conversation:** Reattach architecture + interoperability + appropriate translation prompt and the *current* applicable source files. Do not paste the entire nine-program codebase unless needed.
- **When the implementation changes:** Update docs only when a real convention changes. Keep example identifiers in docs distinct from your production code, and update the translation register every operation.
- **Sensitive workplace data:** Follow your organization's policies for what source data, production logic, logs, and files may be uploaded. Prefer synthetic fixtures or approved snippets for tests and sharing.
- **Working code wins:** If the examples in this archive differ from your repository's actual names (`RID`, `df_foo`, `read_extract`, exact checkpoints), use the real repository names. Do not rename working production code to fit the docs.

## 8. Troubleshooting reminders from this project

- `ModuleNotFoundError: etl`: verify the active virtual environment and editable install; tests may pass under pytest's `pythonpath = ["src"]` even when `python run.py` cannot import `etl`.
- `missing source root: <filename>`: check the `DATASETS` mapping uses **ordered `(root_alias, Path(filename))` tuples**, not `{...}` sets. Source-root aliases come from `workstation.json`.
- DuckDB `table does not exist`: compare `con.register("name", df)` with the actual `.sql` `FROM/JOIN` name and use **the same connection**.
- DuckDB parameter mismatch: every `$param` in SQL needs a matching Python `params` key; **remove unused keys**.
- DuckDB unfinished result: do not leave a diagnostic `execute().fetchone()` result unfinished on the connection before another query.
- Pytest missing `RID` / missing 500 columns: orchestration tests should **mock processing**, while the separate SQL processing test should supply the real required schema.
- Checkpoint `AssertionError: not found`: ensure the test uses the **actual** filename emitted by `write_checkpoint()` and verify the source checkpoint is written before any test-specific interruption.

## 9. Definition of done for each translation

An operation is **implemented** when it has a working processing function/query and explicit integration in its stage. It is **tested** when focused pytest exercises actual transformation logic and edge cases. It is **SAS-validated** only after output reconciliation against the original SAS counterpart, including a record of any known differences. Keep these statuses distinct in the translation register.

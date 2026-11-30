# Task: Analyze and Translate the Next SAS DATA Step and PROC SORT

We are continuing Stage 1 of the established SAS-to-Python ETL migration.

The previous PROC SQL aggregation has been translated successfully. All 187 pytest tests pass, and its output dimensions match SAS.

The next operation consists of:

1. A SAS DATA step of approximately 600 lines, primarily calculating ratios, logarithms, and derived financial features.
2. A subsequent PROC SORT that sorts the resulting dataset by entity identifier and reporting date.

The DATA step writes its output to a permanent SAS library. The PROC SORT writes a separate sorted dataset to WORK.

The original maintainer has confirmed a preference for preserving both datasets.

Follow the established architecture, component interoperability guide, DATA-step translation requirements, and uppercase column-naming convention.

## Phase 1 — Semantic Analysis Only

Do not generate Python code until the analysis has been reviewed.

### A. Dataset dependencies

Identify:

- The exact SAS input dataset.
- The existing Python DataFrame corresponding to that input.
- The DATA step's output dataset.
- The PROC SORT input and output datasets.
- The correct insertion point in `stages/stage_01.py`.

Do not infer dataset identity solely from SAS member names. Multiple SAS libraries may contain identically named datasets.

### B. Calculation analysis

Examine all calculated features.

Identify:

- Ratios and their numerators and denominators.
- Logarithmic transformations.
- Embedded arithmetic and operator precedence.
- Intermediate calculations.
- Reassignments to existing variables.
- Dependencies between derived variables.
- Conditional calculations.
- Missing-value behavior.
- SAS functions requiring special treatment.

Pay particular attention to sequential DATA-step assignments.

Identify cases where a variable is calculated and subsequently referenced in another calculation.

Preserve these dependencies in the Polars implementation.

Do not combine dependent calculations into a single `.with_columns()` call when doing so would change SAS evaluation semantics.

### C. Numerical equivalence

Analyze the behavior of:

- Division by zero.
- Zero or negative logarithm arguments.
- Missing numerators or denominators.
- Missing arithmetic operands.
- Floating-point precision.
- SAS SUM functions, if present.
- Conditional expressions and missing-value propagation.

Identify any differences between SAS and Polars that could affect numerical equivalence.

Do not replace missing values with zero unless explicitly required by the SAS code.

Do not change formulas or calculation order.

### D. Column naming

All input references, calculated features, temporary columns, and output columns must use uppercase column names.

The existing normalization utility is already established.

Do not recreate the utility or introduce redundant normalization.

### E. PROC SORT analysis

Analyze the original PROC SORT separately.

Identify:

- Exact sorting columns.
- Ascending or descending order.
- Sorting options such as EQUALS, NOEQUALS, NODUPKEY, or NODUP.
- Whether duplicate observations are retained.
- Whether sorting changes the output dimensions.
- Whether subsequent operations depend on sorted observations.

The default implementation preference is to use Polars `.sort()` within the existing Stage 1 orchestrator.

Do not create a dedicated processing module for a straightforward sort unless there is a documented technical reason.

### F. Preserve both output datasets

The maintainer has explicitly requested that both datasets remain available.

The implementation must preserve:

1. The DATA-step output before sorting.
2. The separately sorted output produced by PROC SORT.

Use the established checkpoint-writing mechanism.

Preserve the original dataset identities through the existing checkpoint naming convention.

Identify whether the permanent-library output also requires publication through the existing outputs mechanism.

Do not collapse the outputs into one dataset.

### G. Existing architecture

The expected implementation consists of:

- A Polars processing module for the DATA-step calculations.
- Configuration changes only where required.
- Minimal integration into `stages/stage_01.py`.
- A checkpoint for the calculated dataset.
- A separate sorting operation.
- A checkpoint for the sorted dataset.
- Focused pytest tests.

Do not modify previously translated processing operations or redesign the ETL infrastructure.

### H. Testing plan

Propose pytest tests covering:

- Representative ratio calculations.
- Embedded arithmetic.
- Logarithmic transformations.
- Zero denominators.
- Zero and negative logarithm arguments.
- Missing values.
- Dependencies between calculated features.
- Sequential variable assignments.
- Existing-column reassignment.
- Uppercase output column names.
- Preservation of both outputs.
- Correct sort order.
- Duplicate sorting keys.
- Row and column counts.

Use independently determined expected values.

Do not weaken tests to accommodate an incorrect translation.

## Phase 1 Deliverables

Provide:

1. A summary of the DATA-step operation.
2. Verified input and output mappings.
3. A breakdown of calculation categories.
4. An analysis of derived-column dependencies.
5. SAS-to-Polars numerical compatibility risks.
6. A separate assessment of PROC SORT.
7. A proposed implementation and checkpoint sequence.
8. A focused testing plan.
9. Any unresolved ambiguities requiring clarification.

**Stop after Phase 1. Do not generate implementation code until I approve the analysis.**

## Phase 2 — Implementation After Approval

Following approval, generate:

1. The Polars processing module.
2. Required configuration changes.
3. Minimal Stage 1 orchestration changes.
4. Both Parquet checkpoints.
5. Complete pytest tests.
6. A summary of modified files and remaining parity risks.

Preserve the original SAS calculation semantics, operation order, feature names, and dataset identities.

The implementation must maintain both requested outputs without introducing unnecessary architectural complexity.

## SAS Source

I will provide the complete DATA step and subsequent PROC SORT following this prompt.

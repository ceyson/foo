# Task: Semantic Analysis of SAS Macro-Driven Winsorization Operations

We are continuing Stage 1 of the established SAS-to-Python ETL migration.

The preceding SAS DATA step and PROC SORT have been addressed. The next section of the SAS program appears to implement a series of macro-driven winsorization operations.

The supplied SAS code contains:

- Approximately 200 individual macro variable declarations using `%LET` statements, apparently referencing fields in the previously processed dataset.
- A macro that appears to implement iterative execution over a collection of macro variables.
- Four macros that appear to perform winsorization or related statistical transformations.
- Associated PROC MEANS, PROC SQL, DATA step and PROC SORT operations.
- Macro invocation statements.

These descriptions represent preliminary observations and should not be treated as established facts. Independently verify the behavior of the supplied SAS code.

Follow the established project architecture, component interoperability guide, SAS translation requirements and uppercase column-naming convention.

## Phase 1 — Semantic Analysis Only

Do not generate Python code until the analysis and proposed implementation approach have been reviewed and approved.

### A. Macro Variable Inventory

Examine all `%LET` statements and determine:

- The purpose of the macro variables.
- The fields referenced by each declaration.
- Whether all referenced fields exist in the previously processed dataset, where this can be established.
- Whether duplicate field references exist.
- Whether the declarations represent a single collection or multiple logical collections.
- Whether their numbering is continuous.
- Whether their declaration or processing order is significant.
- Whether every declared macro variable is actually used.

Identify any discrepancies without correcting or modifying the original SAS behavior.

### B. Iterator Macro Analysis

Examine the macro responsible for iterative execution.

Determine:

- Its accepted parameters.
- How the iteration bounds are established.
- Whether iteration bounds are inclusive or exclusive.
- How indirect macro variable references are resolved.
- How the referenced fields are passed to other macros.
- Whether the iterator supports multiple functions or macros.
- Whether processing order affects the resulting datasets.
- Whether each iteration operates on the original dataset or the dataset modified by the preceding iteration.

Distinguish macro definitions from actual macro invocations.

Provide a clear explanation of the effective execution sequence.

### C. Individual Winsorization Macro Analysis

Analyze each of the four apparent winsorization macros independently.

For each macro, document:

1. Purpose and statistical methodology.
2. Input parameters.
3. Input datasets.
4. Referenced variables.
5. Population selection and filtering criteria.
6. Grouping or classification variables.
7. Statistics calculated by PROC MEANS.
8. Statistical thresholds or bounds.
9. PROC SQL calculations, joins and filtering.
10. DATA step transformations.
11. Treatment of missing values.
12. Treatment of observations outside calculated bounds.
13. Treatment of observations exactly equal to calculated bounds.
14. Treatment of groups with insufficient observations or missing statistics.
15. Output datasets and modified or newly created fields.
16. Dependencies on preceding macro executions.
17. Associated sorting operations.

Determine whether each macro actually performs winsorization in the conventional statistical sense or implements a different transformation.

Provide mathematical expressions or pseudocode where helpful to explain the methodology.

### D. SAS Execution Semantics

Identify SAS-specific behavior that must be preserved to achieve functional equivalence.

Pay particular attention to:

- Missing-value comparisons.
- Statistical calculation definitions and defaults, including percentile definitions if applicable.
- PROC MEANS grouping and output behavior.
- PROC SQL aggregation and potential remerging behavior.
- DATA step assignment order.
- Conditional execution.
- DATA step MERGE and BY-group behavior, where applicable.
- Dataset overwriting.
- Intermediate dataset reuse.
- Sorting and duplicate handling.
- Sequential versus independent execution.
- Macro variable resolution and scope.

Do not assume that default Python, Polars, NumPy or DuckDB behavior is equivalent to the corresponding SAS behavior.

### E. Cross-Macro Comparative Analysis

Compare all four macros collectively.

Produce a comparison matrix containing, at minimum:

| Characteristic | Macro 1 | Macro 2 | Macro 3 | Macro 4 |
|---|---|---|---|---|
| Input dataset | | | | |
| Fields processed | | | | |
| Population selection | | | | |
| Grouping criteria | | | | |
| Statistical methodology | | | | |
| Lower bound | | | | |
| Upper bound | | | | |
| Missing-value handling | | | | |
| Output dataset | | | | |
| Dataset mutation | | | | |
| Execution dependencies | | | | |

Identify:

- Identical operations.
- Parameterizable differences.
- Fundamentally different calculations.
- Overlapping field collections.
- Repeated processing of individual fields.
- Shared intermediate datasets.
- Dependencies that prevent independent execution.
- Opportunities for safe reuse of common computational logic.

Do not recommend consolidation solely because the SAS macros appear structurally similar.

### F. Dataset Lineage and Execution Order

Construct the effective dataset lineage for the entire supplied section.

Identify:

- The dataset inherited from the preceding PROC SORT.
- Every intermediate dataset created.
- Every dataset overwritten.
- Which datasets are consumed by subsequent macro iterations.
- Which datasets are consumed by subsequent macros.
- Which datasets are temporary.
- Which datasets are permanent.
- Which datasets must remain available to subsequent Stage 1 operations.

Provide an execution-order table identifying the operation, input dataset, transformation and output dataset.

Distinguish the physical SAS dataset names from their logical roles in the proposed Python implementation.

### G. Proposed Python Architecture

After completing the semantic analysis, recommend an implementation approach consistent with the existing ETL architecture.

Evaluate whether the implementation should use:

- A single parameterized winsorization function.
- Multiple specialized winsorization functions.
- Shared statistical calculation utilities.
- Separate field configuration collections.
- An explicit sequential transformation controller.
- A combination of these approaches.

Explain the suitability of Polars, DuckDB or other already approved project dependencies for the identified operations.

Preserve the established preference for SQL where appropriate, without mechanically translating every SAS operation into SQL.

Do not introduce additional dependencies without justification.

Do not prematurely optimize, consolidate or redesign the statistical methodology.

### H. Validation and Testing Strategy

Propose a pytest-based testing strategy that establishes functional equivalence at both the individual macro level and the complete section level.

Include, where applicable:

- Field inventory validation.
- Statistical calculation parity.
- Threshold calculation parity.
- Group-level calculation parity.
- Missing-value behavior.
- Boundary conditions.
- Outlier replacement behavior.
- Constant-value populations.
- Small populations.
- Duplicate field references.
- Sequential transformation behavior.
- Intermediate dataset comparisons.
- Final dataset dimensions.
- Column names and data types.
- Row ordering.
- Numerical comparisons against SAS-generated reference outputs.

Identify which SAS reference datasets and intermediate statistical outputs should be obtained from the original implementation to support validation.

### I. Uncertainties and Maintainer Questions

Explicitly identify any behavior that cannot be conclusively determined from the supplied SAS code.

Separate:

- Confirmed behavior.
- Reasonable interpretations.
- Unresolved questions.
- Potential defects or inconsistencies in the original implementation.

Do not silently correct suspected SAS defects.

The objective remains functional equivalence, not remediation or modernization of the underlying statistical methodology.

## Required Deliverables

Provide:

1. An executive summary of the entire section.
2. A macro variable and field inventory.
3. An explanation of the iterator.
4. Individual analyses of all four macros.
5. A cross-macro comparison matrix.
6. Dataset lineage and execution order.
7. A recommended Python component architecture.
8. A proposed incremental implementation plan.
9. A validation and testing strategy.
10. Outstanding questions requiring clarification.

Stop after completing the analysis. Do not generate implementation code, modify existing project files or proceed to translation until explicitly instructed.

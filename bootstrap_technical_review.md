# Python Project Bootstrap — Technical Implementation Review

**Project:** SAS-to-Python ETL migration  
**Document:** `docs/bootstrap/bootstrap_technical_review.md`  
**Review updated:** 19 December 2026  
**Assessment:** Source-informed technical review; operational validation reported by the developer  
**Disposition:** Retain the current implementation; address only demonstrated defects or operating-policy requirements.

## 1. Executive assessment

The project provides a reproducible *workflow* for establishing and using a project-specific Python virtual environment on a Windows development workstation. It installs exactly pinned external distributions, installs the local `etl` package in editable mode, checks for environment drift, protects environments it does not own, and supports explicit rebuild with recovery of a previous managed environment. A separate capture utility records Python and distribution provenance. Batch and PowerShell entry points reduce the need for developers to remember package-installation or interpreter-selection commands.

The implementation is more defensive than a simple `python -m venv` / `pip install` script. It is appropriately scoped to this migration: its job is **environment management and ETL launch**, not SAS transformation or SAS-to-Python reconciliation.

**Review conclusion:** The architecture is coherent for its stated purpose and does not warrant redesign. The verified implementation has meaningful safeguards and test coverage. Its guarantees are conditional on a compatible permitted Python installation, reachable approved package artifacts, and the corporate operating environment allowing installed native extensions to execute. OneDrive versus local-disk application-control behavior remains an IT/platform question, not a defect established in the bootstrap.

## 2. Materials examined and evidence status

### Production source reviewed

| File in project | Source examined | Responsibility |
|---|---|---|
| `scripts/bootstrap.py` | Yes — uploaded current source | Configuration, environment creation/reuse/rebuild, installation, verification, ETL run |
| `scripts/capture_environment.py` | Yes — uploaded current source | Environment provenance capture and optional initial runtime configuration |
| `run.bat` | Yes — uploaded current source | Windows command-prompt launcher |
| `activate.ps1` | Yes — uploaded current source | PowerShell bootstrap verification and interactive activation |

### Supporting evidence and files not examined

The earlier source of `tests/test_bootstrap.py` and `tests/test_capture_environment.py` was recovered and examined. Most tests mock subprocess execution; an optional real-venv probe is guarded by `ETL_TEST_VENV=1`. The developer also reports successful actual bootstrap, activation, dependency loading, and validator execution after changing the environment root.

The **current** `settings/environment.json`, `requirements.txt`, `pyproject.toml`, the live installed-package list, and an actual `docs/baselines/` capture were **not supplied for this source review**. Their existence and use are evidenced by the production code, but their exact current contents and organizational approval have not been independently checked. No Windows end-to-end execution was performed in this review environment.

In this document, **source-verified** means visible in the uploaded implementation; **test-evidenced** means covered by the recovered test source; **operationally reported** means a result confirmed by the developer on the corporate desktop.

## 3. System boundaries and file responsibilities

The bootstrap expects a project with at least the following relevant layout:

```text
<project-root>/
├── run.bat                       # Windows launcher
├── activate.ps1                  # PowerShell activation helper
├── run.py                        # ETL application entry point
├── pyproject.toml                # Python package/build metadata
├── requirements.txt              # External exact-version pins
├── settings/
│   └── environment.json          # Runtime policy and venv_root
├── scripts/
│   ├── bootstrap.py
│   └── capture_environment.py
├── src/
│   └── etl/                      # Local editable Python package
├── docs/
│   ├── bootstrap/
│   └── baselines/                # Captured environment records
└── tests/
    ├── test_bootstrap.py
    └── test_capture_environment.py
```

The environment itself is **outside** the project and is resolved as:

```text
<venv_root>/<project-root-directory-name>/
    Scripts/python.exe
    Scripts/Activate.ps1
    Lib/site-packages/
    .etl-owner.json
    .pyproject.sha256
    .external-pins.txt       # When external pins exist
```

The location need not be the root of `C:`. The project's `settings/environment.json` supplies `venv_root`, and the `ETL_VENVS_ROOT` process environment variable takes precedence when nonempty (`bootstrap.py`, lines 108–126). The resolver requires an absolute path, creates the parent directory if needed, and refuses an environment path it detects as redirected. The name of the virtual environment is derived from `ROOT.name` rather than the Python package name.

> **Consequence:** Two distinct project directories with the same final directory name and the same `venv_root` would target the same environment path. The ownership marker prevents silent reuse by the other project; it does not automatically invent a disambiguated name. Moving the project to a new absolute path also changes its ownership identity and may require creating a fresh environment.

## 4. Execution and setup flow

### 4.1 Windows launcher

`run.bat` (`run.bat`, lines 1–16) changes to the project directory with `pushd "%~dp0"`, invokes `python scripts\bootstrap.py`, and restores the original directory with `popd`. Its three branches are:

| Command | Result |
|---|---|
| `run.bat --setup` | Calls `bootstrap.py --setup` |
| `run.bat --rebuild-env` | Calls `bootstrap.py --rebuild-env` |
| `run.bat [application arguments]` | Calls `bootstrap.py --run [application arguments]` |

The batch file propagates the returned exit code and does **not** require an already activated virtual environment. It **does** require a usable `python` executable on `PATH` to start the bootstrap. It does not itself launch an interactive menu or keep a double-clicked command window open after completion.

### 4.2 Existing-environment reuse

`bootstrap.py` loads `settings/environment.json`, reads the expected runtime, parses external pins, and hashes `pyproject.toml` (`bootstrap.py`, lines 108–118). For an existing environment, it:

1. Confirms an ownership marker named `.etl-owner.json` matches the current absolute project path.
2. Requires `.pyproject.sha256` to match the current `pyproject.toml` hash.
3. Probes the environment with its *own* Python interpreter, in isolated mode (`-I`).
4. Verifies the runtime characteristics, a single editable installation referring to this project, the installed-distribution inventory, and successful `pip check`.
5. Checks that Python resolves `etl` from this project's `src/etl` directory.
6. Returns the selected environment's `python.exe` for the requested operation.

A changed dependency pin, unexpected package, missing editable install, changed package metadata, or runtime mismatch produces an error rather than a silent in-place repair. `pip`, `setuptools`, and `wheel` are exempted from **extra-package** drift checks unless explicitly present in the expected pins; `pip check` still runs.

### 4.3 New environment creation

When no managed environment exists, setup verifies that the invoking Python matches the configured runtime and then:

1. Creates the environment directory and writes the project ownership marker.
2. Invokes `sys.executable -I -m venv <environment>`.
3. Generates `.external-pins.txt` from the pinned external requirements.
4. Installs those pins using `<environment-python> -I -m pip install --no-deps -r ...`.
5. Installs the project separately with `<environment-python> -I -m pip install --no-deps -e .`.
6. Runs the full environment verifier.
7. Records the `pyproject.toml` SHA-256 stamp only after successful verification.

Both pip installations disable pip version checks. Python module invocation is used rather than relying on the `pip.exe` launcher, an operationally relevant distinction in the observed Windows application-control incident (`bootstrap.py`, lines 152–167).

**Pin-policy limitation:** `requirements.txt` must be a collection of uniquely named `name==version` specifications (comments and a local `-e .` entry are handled specially). Version ranges, additional editable dependencies, and more elaborate pip requirement syntax are rejected by the parser. The use of `--no-deps` means the curated pin list must include the required external transitive dependencies; they are not automatically resolved during the external-pin installation.

### 4.4 Running the ETL

For `--run`, the bootstrap requires `run.py`, calls `setup()` first, prepares a child process environment, removes inherited `PYTHONHOME` and `PYTHONPATH`, sets `VIRTUAL_ENV`, prepends the selected `Scripts` directory to `PATH`, and calls:

```text
<selected-venv>/Scripts/python.exe <project-root>/run.py [arguments...]
```

The working directory is the project root; the application exit status is propagated (`bootstrap.py`, lines 181–201). This avoids relying on whatever virtual environment happened to be active in the caller's terminal. It does not execute tests or the validator automatically; those are separate workflows.

### 4.5 Interactive developer activation

`activate.ps1` uses a Python executable located via `Get-Command python`, executes the bootstrap's `--setup` to check or create the environment, then calls `--activate-path` to retrieve the configured activation script and dot-sources that script in its script block (`activate.ps1`, lines 1–16). It prints the terminal Python path afterward.

The script's own opening comment recommends dot-sourcing it from the project root:

```powershell
. .\activate.ps1
```

**Reviewer qualification:** The activation file is dot-sourced inside a nested script block invoked with `&`. Environment-variable changes may persist in the PowerShell process, but functions and prompt customizations can be scope-sensitive. The reported functional test demonstrates use of the selected Python; a separate interactive-shell check would establish whether all activation conveniences (for example, `deactivate` and prompt changes) persist as intended. This does not affect `run.bat`, which invokes the selected interpreter directly.

## 5. Configuration and precedence

The runtime configuration has the following shape (values illustrative):

```json
{
  "runtime": {
    "python": "3.x.y",
    "implementation": "CPython",
    "bits": 64,
    "platform": "win32",
    "machine": "AMD64"
  },
  "venv_root": "C:\\venvs"
}
```

- `runtime` is a required **compatibility tuple**: Python version, implementation, bitness, platform, and machine type. It is enforced for existing environments and before creating a new one.
- `venv_root` is the default environment parent directory.
- `ETL_VENVS_ROOT` overrides `venv_root` when set and nonempty.
- `pyproject.toml` content is SHA-256-stamped to detect changes that require explicit rebuild.
- `requirements.txt` supplies strict distribution-version expectations; drift is detected during verification.

The full interpreter build string is recorded by the capture utility but is **not** part of the five-field runtime comparison. Environment capture is therefore stronger *audit metadata* than the runtime tuple used for compatibility enforcement.

Changing `venv_root` selects a different environment location; it does not move the old environment. This was exercised operationally when the user changed from `C:\venvs` to an alternative OneDrive-based `development\venvs` location.

## 6. Capture, provenance, and initialization

`capture_environment.py` (`capture_environment.py`, lines 14–56) requires execution from a virtual environment (`sys.prefix != sys.base_prefix`). Each invocation creates a timestamped folder:

```text
docs/baselines/<UTC-timestamp>/
├── environment.json
└── requirements.observed.txt
```

The snapshot records the five-field runtime tuple, UTC timestamp, full `sys.version` build string, active interpreter path, base interpreter path, names of distributions with direct-origin metadata, and an installed `name==version` inventory. The latter records observed packages, not hashes of installation artifacts or native-binary signatures. For privacy and portability, the snapshot captures names of direct/editable distributions rather than full `direct_url.json` contents.

With `--initialize`, the utility also initializes `settings/environment.json` **only when its `runtime` is `null`**. It preserves other existing settings and, when creating an entirely new file, sets `venv_root` to `C:\venvs`. If `runtime` is already populated, it preserves that configuration and exits with a message; the snapshot is still saved. This is deliberate protection against accidentally overwriting a reviewed interpreter policy.

The runtime baseline and requirements inventory are complementary: one establishes the expected interpreter family, the other documents observed distribution versions. Neither independently proves equivalence between SAS and Python outputs.

## 7. Environment ownership, concurrency, and rebuild protection

**Source-verified controls:**

- **Ownership:** `.etl-owner.json` stores the absolute project path; unmanaged or differently owned directories are not replaced.
- **Explicit rebuild:** Existing managed environments are reused and checked by default. Replacement requires `--rebuild-env`.
- **Rebuild-from-outside requirement:** A rebuild is refused when the calling interpreter's `sys.prefix` identifies the target environment.
- **Mutual exclusion:** A per-project `.setup-lock` directory under the environment root prevents concurrent setup from proceeding through the same target; the lock is removed during normal or handled completion.
- **Preservation on rebuild:** An existing managed environment is renamed to a unique `.backup-<id>` directory before the replacement is created.
- **Failure recovery:** If environment construction or verification fails, the incomplete attempt is retained as `.failed-<id>` and the earlier backup is moved back to the expected environment path.
- **No automatic deletion:** The source does not automatically delete retained backups or failed builds.

These are meaningful protective measures, particularly on a managed workstation. A machine crash can leave a stale `.setup-lock`; the code does not implement automatic stale-lock detection. Any manual recovery should be performed only after establishing that no setup is still in progress. The marker is a guard against accidental replacement, **not** a security boundary or a substitute for filesystem permissions.

## 8. Test evidence and assurance limits

The earlier recovered tests cover the intended control logic:

| Covered behavior | Test |
|---|---|
| Fresh creation, pin installation, editable registration | `test_missing_parent_and_project_environment` |
| Reuse and drift verification | `test_existing_environment_reused`; `test_dependency_drift_stops_launch` |
| Interpreter mismatch | `test_python_version_mismatch` |
| Requirements parser validation | `test_requirements_parsing`; `test_reject_unsupported_or_duplicate_pins` |
| Unmanaged-environment protection | `test_unmanaged_environment_protected` |
| Failed-rebuild restoration | `test_failed_rebuild_restores_environment` |
| Packaging metadata change | `test_metadata_change_requires_explicit_rebuild` |
| Missing editable origin | `test_missing_editable_registration` |
| Argument forwarding, exit status, isolated child environment | `test_runner_exit_code_arguments_and_child_environment` |
| Activation-path resolution | `test_activation_path` |
| Optional real `venv`/editable-origin probe | `test_real_venv_probe_detects_editable_origin` (`ETL_TEST_VENV=1`) |
| Snapshot metadata, installed distributions, initialization protection | `test_capture_environment_metadata`; `test_capture_installed_packages`; `test_initialize_preserves_custom_settings`; `test_existing_baseline_preserved` |

Most bootstrap tests simulate subprocess operations while exercising real temporary-directory state. They test path selection, safeguards, transitions, and error behavior; they are **not** full network/package-installation tests. The optional real-venv probe and the developer's reported Windows execution provide separate integration evidence. The full current test run and the exact versions of `pyproject.toml`/`requirements.txt` were not examined for this review.

**Representative commands** (run from the project root, assuming Python is on `PATH`):

```powershell
# Create or verify the configured environment
.\run.bat --setup

# Run the ETL through the selected interpreter
.\run.bat

# Forward normal ETL arguments
.\run.bat --report-date 2026-01-31

# Activate for interactive development; script comment recommends dot-sourcing
. .\activate.ps1

# Verify the interpreter selected for the terminal
python -c "import sys; print(sys.executable)"

# Capture the current active environment; capture itself requires a venv
python scripts/capture_environment.py
```

`--rebuild-env` is an **explicit recovery/maintenance operation**, not a routine startup step. It must be invoked from outside the environment being replaced, using a compatible Python interpreter.

## 9. Observed corporate VDI application-control incident

**Operationally reported, 18 December 2026:** In an environment under `C:\venvs\<project>`, Python and `python -m pip list` worked, but Windows blocked execution of the `pip.exe` wrapper and refused to load Polars' `_polars_runtime.pyd`. The latter existed on disk; the error identified application-control policy **4551**. The developer saw no relevant Event Viewer entries. The precise blocking policy and whether this resulted from directory location, trust classification, or another factor have not been established.

The developer changed `venv_root` to an existing OneDrive development area, created a **new** project environment there, activated it through the project helper, confirmed Polars could import, and successfully executed a single-command SAS-baseline CSV versus Python-Parquet validation. This is strong operational evidence that the configurable-root design is useful. It is **not** a general guarantee that OneDrive-hosted environments are always permitted, stable, or immune to synchronization problems.

The persistence of environments under corporate policy, execution permission for `.exe`/`.dll`/`.pyd` files, and approved package sources remain organizational platform responsibilities. The bootstrap does not and should not attempt to bypass application-control restrictions.

## 10. Review findings and bounded follow-up

| Finding | Assessment |
|---|---|
| External, configurable project-named environments | Suitable; source-verified |
| Exact external version pins and editable local install | Appropriate for this project's repeatability goals; source-verified |
| Runtime and dependency drift detection | Substantive safeguard; source-verified |
| Ownership marker, locking, recovery-oriented rebuild | Substantive safeguard; source-verified |
| Environment capture and provenance | Useful review evidence; source-verified |
| Shell independence | No prior activation required; **base `python` must still be available on `PATH`** |
| OneDrive environment location | Demonstrated operational workaround; long-term support/persistence not confirmed |
| Full reproducibility | Conditional; installed artifact hashes, approved sources, and native-execution rights are outside the bootstrap's guarantees |
| Native-extension execution smoke test | Not performed by `verify()`; a full application or dependency import can still fail after bootstrap verification |
| PowerShell activation ergonomics | Selected interpreter reported working; nested scope warrants a narrow interactive check if prompt/deactivation is important |

### Minimal reviewer verification (no redesign proposed)

1. Confirm the actual `runtime` and `venv_root` values against the reviewed `settings/environment.json`; confirm whether `ETL_VENVS_ROOT` is set on the workstation.
2. Confirm `requirements.txt` is a curated, complete exact-version inventory and `pyproject.toml` installs the intended local `etl` project. Record the versions reviewed.
3. Retain one representative `docs/baselines/` snapshot and one successful bootstrap/test log, redacting workstation-specific or internal details as appropriate.
4. On an approved workstation, verify package imports involving native modules separately from the bootstrap's distribution-metadata checks.
5. Resolve the permitted location for persistent Python environments through organizational IT controls; do not redesign packaging to mask a platform policy restriction.

## 11. Conclusion

The examined production source implements the central behaviors previously attributed to the bootstrap: configurable project-specific environment location; exact external dependency installation; editable `etl` registration; runtime and distribution checks; deterministic ETL launch; provenance capture; and guarded explicit rebuilding. The recovered tests meaningfully exercise these behaviors, and the developer reports successful real-workstation execution after the virtual-environment location was changed.

**The recommended disposition is to document and retain the bootstrap as an established project component.** Remaining work is limited to normal operational evidence, policy confirmation, and any concrete defects uncovered by use—not expansion into a new environment-management framework.

---

**Reviewer source index:** `scripts/bootstrap.py` (notably lines 15–35, 42–105, 108–178, 181–208); `scripts/capture_environment.py` (lines 11–56); `run.bat` (lines 1–16); `activate.ps1` (lines 1–16); previously recovered `tests/test_bootstrap.py` and `tests/test_capture_environment.py`. Current configuration and packaging files were not part of the supplied source set.

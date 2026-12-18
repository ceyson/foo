"""Offline tests for scripts/bootstrap.py. Run from the root with python -m pytest."""
import json
import os
import subprocess
import sys
import venv
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts import bootstrap as boot


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Use real temporary files but simulate pip, interpreter probes and the model."""
    root = tmp_path.resolve() / "sample model"
    parent = tmp_path.resolve() / "local" / "venvs"
    env = parent / root.name
    (root / "settings").mkdir(parents=True)
    (root / "src/etl").mkdir(parents=True)
    (root / "settings/environment.json").write_text(json.dumps({
        "runtime": boot.runtime(), "venv_root": str(parent)
    }), encoding="utf-8")
    (root / "requirements.txt").write_text("Sample_Lib==1.0\n-e .\n")
    (root / "pyproject.toml").write_text('[project]\nname = "sample-model"\n')
    (root / "run.py").write_text("raise AssertionError('Never execute this file')")
    monkeypatch.setattr(boot, "ROOT", root)
    monkeypatch.setenv("ETL_VENVS_ROOT", str(parent))
    case = SimpleNamespace(root=root, env=env, py=boot.executable(env), calls=[],
                           packages=[["sample-lib", "1.0"], ["sample-model", "3.0"]],
                           editable=["sample-model"], fail_install=False)

    def probe(cmd, **kwargs):
        assert cmd == [case.py, "-I", "-c", boot.PROBE, root]
        return json.dumps([str(env), boot.runtime(), case.packages, case.editable])

    def run(cmd, **kwargs):
        case.calls.append((cmd, kwargs))
        if case.fail_install and "install" in cmd:
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 17 if root / "run.py" in cmd else 0)

    # Patch only this module's subprocess reference, leaving pytest untouched.
    monkeypatch.setattr(boot, "subprocess", SimpleNamespace(run=run, check_output=probe))
    return case


def test_missing_parent_and_project_environment(project):
    p = project
    assert not p.env.parent.exists()
    assert boot.main(["--setup"]) == 0
    assert p.env.is_dir()
    assert json.loads((p.env / boot.MARK).read_text()) == {"project": str(p.root)}
    commands = [cmd for cmd, _ in p.calls]
    assert [sys.executable, "-I", "-m", "venv", p.env] in commands
    assert (p.env / ".external-pins.txt").read_text().splitlines() == ["sample-lib==1.0"]
    installs = [(cmd, kw) for cmd, kw in p.calls if "install" in cmd]
    assert len(installs) == 2
    assert installs[0][0][-2:] == ["-r", p.env / ".external-pins.txt"]
    assert installs[1][0][-2:] == ["-e", "."]
    assert all(cmd[0] == p.py and kw["cwd"] == p.root for cmd, kw in installs)
    assert [p.py, "-I", "-m", "pip", "check"] in commands
    assert all(p.root / "run.py" not in cmd for cmd in commands)


def test_existing_environment_reused(project):
    boot.setup()
    project.calls.clear()
    assert boot.setup() == project.py
    assert all("venv" not in cmd and "install" not in cmd for cmd, _ in project.calls)
    assert any(cmd[-2:] == ["pip", "check"] for cmd, _ in project.calls)


def test_python_version_mismatch(project, monkeypatch):
    wrong = dict(boot.runtime(), python="0.0.0")
    monkeypatch.setattr(boot, "runtime", lambda: wrong)
    with pytest.raises(ValueError, match="Python mismatch"):
        boot.setup()
    assert not project.env.exists()
    assert not project.calls


@pytest.mark.parametrize("packages, message", [
    ([], "sample-lib: expected 1.0, found None"),
    ([("sample-lib", "2")], "sample-lib: expected 1.0, found 2"),
    ([("sample-lib", "1.0"), ("extra", "4")], "extra: expected None, found 4"),
], ids=["missing", "wrong-version", "unexpected"])
def test_dependency_drift_stops_launch(project, packages, message):
    boot.setup()
    project.calls.clear()
    project.packages = packages + [("sample-model", "3.0")]
    with pytest.raises(ValueError, match="Dependency differences") as error:
        boot.main(["--run"])
    assert message in str(error.value)
    assert not project.calls


def test_requirements_parsing(tmp_path):
    file = tmp_path / "requirements.txt"
    file.write_text("# Frozen\nFoo_Bar==1.2  # comment\n\n--editable .\n", encoding="utf-8-sig")
    assert boot.pins(file) == {"foo-bar": "1.2"}


@pytest.mark.parametrize("text", ["-e C:/old/foo", "foo>=1", "foo", "a_b==1\na-b==2"])
def test_reject_unsupported_or_duplicate_pins(tmp_path, text):
    file = tmp_path / "requirements.txt"
    file.write_text(text)
    with pytest.raises(ValueError):
        boot.pins(file)


def test_unmanaged_environment_protected(project):
    project.env.mkdir(parents=True)
    keep = project.env / "keep.txt"
    keep.write_text("original")
    with pytest.raises(ValueError, match="Unmanaged"):
        boot.setup(rebuild=True)
    assert keep.read_text() == "original"
    assert not project.calls


def test_failed_rebuild_restores_environment(project):
    boot.setup()
    sentinel = project.env / "old.txt"
    sentinel.write_text("original")
    project.fail_install = True
    with pytest.raises(subprocess.CalledProcessError):
        boot.setup(rebuild=True)
    assert sentinel.read_text() == "original"
    assert not list(project.env.parent.glob("*.setup-lock"))
    assert len(list(project.env.parent.glob("*.failed-*"))) == 1


def test_metadata_change_requires_explicit_rebuild(project):
    boot.setup()
    (project.root / "pyproject.toml").write_text("[project]\nversion='2'\n")
    project.calls.clear()
    with pytest.raises(ValueError, match="rebuild-env"):
        boot.setup()
    assert not project.calls


def test_missing_editable_registration(project):
    project.editable = []
    with pytest.raises(ValueError, match="Editable install"):
        boot.setup()


def test_runner_exit_code_arguments_and_child_environment(project, monkeypatch):
    monkeypatch.setenv("PYTHONPATH", "unrelated")
    args = ["--report-date", "2026-01-31", "--label", "two words"]
    assert boot.main(["--run", *args]) == 17
    cmd, kwargs = project.calls[-1]
    assert cmd == [project.py, project.root / "run.py", *args]
    assert kwargs["cwd"] == project.root
    child = kwargs["env"]
    assert child["VIRTUAL_ENV"] == str(project.env)
    assert child["PATH"].split(os.pathsep)[0] == str(project.py.parent)
    assert "PYTHONPATH" not in child
    assert os.environ["PYTHONPATH"] == "unrelated"


def test_activation_path(project, capsys):
    assert boot.main(["--activate-path"]) == 0
    assert Path(capsys.readouterr().out.strip()) == project.env / "Scripts/Activate.ps1"


@pytest.mark.skipif(os.getenv("ETL_TEST_VENV") != "1", reason="Set ETL_TEST_VENV=1 for real venv probe")
def test_real_venv_probe_detects_editable_origin(tmp_path):
    """Exercise the actual probe offline with synthetic editable package metadata."""
    env = tmp_path / "probe"
    root = (tmp_path / "source folder").resolve()
    root.mkdir()
    venv.EnvBuilder(with_pip=False).create(env)
    py = boot.executable(env)
    site = subprocess.check_output(
        [py, "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"], text=True
    ).strip()
    dist = Path(site) / "sample_model-1.0.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text("Metadata-Version: 2.1\nName: sample-model\nVersion: 1.0\n")
    (dist / "direct_url.json").write_text(json.dumps({
        "url": root.as_uri(), "dir_info": {"editable": True}
    }))
    for folder, expected in [(root, ["sample-model"]), (root.parent, [])]:
        output = subprocess.check_output([py, "-I", "-c", boot.PROBE, folder], text=True)
        prefix, runtime, packages, local = json.loads(output)
        assert Path(prefix).resolve() == env.resolve()
        assert runtime == boot.runtime()
        assert ["sample-model", "1.0"] in packages
        assert local == expected

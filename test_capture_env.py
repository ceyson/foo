"""Baseline capture tests. All output goes to a pytest temporary directory."""
import json
import platform
import struct
import sys
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from scripts import capture_environment as capture


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Simulate a Windows venv without changing the interpreter running pytest."""
    fake_sys = SimpleNamespace(
        prefix=str(tmp_path / "venv"), base_prefix=str(tmp_path / "base"),
        executable=str(tmp_path / "venv/Scripts/python.exe"),
        _base_executable=str(tmp_path / "base/python.exe"),
        version=sys.version, platform=sys.platform,
    )
    monkeypatch.setattr(capture, "ROOT", tmp_path)
    monkeypatch.setattr(capture, "sys", fake_sys)
    monkeypatch.setattr(capture, "distributions", lambda: [])
    return tmp_path


def snapshot(project):
    folders = list((project / "docs/baselines").iterdir())
    assert len(folders) == 1
    return folders[0]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_capture_requires_virtual_environment(project):
    capture.sys.prefix = capture.sys.base_prefix
    with pytest.raises(SystemExit, match="virtual environment"):
        capture.capture(initialize=True)
    assert not (project / "docs").exists()
    assert not (project / "settings").exists()


def test_capture_environment_metadata(project):
    capture.capture()
    data = read_json(snapshot(project) / "environment.json")
    assert data["runtime"] == {
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "platform": sys.platform,
        "bits": struct.calcsize("P") * 8,
        "machine": platform.machine(),
    }
    assert data["python"] == capture.sys.executable
    assert data["base"] == capture.sys._base_executable
    assert data["build"] == sys.version
    assert datetime.fromisoformat(data["captured"]).tzinfo == timezone.utc
    assert not (project / "settings/environment.json").exists()


def test_capture_installed_packages(project, monkeypatch):
    def distribution(name, version, direct=False):
        def read_text(filename):
            assert filename == "direct_url.json"
            return '{"url":"file:///private-project"}' if direct else None

        return SimpleNamespace(metadata={"Name": name}, version=version, read_text=read_text)

    packages = [distribution("Zoo", "2.0"), distribution("alpha", "1.3", True)]
    monkeypatch.setattr(capture, "distributions", lambda: packages)
    capture.capture()
    folder = snapshot(project)
    inventory = (folder / "requirements.observed.txt").read_text(encoding="utf-8")
    assert inventory.splitlines() == ["alpha==1.3", "Zoo==2.0"]
    assert read_json(folder / "environment.json")["direct_or_editable"] == ["alpha"]
    assert "private-project" not in (folder / "environment.json").read_text()


def test_initialize_creates_config_and_preserves_requirements(project):
    requirements = project / "requirements.txt"
    requirements.write_bytes(b"sample==1.0\n")
    capture.capture(initialize=True)
    config = read_json(project / "settings/environment.json")
    assert config["runtime"] == read_json(snapshot(project) / "environment.json")["runtime"]
    assert config["venv_root"] == r"C:\venvs"
    assert requirements.read_bytes() == b"sample==1.0\n"


def test_initialize_preserves_custom_settings(project):
    path = project / "settings/environment.json"
    path.parent.mkdir()
    config = {"runtime": None, "venv_root": str(project / "custom"), "keep": True}
    path.write_text(json.dumps(config), encoding="utf-8-sig")
    capture.capture(initialize=True)
    assert read_json(path) == dict(config, runtime=capture.runtime())


def test_existing_baseline_preserved(project):
    path = project / "settings/environment.json"
    path.parent.mkdir()
    original = b'{"runtime":{"python":"3.9.0"},"venv_root":"custom"}'
    path.write_bytes(original)
    old = project / "docs/baselines/previous/environment.json"
    old.parent.mkdir(parents=True)
    old.write_bytes(original)
    with pytest.raises(SystemExit, match="Existing runtime preserved"):
        capture.capture(initialize=True)
    assert path.read_bytes() == old.read_bytes() == original
    assert len(list(old.parent.parent.glob("*/environment.json"))) == 2

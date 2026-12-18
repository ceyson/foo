"""External project environment. Only explicit rebuilds can replace a managed venv."""
import json
import hashlib
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path
if __package__:
    from .capture_environment import ROOT, runtime
else:
    from capture_environment import ROOT, runtime

MARK = '.etl-owner.json'
PROBE = """
import json, platform, struct, sys, importlib.metadata as m
from pathlib import Path
from urllib.request import url2pathname
from urllib.parse import urlsplit
root = Path(sys.argv[1]).resolve()
local = set()
packages = set()
for d in m.distributions():
    info = json.loads(d.read_text('direct_url.json') or '{}')
    if info.get('dir_info', {}).get('editable'):
        url = urlsplit(info['url'])
        if url.scheme == 'file' and Path(url2pathname(url.path)).resolve() == root:
            local.add(d.metadata['Name'])
    packages.add((d.metadata['Name'], d.version))
print(json.dumps([sys.prefix, dict(python=platform.python_version(),
 implementation=platform.python_implementation(), bits=struct.calcsize('P')*8,
 platform=sys.platform, machine=platform.machine()),
 sorted(packages), sorted(local)]))
"""


def name(s):
    return re.sub('[-_.]+', '-', s).lower()


def pins(file):
    result = {}
    for line in file.read_text(encoding='utf-8-sig').splitlines():
        line = line.partition('#')[0].strip()
        if not line:
            continue
        if line in ('-e .', '--editable .'):
            continue
        if line.startswith(('-e ', '--editable ')):
            raise ValueError('Replace the editable entry for this project with -e . after reviewing it. Other editable dependencies are unsupported.')
        match = re.fullmatch(r'([\w.-]+)==([\w.+!-]+)', line, re.ASCII)
        if not match or name(match[1]) in result:
            raise ValueError(f'{file}: require one unique name==version per line: {line}')
        result[name(match[1])] = match[2]
    return result


def drift(expected, installed):
    actual = {}
    errors = []
    for key, version in installed:
        key = name(key)
        if key in actual:
            errors.append(f'duplicate: {key}')
        actual[key] = version
    for key in sorted(set(expected) | (set(actual) - {'pip', 'setuptools', 'wheel'})):
        if actual.get(key) != expected.get(key):
            errors.append(f'{key}: expected {expected.get(key)}, found {actual.get(key)}')
    return errors


def check_runtime(actual, expected):
    if actual != expected:
        raise ValueError(f'Python mismatch. Required {expected}, found {actual}')


def executable(env):
    return env / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')


def verify(env, required, expected):
    py = executable(env)
    prefix, actual, packages, local = json.loads(subprocess.check_output(
        [py, '-I', '-c', PROBE, ROOT], text=True))
    if len(local) != 1:
        raise ValueError('Editable install for this project missing. Use --rebuild-env outside the project venv.')
    project = name(local[0])
    if project in expected:
        raise ValueError('Remove the external pin for the local project: ' + project)
    packages = [(key, version) for key, version in packages if name(key) != project]
    print('Verified editable install:', local[0], ROOT, flush=True)
    if Path(prefix).resolve() != env:
        raise ValueError('Unexpected virtual environment prefix')
    check_runtime(actual, required)
    problems = drift(expected, packages)
    if problems:
        raise ValueError('Dependency differences:\n' + '\n'.join(problems))
    subprocess.run([py, '-I', '-m', 'pip', 'check'], check=True)
    if (ROOT / 'src/etl').is_dir():
        subprocess.run([py, '-I', '-c',
            "import importlib.util as u,sys,pathlib; s=u.find_spec('etl'); "
            "sys.exit(s is None or pathlib.Path(sys.argv[1]).resolve() not in "
            "[pathlib.Path(x).resolve() for x in (s.submodule_search_locations or [])])",
            ROOT / 'src/etl'], check=True)


def setup(rebuild=False):
    config = json.loads((ROOT / 'settings/environment.json').read_text(encoding='utf-8-sig'))
    required = config['runtime']
    if not required:
        raise ValueError('Capture and review your current Python first. See docs/bootstrap.md.')
    file = ROOT / 'requirements.txt'
    expected = pins(file)
    metadata = ROOT / 'pyproject.toml'
    digest = hashlib.sha256(metadata.read_bytes()).hexdigest()
    if not (ROOT / 'src/etl').is_dir():
        raise ValueError('Expected src/etl in this project. Copy the package before setup.')
    parent = Path(os.getenv('ETL_VENVS_ROOT') or config['venv_root'])
    if not parent.is_absolute():
        raise ValueError('Set ETL_VENVS_ROOT to an absolute local directory.')
    parent = parent.resolve()
    if not parent.exists():
        print('Creating parent', parent, flush=True)
    parent.mkdir(parents=True, exist_ok=True)
    env = parent / ROOT.name
    if env.is_symlink() or env.resolve() != env:
        raise ValueError('Refusing redirected environment')
    owner = {'project': str(ROOT)}
    lock = parent / (ROOT.name + '.setup-lock')
    lock.mkdir()
    try:
        backup = None
        if env.exists():
            marker = env / MARK
            if not marker.is_file() or json.loads(marker.read_text()) != owner:
                raise ValueError(f'Unmanaged environment at {env}. Preserve it and choose a fresh location.')
            if not rebuild:
                print("Checking existing environment", env, flush=True)
                stamp = env / '.pyproject.sha256'
                if not stamp.is_file() or stamp.read_text() != digest:
                    raise ValueError('First editable setup or pyproject.toml changed. Run --rebuild-env outside this venv.')
                verify(env, required, expected)
                return executable(env)
            if Path(sys.prefix).resolve() == env:
                raise ValueError('Rebuild from outside the target venv using base Python.')
        check_runtime(runtime(), required)
        if env.exists():
            backup = parent / (ROOT.name + '.backup-' + uuid.uuid4().hex)
            env.rename(backup)
            print('Previous environment retained at', backup)
        try:
            print("Creating environment", env, flush=True)
            env.mkdir()
            (env / MARK).write_text(json.dumps(owner))
            subprocess.run([sys.executable, '-I', '-m', 'venv', env], check=True)
            py = executable(env)
            if expected:
                external = env / '.external-pins.txt'
                external.write_text(''.join(f'{key}=={value}\n' for key, value in expected.items()),
                                    encoding='utf-8')
                subprocess.run([py, '-I', '-m', 'pip', '--disable-pip-version-check',
                                'install', '--no-deps', '-r', external], cwd=ROOT, check=True)
            subprocess.run([py, '-I', '-m', 'pip', '--disable-pip-version-check',
                            'install', '--no-deps', '-e', '.'], cwd=ROOT, check=True)
            verify(env, required, expected)
            (env / '.pyproject.sha256').write_text(digest)
        except BaseException:
            if env.exists():
                failed = parent / (ROOT.name + '.failed-' + uuid.uuid4().hex)
                env.rename(failed)
                print('Incomplete build retained at', failed)
            if backup:
                backup.rename(env)
            raise
        return py
    finally:
        lock.rmdir()


def main(args):
    if args == ['--activate-path']:
        # Only emit the path here. PowerShell invokes --setup separately.
        cfg = json.loads((ROOT / 'settings/environment.json').read_text(encoding='utf-8-sig'))
        print(Path(os.getenv('ETL_VENVS_ROOT') or cfg['venv_root']) / ROOT.name / 'Scripts/Activate.ps1')
        return 0
    if args in (['--setup'], ['--rebuild-env']):
        print('Verified interpreter:', setup(args == ['--rebuild-env']))
        return 0
    if not args or args[0] != '--run':
        raise ValueError('Choose --setup, --rebuild-env or --run [application arguments].')
    runner = ROOT / 'run.py'
    if not runner.is_file():
        raise ValueError(f'Missing {runner}')
    py = setup()
    env = os.environ.copy()
    env.pop('PYTHONHOME', None)
    env.pop('PYTHONPATH', None)
    env['VIRTUAL_ENV'] = str(py.parent.parent)
    env['PATH'] = str(py.parent) + os.pathsep + env.get('PATH', '')
    return subprocess.run([py, runner, *args[1:]], cwd=ROOT, env=env).returncode


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f'Bootstrap failed: {exc}')

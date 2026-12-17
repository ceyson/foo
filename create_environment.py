"""Run with the working project's interpreter. Never modify that interpreter."""
import argparse
import json
import platform
import struct
import sys
from datetime import datetime, timezone
from importlib.metadata import distributions
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def runtime():
    return dict(python=platform.python_version(), implementation=platform.python_implementation(),
                bits=struct.calcsize('P') * 8, platform=sys.platform, machine=platform.machine())


def capture(initialize=False):
    if sys.prefix == sys.base_prefix:
        raise SystemExit('Use the existing virtual environment interpreter.')
    packages, review = [], []
    for dist in distributions():
        name = dist.metadata['Name']
        packages.append(f'{name}=={dist.version}')
        if dist.read_text('direct_url.json'):
            review.append(name)
    now = datetime.now(timezone.utc)
    folder = ROOT / 'docs/baselines' / now.strftime('%Y%m%dT%H%M%S%fZ')
    folder.mkdir(parents=True)
    record = dict(runtime=runtime(), captured=now.isoformat(), build=sys.version,
                  python=sys.executable, base=getattr(sys, '_base_executable', sys.base_prefix),
                  direct_or_editable=sorted(review))
    (folder / 'environment.json').write_text(json.dumps(record, indent=2), encoding='utf8')
    (folder / 'requirements.observed.txt').write_text(
        ''.join(line + '\n' for line in sorted(packages, key=str.lower)), encoding='utf8')
    if initialize:
        path = ROOT / 'settings/environment.json'
        path.parent.mkdir(exist_ok=True)
        config = (json.loads(path.read_text(encoding='utf-8-sig')) if path.exists()
                  else dict(venv_root=r'C:\venvs', runtime=None))
        if config['runtime'] is not None:
            raise SystemExit(f'Existing runtime preserved. Snapshot saved to {folder}')
        config['runtime'] = record['runtime']
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(config, indent=2), encoding='utf8')
        temp.replace(path)
    print(folder)
    print(json.dumps(record, indent=2))
    print('Review direct/editable packages and pins before setup.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--initialize', action='store_true')
    capture(parser.parse_args().initialize)

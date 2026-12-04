"""Inspect the F01 environment without installing packages or loading models."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import sys
from collections.abc import Mapping


REQUIRED = ('torch', 'torchvision', 'numpy', 'pillow', 'vietocr', 'pyyaml',
            'fastapi', 'uvicorn', 'jsonschema', 'referencing', 'coverage')
CV_VARIANTS = ('opencv-python', 'opencv-python-headless')


def canonical_name(name: str) -> str:
    return re.sub(r'[-_.]+', '-', name).lower()


def installed_versions() -> dict[str, str]:
    return {canonical_name(d.metadata['Name']): d.version
            for d in importlib.metadata.distributions() if d.metadata.get('Name')}


def inspect_environment(versions: Mapping[str, str] | None = None) -> dict:
    installed = installed_versions() if versions is None else {
        canonical_name(name): version for name, version in versions.items()}
    missing = [name for name in REQUIRED if name not in installed]
    cv = [name for name in CV_VARIANTS if name in installed]
    if not cv:
        missing.append('opencv-python or opencv-python-headless')
    warnings = ['Multiple distributions provide cv2; fresh installation should choose one variant.'] if len(cv) > 1 else []
    return {
        'passed': not missing, 'python': platform.python_version(),
        'implementation': platform.python_implementation(),
        'platform': platform.platform(), 'machine': platform.machine(),
        'versions': dict(sorted(installed.items())), 'missing': missing,
        'opencv_variants': cv, 'warnings': warnings,
        'clean_install_verified': False, 'gpu_verified': False,
    }


def check_lock(path: Path, versions: Mapping[str, str]) -> list[str]:
    """Compare exact local distribution pins; never resolve or install a lock."""
    installed = {canonical_name(k): v for k, v in versions.items()}
    pins = {}
    for number, raw in enumerate(path.read_text('utf-8').splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Za-z0-9][A-Za-z0-9_.-]*)==([^\s;]+)', line)
        if not match:
            raise ValueError(f'Invalid exact pin at line {number}')
        name, version = canonical_name(match[1]), match[2]
        if name in pins:
            raise ValueError(f'Duplicate pin for {name}')
        pins[name] = version
    if not pins:
        raise ValueError('Lock contains no exact pins')
    return [f'{name}: expected {version}; installed {installed.get(name, "MISSING")}'
            for name, version in pins.items() if installed.get(name) != version]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, help='Observed exact-pin snapshot to compare')
    args = parser.parse_args(argv)
    report = inspect_environment()
    try:
        errors = check_lock(args.lock, report['versions']) if args.lock else []
    except (OSError, ValueError) as exc:
        errors = [str(exc)]
    report = {**report, 'lock_errors': errors,
              'passed': report['passed'] and not errors}
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())

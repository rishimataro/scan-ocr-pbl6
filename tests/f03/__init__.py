"""F03 tests: server under src/scan_service. Mocks live only here, never in served code."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / 'src', ROOT / 'scripts'):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

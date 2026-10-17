"""Environment-only overlay; all player semantics are inherited from frozen C2."""
from pathlib import Path

BASE = Path(__file__).resolve().parents[2] / 'collection-c2-20261015' / 'lakebench'
if not BASE.is_dir():
    raise RuntimeError('The frozen C2 player runtime is required')
__path__.append(str(BASE))

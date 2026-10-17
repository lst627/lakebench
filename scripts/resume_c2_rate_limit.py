"""Use the recovery-only overlay while retaining all rejected-request cost holds."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'validation/c2-rate-limit-recovery-20261015'))
import lakebench.episode_recovery

from resume_c2 import main


if __name__ == '__main__':
    main()

"""Run the approval-bound smoke from an isolated source snapshot."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.calibration_smoke import main


if __name__ == '__main__':
    main()

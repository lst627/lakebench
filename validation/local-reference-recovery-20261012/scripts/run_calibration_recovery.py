"""Run the separately verified, approval-bound C1 recovery launcher."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.calibration_recovery import main


if __name__ == '__main__':
    main()

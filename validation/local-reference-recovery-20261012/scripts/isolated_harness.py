"""Run the harness from this copied source tree, not the remote working checkout."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.__main__ import main


if __name__ == '__main__':
    main()

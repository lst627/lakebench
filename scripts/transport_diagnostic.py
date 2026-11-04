"""Wrap the repository's lossless WebP transport helper for its CLI."""
import runpy, sys
from pathlib import Path
# reuse the exact established helper logic through its module
sys.path.insert(0, str(Path(__file__).resolve().parent))
runpy.run_path(str(Path(__file__).resolve().parent / 'prepare_judge_webp.py'), run_name='__main__')

"""Declared pre-inference page-readiness overlay; the frozen player is unchanged."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys

from playwright.sync_api import Page


project = Path(os.environ['LAKEBENCH_PROJECT_DIR'])
campaign = project / 'runs/diagnostic-32-v1-20261018'
source = project / 'validation/diagnostic32-20261018-r2'
amendment = json.loads((campaign / 'setup-readiness-amendment.json').read_text())
if (amendment['base_protocol_sha256'] != hashlib.sha256((campaign / 'protocol.json').read_bytes()).hexdigest()
        or amendment['overlay_sha256'] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        or amendment['scope'] != 'pre_inference_lake_page_loading_only'
        or amendment['models_prompts_actions_limits_and_outcome_detector_unchanged'] is not True):
    raise PermissionError('Unbound setup-only readiness overlay')
identity = sys.argv[sys.argv.index('--assignment') + 1]
protocol = json.loads((campaign / 'protocol.json').read_text())
assignment = next(row for row in protocol['assignments'] if row['id'] == identity)
if assignment['game'] != 'lake':
    raise PermissionError('The readiness overlay is only for the Lake author page')
original_goto = Page.goto


def loaded_goto(page, url, **kwargs):
    if url != 'https://www.newgrounds.com/portal/view/657107':
        raise PermissionError('Unexpected navigation during the Lake setup overlay')
    kwargs.update(wait_until='load', timeout=120000)
    return original_goto(page, url, **kwargs)


Page.goto = loaded_goto
records = campaign / 'readiness-overlays'
records.mkdir(mode=0o700, exist_ok=True)
record = {'assignment': identity, 'slurm_job': os.environ['LAKEBENCH_SLURM_JOB_ID'],
          'amendment_sha256': hashlib.sha256((campaign / 'setup-readiness-amendment.json').read_bytes()).hexdigest(),
          'base_protocol_sha256': amendment['base_protocol_sha256'], 'scope': amendment['scope']}
(records / (identity + '-' + record['slurm_job'] + '.json')).write_text(json.dumps(record, indent=2) + '\n')
sys.path.insert(0, str(source / 'scripts'))
runpy.run_path(str(source / 'scripts/launch_diagnostic32.py'), run_name='__main__')

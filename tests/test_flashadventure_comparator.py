import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest


class FlashAdventureComparatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[1]
        cls.base = cls.root / 'validation/collection-c2-20261015'
        cls.overlay = cls.root / 'validation/flashadventure-c2-environment-v1'
        cls.protocol = json.loads((cls.root / 'experiments/flashadventure-c3-pilot-1000.json').read_text())
        cls.reference = json.loads((cls.base / 'experiments/lake-arles-c2-1000.json').read_text())

    def test_player_and_request_conditions_are_unchanged(self):
        for field in ('player', 'models', 'transport', 'retry_policy_proposal'):
            self.assertEqual(self.protocol[field], self.reference[field])
        self.assertEqual(self.protocol['run_matrix']['primary_cells'], 4)
        self.assertEqual({game['id'] for game in self.protocol['games']},
                         {'computer-office-escape', 'geometric-room-escape'})

    def test_implementation_hashes_match_the_frozen_sources(self):
        for relative, expected in self.protocol['implementation_hashes'].items():
            self.assertEqual(hashlib.sha256((self.root / relative).read_bytes()).hexdigest(), expected, relative)

    def test_overlay_only_adds_environment_hooks(self):
        baseline = (self.base / 'lakebench/__main__.py').read_text()
        overlay = (self.overlay / 'lakebench/__main__.py').read_text()
        overlay = overlay.replace(', environment_adapter=None):', '):')
        overlay = overlay.replace(',\n                    environment_adapter=environment_adapter)', ')')
        overlay = overlay.replace('            if environment_adapter is not None:\n                environment_adapter.attach(page, folder, args)\n', '')
        overlay = overlay.replace('                if environment_adapter is not None:\n                    environment_adapter.arrange(page, folder, args)\n', '')
        overlay = overlay.replace('                    if environment_adapter is not None:\n                        environment_adapter.assert_layout()\n', '')
        self.assertEqual(overlay, baseline)
        self.assertFalse((self.overlay / 'lakebench/core.py').exists())
        self.assertFalse((self.overlay / 'lakebench/feedback.py').exists())

    def test_actual_runner_forwards_and_executes_environment_hooks_offline(self):
        code = '''import sys,json,tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0, 'validation/flashadventure-c2-environment-v1')
from lakebench.__main__ import run
with tempfile.TemporaryDirectory() as directory:
 args=SimpleNamespace(mode='manual',url=Path('tests/fixture.html').resolve().as_uri(),model=None,
  crop=[100,80,600,400],headless=True,skip_setup=True,output=directory,width=900,height=600,
  steps=1,minutes=1,token_budget=1000,max_output_tokens=100,history=12,settle_ms=0,
  condition='notes',effort='low',efficient=True,invalid_action_policy='stop')
 adapter=Mock(spec=['attach','arrange','assert_layout'])
 with patch('builtins.input',return_value='{"kind":"wait","milliseconds":0}'):
  run(args,environment_adapter=adapter)
 adapter.attach.assert_called_once()
 adapter.arrange.assert_called_once()
 adapter.assert_layout.assert_called_once()
 folder=next(Path(directory).iterdir())
 summary=json.loads((folder/'summary.json').read_text())
 assert summary['actions_executed']==1 and summary['status']=='action_budget',summary
 assert not list(folder.glob('*-request.json'))
print('Real browser runner and adapter hooks passed without model calls.')
'''
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=self.root,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('without model calls', result.stdout)

    def test_actual_imported_prompt_and_policy_compile_without_network(self):
        code = '''import sys,json,hashlib,copy
sys.path.insert(0, 'scripts')
import launch_flashadventure as launch
from lakebench.core import request_messages
manifest=json.loads(open('experiments/flashadventure-c3-pilot-1000.json').read())
assert len(launch.checked_pools(manifest))==4
crop=dict(zip(('x','y','width','height'),manifest['player']['crop']))
messages=request_messages(b'',crop,[],'','notes',{'actions_used':0,'actions_remaining':1000},explicit_action_schema=True)
assert hashlib.sha256(messages[0]['content'].encode()).hexdigest()=='1ec5041478e8065d14c4290fdb391596ab142f55cf9b18998bbe4c1c2e0ade96'
for field,value in [('history',11),('settle_ms',0),('max_output_tokens',4096)]:
 changed=copy.deepcopy(manifest);changed['player'][field]=value
 try:launch.checked_pools(changed)
 except (PermissionError,ValueError):pass
 else:raise AssertionError('Changed setting was accepted: '+field)
print('C2 prompt parity, four-cell scope and changed-setting rejection passed; no network calls.')
'''
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=self.root,
                                check=True, text=True, capture_output=True)
        self.assertIn('no network calls', result.stdout)

    def test_official_builds_are_pinned_without_shipping_game_binaries(self):
        self.assertEqual(self.protocol['upstream']['commit'], 'c2a9cdad5dc03df1c901f0f5f872f7e21238e248')
        for game in self.protocol['games']:
            resources = game['accepted_bootstrap_resources']
            encoded = json.dumps(resources, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
            self.assertEqual(hashlib.sha256(encoded).hexdigest(), game['accepted_build_sha256'])
            self.assertTrue(all(item['url'].startswith('https://masasgames.com/') for item in resources))
        self.assertEqual(self.protocol['spending_proposal_not_approval']['total_cap_usd'], 400)


if __name__ == '__main__':
    unittest.main()

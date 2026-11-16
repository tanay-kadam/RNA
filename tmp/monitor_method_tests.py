"""Read-only, time-bounded SSH monitoring of the configured method run."""
from __future__ import annotations
import argparse
import base64
from pathlib import Path
import re
import shlex
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--mode', choices=['status', 'results'], default='status')
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
match = re.search(r'^run_name:\s*([A-Za-z0-9_-]+)\s*$', (root / 'configs/rna_method_tests_20261112.yaml').read_text(), re.MULTILINE)
if match is None: raise ValueError('invalid configured run name')
run = match.group(1)
code = '''import json
from pathlib import Path
root=Path('/home/tkadam/rna_remote/results/runs/RUN_PLACEHOLDER')
out={'run':str(root)}
status=root/'orchestration_status.json'
out['orchestration']=json.loads(status.read_text()) if status.exists() else {'status':'not_started'}
out['tasks']={}
for task in ['edit','arm','family','sampling','sites']:
 folder=root/task
 record={}
 for name in ['status','selection']:
  path=folder/(name+'.json')
  if path.exists():
   item=json.loads(path.read_text())
   if name=='selection':item={k:item[k] for k in ['candidate','control','validation_ap_gain','accuracy_screen_passed']}
   record[name]=item
 trials=folder/'trials.json'
 if trials.exists():
  items=json.loads(trials.read_text());record['fits']=len(items)
  if items:record['last_fit']={k:items[-1][k] for k in ['mode','setting','seed','epoch','wall_seconds']}
 if MODE_PLACEHOLDER=='results' and (folder/'summary.json').exists():
  summary=json.loads((folder/'summary.json').read_text())
  record['means']={}
  for mode in summary['selection']['settings']:
   values=[r for r in summary['results'] if r['mode']==mode]
   record['means'][mode]={phase:sum(r[phase]['ap'] for r in values)/len(values) for phase in ['val','test']}
   if task=='sampling':record['means'][mode].update({phase+'_alternate':sum(r[phase+'_alternate']['ap'] for r in values)/len(values) for phase in ['val','test']})
  record['intervals']=summary.get('descriptive_head_group_bootstrap_95_interval_ap_difference')
 out['tasks'][task]=record
for name in ['orchestration.log','prepare_console.log','evaluate_console.log','verify_console.log','full_tests.log']:
 path=root/name
 if path.exists():out[name]=path.read_text(errors='replace').splitlines()[-10:]
if (root/'verification.json').exists():
 v=json.loads((root/'verification.json').read_text());out['verification']={k:v[k] for k in ['status','selected_checkpoints_replayed','prediction_arrays_recomputed','maximum_cpu_replay_error','quartet_motif_and_sham_checks']}
if (root/'current_checkout_test_status.json').exists():
 import xml.etree.ElementTree as ET
 out['current_checkout_tests']=json.loads((root/'current_checkout_test_status.json').read_text())
 suites=ET.parse(root/'full_current_checkout.xml').getroot().findall('testsuite')
 out['current_checkout_test_counts']={k:sum(int(s.attrib.get(k,0)) for s in suites) for k in ['tests','failures','errors','skipped']}
print(json.dumps(out,indent=2))
'''.replace('RUN_PLACEHOLDER', run).replace('MODE_PLACEHOLDER', repr(args.mode))
encoded = base64.b64encode(code.encode()).decode()
remote = 'cd /home/tkadam/rna_remote && python3 -c ' + shlex.quote('import base64;exec(base64.b64decode(' + repr(encoded) + '))')
command = ['ssh', '-n', '-i', str(Path.home() / '.ssh/rna_seeklab'), '-o', 'IdentitiesOnly=yes', '-o', 'BatchMode=yes',
           '-o', 'StrictHostKeyChecking=yes', '-o', 'ConnectTimeout=12', '-o', 'ServerAliveInterval=10', '-o', 'ServerAliveCountMax=2',
           'tkadam@seeklab-01.ece.ncsu.edu', remote]
try:
    result = subprocess.run(command, capture_output=True, text=True, timeout=35)
    print(result.stdout)
    if result.stderr: print(result.stderr)
    raise SystemExit(result.returncode)
except subprocess.TimeoutExpired:
    print('SSH monitoring request timed out; detached experiments remain independent.')
    raise SystemExit(2)

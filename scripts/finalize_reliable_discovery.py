"""Consolidate original and stronger-control evidence without rewriting either study."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def finalize(config_path: Path) -> dict:
    """Keep pilot successes visible while marking stronger claims unsupported."""
    cfg = yaml.safe_load(config_path.read_text())
    source = ROOT / cfg['source_run']
    controls = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    setup_logging('INFO', log_file=controls / 'finalize.log')
    primary = json.loads((source / 'summary.json').read_text())
    extra = json.loads((controls / 'summary.json').read_text())
    verification = json.loads((source / 'report/verification.json').read_text())
    suites = list(ET.parse(controls / 'tests.xml').getroot().iter('testsuite'))
    tests = {key: sum(int(s.get(key, 0)) for s in suites) for key in ['tests', 'failures', 'errors', 'skipped']}
    if tests['failures'] or tests['errors'] or extra['status'] != 'completed' or verification['status'] != 'passed':
        raise ValueError('completion or test gate failed')
    assessment = {
        'status': 'completed_and_audited', 'original_run': cfg['source_run'],
        'control_run': str(controls.relative_to(ROOT)), 'fits': primary['fits'],
        'smokes': primary['smokes'], 'checkpoint_replays': primary['checkpoint_replays'],
        'identity_simulation_runs': primary['simulations'],
        'verification_histories': primary['verification_evaluations'] + extra['evaluations'],
        'repository_tests': tests,
        'claims': {
            'identity_specificity': primary['claims']['identity_specificity'],
            'provenance_pu_gain': primary['claims']['provenance_pu_gain'],
            'joint_verification_efficiency': {
                'classification': extra['classification'],
                'initial_pilot_gate_passed': primary['claims']['joint_verification_efficiency']['pilot_gate_passed'],
                'stronger_control_gate_passed': extra['stronger_control_gate_passed'],
                'comparisons': extra['comparisons'],
                'reason': 'Original positive simulator result does not establish incremental value beyond grouping without RNA scores.'},
            'natural_biological_discovery': primary['claims']['natural_biological_discovery'],
            'ijcai_ready': primary['claims']['ijcai_ready']},
        'scope': 'real RNA features and publication-separated records; generated identity/capture/verification truth',
        'artifact_verification': verification['status'],
        'interpretation': 'All three minimal prototypes implemented and tested; none supports the stronger proposed paper contribution under current controls.'}
    write_json(source / 'report/final_assessment.json', assessment)
    write_json(controls / 'final_assessment.json', assessment)
    old_archive = ROOT / 'results' / (source.name + '_evidence.zip')
    final_archive = ROOT / 'results' / 'rna_reliable_discovery_20261103_final_evidence.zip'
    if final_archive.exists():
        raise RuntimeError('preserve completed final package')
    paths = [p for p in controls.rglob('*') if p.is_file()]
    code = [config_path, Path(__file__), ROOT / 'scripts/run_verification_controls.py',
            ROOT / 'src/graph/verification_controls.py', ROOT / 'tests/test_verification_controls.py',
            ROOT / 'docs/rna_verification_controls_plan.md']
    with zipfile.ZipFile(final_archive, 'w', compression=zipfile.ZIP_DEFLATED) as target:
        with zipfile.ZipFile(old_archive) as original:
            for name in original.namelist():
                target.writestr(name, original.read(name))
        for p in paths:
            target.write(p, 'controls/' + str(p.relative_to(controls)))
        for p in code:
            target.write(p, 'controls_source/' + str(p.relative_to(ROOT)))
        target.write(source / 'report/final_assessment.json', 'final_assessment.json')
    receipt = {'archive': str(final_archive.relative_to(ROOT)), 'sha256': digest(final_archive),
               'bytes': final_archive.stat().st_size, 'original_sha256': digest(old_archive),
               'additional_files_sha256': {str(p.relative_to(ROOT)): digest(p) for p in paths + code}}
    write_json(controls / 'final_package_receipt.json', receipt)
    return {'assessment': assessment, 'package': receipt}


def main() -> None:
    """Publish the final evidence-linked assessment."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    path = ROOT / args.config
    cfg = yaml.safe_load(path.read_text())
    set_seed(cfg['seed'])
    result = finalize(path)
    LOG.info('Final assessment: %s', result['assessment']['interpretation'])
    print(json.dumps(result))


if __name__ == '__main__':
    main()

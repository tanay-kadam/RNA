"""Independently recalculate compact arm-training prediction and selection receipts."""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_arm_training import bootstrap_difference, digest, write_json
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def verify(config_path: Path) -> dict:
    """Replay summary arithmetic without the raw sequence features or weights."""
    cfg=yaml.safe_load(config_path.read_text(encoding='utf-8'));set_seed(cfg['seed'])
    out=ROOT/cfg['arm_training_evidence'];setup_logging('INFO',log_file=out/'local_verification.log')
    summary=json.loads((out/'summary.json').read_text()); selection=json.loads((out/'selection.json').read_text())
    fitted_cfg=json.loads((out/'prepared.json').read_text())['config']
    assert summary['selection']==selection and selection['frozen_before_test_scoring'] is True
    assert digest(out/'predictions.npz')==summary['predictions_sha256']
    inventory=json.loads((out/'test_source_inventory.json').read_text())['files']
    for name,expected in inventory.items():
        assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==expected,name
    correction=json.loads((out/'execution_correction.json').read_text())
    old=out/correction['fitted_source_snapshot'];new=ROOT/correction['source_path']
    assert digest(old)==correction['fitted_source_sha256']
    assert hashlib.sha256(new.read_bytes().replace(b'\r\n',b'\n')).hexdigest()==correction['corrected_source_sha256']
    old_ast=ast.parse(old.read_text());new_ast=ast.parse(new.read_text(encoding='utf-8'))
    for name in ['fit','prepare','query_objective','evaluate','finish','build_query_cohort']:
        first=next(n for n in old_ast.body if isinstance(n,ast.FunctionDef) and n.name==name)
        second=next(n for n in new_ast.body if isinstance(n,ast.FunctionDef) and n.name==name)
        assert ast.dump(first)==ast.dump(second),name
    checks=0
    for path in sorted((out/'trials').glob('*/summary.json')):
        trial=json.loads(path.read_text());saved=np.load(path.parent/'validation.npz')
        for key,value in [('ap',average_precision_score(saved['labels'],saved['scores'])),
                          ('auroc',roc_auc_score(saved['labels'],saved['scores'])),
                          ('stress_loss',saved['query_losses'].mean())]:
            np.testing.assert_allclose(value,trial['validation'][key],atol=1e-7,rtol=1e-6);checks+=1
    predictions=np.load(out/'predictions.npz'); losses={}
    for mode in summary['means']:
        rows=[r for r in summary['results'] if r['mode']==mode]
        for row in rows:
            scores=predictions[row['trial']]; labels=predictions['labels']
            np.testing.assert_allclose(average_precision_score(labels,scores),row['test']['ap'],atol=1e-12)
            np.testing.assert_allclose(roc_auc_score(labels,scores),row['test']['auroc'],atol=1e-12)
            np.testing.assert_allclose(predictions[row['trial']+'_query_losses'].mean(),row['test']['stress_loss'],atol=1e-7)
            checks+=3
        losses[mode]=np.stack([predictions[r['trial']+'_query_losses'] for r in sorted(rows,key=lambda r:r['seed'])])
    for mode,comparison in summary['comparisons'].items():
        interval=bootstrap_difference(losses['exact'],losses[mode],predictions['query_groups'],fitted_cfg['evaluation']['bootstrap_replicates'],fitted_cfg['seed'])
        np.testing.assert_allclose(interval,comparison['test_query_loss_difference_interval'],atol=1e-12)
    examples=json.loads((out/'demo_examples.json').read_text())
    example_checks=0
    for query in examples['examples']:
        positive=np.asarray(query['labels'],dtype=bool)
        for model in query['models'].values():
            p=model['mixture']; a,d,w=[np.asarray(model[k]) for k in ['offset','slope','weight']]
            values=np.asarray(model['base'])+(w*np.maximum(a+p*d,0)).sum(1)
            loss=np.maximum(1+values[~positive,None]-values[positive][None,:],0).mean()
            np.testing.assert_allclose(loss,model['worst_loss'],atol=1e-12);example_checks+=1
    suites=list(ET.parse(out/'final_tests.xml').getroot().iter('testsuite'))
    tests={k:sum(int(s.attrib[k]) for s in suites) for k in ['tests','failures','errors','skipped']}
    assert tests['errors']==tests['failures']==tests['skipped']==0
    receipt={'status':'passed','metric_checks':checks,'bootstrap_intervals':len(summary['comparisons']),
        'model_test_sources':len(inventory),'fitted_training_functions_unchanged_after_serialization_fix':True,
        'demo_witness_loss_checks':example_checks,'test_query_relation_groups':len(np.unique(predictions['query_groups'])),
        'tests':tests,'success_gate_passed':summary['success_gate_passed']}
    write_json(out/'local_verification.json',receipt);LOG.info('Local audit passed: %s',receipt)
    return receipt


def main() -> None:
    """Audit downloaded evidence under the final submission configuration."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',default='configs/final_submission.yaml')
    print(json.dumps(verify(ROOT/parser.parse_args().config)))


if __name__=='__main__':main()

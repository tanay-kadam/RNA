"""Export deterministic held-out examples of the newly trained pairing heads."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import torch
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.run_arm_training import digest, make_model, phase_curve, write_json
from src.models.arm_training import TorchArmCurve, worst_mixture
from src.models.protein_context import mean_adjacency
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def export(config_path: Path) -> None:
    """Use node hashes, independent of prediction outcomes, to select demo examples."""
    cfg=yaml.safe_load(config_path.read_text()); set_seed(cfg['seed']); torch.set_num_threads(cfg['training']['threads'])
    out=ROOT/cfg['results_dir']/cfg['run_name']; setup_logging('INFO',log_file=out/'demo_export.log')
    summary=json.loads((out/'summary.json').read_text()); selection=summary['selection']
    raw=dict(np.load(out/'inputs.npz')); arrays={k:torch.as_tensor(v).double() if v.dtype.kind=='f' else torch.as_tensor(v) for k,v in raw.items() if not k.endswith(('mean','std'))}
    adj=mean_adjacency(raw['message_rri'],len(raw['x']),torch.device('cpu')).double()
    cohort=json.loads((out/'cohort.json').read_text())['test']
    indexes=sorted(range(len(cohort)),key=lambda i:hashlib.sha256(f'{cfg["seed"]}:{cohort[i]["query"]}'.encode()).hexdigest())[:3]
    examples=[{'query':cohort[i]['query'],'targets':cohort[i]['targets'],'labels':cohort[i]['labels'],'models':{}} for i in indexes]
    checks=0
    for row in selection['selected']:
        name=next(n for n in row['trials'] if n.endswith('_s'+str(cfg['training']['seeds'][0])))
        checkpoint=out/'trials'/name/'checkpoint.pt'
        if digest(checkpoint)!=selection['trial_checkpoint_sha256'][name]: raise ValueError('checkpoint mismatch')
        state=torch.load(checkpoint,map_location='cpu',weights_only=False)
        model=make_model(cfg,raw['x'].shape[1]).double(); model.load_state_dict(state['state_dict']); model.eval()
        with torch.no_grad():
            z=model.encode(arrays['x'],adj); curve=phase_curve(model,z,arrays,'test',row['mode'])
            for result,i in zip(examples,indexes):
                lo,hi=raw['test_offsets'][i:i+2]; sub=TorchArmCurve(*[v[lo:hi] for v in (curve.base,curve.offset,curve.slope,curve.weight)])
                loss,receipt=worst_mixture(sub,arrays['test_query_labels'][lo:hi],margin=cfg['training']['margin'])
                result['models'][row['mode']]={**{k:getattr(sub,k).tolist() for k in ['base','offset','slope','weight']},
                    'worst_loss':float(loss),'mixture':receipt['mixture'],'checkpoint_sha256':digest(checkpoint),'trial':name}
                checks+=1
    write_json(out/'demo_examples.json',{'examples':examples,'selection_rule':'First three SHA256(seed:query) nodes; seed 11; no outcome-based selection.',
        'margin':cfg['training']['margin'],'checked_curves':checks,'summary_sha256':digest(out/'summary.json')})
    LOG.info('Exported %d replayed model/query curves',checks)


def main() -> None:
    """Export compact coefficients without sequences or checkpoints."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',default='configs/rna_arm_training.yaml')
    export(ROOT/parser.parse_args().config)


if __name__=='__main__': main()

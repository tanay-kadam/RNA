"""Validation-only RNA representation comparison with immutable trial records."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
from sklearn.metrics import average_precision_score
import torch
from torch import nn
from torch.nn import functional as F
import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.graph.integrated_protocol import mean_adjacency
from src.models.protein_context import MeanSAGE
from src.utils import get_logger,set_seed,setup_logging
from src.utils.integrated_artifacts import digest,write_json

LOG=get_logger(__name__)


class EncoderProbe(nn.Module):
    """A symmetric pair decoder with a common hidden representation."""
    def __init__(self,dim: int,hidden: int,predictor: str,layers: int,dropout: float) -> None:
        super().__init__();self.projection=nn.Linear(dim,hidden)
        self.encoder=MeanSAGE(hidden,layers,dropout) if predictor=='sage' else None
        self.decoder=nn.Sequential(nn.Linear(hidden*2,hidden),nn.ReLU(),nn.Dropout(dropout),nn.Linear(hidden,1))

    def forward(self,x: torch.Tensor,pairs: torch.Tensor,adj: torch.Tensor) -> torch.Tensor:
        z=F.relu(self.projection(x));z=self.encoder(z,adj) if self.encoder is not None else z
        a,b=z[pairs[:,0]],z[pairs[:,1]]
        return self.decoder(torch.cat([a*b,(a-b).abs()],dim=1)).squeeze(-1)


def train(cfg: dict,job: dict,smoke: bool) -> dict:
    """Fit without loading or evaluating disease test labels."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];name='_'.join(str(job[k]) for k in ['encoder','treatment','predictor','hidden','seed'])
    folder=run/('encoder_smokes' if smoke else 'encoder_trials')/name;folder.mkdir(parents=True,exist_ok=True)
    if (folder/'summary.json').exists():
        previous=json.loads((folder/'summary.json').read_text())
        if previous.get('status') in {'completed','smoke_passed'} and digest(folder/'checkpoint.pt')==previous['checkpoint_sha256']:return previous
        raise RuntimeError('existing incomplete trial retained; new attempt directory required')
    setup_logging('INFO',log_file=folder/'train.log');set_seed(job['seed']);torch.set_num_threads(cfg['training']['threads'])
    if not torch.cuda.is_available():raise RuntimeError('CUDA required')
    x=np.load(ROOT/cfg['paths']['embeddings_dir']/job['encoder']/(job['treatment']+'.npy'))
    p=dict(np.load(run/'encoder_protocol.npz'));warm=p['warm_nodes'];mean=x[warm].mean(0);std=x[warm].std(0);std[std<1e-6]=1
    x=torch.tensor((x-mean)/std,device='cuda');adj=mean_adjacency(p['message'],len(x),'cuda')
    model=EncoderProbe(x.shape[1],job['hidden'],job['predictor'],2,cfg['training']['dropout']).cuda()
    optimizer=torch.optim.Adam(model.parameters(),lr=cfg['training']['lr']);started=time.time();best=-1.;state=None;history=[];best_epoch=0
    tpair=torch.tensor(p['train_pairs'],device='cuda');labels=torch.tensor(p['train_labels'],device='cuda');vpair=torch.tensor(p['validation_pairs'],device='cuda');vlabels=p['validation_labels']
    if smoke:
        n=cfg['smoke']['examples'];ids=np.r_[np.flatnonzero(p['train_labels']==1)[:n],np.flatnonzero(p['train_labels']==0)[:n]]
        tpair=tpair[ids];labels=labels[ids]
        ids=np.r_[np.flatnonzero(vlabels==1)[:n],np.flatnonzero(vlabels==0)[:n]];vpair=vpair[ids];vlabels=vlabels[ids]
    torch.save({'mean':mean,'std':std},folder/'normalization.pt')
    record={'status':'running','job':job,'device':torch.cuda.get_device_name(0),'gpu':os.environ.get('CUDA_VISIBLE_DEVICES'),
        'test_evaluated':False,'protocol_sha256':digest(run/'encoder_protocol.npz'),'config_sha256':digest(run/'resolved_config.yaml'),
        'source_sha256':digest(Path(__file__)),'command':sys.argv,'parameters':sum(v.numel() for v in model.parameters())}
    write_json(folder/'summary.json',record);(folder/'links_report.txt').write_text('Validation-only encoder development.\n')
    for epoch in range(1,(cfg['smoke']['epochs'] if smoke else cfg['training']['epochs'])+1):
        model.train();optimizer.zero_grad();logits=model(x,tpair,adj);loss=F.binary_cross_entropy_with_logits(logits,labels)
        if not torch.isfinite(loss):raise ValueError('nonfinite loss')
        loss.backward()
        if any(v.grad is not None and not torch.isfinite(v.grad).all() for v in model.parameters()):raise ValueError('nonfinite gradients')
        optimizer.step()
        if smoke or epoch==1 or epoch%10==0:
            model.eval()
            with torch.no_grad():scores=model(x,vpair,adj).sigmoid().cpu().numpy()
            ap=float(average_precision_score(vlabels,scores));history.append({'epoch':epoch,'loss':float(loss),'validation_ap':ap,'elapsed_seconds':time.time()-started})
            LOG.info('epoch %d validation AP %.6f',epoch,ap)
            if ap>best:
                best=ap;best_epoch=epoch;state=copy.deepcopy({k:v.detach().cpu() for k,v in model.state_dict().items()});best_scores=scores.copy()
            if not smoke and epoch>=cfg['training']['min_epochs'] and epoch-best_epoch>=cfg['training']['patience']:break
    torch.save({'state_dict':state,'job':job,'input_dim':x.shape[1],'mean':mean,'std':std},folder/'checkpoint.pt')
    np.savez_compressed(folder/'validation_predictions.npz',scores=best_scores,labels=vlabels)
    write_json(folder/'history.json',history)
    record.update(status='smoke_passed' if smoke else 'completed',validation_ap=best,best_epoch=best_epoch,epochs=epoch,
        elapsed_seconds=time.time()-started,checkpoint_sha256=digest(folder/'checkpoint.pt'))
    write_json(folder/'summary.json',record);return record


def main() -> None:
    """Run one explicitly assigned device trial."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--job',required=True);parser.add_argument('--smoke',action='store_true');args=parser.parse_args()
    cfg=yaml.safe_load(Path(args.config).read_text());job=json.loads(args.job)
    print(json.dumps(train(cfg,job,args.smoke)))


if __name__=='__main__':main()

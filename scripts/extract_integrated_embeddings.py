"""Resume pooled frozen-encoder extraction without storing nucleotide tensors."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

import numpy as np
import torch
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.models.rna_representations import FrozenRNAEncoder, pool_sequence, sequence_windows
from src.utils import get_logger,set_seed,setup_logging
from src.utils.integrated_artifacts import digest,disk_precheck,write_json

LOG=get_logger(__name__)


def main() -> None:
    """Extract both treatments per RNA; publish a success receipt only after all rows pass."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--encoder',required=True)
    parser.add_argument('--smoke',action='store_true');parser.add_argument('--shard',type=int,default=0);parser.add_argument('--shards',type=int,default=1);args=parser.parse_args()
    cfg=yaml.safe_load(Path(args.config).read_text());set_seed(cfg['seed']);torch.set_num_threads(cfg['training']['threads'])
    if args.encoder not in cfg['features']['encoders']:raise ValueError('encoder outside frozen grid')
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];audit=json.loads((run/'audit_complete.json').read_text())
    if audit['config_sha256']!=digest(Path(args.config)):raise RuntimeError('config drift')
    rows=json.loads((run/'sequences.json').read_text());row_ids=list(range(len(rows)))
    if not 0<=args.shard<args.shards:raise ValueError('invalid shard')
    if args.shards>1:
        row_ids=row_ids[args.shard::args.shards];rows=[rows[i] for i in row_ids]
    out=ROOT/cfg['paths']['embeddings_dir']/args.encoder
    if args.shards>1:out=out/f'shard{args.shard}'
    if args.smoke:out=out/'smoke'
    out.mkdir(parents=True,exist_ok=True);setup_logging('INFO',log_file=out/'extraction.log')
    code_hash=digest(ROOT/'src/models/rna_representations.py');identity={'config_sha256':audit['config_sha256'],'sequence_sha256':digest(run/'sequences.json'),'code_sha256':code_hash,'shard':args.shard,'shards':args.shards}
    if (out/'complete.json').exists():
        record=json.loads((out/'complete.json').read_text())
        if record['identity']!=identity:raise RuntimeError('embedding identity changed')
        for name,expected in record['sha256'].items():
            if digest(out/name)!=expected:raise RuntimeError('embedding hash mismatch')
        print(json.dumps(record));return
    if args.smoke:
        lengths=np.array([len(r['sequence']) for r in rows]);ids=np.unique([int(lengths.argmin()),int(np.argmin(abs(lengths-cfg['features']['window_length']))),int(lengths.argmax())])
        rows=[rows[int(i)] for i in ids]
        # The longest sequence smoke covers terminal/middle windows without encoding all of it.
        rows[-1]=dict(rows[-1],sequence=rows[-1]['sequence'][:cfg['features']['window_length']*2+17])
    np.save(out/'row_ids.npy',np.asarray(row_ids,dtype=np.int64))
    encoder=FrozenRNAEncoder(args.encoder,cfg['features'],ROOT)
    started=time.time();done_path=out/'progress.json';done=0
    if done_path.exists():
        prior=json.loads(done_path.read_text())
        if prior['identity']!=identity:raise RuntimeError('resume identity changed')
        done=prior['completed']
    prefix=windows=None
    if done:
        prefix=np.load(out/'prefix.npy',mmap_mode='r+');windows=np.load(out/'windows.npy',mmap_mode='r+')
    for i in range(done,len(rows)):
        disk_precheck(out,cfg['features']['min_disk_free_gb'])
        seq=rows[i]['sequence'];bounds=sequence_windows(len(seq),cfg['features']['window_length'],cfg['features']['stride'],'windows')
        first=encoder.nucleotide_embeddings(seq[:cfg['features']['window_length']]);p=first.mean(0)
        def forward(value: str) -> np.ndarray:
            return first if value==seq[:cfg['features']['window_length']] else encoder.nucleotide_embeddings(value)
        w=pool_sequence(seq,bounds,forward)
        if prefix is None:
            prefix=np.lib.format.open_memmap(out/'prefix.npy',mode='w+',dtype='float32',shape=(len(rows),len(p)))
            windows=np.lib.format.open_memmap(out/'windows.npy',mode='w+',dtype='float32',shape=(len(rows),len(p)))
        prefix[i]=p;windows[i]=w
        if (i+1)%cfg['features']['checkpoint_interval']==0 or i==len(rows)-1:
            prefix.flush();windows.flush();record={'status':'extracting','completed':i+1,'total':len(rows),'elapsed_this_attempt':time.time()-started,'identity':identity,'metadata':encoder.metadata}
            write_json(done_path,record);LOG.info('%s %d/%d elapsed %.1fs',args.encoder,i+1,len(rows),time.time()-started)
    assert prefix is not None and windows is not None
    if not np.isfinite(prefix).all() or not np.isfinite(windows).all():raise RuntimeError('nonfinite pooled embeddings')
    record={'status':'smoke_passed' if args.smoke else 'completed','identity':identity,'metadata':encoder.metadata,'rows':len(rows),
            'elapsed_seconds':time.time()-started,'gpu':os.environ.get('CUDA_VISIBLE_DEVICES'),
            'sha256':{name:digest(out/name) for name in ['prefix.npy','windows.npy']}}
    write_json(out/'complete.json',record);print(json.dumps(record))


if __name__=='__main__':main()

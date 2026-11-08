"""Freeze training-only probe supervision and disease candidates before development."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import pickle
import sys

import numpy as np
import yaml

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src.graph.integrated_protocol import encoder_protocol,ontology_features
from src.graph.publication_paths import PublicationPaths
from src.utils import get_logger,set_seed,setup_logging
from src.utils.integrated_artifacts import digest,disk_precheck,write_json

LOG=get_logger(__name__)


def load_path_index(cfg: dict) -> tuple[PublicationPaths,dict]:
    """Construct context using only publication witnesses permitted by the frozen split."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']
    data=dict(np.load(ROOT/cfg['paths']['covered_inputs']));mapping={int(v):i for i,v in enumerate(data['original_ids'])}
    interactions=json.loads((run/'interaction_assertions.json').read_text());associations=json.loads((run/'disease_assertions.json').read_text())
    split=json.loads((run/'publication_split.json').read_text());heldout={p for p,s in split.items() if s!='train'}
    allowed={p for r in interactions for p in r['publications']}|{p for r in associations if r['split']=='train' for p in r['publications']}
    allowed-=heldout
    index=PublicationPaths(interactions,associations,mapping,len(data['rna_features']),len(data['protein_features']),allowed,cfg['disease']['max_paths'])
    return index,data


def prepare(cfg: dict,protocol: dict) -> dict:
    """Publish no metrics; target labels are used only for splitting and filtering candidates."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']
    if (run/'study_prepared.json').exists():return json.loads((run/'study_prepared.json').read_text())
    audit=json.loads((run/'audit_complete.json').read_text())
    if not audit['statistics']['feasibility']['passed']:raise RuntimeError('disease feasibility gate failed')
    index,data=load_path_index(cfg);mapping={int(v):i for i,v in enumerate(data['original_ids'])}
    interactions=json.loads((run/'interaction_assertions.json').read_text());split=json.loads((run/'publication_split.json').read_text())
    p=encoder_protocol(interactions,mapping,data['sequence_groups'],data['rri'],data['subtypes'][:index.nrna],
        {p for p,s in split.items() if s!='train'},cfg['split']['encoder_validation_fraction'],protocol['encoder']['supervised_warm_fraction'],cfg['seed'])
    np.savez_compressed(run/'encoder_protocol.npz',**p)
    associations=json.loads((run/'disease_assertions.json').read_text());diseases=json.loads((run/'diseases.json').read_text())
    phase_diseases=[{r['disease'] for r in associations if r['split']==phase} for phase in ['train','validation','test']]
    eligible=sorted(set.intersection(*phase_diseases))
    rows=[r for r in associations if r['split']=='train']
    known={(r['rna'],r['disease']) for r in associations};rng=np.random.default_rng(cfg['seed']+17)
    pools={s:np.flatnonzero(data['subtypes'][:index.nrna]==s) for s in np.unique(data['subtypes'][:index.nrna])}
    positives=[];negatives=[]
    for row in rows:
        a,d=row['rna'],row['disease'];pool=pools[data['subtypes'][a]]
        candidates=[int(v) for v in pool if (int(v),d) not in known]
        if not candidates:continue
        positives.append((a,d));negatives.append((int(rng.choice(candidates)),d))
    order=rng.permutation(len(positives));positives=np.asarray(positives,dtype=np.int64)[order];negatives=np.asarray(negatives,dtype=np.int64)[order]
    block_size=max(1,cfg['training']['batch_size']//2)
    block_ids=np.arange(len(positives))//block_size
    np.savez_compressed(run/'disease_protocol.npz',positive=positives,negative=negatives,block_ids=block_ids,eligible_diseases=np.asarray(eligible,dtype=np.int64))
    ancestry=json.loads((run/'ontology_ancestry.json').read_text())
    np.save(run/'disease_features.npy',ontology_features([d['id'] for d in diseases],ancestry,cfg['disease']['ontology_dim']))
    write_json(run/'resolved_config.yaml.json',cfg)
    (run/'resolved_config.yaml').write_text(yaml.safe_dump(cfg,sort_keys=False))
    record={'status':'prepared','encoder_supervision':{k:len(p[k]) for k in ['train_pairs','validation_pairs','message','warm_nodes','validation_nodes']},
        'disease_training_pairs':len(positives)*2,'eligible_diseases':eligible,
        'training_context':'Fixed matched positive/negative blocks share removal of every supervised assertion in that block, across all methods. Publication exclusions are additionally query-specific and matched across labels.',
        'protocol_sha256':{name:digest(run/name) for name in ['encoder_protocol.npz','disease_protocol.npz','disease_features.npy']},
        'study_protocol':protocol}
    write_json(run/'study_prepared.json',record);return record


def cache_paths(cfg: dict,disease: int) -> dict:
    """Cache feature-only candidate paths once for all methods and both held-out phases."""
    run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];folder=run/'candidate_paths';folder.mkdir(exist_ok=True)
    out=folder/f'disease{disease}.pkl.gz';receipt=folder/f'disease{disease}.json'
    if receipt.exists():
        result=json.loads(receipt.read_text())
        if digest(out)!=result['sha256']:raise RuntimeError('candidate path cache changed')
        return result
    index,_=load_path_index(cfg);disk_precheck(run,cfg['features']['min_disk_free_gb'])
    paths=[index.query(rna,disease) for rna in range(index.nrna)]
    temporary=out.with_suffix('.partial')
    with gzip.open(temporary,'wb') as handle:pickle.dump(paths,handle,protocol=5)
    temporary.replace(out)
    result={'disease':disease,'rna_candidates':index.nrna,'queries_with_paths':sum(bool(p) for p in paths),'paths':sum(map(len,paths)),
        'sha256':digest(out),'bytes':out.stat().st_size,'source_hashes':{n:digest(run/n) for n in ['interaction_assertions.json','disease_assertions.json','publication_split.json']}}
    write_json(receipt,result);LOG.info('Disease %d candidate paths %d; bytes %d',disease,result['paths'],result['bytes'])
    return result


def main() -> None:
    """Prepare deterministic source-controlled study inputs or one path-cache partition."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);parser.add_argument('--protocol',default='configs/integrated_study_protocol.yaml');parser.add_argument('--cache-disease',type=int);args=parser.parse_args()
    cfg=yaml.safe_load(Path(args.config).read_text());set_seed(cfg['seed']);run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];setup_logging('INFO',log_file=run/'study_prepare.log')
    record=prepare(cfg,yaml.safe_load(Path(args.protocol).read_text())) if args.cache_disease is None else cache_paths(cfg,args.cache_disease)
    print(json.dumps(record))


if __name__=='__main__':main()

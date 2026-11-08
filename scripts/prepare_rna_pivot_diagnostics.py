"""Prepare real-data diagnostics without silently changing their claim scope."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import sys
from typing import Any
import zipfile

import numpy as np
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.datasets.pivot_sources import annotated_rna_identity
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def partition(barcode: str, fractions: list[float], seed: int) -> int:
    """Assign an entire barcode deterministically, independently of its contents."""
    value=int.from_bytes(hashlib.sha256(f'{seed}:{barcode}'.encode()).digest()[:8],'big')/2**64
    return 0 if value<fractions[0] else (1 if value<sum(fractions[:2]) else 2)


def contact_records(path: Path, cfg: dict[str,Any]):
    """Stream full clusters and retain a conservative annotation projection."""
    allowed=set(cfg['rna_classes'])
    with gzip.open(path,'rt') as handle:
        for line in handle:
            fields=line.rstrip('\n').split('\t')
            size=len(fields)-1
            if not 1<=size<=cfg['max_cluster_reads']:
                continue
            genes={gene for feature in fields[1:] if (gene:=annotated_rna_identity(feature,allowed)) is not None}
            yield fields[0],size,genes


def prepare_contacts(cfg: dict[str,Any], raw: Path, out: Path) -> dict[str,Any]:
    """Choose vocabulary on training clusters and save exact categorical counts."""
    spec=cfg['diagnostics']['contacts']
    counts=Counter()
    scan=Counter()
    for barcode,size,genes in contact_records(raw/'sprite_dmso.txt.gz',spec):
        fold=partition(barcode,spec['partition_fractions'],cfg['seed'])
        scan[fold]+=1
        if fold==0:
            counts.update(genes)
    vocabulary=[name for name,_ in sorted(counts.items(),key=lambda x:(-x[1],x[0]))[:spec['vocabulary_size']]]
    indices={name:i for i,name in enumerate(vocabulary)}
    bins=np.array(spec['cluster_size_bins'])
    hist=np.zeros((2,3,len(bins),2**len(vocabulary)),dtype=np.int64)
    for condition_index,condition in enumerate(['dmso','actd']):
        for barcode,size,genes in contact_records(raw/f'sprite_{condition}.txt.gz',spec):
            selected=genes.intersection(indices)
            if not spec['min_selected']<=len(selected)<=spec['max_selected']:
                continue
            state=sum(1<<indices[g] for g in selected)
            size_bin=int(np.searchsorted(bins,size,side='left'))
            hist[condition_index,partition(barcode,spec['partition_fractions'],cfg['seed']),size_bin,state]+=1
    np.savez_compressed(out/'contacts.npz',hist=hist,vocabulary=np.array(vocabulary))
    result={'status':'prepared_narrow_diagnostic','vocabulary':vocabulary,'training_frequency':{g:counts[g] for g in vocabulary},'counts_by_condition_and_fold':hist.sum(axis=(2,3)).tolist(),'scanned_dmso_size_eligible_by_fold':dict(scan),'n_independent_replicate_libraries_verified':0,'scope':'whole-barcode prediction within two treatment sources; no independent-replicate pass'}
    LOG.info('Contact counts %s',result['counts_by_condition_and_fold'])
    return result


def read_profile(text: str, minimum_depth: int, clip: float) -> dict[int,tuple[float,str]]:
    """Read unsmoothed background-corrected rates with depth-based QC."""
    values={}
    for row in csv.DictReader(io.StringIO(text),delimiter='\t'):
        try:
            rate=float(row['HQ_profile'])
            depth=min(int(row['Modified_effective_depth']),int(row['Untreated_effective_depth']))
            if np.isfinite(rate) and depth>=minimum_depth and abs(rate)<=clip:
                values[int(row['Nucleotide'])]=(rate,row['Sequence'].upper().replace('T','U'))
        except (ValueError,TypeError):
            continue
    return values


def prepare_folding(cfg: dict[str,Any], raw: Path, out: Path) -> dict[str,Any]:
    """Build next-length forecasts with disjoint target lengths and replicates."""
    spec=cfg['diagnostics']['folding']
    profiles: dict[tuple[str,int],dict[int,dict[int,tuple[float,str]]]]={}
    with zipfile.ZipFile(raw/'folding_processed.zip') as archive:
        for name in archive.namelist():
            parts=name.split('/')
            if name.startswith('__MACOSX') or len(parts)<7 or parts[1]!='01_TECprobeML_separate' or parts[2] not in spec['family_dirs'] or spec['reagent'] not in parts[3] or parts[4]!='analysis' or not name.endswith('_profile.txt'):
                continue
            match=re.search(r'_Rep(\d+)$',parts[3])
            if not match or not parts[5].endswith('_analysis'):
                continue
            replicate=int(match.group(1))
            length=int(parts[5].split('_')[0])
            condition=parts[3][:match.start()]
            key=(parts[2]+'/'+condition,replicate)
            profiles.setdefault(key,{})[length]=read_profile(archive.read(name).decode(),spec['min_effective_depth'],spec['clip_absolute_reactivity'])
    rows={'train':[],'validation':[],'test':[]}
    groups=sorted({key[0] for key in profiles})
    meta={}
    h=spec['history_lengths']
    for group_index,group in enumerate(groups):
        lengths=sorted(set(profiles.get((group,1),{})).intersection(profiles.get((group,2),{})))
        n=len(lengths)
        first=int(n*spec['train_fraction']); second=int(n*(spec['train_fraction']+spec['validation_fraction']))
        meta[group]={'lengths':n,'train_length_max':lengths[first-1] if first else None,'validation_length_max':lengths[second-1] if second else None,'replicates':[1,2]}
        for i,length in enumerate(lengths):
            role='train' if i<first else ('validation' if i<second else 'test')
            replicate=2 if role=='test' else 1
            series=profiles[group,replicate]
            if any(length-j not in series for j in range(1,h+1)):
                continue
            for position,(target,base) in series[length].items():
                histories=[series[length-j].get(position,(float('nan'),''))[0] for j in range(1,h+1)]
                if not np.isfinite(histories[0]):
                    continue
                x=histories+[float(np.isfinite(v)) for v in histories]+[float(base==b) for b in 'ACGU']+[position/length,(length-position)/length]
                rows[role].append((x,target,group_index,length,position))
    arrays={}
    for role,records in rows.items():
        arrays[role+'_x']=np.array([r[0] for r in records],dtype=np.float64)
        arrays[role+'_y']=np.array([r[1] for r in records],dtype=np.float64)
        arrays[role+'_group']=np.array([r[2] for r in records],dtype=np.int64)
        arrays[role+'_length']=np.array([r[3] for r in records],dtype=np.int64)
        arrays[role+'_position']=np.array([r[4] for r in records],dtype=np.int64)
    np.savez_compressed(out/'folding.npz',**arrays,groups=np.array(groups))
    result={'status':'prepared_narrow_diagnostic','groups':groups,'group_metadata':meta,'rows':{k:len(v) for k,v in rows.items()},'sequence_families':3,'scope':'replicate-2 late-length forecasts from observed previous profiles; no unseen-sequence/schedule test'}
    LOG.info('Folding rows %s',result['rows'])
    return result


def main() -> None:
    """Save diagnostic arrays, exact input hashes and scope limits."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True)
    args=parser.parse_args();path=ROOT/args.config;cfg=yaml.safe_load(path.read_text());set_seed(cfg['seed'])
    raw=ROOT/cfg['paths']['raw_dir'];out=ROOT/cfg['paths']['results_dir'];out.mkdir(parents=True,exist_ok=True)
    setup_logging('INFO',log_file=out/'prepare.log')
    report={'config_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'command':sys.argv,'inputs':{n:hashlib.sha256((raw/n).read_bytes()).hexdigest() for n in ['sprite_dmso.txt.gz','sprite_actd.txt.gz','folding_processed.zip']}}
    report['contacts']=prepare_contacts(cfg,raw,out)
    report['folding']=prepare_folding(cfg,raw,out)
    (out/'prepared.json').write_text(json.dumps(report,indent=2)+'\n')


if __name__=='__main__':
    main()

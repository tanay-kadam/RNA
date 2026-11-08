"""Inventory downloaded source objects before any predictive fit."""
from __future__ import annotations

import argparse
from collections import Counter
import io
import json
from pathlib import Path
import sys
import zipfile
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.datasets.pivot_sources import article_media, parse_geo_metadata, sample_characteristics
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def zip_inventory(path: Path) -> dict[str, Any]:
    """Inspect archive members without filesystem extraction or script execution."""
    with zipfile.ZipFile(path) as archive:
        members = [{'name':x.filename,'bytes':x.file_size} for x in archive.infolist() if not x.is_dir()]
        previews = {}
        candidates = [x for x in archive.infolist() if x.filename.endswith(('.csv','.txt','.tsv','.json','.md','.sh','.react')) and not x.is_dir()]
        for item in candidates[:8]:
            with archive.open(item) as handle:
                previews[item.filename] = handle.read(2000).decode(errors='replace')
    return {'members':members,'previews':previews}


def main() -> None:
    """Save structured inventory, bibliographic corrections and source previews."""
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',required=True)
    args=parser.parse_args()
    cfg=yaml.safe_load((ROOT/args.config).read_text())
    set_seed(cfg['seed'])
    raw=ROOT/cfg['paths']['raw_dir']
    run=ROOT/cfg['paths']['results_dir']
    run.mkdir(parents=True,exist_ok=True)
    setup_logging('INFO',log_file=run/'inventory.log')
    result: dict[str,Any]={'media':{},'archives':{},'aso':{},'excluded_retracted_source':{'pmcid':'PMC11682925','retraction_pmid':'41344327'}}
    for filename in ['casrx.xml','tdmd.xml','translation.xml','folding.xml']:
        if (raw/filename).exists():
            result['media'][filename]=article_media((raw/filename).read_text())
    for path in raw.glob('*.zip'):
        try:
            result['archives'][path.name]=zip_inventory(path)
        except zipfile.BadZipFile:
            result['archives'][path.name]={'error':'not a valid ZIP; excluded'}
    if (raw/'aso_geo.txt').exists():
        records=parse_geo_metadata((raw/'aso_geo.txt').read_text())
        samples=[r for r in records if r['kind']=='SAMPLE']
        result['aso']={'n_samples':len(samples),'sample_metadata':samples,'treatments':dict(Counter(v for r in samples for v in sample_characteristics(r).get('treatment',[])))}
    (run/'source_inventory.json').write_text(json.dumps(result,indent=2)+'\n')
    compact={'media':result['media'],'archives':{k:{'members':len(v.get('members',[])),'first_members':v.get('members',[])[:12],'previews':v.get('previews',{})} for k,v in result['archives'].items()},'aso':{'n_samples':result['aso'].get('n_samples'),'treatments':result['aso'].get('treatments')}}
    LOG.info('Inventory saved; %d archives, %d ASO samples',len(result['archives']),result['aso'].get('n_samples',0))
    print(json.dumps(compact,indent=2))


if __name__=='__main__':
    main()

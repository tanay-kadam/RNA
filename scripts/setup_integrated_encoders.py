"""Install isolated pinned adapters and receipt the exact author checkpoints."""
from __future__ import annotations

import argparse
import json
import importlib
import os
from pathlib import Path
import subprocess
import sys
import zipfile

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, disk_precheck, download_source, write_json

LOG = get_logger(__name__)


def main() -> None:
    """Provision without changing the existing experiment environments."""
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',required=True)
    parser.add_argument('--environment',default='configs/integrated_encoder_environment_v3.yaml')
    args=parser.parse_args()
    cfg=yaml.safe_load(Path(args.config).read_text()); envcfg=yaml.safe_load(Path(args.environment).read_text())
    set_seed(cfg['seed']);run=ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name'];run.mkdir(parents=True,exist_ok=True)
    setup_logging('INFO',log_file=run/'encoder_setup.log')
    reserve=cfg['features']['min_disk_free_gb'];disk_precheck(ROOT,reserve)
    target=ROOT/'.integrated_deps';target.mkdir(exist_ok=True)
    subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','--no-deps','--target',str(target),*envcfg['packages']],check=True)
    modeldir=ROOT/'data/models/integrated_ncrna';modeldir.mkdir(parents=True,exist_ok=True)
    spec=envcfg['flash_attention'];wheel=modeldir/spec['filename']
    flash=download_source(spec['url'],wheel,cfg['execution']['source_timeout_seconds'],reserve)
    subprocess.run([sys.executable,'-m','pip','install','--no-deps','--target',str(target),str(wheel)],check=True)
    archive=modeldir/'rinalmo_source.zip'
    source=download_source(envcfg['rinalmo']['archive_url'],archive,cfg['execution']['source_timeout_seconds'],reserve)
    with zipfile.ZipFile(archive) as z:
        members=[n for n in z.namelist() if '/rinalmo/' in n and not n.endswith('/')]
        for name in members:
            rel=Path('rinalmo')/name.split('/rinalmo/',1)[1]
            if '..' in rel.parts:raise ValueError('unsafe model source archive')
            path=target/rel;path.parent.mkdir(parents=True,exist_ok=True)
            data=z.read(name)
            if path.exists() and path.read_bytes()!=data:raise RuntimeError('model source drift')
            path.write_bytes(data)
    rinalmo=download_source(envcfg['rinalmo']['weights_url'],modeldir/envcfg['rinalmo']['weights_filename'],120,reserve)
    sys.path.insert(0,str(target))
    importlib.invalidate_caches()
    from huggingface_hub import HfApi, snapshot_download
    info=HfApi().model_info(cfg['features']['rnaernie_model'])
    snapshot_download(repo_id=cfg['features']['rnaernie_model'],revision=info.sha,local_dir=modeldir/'rnaernie',
                      allow_patterns=['*.json','*.txt','*.safetensors'])
    tokenizer_records={}
    tokenizer=envcfg['rnaernie_tokenizer'];package=target/'rnaernie_author'
    (package/'rnaernie').mkdir(parents=True,exist_ok=True)
    for path in [package/'__init__.py',package/'rnaernie/__init__.py']:path.touch(exist_ok=True)
    import urllib.request
    for name in tokenizer['files']:
        path=package/name
        source_record=download_source(tokenizer['repository']+name,modeldir/('tokenizer_'+Path(name).name),45,reserve)
        data=(modeldir/('tokenizer_'+Path(name).name)).read_bytes()
        if path.exists() and path.read_bytes()!=data:raise RuntimeError('author tokenizer source changed')
        path.write_bytes(data);tokenizer_records[name]=source_record
    header_cfg=envcfg['python_headers'];headers=ROOT/header_cfg['directory'];headers.mkdir(parents=True,exist_ok=True)
    if not (headers/'usr/include/python3.10/Python.h').exists():
        subprocess.run(['apt-get','download',header_cfg['package']],cwd=headers,check=True)
        deb=next(headers.glob('*.deb'));subprocess.run(['dpkg-deb','-x',str(deb),str(headers)],check=True)
    manifests={'rinalmo_source':source,'rinalmo_weights':rinalmo,'flash_attention':flash,'rnaernie_revision':info.sha,
        'environment_sha256':digest(Path(args.environment)), 'rnaernie_files':{str(p.relative_to(modeldir/'rnaernie')):digest(p) for p in (modeldir/'rnaernie').glob('*') if p.is_file()},
        'packages':subprocess.check_output([sys.executable,'-m','pip','list','--path',str(target),'--format=json'],text=True),
        'tokenizer_sources':tokenizer_records,'python_header_package':{p.name:digest(p) for p in headers.glob('*.deb')}}
    write_json(run/'encoder_environment.json',manifests)
    print(json.dumps({'status':'encoder_environment_ready','rnaernie_revision':info.sha}))


if __name__=='__main__':main()

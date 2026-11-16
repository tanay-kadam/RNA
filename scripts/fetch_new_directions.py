"""Fetch bounded experimental inputs for the five new RNA directions."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
from typing import Any

import requests
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def download(url: str, path: Path, timeout: int, limit: int) -> dict[str, Any]:
    """Preserve bounded public responses with source receipts and actual magic bytes."""
    record: dict[str, Any] = {'url': url, 'path': str(path.relative_to(ROOT))}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with requests.get(url, timeout=timeout, stream=True) as response:
            record.update(status=response.status_code, content_type=response.headers.get('Content-Type'), final_url=response.url)
            response.raise_for_status()
            size = 0
            digest = hashlib.sha256()
            with path.open('wb') as handle:
                for chunk in response.iter_content(1 << 20):
                    size += len(chunk)
                    if size > limit:
                        raise ValueError('response exceeds configured byte limit')
                    digest.update(chunk)
                    handle.write(chunk)
        with path.open('rb') as handle:
            magic = handle.read(16).hex()
        record.update(downloaded=True, bytes=size, sha256=digest.hexdigest(), magic=magic)
    except Exception as exc:
        record.update(downloaded=False, error=f'{type(exc).__name__}: {exc}')
    LOG.info('%s downloaded=%s bytes=%s', path.name, record['downloaded'], record.get('bytes'))
    return record


def main() -> None:
    """Download direct tables and bounded RMDB assay assets without fitting models."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_new_directions_20261110.yaml')
    parser.add_argument('--only', default='', help='Comma-separated configured source names; omit to fetch all sources and RMDB.')
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg['seed'])
    out = ROOT / cfg['results_dir'] / cfg['run_name']
    raw = ROOT / cfg['raw_dir']
    out.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', out / 'fetch.log')
    policy = cfg['fetch']
    receipts = []
    with ThreadPoolExecutor(max_workers=5) as pool:
        selected = set(args.only.split(',')) if args.only else set(policy['sources'])
        futures = [pool.submit(download, url, raw / name, policy['timeout'], policy['maximum_bytes'])
                   for name, url in policy['sources'].items() if name in selected]
        for future in futures:
            receipts.append(future.result())
            receipt_name = 'source_receipts_retry.json' if args.only else 'source_receipts.json'
            (out / receipt_name).write_text(json.dumps(receipts, indent=2) + '\n')
    for tag in ([] if args.only else policy['rmdb_releases']):
        url = f'https://api.github.com/repos/DasLab/rmdb.github.io/releases/tags/{tag}'
        meta = download(url, raw / f'{tag}.json', policy['timeout'], policy['maximum_bytes'])
        receipts.append(meta)
        if not meta['downloaded']:
            continue
        assets = json.loads((raw / f'{tag}.json').read_text()).get('assets', [])
        eligible = [a for a in assets if a['name'].endswith('.rdat') and a['size'] <= policy['rmdb_maximum_asset_bytes']]
        with ThreadPoolExecutor(max_workers=5) as pool:
            receipts.extend(pool.map(lambda a: download(a['browser_download_url'], raw / 'rmdb' / a['name'],
                                                        policy['timeout'], policy['rmdb_maximum_asset_bytes']), eligible))
        (out / 'source_receipts.json').write_text(json.dumps(receipts, indent=2) + '\n')
    with (out / 'links_report.txt').open('a' if args.only else 'w') as handle:
        handle.write('\n'.join(r['url'] for r in receipts) + '\n')
    (out / ('fetch_retry_summary.json' if args.only else 'fetch_summary.json')).write_text(json.dumps({'files': len(receipts), 'downloaded': sum(r['downloaded'] for r in receipts)}, indent=2) + '\n')
    LOG.info('fetch complete: %s files', len(receipts))


if __name__ == '__main__':
    main()

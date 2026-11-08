"""Fetch bounded, provenance-tracked inputs for the five-direction screen."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import urllib.request
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def fetch_source(name: str, url: str, cfg: dict[str, Any]) -> dict[str, Any]:
    """Persist bytes and an explicit receipt; retain unsuccessful attempts."""
    target = ROOT / cfg['paths']['raw_dir'] / name
    target.parent.mkdir(parents=True, exist_ok=True)
    receipt_path = target.with_name(target.name + '.receipt.json')
    if target.exists() and receipt_path.exists():
        receipt = json.loads(receipt_path.read_text())
        valid_format = not name.endswith(('.zip','.xlsx')) or target.read_bytes()[:2] == b'PK'
        if receipt.get('sha256') == hashlib.sha256(target.read_bytes()).hexdigest() and valid_format:
            return receipt
    record: dict[str, Any] = {'name': name, 'url': url, 'retrieved_utc': datetime.now(timezone.utc).isoformat()}
    partial = target.with_name(target.name + '.partial')
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'RNA-research-feasibility/1.0'})
        with urllib.request.urlopen(req, timeout=cfg['sources']['timeout_seconds']) as response:
            count = 0
            with partial.open('wb') as handle:
                while chunk := response.read(1024 * 1024):
                    count += len(chunk)
                    if count > cfg['sources']['maximum_file_bytes']:
                        raise ValueError('configured download bound exceeded')
                    handle.write(chunk)
            declared = response.headers.get('Content-Length')
            if count == 0 or (declared and count != int(declared)):
                raise ValueError('empty or incomplete HTTP response')
            record.update(effective_url=response.url, bytes=count, content_type=response.headers.get('Content-Type'))
        if name.endswith(('.zip', '.xlsx')) and partial.read_bytes()[:2] != b'PK':
            raise ValueError('expected ZIP-based file; received a different response format')
        if name.endswith('.gz') and partial.read_bytes()[:2] not in {b'PK', b'\x1f\x8b'}:
            raise ValueError('expected compressed archive magic')
        partial.replace(target)
        record.update(status='downloaded', sha256=hashlib.sha256(target.read_bytes()).hexdigest())
        LOG.info('Fetched %s bytes=%d', name, count)
    except Exception as exc:
        record.update(status='failed', error=f'{type(exc).__name__}: {exc}')
        LOG.warning('%s %s', name, record['error'])
    receipt_path.write_text(json.dumps(record, indent=2) + '\n')
    return record


def main() -> None:
    """Resolve the config, acquire independent sources and preserve run metadata."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    parser.add_argument('--media-only', action='store_true')
    parser.add_argument('--only', nargs='*')
    args = parser.parse_args()
    config_path = ROOT / args.config
    cfg = yaml.safe_load(config_path.read_text())
    set_seed(cfg['seed'])
    run = ROOT / cfg['paths']['results_dir']
    run.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=run / 'fetch.log')
    (run / 'resolved_config.yaml').write_text(yaml.safe_dump(cfg, sort_keys=False))
    requests = cfg['sources']['requests']
    if args.media_only:
        inventory = json.loads((run/'source_inventory.json').read_text())
        requests = {m['name']:m['cdn_url'] for media in inventory['media'].values() for m in media if m['name'].endswith(('.zip','.xlsx')) and 'cdn_url' in m}
    if args.only:
        requests = {name:url for name,url in requests.items() if name in args.only}
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(fetch_source, name, url, cfg) for name, url in requests.items()]
        records = [future.result() for future in futures]
    receipt_name='media_receipts.json' if args.media_only else ('retry_receipts.json' if args.only else 'source_receipts.json')
    (run / receipt_name).write_text(json.dumps({'command':sys.argv, 'config_sha256':hashlib.sha256(config_path.read_bytes()).hexdigest(), 'sources':records}, indent=2) + '\n')
    with (run / 'links_report.txt').open('a') as links:
        links.write('\n'.join(f"{r['status']} {r['name']} {r['url']}" for r in records) + '\n')
    LOG.info('Acquisition finished: %d/%d responses downloaded; formats and eligibility not yet validated', sum(r['status']=='downloaded' for r in records),len(records))


if __name__ == '__main__':
    main()

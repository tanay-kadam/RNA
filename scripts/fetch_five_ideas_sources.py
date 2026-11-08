"""Retrieve bounded primary inputs for the five-idea feasibility study."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any
import urllib.request

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, write_json

LOG = get_logger(__name__)


def fetch_one(name: str, urls: list[str], cfg: dict[str, Any]) -> dict[str, Any]:
    """Preserve failed attempts and accept only complete, bounded responses."""
    target = ROOT / cfg['paths']['raw_dir'] / name
    receipt = target.with_suffix(target.suffix + '.receipt.json')
    if target.exists() and receipt.exists():
        previous = json.loads(receipt.read_text(encoding='utf-8'))
        if previous.get('sha256') == digest(target):
            return previous
        raise ValueError(f'input changed: {target}')
    attempts = []
    target.parent.mkdir(parents=True, exist_ok=True)
    for url in urls:
        partial = target.with_suffix(target.suffix + '.partial')
        try:
            request = urllib.request.Request(url, headers={'User-Agent': 'ncRNA-KG-research/1.0'})
            with urllib.request.urlopen(request, timeout=cfg['sources']['timeout_seconds']) as response:
                total = 0
                with partial.open('wb') as handle:
                    while chunk := response.read(1024 * 1024):
                        total += len(chunk)
                        if total > cfg['sources']['maximum_file_bytes']:
                            raise ValueError('configured download limit exceeded')
                        handle.write(chunk)
                declared = response.headers.get('Content-Length')
                if total == 0 or (declared and total != int(declared)):
                    raise ValueError('empty or incomplete response')
                if name.endswith('.gz') and partial.read_bytes()[:2] not in {b'PK', b'\x1f\x8b'}:
                    raise ValueError('expected ZIP/gzip magic; response is not an archive')
                record = {'status': 'available', 'name': name, 'url': url,
                          'effective_url': response.url, 'bytes': total,
                          'retrieved_utc': datetime.now(timezone.utc).isoformat(), 'attempts': attempts}
            partial.replace(target)
            record['sha256'] = digest(target)
            write_json(receipt, record)
            LOG.info('Retrieved %s (%d bytes)', name, total)
            return record
        except Exception as exc:
            attempts.append({'url': url, 'error': f'{type(exc).__name__}: {exc}'})
            LOG.warning('%s: %s', name, attempts[-1]['error'])
    record = {'status': 'unavailable', 'name': name, 'attempts': attempts}
    write_json(receipt, record)
    return record


def main() -> None:
    """Fetch independent sources with an immutable input/config receipt."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/rna_five_ideas.yaml')
    args = parser.parse_args()
    path = ROOT / args.config
    cfg = yaml.safe_load(path.read_text(encoding='utf-8'))
    set_seed(cfg['seed'])
    run = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    run.mkdir(parents=True, exist_ok=True)
    setup_logging('INFO', log_file=run / 'fetch.log')
    requests = [(name, [f'{base}/{name}' for base in cfg['sources']['npinter_base_urls']])
                for name in cfg['sources']['npinter_files']]
    requests.extend([('copomus.xml', [cfg['sources']['mutation_xml']]),
                     ('rime_metadata.json', [cfg['sources']['rime_metadata']])])
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda item: fetch_one(*item, cfg), requests))
    write_json(run / 'source_receipts.json', {'config_sha256': digest(path),
               'command': sys.argv, 'sources': records})
    LOG.info('Available sources: %d/%d', sum(r['status'] == 'available' for r in records), len(records))


if __name__ == '__main__':
    main()

"""Audit whether public files support the proposed joint-observation tasks."""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from typing import Any

from bs4 import BeautifulSoup
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.fetch_followup_pilots import fetch_source
from scripts.prepare_followup_pilots import write_json
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)


def excerpts(text: str, phrases: list[str]) -> dict[str, list[str]]:
    """Record bounded evidence passages instead of inferring measurements from titles."""
    return {p: [text[max(0, m.start() - 150):m.end() + 950] for m in list(re.finditer(re.escape(p), text, re.I))[:4]] for p in phrases}


def main() -> None:
    """Check read metadata and actual source schemas without purchasing raw-signal space."""
    cfg = yaml.safe_load((ROOT / 'configs/rna_followup_data_audit_20261111.yaml').read_text())
    method_cfg = yaml.safe_load((ROOT / 'configs/rna_followup_pilots_20261111.yaml').read_text())
    set_seed(cfg['seed'])
    run = ROOT / cfg['results_dir'] / cfg['run_name']
    raw = ROOT / cfg['raw_dir']
    setup_logging('INFO', run / 'joint_data_audit.log')
    receipts = [fetch_source(name, url, raw, cfg) for name, url in cfg['sources'].items()]
    write_json(run / 'source_receipts_joint_audit.json', receipts)
    evidence: dict[str, Any] = {}
    for name, phrases in [('mirror_paper.html', ['Sanger sequencing', 'Read 1', 'barcode', 'reference sequences']),
                          ('cluster_paper.html', ['Deep amplicon', 'Mecp2', 'PRJNA1100948']),
                          ('modidec_paper_pmc.html', ['sufficient distance', 'doubly modified', 'five constructs']),
                          ('clustered_modification_paper_pmc.html', ['same base sequence', '33–37', 'three site-specifically'])]:
        if (raw / name).exists():
            text = BeautifulSoup((raw / name).read_text(), 'html.parser').get_text(' ', strip=True)
            evidence[name] = excerpts(text, phrases)
    mirror = pd.read_csv(raw / 'adar_runs.tsv', sep='\t')
    nucleotide_bytes = sum(int(n) for v in mirror.fastq_bytes.dropna().astype(str) for n in v.split(';') if n)
    example = pd.read_csv(raw / 'mirror_editing_example.csv')
    references = (raw / 'mirror_reference.fa').read_text().splitlines()
    reference_headers = [line[1:] for line in references if line.startswith('>')]
    table_schemas = {}
    for name in sorted(raw.glob('mirror_source*.xlsx')):
        book = pd.ExcelFile(name)
        table_schemas[name.name] = {}
        for sheet in book.sheet_names:
            frame = pd.read_excel(book, sheet_name=sheet, header=None).fillna('').astype(str)
            table_schemas[name.name][sheet] = {'rows': len(frame), 'columns': frame.shape[1], 'first_rows': frame.head(6).values.tolist()}
    cluster = pd.read_csv(raw / 'cluster_corrected_runs.tsv', sep='\t') if (raw / 'cluster_corrected_runs.tsv').exists() else pd.DataFrame()
    write_json(run / 'joint_data_evidence.json', {'passages': evidence, 'mirror_table_schemas': table_schemas,
                                                'mirror_reference_headers_first5': reference_headers[:5],
                                                'cluster_runs': cluster.fillna('').to_dict('records')})
    adar = {'status': 'data_blocked_in_bounded_audit', 'method_fitted': False,
            'mirror_run_count': len(mirror), 'mirror_fastq_bytes': nucleotide_bytes,
            'example_columns': list(example.columns), 'example_reference_count': int(example.ref.nunique()),
            'provided_example_reference_sequences': len(reference_headers),
            'guide_resolved_reference_targets_in_example': ['GAPDH'],
            'cluster_run_count': len(cluster), 'cluster_amplicon_target': 'Mecp2',
            'requirements': {'targets': method_cfg['adar']['minimum_targets'], 'series': method_cfg['adar']['minimum_series'], 'joint_outcomes': method_cfg['adar']['require_linked_reads']},
            'reason': 'Downloaded source tables provide site-level editing or assay summaries; the usable guide-resolved reference example covers one gene. Raw MIRROR reads and guide/barcode reconstruction could permit more, but six-target linked outcomes across the declared series were not reconstructed. No desired-only labels inferred from marginals.',
            'limitation': 'This is a bounded reconstruction/data-readiness result, not proof the public raw reads cannot support the task. No joint-outcome method was tested.'}
    nanopore = {'status': 'data_blocked_in_bounded_audit', 'method_fitted': False,
                'requirements': {'contexts': method_cfg['nanopore']['minimum_matched_contexts'], 'distance_max_nt': method_cfg['nanopore']['maximum_modification_distance'], 'states': method_cfg['nanopore']['required_states']},
                'eligible_matched_contexts_confirmed': 0,
                'sources_examined': ['RMaP PRJEB84053', 'ModiDeC PRJEB88778', 'clustered chemistry PRJNA1404165'],
                'reason': 'ModiDeC separates its modified oligos. The clustered-chemistry study uses three chemical variants of the same base sequence, not ten contexts with crossed unmodified/single/single/double states. RMaP inventories do not establish that required crossed design.',
                'limitation': 'No global claim that suitable data are unavailable. No raw-signal decoder was fitted; no mixtures of separately modified reads substituted for double-modified molecules.'}
    for task, summary in [('adar', adar), ('nanopore', nanopore)]:
        folder = run / task
        folder.mkdir(exist_ok=True)
        write_json(folder / 'summary.json', summary)
        LOG.info('%s: %s', task, summary['status'])


if __name__ == '__main__':
    main()

"""Audit source evidence and freeze disease publication partitions before training."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import sys
from urllib.parse import unquote

import networkx as nx
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.datasets.disease_ontology import load_disease_ontology
from src.datasets.evidence import iter_rnadisease, publication_ids, publication_split
from src.datasets.npinter import iter_npinter_rows
from src.graph.joint import read_string_aliases
from src.models.rna_pairing import normalize_sequence, reference_text
from src.utils import get_logger, set_seed, setup_logging
from src.utils.integrated_artifacts import digest, download_source, write_json

LOG = get_logger(__name__)


def alias_candidates(nodes: list[dict], mapping_paths: list[Path], gff: Path) -> dict[str, set[int]]:
    """Preserve ambiguous aliases; callers must require one compatible RNA identifier."""
    result: dict[str, set[int]] = defaultdict(set)
    identifiers = {row['node_id']: i for i, row in enumerate(nodes)}
    for i, row in enumerate(nodes):
        if row['node_kind'] == 'rna':
            for key in [row['node_id'], row['name']]:
                if key:
                    result[key.casefold()].add(i)
    for path in mapping_paths:
        if not path.exists():
            continue
        with path.open() as handle:
            for row in csv.reader(handle, delimiter='\t'):
                if len(row) >= 6 and row[3] == '9606' and row[2] in identifiers and row[5]:
                    result[row[5].casefold()].add(identifiers[row[2]])
    if gff.exists():
        for line in reference_text(gff).splitlines():
            if not line or line.startswith('#'):
                continue
            row = line.split('\t')
            if len(row) != 9:
                raise ValueError('malformed miRBase GFF')
            attrs = dict(part.split('=', 1) for part in row[8].split(';') if '=' in part)
            accession, name = attrs.get('ID', ''), unquote(attrs.get('Name', ''))
            if accession in identifiers and name:
                result[name.casefold()].add(identifiers[accession])
    return result


def match_rna(keys: list[str], rna_type: str, nodes: list[dict], aliases: dict[str, set[int]]) -> int | None:
    """Require one consistent same-type mapping across all supplied identifiers."""
    hits = set().union(*(aliases.get(key.casefold(), set()) for key in keys if key))
    if len(hits) != 1:
        return None
    node = next(iter(hits))
    if nodes[node]['node_type'] not in {rna_type, 'ncRNA'} and rna_type != 'ncRNA':
        return None
    return node


def prepare(cfg: dict, config_path: Path) -> dict:
    """Write immutable source assertions, mapped graph, split receipt and feasibility gate."""
    run = ROOT / cfg['paths']['results_dir'] / 'runs' / cfg['run_name']
    run.mkdir(parents=True, exist_ok=True)
    receipt = run / 'audit_complete.json'
    if receipt.exists():
        prior = json.loads(receipt.read_text())
        if prior['config_sha256'] != digest(config_path):
            raise RuntimeError('configuration drift; use a new run version')
        for name, expected in prior['artifact_sha256'].items():
            if digest(run / name) != expected:
                raise RuntimeError(f'audit artifact drift: {name}')
        return prior
    if (run / 'plan.json').exists():
        prior = json.loads((run / 'plan.json').read_text())
        if prior['config_sha256'] != digest(config_path):
            raise RuntimeError('incomplete audit configuration drift')
    setup_logging('INFO', log_file=run / 'prepare.log')
    coverage = json.loads((ROOT / cfg['paths']['original_coverage']).read_text())
    if coverage.get('rna_fm_used') is not True:
        raise RuntimeError('verified RNA-FM feature provenance required')
    plan = {'config_sha256': digest(config_path), 'resolved_config': cfg, 'status': 'preparing',
            'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in [Path(__file__), ROOT/'src/datasets/evidence.py']}}
    write_json(run / 'plan.json', plan)
    raw = ROOT / cfg['paths']['raw_dir']
    sources = {}
    for name, spec in cfg['sources'].items():
        sources[name] = download_source(spec['url'], raw / spec['filename'], cfg['execution']['source_timeout_seconds'], cfg['features']['min_disk_free_gb'])
        LOG.info('Retrieved %s: %s', name, sources[name]['sha256'])
    write_json(run / 'sources.json', sources)
    with (ROOT / cfg['paths']['original_nodes']).open() as handle:
        nodes = list(csv.DictReader(handle, delimiter='\t'))
    graph = dict(np.load(ROOT / cfg['paths']['original_graph']))
    covered = dict(np.load(ROOT / cfg['paths']['covered_inputs']))
    nrna = len(covered['rna_features'])
    covered_ids = set(map(int, covered['original_ids'][:nrna]))
    original_to_covered = {int(v): i for i, v in enumerate(covered['original_ids'])}
    aliases = alias_candidates(nodes, [ROOT / p for p in cfg['paths']['rnacentral_mappings']], raw / cfg['sources']['mirbase']['filename'])
    ontology = load_disease_ontology(raw / cfg['sources']['ontology']['filename'])
    associations: dict[tuple[int, str], set[str]] = defaultdict(set)
    counters = Counter()
    disease_names = {}
    with (run / 'disease_source_records.jsonl').open('w') as out:
        for record in iter_rnadisease(raw / cfg['sources']['rnadisease']['filename'], cfg['graph']['organism'], cfg['graph']['allowed_rna_types']):
            counters['eligible_source_rows'] += 1
            node = match_rna([record.subject], record.subject_type, nodes, aliases)
            disease = record.object if record.object in ontology.terms else ontology.match(record.object_name)
            mapped = record.to_dict()
            mapped.update(node=node, disease=disease, mapping_status='mapped' if node is not None and disease else 'unresolved_or_ambiguous')
            out.write(json.dumps(mapped) + '\n')
            if node is None or not disease:
                counters['unmapped_rows'] += 1
                continue
            disease_names[disease] = ontology.terms[disease].name
            associations[(node, disease)].update(record.publications)
            counters['mapped_source_rows'] += 1
            counters['mapped_type_' + nodes[node]['node_type']] += 1
    disease_ids = sorted(disease_names)
    disease_index = {key: i for i, key in enumerate(disease_ids)}
    primary = {(str(original_to_covered[a]), d): tuple(sorted(pubs)) for (a, d), pubs in associations.items() if a in covered_ids and pubs}
    split, split_counts = publication_split(primary, cfg['split']['fractions'], cfg['seed'])
    write_json(run / 'publication_split.json', split)
    primary_rows = []
    for (rna, disease), pubs in sorted(primary.items()):
        phases = {split[p] for p in pubs}
        if len(phases) != 1:
            raise AssertionError('cross-partition duplicate disease assertion')
        primary_rows.append({'rna': int(rna), 'disease': disease_index[disease], 'publications': pubs, 'split': next(iter(phases))})
    write_json(run / 'disease_assertions.json', primary_rows)
    write_json(run / 'diseases.json', [{'id': d, 'name': disease_names[d], 'parents': ontology.terms[d].parents} for d in disease_ids])
    all_terms = sorted(k for k, v in ontology.terms.items() if not v.is_obsolete)
    write_json(run / 'ontology_ancestry.json', {d: ontology.terms[d].parents for d in all_terms})
    write_json(run / 'rna_aliases.json', {k: sorted(v) for k,v in aliases.items()})
    phase_diseases = {phase: {r['disease'] for r in primary_rows if r['split'] == phase} for phase in ['train', 'validation', 'test']}
    shared = set.intersection(*phase_diseases.values())
    counts = Counter(r['split'] for r in primary_rows)
    requirements = cfg['split']
    passed = counts['train'] >= requirements['min_train'] and counts['validation'] >= requirements['min_validation'] and counts['test'] >= requirements['min_test'] and len(shared) >= requirements['min_shared_diseases']
    gate = {'passed': passed, 'counts': dict(counts), 'shared_diseases': len(shared), 'publication_groups': split_counts,
            'primary_rnas': len({r['rna'] for r in primary_rows}), 'primary_diseases': len({r['disease'] for r in primary_rows})}
    write_json(run / 'feasibility.json', gate)
    LOG.info('Disease feasibility %s', gate)
    protein_nodes = {r['node_id'] for r in nodes if r['node_kind'] == 'protein'}
    protein_alias = read_string_aliases(ROOT / cfg['paths']['string_info'], ROOT / cfg['paths']['string_aliases'], protein_nodes)
    id_index = {r['node_id']: i for i, r in enumerate(nodes)}
    valid_pairs = {kind: {tuple(sorted(map(int, p))) for p in graph[key]} for kind, key in [('rna_rna','rri'), ('rna_protein','rpi')]}
    witnesses: dict[tuple[int,int,str], set[str]] = defaultdict(set)
    with (run / 'interaction_source_records.jsonl').open('w') as out:
        for filename in cfg['graph']['npinter_files']:
            path = ROOT / cfg['paths']['npinter_dir'] / filename
            for row in iter_npinter_rows(path):
                if row.organism != cfg['graph']['organism']:
                    continue
                endpoints = [(row.mol_a_id, row.mol_a_name, row.mol_a_type), (row.mol_b_id, row.mol_b_name, row.mol_b_type)]
                resolved = []
                for accession, name, kind in endpoints:
                    if kind == 'protein':
                        hits = {protein_alias[k.casefold()] for k in [accession,name] if k.casefold() in protein_alias}
                        resolved.append(id_index[next(iter(hits))] if len(hits) == 1 else None)
                    else:
                        resolved.append(match_rna([accession,name], kind, nodes, aliases) if kind in cfg['graph']['allowed_rna_types'] else None)
                if None in resolved or resolved[0] == resolved[1]:
                    continue
                relation = 'rna_protein' if any(e[2] == 'protein' for e in endpoints) else 'rna_rna'
                pair = tuple(sorted(resolved))
                if pair not in valid_pairs[relation]:
                    continue
                pubs = publication_ids(row.pubmed)
                witnesses[(*pair, relation)].update(pubs)
                out.write(json.dumps({'subject':pair[0], 'object':pair[1], 'relation':relation, 'source':'npinter',
                    'source_row':filename + ':' + row.interaction_id, 'publications':pubs,
                    'evidence':row.methods, 'context':row.tissue_or_cell}) + '\n')
            LOG.info('Recovered source witnesses from %s', filename)
    witness_rows = [{'a': a, 'b': b, 'relation': kind, 'publications': sorted(pubs)} for (a,b,kind),pubs in sorted(witnesses.items())]
    write_json(run / 'interaction_assertions.json', witness_rows)
    # STRING physical links have no per-assertion publication witnesses in this bundle.
    observed = nx.Graph()
    observed.add_nodes_from(range(len(nodes)))
    for key in ['rri','rpi','ppi']:
        observed.add_edges_from(graph[key].tolist())
    before = sorted((len(c) for c in nx.connected_components(observed)), reverse=True)
    observed.add_nodes_from(range(len(nodes), len(nodes) + len(disease_ids)))
    observed.add_edges_from((a, len(nodes)+disease_index[d]) for a,d in associations)
    after = sorted((len(c) for c in nx.connected_components(observed)), reverse=True)
    write_json(run / 'integrated_graph.json', {'nodes': [dict(r, has_sequence=(i in covered_ids if r['node_kind']=='rna' else True)) for i,r in enumerate(nodes)],
        'disease_nodes': [{'id': d, 'name': disease_names[d]} for d in disease_ids],
        'disease_edges': [[a,len(nodes)+disease_index[d]] for a,d in sorted(associations)],
        'base_graph': cfg['paths']['original_graph']})
    resolved = json.loads((ROOT / cfg['paths']['resolved_sequences']).read_text())
    sequence_rows = []
    for old in covered['original_ids'][:nrna]:
        record = resolved[str(int(old))]
        sequence = normalize_sequence(record['sequence'])
        sequence_rows.append({'node':int(old), 'sequence':sequence, 'sequence_sha256':__import__('hashlib').sha256(sequence.encode()).hexdigest(), 'source':record['source']})
    write_json(run / 'sequences.json', sequence_rows)
    stats = {'source_mapping':dict(counters), 'feasibility':gate, 'base_nodes':len(nodes), 'base_edges':sum(len(graph[k]) for k in ['rri','rpi','ppi']),
        'disease_nodes':len(disease_ids), 'disease_edges':len(associations), 'base_components':len(before), 'base_largest':before[0],
        'integrated_components':len(after), 'integrated_largest':after[0],
        'interaction_pairs_with_publications':sum(bool(r['publications']) for r in witness_rows),
        'interaction_pairs_recovered':len(witness_rows), 'rna_sequence_covered':nrna,
        'rna_missing_sequence':sum(r['node_kind']=='rna' for r in nodes)-nrna,
        'long_rnas':sum(len(r['sequence'])>cfg['features']['window_length'] for r in sequence_rows),
        'note':'Observed source assertions; indirect paths do not establish RNA binding or causal disease mechanisms.'}
    artifacts = ['sources.json','publication_split.json','disease_assertions.json','diseases.json','ontology_ancestry.json',
        'interaction_assertions.json','integrated_graph.json','sequences.json','feasibility.json','rna_aliases.json',
        'disease_source_records.jsonl','interaction_source_records.jsonl']
    record = {'status':'audit_completed' if passed else 'blocked_disease_feasibility', 'config_sha256':digest(config_path),
        'statistics':stats, 'artifact_sha256':{name:digest(run/name) for name in artifacts}}
    write_json(receipt, record)
    write_json(run / 'summary.json', record)
    (run / 'links_report.txt').write_text('Integrated KG source audit.\nObserved and predicted links remain separate.\n' + json.dumps(stats,indent=2))
    return record


def main() -> None:
    """Run the config-defined source audit; failure leaves an explicit status."""
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    path = Path(args.config)
    cfg = yaml.safe_load(path.read_text())
    set_seed(cfg['seed'])
    try:
        result = prepare(cfg, path)
    except Exception as exc:
        run = ROOT/cfg['paths']['results_dir']/'runs'/cfg['run_name']
        write_json(run/'summary.json', {'status':'audit_failed','error':f'{type(exc).__name__}: {exc}'})
        LOG.exception('Integrated KG audit failed')
        raise
    print(json.dumps({'status':result['status'],'statistics':result['statistics']}))


if __name__ == '__main__':
    main()

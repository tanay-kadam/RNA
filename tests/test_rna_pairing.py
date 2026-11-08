from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import torch

from src.models.rna_pairing import (PairingPredictor, SeedEvidence, count_sites, dinucleotide_shuffle,
    mature_references, normalize_sequence, pairing_channels, reference_text, reverse_complement, unary_composition)
from src.models.protein_context import mean_adjacency


def test_official_html_wrappers_decode_to_fasta_and_gff(tmp_path: Path) -> None:
    p = tmp_path / "source"
    p.write_text('<p>&gt;hsa-x MIMAT1 Homo sapiens<br>ACGUACGU<br></p>')
    assert reference_text(p).startswith('>hsa-x MIMAT1')
    assert '\nACGUACGU\n' in reference_text(p)
    assert normalize_sequence('ac gt\n') == 'ACGU'
    with pytest.raises(ValueError): normalize_sequence('<html>')


def test_mature_accession_mapping_requires_real_gff_parent_relationship() -> None:
    fasta = '>hsa-x-5p MIMAT1 human\nACGUACGU\n>hsa-x-3p MIMAT2 human\nUGCAUGCA\n>mmu-y MIMAT3 mouse\nAAAAUUUU\n'
    gff = '##gff-version 3\nchr1\tmiRBase\tmiRNA\t1\t8\t.\t+\t.\tID=MIMAT1;Name=hsa-x-5p;Derives_from=MI1\nchr1\tmiRBase\tmiRNA\t10\t18\t.\t+\t.\tID=MIMAT2;Name=hsa-x-3p;Derives_from=MI1\n'
    mapping, report = mature_references(fasta, gff, 'hsa-')
    assert mapping['MI1'] == ['ACGUACGU', 'UGCAUGCA']
    assert mapping['MIMAT1'] == ['ACGUACGU'] and 'MI-guessed' not in mapping
    assert report['precursor_accessions'] == 1
    with pytest.raises(ValueError): mature_references('<error>', gff, 'hsa-')


def test_dinucleotide_shuffles_preserve_all_counts_and_endpoints() -> None:
    sequence = 'ACGUAACCUUGGACGUAGCUU'
    for seed in range(20):
        shuffled = dinucleotide_shuffle(sequence, seed)
        assert shuffled[0] == sequence[0] and shuffled[-1] == sequence[-1]
        assert Counter(sequence) == Counter(shuffled)
        assert Counter(zip(sequence, sequence[1:])) == Counter(zip(shuffled, shuffled[1:]))
    assert len({dinucleotide_shuffle(sequence, s) for s in range(20)}) > 1


def test_seed_scans_use_both_directions_and_find_beyond_prefix() -> None:
    bank = SeedEvidence(['ACGUACGU', 'UUUUCGUACGAGG'], [['ACGUACGU'], []], 4, 5, 17)
    value, controls = bank.features(np.array([[0, 1], [1, 0]]))
    np.testing.assert_array_equal(value[0], value[1])
    assert value[0, 0] == pytest.approx(np.log(2))
    assert value[0, 8] == pytest.approx(np.log(2))
    assert value[0, 2] > 0 and controls.shape == (5, 2, 12)
    assert count_sites('AAAAA', 'AAA') == 3
    assert reverse_complement('ACGUN') == 'NACGU'


def test_pairing_ablations_have_matched_shapes_and_independent_decoy() -> None:
    observed = np.ones((3, 12), dtype=np.float32) * 4
    decoys = np.stack([np.ones_like(observed) * k for k in range(5)])
    for c in ['unary', 'raw_seed', 'decoy_seed', 'excess_seed']:
        result = pairing_channels(observed, decoys, c)
        assert result.shape == (3, 48) and np.isfinite(result).all()
    np.testing.assert_array_equal(pairing_channels(observed, decoys, 'unary'), 0)
    assert pairing_channels(observed, decoys, 'decoy_seed')[0, 0] == 0
    assert pairing_channels(observed, decoys, 'excess_seed')[0, 0] == 4


def test_unary_composition_exposes_length_and_mapping_to_every_condition() -> None:
    x = unary_composition(['ACGUACGU', 'AAAAAAAA'], [['ACGUACGU'], []])
    assert x.shape == (2, 70)
    np.testing.assert_array_equal(x[:, 5], [1, 0])
    assert x[0, 6:].sum() == pytest.approx(1.)


def test_gated_pairing_predictor_is_symmetric_and_has_finite_gradients() -> None:
    model = PairingPredictor(8, 8, 1, 0.)
    z = model.encode(torch.randn(4, 8), mean_adjacency(np.array([[0, 1], [1, 2]]), 4, torch.device('cpu')))
    pairs = torch.tensor([[0, 2], [1, 3]])
    evidence = torch.randn(2, 48);flags = torch.tensor([1., 0., 0., 1.])
    scores = model.score(z, pairs, evidence, flags)
    torch.testing.assert_close(scores, model.score(z, pairs.flip(1), evidence, flags))
    torch.nn.functional.binary_cross_entropy_with_logits(scores, torch.tensor([1., 0.])).backward()
    assert all(p.grad is None or torch.isfinite(p.grad).all() for p in model.parameters())


def test_primary_filter_keeps_original_negative_alignment() -> None:
    from scripts.develop_rna_pairing import filter_primary_pairs
    p = {}
    for phase in ['train', 'val', 'test']:
        p[phase+'_pairs'] = np.array([[0, 1], [2, 3], [0, 4], [2, 5]])
        p[phase+'_labels'] = np.array([1., 1., 0., 0.])
    result = filter_primary_pairs(p, {(0, 1)})
    np.testing.assert_array_equal(result['val_pairs'], [[0, 1], [0, 4]])
    np.testing.assert_array_equal(result['val_labels'], [1., 0.])


def test_development_selection_precedes_test_and_replays_selected_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import importlib.util
    import json
    import scripts.develop_rna_pairing as runner
    import scripts.run_protein_context_transfer as shared
    from src.graph.protein_context import build_transfer_protocol
    spec = importlib.util.spec_from_file_location('pair_fixture', Path(__file__).with_name('test_protein_context_transfer.py'))
    fixture = importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
    monkeypatch.setattr(runner, 'ROOT', tmp_path);monkeypatch.setattr(shared, 'ROOT', tmp_path)
    data = fixture.fixture_data();groups = np.array([f'g{i//2}' for i in range(60)])
    protocol, _ = build_transfer_protocol(data, groups, fixture.experimental_config(), 'cold_sequence', 17)
    protocol = runner.filter_primary_pairs(protocol, {tuple(map(int, row)) for row in data['rri']})
    cfg = {'run_name': 'tiny_pair', 'paths': {'results_dir': 'results'}, 'seed': 17, 'design_file': 'tiny',
        'features': {'prefix_length': 4, 'decoys': 3},
        'experiments': {'conditions': ['unary', 'raw_seed', 'decoy_seed', 'excess_seed'], 'hidden_grid': [8], 'dropout_grid': [0.],
                       'init_seeds': [11, 23], 'min_validation_gain': .01},
        'training': {'device': 'cpu', 'layers': 1, 'lr': .001, 'epochs': 2, 'min_epochs': 1, 'patience': 1, 'train_pairs_per_epoch': 16, 'score_batch_size': 8}}
    config = tmp_path/'config.json';config.write_text(json.dumps(cfg))
    suite = runner.suite_path(cfg);suite.mkdir(parents=True)
    np.savez_compressed(suite/'protocol.npz', **protocol)
    flags = np.array([i % 3 == 0 for i in range(60)], dtype=np.float32)
    np.savez_compressed(suite/'inputs.npz', x=np.random.default_rng(0).normal(size=(60, 10)).astype(np.float32), mature_flags=flags)
    sequences = ['ACGUACGU' if f else 'UUUUCGUACGAGG' for f in flags]
    arms = [['ACGUACGU'] if f else [] for f in flags]
    runner.write_json(suite/'sequence_bank.json', {'sequences': sequences, 'arms': arms})
    bank = SeedEvidence(sequences, arms, 4, 3, 34)
    features = {}
    for phase in ['train', 'val']:
        features[phase+'_observed'], features[phase+'_decoys'] = bank.features(protocol[phase+'_pairs'])
    np.savez_compressed(suite/'development_features.npz', **features)
    plan = {'config_path': 'config.json', 'config_sha256': runner.digest(config), 'code_sha256': {}, 'files_sha256': {}, 'jobs': []}
    runner.write_json(suite/'plan.json', plan)
    for condition in cfg['experiments']['conditions']:
        for seed in cfg['experiments']['init_seeds']:
            r = runner.train(cfg, condition, 8, 0., seed, False)
            assert r['status'] == 'trained' and not r['test_evaluated']
            plan['jobs'].append({'condition': condition, 'hidden': 8, 'dropout': 0., 'seed': seed})
    runner.write_json(suite/'plan.json', plan)
    assert not (suite/'test_features.npz').exists()
    selected = runner.select(cfg)
    assert selected['status'] == 'locked' and selected['test_features_constructed'] is False
    with pytest.raises(RuntimeError, match='selection is locked'):
        runner.train(cfg, 'unary', 8, 0., 11, False)
    if not selected['proceed_to_test']:
        with pytest.raises(ValueError): runner.evaluate(cfg)
        # This synthetic fixture forces the analysis path; real study gates remain immutable.
        selected['proceed_to_test'] = True;runner.write_json(suite/'selection.json', selected)
    sha = runner.digest(suite/'selection.json')
    result = runner.evaluate(cfg)
    assert result['selected_checkpoints'] == 8 and result['checkpoint_replays'] == 8
    assert result['selection_sha256'] == sha and runner.digest(suite/'selection.json') == sha

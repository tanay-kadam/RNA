from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest


def test_tree_pair_inputs_are_symmetric() -> None:
    from scripts.rna_pairing_families import classifier_inputs
    x = np.array([[1., 2.], [3., 4.]])
    pairs = np.array([[0, 1], [1, 0]])
    evidence = np.ones((2, 48))
    value = classifier_inputs(x, pairs, evidence)
    np.testing.assert_array_equal(value[0], value[1])
    assert value.shape == (2, 52)


def test_family_search_locks_before_test_and_replays_both_estimators(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import scripts.develop_rna_pairing as runner
    import scripts.rna_pairing_families as families
    import scripts.run_protein_context_transfer as shared
    from src.graph.protein_context import build_transfer_protocol
    from src.models.rna_pairing import SeedEvidence

    spec = importlib.util.spec_from_file_location('family_fixture', Path(__file__).with_name('test_protein_context_transfer.py'))
    fixture = importlib.util.module_from_spec(spec);spec.loader.exec_module(fixture)
    for module in [runner, families, shared]: monkeypatch.setattr(module, 'ROOT', tmp_path)
    data = fixture.fixture_data();groups = np.array([f'g{i//2}' for i in range(60)])
    protocol, _ = build_transfer_protocol(data, groups, fixture.experimental_config(), 'cold_sequence', 17)
    protocol = runner.filter_primary_pairs(protocol, {tuple(map(int, row)) for row in data['rri']})
    cfg = {'run_name': 'tiny_family', 'source_suite': 'source', 'paths': {'results_dir': 'results'}, 'seed': 17, 'design_file': 'tiny',
        'features': {'prefix_length': 4, 'decoys': 3},
        'experiments': {'conditions': ['unary', 'raw_seed', 'decoy_seed', 'excess_seed'], 'hidden_grid': [8], 'dropout_grid': [0.],
                       'init_seeds': [11, 23], 'min_validation_gain': .01},
        'training': {'device': 'cpu', 'layers': 1, 'lr': .001, 'epochs': 2, 'min_epochs': 1, 'patience': 1, 'train_pairs_per_epoch': 16, 'score_batch_size': 8}}
    config = tmp_path/'config.json';config.write_text(json.dumps(cfg))
    source = tmp_path/'source';source.mkdir()
    np.savez_compressed(source/'inputs.npz', sequence_groups=groups)
    docs = tmp_path/'docs';docs.mkdir()
    for name in ['rna_pairing_family_selection.md', 'rna_pairing_analysis_plan.md']: (docs/name).write_text('synthetic test plan')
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
            assert runner.train(cfg, condition, 8, 0., seed, False)['status'] == 'trained'
            assert families.tree_train(cfg, condition, seed)['status'] == 'trained'
    assert not (suite/'test_features.npz').exists()
    selected = families.select_families(cfg)
    assert selected['test_features_constructed'] is False
    assert len(selected['search']) == 8
    with pytest.raises(RuntimeError, match='selection is locked'): families.tree_train(cfg, 'unary', 11)
    with pytest.raises(RuntimeError, match='selection is locked'): runner.train(cfg, 'unary', 8, 0., 11, False)
    if not selected['proceed_to_test']:
        with pytest.raises(ValueError): families.evaluate_families(cfg)
    # Synthetic path coverage exercises both serialized families, independent of its noisy AP.
    for choice in selected['selected']:
        family = 'hist' if choice['condition'] in {'unary', 'decoy_seed'} else 'neural'
        choice.update(next(c for c in selected['search'] if c['condition'] == choice['condition'] and c['family'] == family))
    selected['proceed_to_test'] = True
    runner.write_json(suite/'family_selection.json', selected)
    sha = runner.digest(suite/'family_selection.json')
    result = families.evaluate_families(cfg)
    assert result['selected_checkpoints'] == 8 and result['checkpoint_replays'] == 8
    assert result['development_fits'] == 16
    assert {r['family'] for r in result['per_seed']} == {'neural', 'hist'}
    assert len(result['bootstrap_intervals']) == 2
    assert result['selection_sha256'] == sha and runner.digest(suite/'family_selection.json') == sha
    (docs/'rna_pairing_analysis_plan.md').write_text('changed')
    with pytest.raises(ValueError, match='locked analysis plan changed'): families.evaluate_families(cfg)

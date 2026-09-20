"""Tests for the no-sequence / model-unavailable paths of the encoders.

These avoid loading the large RNA-FM / BioBERT models by forcing the failure
path, so they run fast and offline.  A missing or un-embeddable sequence must
produce a zero feature row (never a per-id hash vector): a unique fingerprint
per no-sequence node would be a trivially separable shortcut for a downstream
GNN. See ``src.models.hetero_gnn.SequenceFeatureBlock`` for how those zero
rows are actually filled in (a learned per-subtype embedding), which is out
of scope for this encoder.
"""
from __future__ import annotations

import numpy as np
import torch

from src.models.rna_encoder import RNAFMEncoder
from src.models.relation_encoder import TextEncoder


def test_rnafm_missing_sequence_gives_zero_vector(tmp_path):
    enc = RNAFMEncoder(cache_dir=tmp_path / "c", embed_dim=640)
    feats = enc.encode(["a", "b"], [None, None])
    assert feats.shape == (2, 640)
    assert np.allclose(feats, 0.0)
    assert enc.encoded_mask is not None
    assert not enc.encoded_mask.any()


def test_rnafm_zero_vector_when_model_unavailable(tmp_path):
    enc = RNAFMEncoder(cache_dir=tmp_path / "c", embed_dim=640)
    enc._load_failed = True  # noqa: SLF001 - force the no-model path even with a sequence
    feats = enc.encode(["x"], ["ACGUACGU"])
    assert feats.shape == (1, 640)
    assert np.allclose(feats, 0.0)
    assert not enc.encoded_mask[0]


def test_missing_sequence_is_not_cached_over_a_later_sequence(tmp_path):
    """A zero row written while a sequence was missing must not become sticky.

    Regression guard: the cache was once keyed on the node id alone, so a node
    encoded before its sequence was available kept its (then hash-based, now
    zero) vector forever.
    """
    cache = tmp_path / "c"
    cold = RNAFMEncoder(cache_dir=cache, embed_dim=640)
    cold._load_failed = True  # noqa: SLF001
    no_seq = cold.encode(["n1"], [None])

    warm = RNAFMEncoder(cache_dir=cache, embed_dim=640)
    warm._load_failed = True  # noqa: SLF001 - still no model, but now a sequence
    with_seq = warm.encode(["n1"], ["ACGUACGUAC"])

    # Without a real model both are zero rows, but the cache must not have
    # served the no-sequence entry for a node that now has a sequence.
    assert not warm.cache.has(cold._cache_key("n1", "ACGUACGUAC"))  # noqa: SLF001
    assert cold._cache_key("n1", None) != warm._cache_key("n1", "ACGUACGUAC")  # noqa: SLF001
    assert np.allclose(no_seq, 0.0)
    assert np.allclose(with_seq, 0.0)
    assert not cold.encoded_mask[0]
    assert not warm.encoded_mask[0]


def test_encoded_mask_marks_only_genuine_embeddings(tmp_path):
    enc = RNAFMEncoder(cache_dir=tmp_path / "c", embed_dim=640)
    enc._load_failed = True  # noqa: SLF001
    enc.encode(["a", "b"], [None, "ACGU"])
    # Model never loaded, so nothing is a genuine RNA-FM vector.
    assert enc.encoded_mask is not None
    assert enc.encoded_mask.sum() == 0


class _FakeBatchConverter:
    """Mimics ``alphabet.get_batch_converter()`` closely enough for _embed_batch."""

    def __call__(self, data):
        lengths = [len(s) for _, s in data]
        max_len = max(lengths) if lengths else 0
        tokens = torch.zeros(len(data), max_len + 2, dtype=torch.long)
        return None, None, tokens


class _FakeRNAFMModel:
    def __call__(self, tokens, repr_layers):
        b, l = tokens.shape
        return {"representations": {repr_layers[0]: torch.ones(b, l, 640)}}


def test_embed_batch_empty_after_cleaning_stays_zero_and_unencoded(tmp_path):
    """A sequence made only of characters outside the RNA-FM alphabet cleans to
    empty; it must fall back to a zero row, not skip cleaning and be embedded.
    """
    enc = RNAFMEncoder(cache_dir=tmp_path / "c", embed_dim=640)
    enc._model = _FakeRNAFMModel()
    enc._alphabet = object()
    enc._batch_converter = _FakeBatchConverter()
    enc._torch = torch
    enc._dev = "cpu"

    feats = enc.encode(["a", "b"], ["ACGU", "XXXX"])  # "X" is outside the alphabet

    assert feats.shape == (2, 640)
    assert enc.encoded_mask[0] and not np.allclose(feats[0], 0.0)
    assert not enc.encoded_mask[1] and np.allclose(feats[1], 0.0)
    assert not enc.cache.has(enc._cache_key("b", "XXXX"))  # noqa: SLF001


def test_text_encoder_fallback(tmp_path):
    enc = TextEncoder(cache_dir=tmp_path / "t", embed_dim=768)
    enc._load_failed = True  # noqa: SLF001
    vecs = enc.encode(["a regulatory effect", "a physical binding"])
    assert vecs.shape == (2, 768)
    assert not np.allclose(vecs[0], vecs[1])
    # determinism
    enc2 = TextEncoder(cache_dir=tmp_path / "t2", embed_dim=768)
    enc2._load_failed = True  # noqa: SLF001
    vecs2 = enc2.encode(["a regulatory effect", "a physical binding"])
    assert np.allclose(vecs, vecs2)

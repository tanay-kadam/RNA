"""Tests for the deterministic fallback paths of the encoders.

These avoid loading the large RNA-FM / BioBERT models by forcing the fallback,
so they run fast and offline.
"""
from __future__ import annotations

import numpy as np

from src.models.rna_encoder import RNAFMEncoder
from src.models.relation_encoder import TextEncoder


def test_rnafm_fallback_no_sequences(tmp_path):
    enc = RNAFMEncoder(cache_dir=tmp_path / "c", embed_dim=640)
    feats = enc.encode(["a", "b"], [None, None])
    assert feats.shape == (2, 640)
    # deterministic across encoders
    enc2 = RNAFMEncoder(cache_dir=tmp_path / "c2", embed_dim=640)
    feats2 = enc2.encode(["a", "b"], [None, None])
    assert np.allclose(feats, feats2)
    # distinct ids give distinct vectors
    assert not np.allclose(feats[0], feats[1])


def test_rnafm_fallback_when_model_unavailable(tmp_path):
    enc = RNAFMEncoder(cache_dir=tmp_path / "c", embed_dim=640)
    enc._load_failed = True  # noqa: SLF001 - force fallback even with a sequence
    feats = enc.encode(["x"], ["ACGUACGU"])
    assert feats.shape == (1, 640)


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

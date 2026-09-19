"""RNA-FM sequence encoder with caching and a deterministic fallback.

Produces a fixed-size embedding per RNA by mean-pooling RNA-FM's final-layer
token representations.  Sequences longer than ``max_len`` are truncated (RNA-FM
positional limit).  When a sequence is missing or the model cannot be loaded, a
deterministic per-id fallback vector is returned so every node gets features.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np

from ..utils.cache import DiskCache
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)

_EMBED_DIM = 640  # rna_fm_t12 representation width


def _fallback_vector(identifier: str, dim: int) -> np.ndarray:
    """Stable pseudo-random unit-scaled vector derived from the id."""
    seed = int(hashlib.sha1(identifier.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    return rng.standard_normal(dim).astype(np.float32) * 0.01


class RNAFMEncoder:
    def __init__(
        self,
        layer: int = 12,
        max_len: int = 1024,
        batch_size: int = 8,
        device: str = "auto",
        cache_dir: Optional[Path | str] = None,
        embed_dim: int = _EMBED_DIM,
        checkpoint: Optional[Path | str] = None,
    ) -> None:
        self.layer = layer
        self.max_len = max_len
        self.batch_size = batch_size
        self.device = device
        self.embed_dim = embed_dim
        self.checkpoint = Path(checkpoint) if checkpoint else None
        self.cache = DiskCache(cache_dir) if cache_dir else None
        self._model = None
        self._alphabet = None
        self._batch_converter = None
        self._torch = None
        self._load_failed = False

    def _cache_key(self, identifier: str) -> str:
        return f"rnafm::L{self.layer}::M{self.max_len}::{identifier}"

    def _resolve_checkpoint(self) -> Optional[Path]:
        """Prefer an explicit local checkpoint; CUHK hub URL often returns 403."""
        candidates: List[Path] = []
        if self.checkpoint is not None:
            candidates.append(self.checkpoint)
        # Default repo location used by scripts/download helpers / HF mirror.
        candidates.append(Path(__file__).resolve().parents[2] / "data" / "models" / "RNA-FM_pretrained.pth")
        for path in candidates:
            if path.exists() and path.stat().st_size > 0:
                return path
        return None

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if self._load_failed:
            return False
        try:
            import argparse

            import fm
            import torch

            # RNA-FM checkpoints pickle an argparse.Namespace; torch>=2.6 defaults
            # weights_only=True and rejects it. Allowlist that type for this load.
            try:
                torch.serialization.add_safe_globals([argparse.Namespace])
            except Exception:  # noqa: BLE001
                pass

            self._torch = torch
            ckpt = self._resolve_checkpoint()
            if ckpt is not None:
                LOG.info("Loading RNA-FM from local checkpoint %s", ckpt)
                model, alphabet = fm.pretrained.rna_fm_t12(str(ckpt))
            else:
                LOG.info(
                    "No local RNA-FM checkpoint; trying hub download "
                    "(often 403 — place RNA-FM_pretrained.pth under data/models/)"
                )
                model, alphabet = fm.pretrained.rna_fm_t12()
            if self.device == "auto":
                dev = "cuda" if torch.cuda.is_available() else "cpu"
            else:
                dev = self.device
            model = model.to(dev).eval()
            self._model = model
            self._alphabet = alphabet
            self._batch_converter = alphabet.get_batch_converter()
            self._dev = dev
            LOG.info("Loaded RNA-FM (rna_fm_t12) on %s", dev)
            return True
        except Exception as exc:  # noqa: BLE001 - any failure -> fallback path
            LOG.warning("RNA-FM unavailable (%s); using deterministic fallback", exc)
            self._load_failed = True
            return False

    def _embed_batch(self, ids: Sequence[str], seqs: Sequence[str]) -> np.ndarray:
        torch = self._torch
        # Keep room for <cls> and <eos>; RNA-FM positional emb is 1024 slots.
        max_content = min(self.max_len, 1022)
        data = []
        for i, s in zip(ids, seqs):
            s = (s or "").upper().replace("T", "U")
            s = "".join(ch for ch in s if ch in "ACGURYKMWSBDHVN-")
            data.append((i, s[:max_content]))
        _, _, tokens = self._batch_converter(data)
        tokens = tokens.to(self._dev)
        with torch.no_grad():
            out = self._model(tokens, repr_layers=[self.layer])
        reps = out["representations"][self.layer]  # (B, L, D)
        vectors = np.empty((len(data), self.embed_dim), dtype=np.float32)
        for i, (_, seq) in enumerate(data):
            # Exclude BOS (pos 0) and EOS (pos len+1); average real tokens.
            length = len(seq)
            if length == 0:
                vectors[i] = _fallback_vector(ids[i], self.embed_dim)
                continue
            token_reps = reps[i, 1 : length + 1]
            vectors[i] = token_reps.mean(dim=0).cpu().numpy().astype(np.float32)
        return vectors

    def encode(
        self, ids: Sequence[str], sequences: Sequence[Optional[str]]
    ) -> np.ndarray:
        """Return an (N, embed_dim) matrix aligned to ``ids``."""
        n = len(ids)
        out = np.zeros((n, self.embed_dim), dtype=np.float32)

        pending_idx: List[int] = []
        pending_ids: List[str] = []
        pending_seqs: List[str] = []

        for i, (identifier, seq) in enumerate(zip(ids, sequences)):
            if self.cache is not None and self.cache.has(self._cache_key(identifier)):
                out[i] = self.cache.get(self._cache_key(identifier))
                continue
            if not seq:
                out[i] = _fallback_vector(identifier, self.embed_dim)
                if self.cache is not None:
                    self.cache.put(self._cache_key(identifier), out[i])
                continue
            pending_idx.append(i)
            pending_ids.append(identifier)
            pending_seqs.append(seq)

        if pending_ids and self._ensure_model():
            for start in range(0, len(pending_ids), self.batch_size):
                sl = slice(start, start + self.batch_size)
                vecs = self._embed_batch(pending_ids[sl], pending_seqs[sl])
                for j, vec in zip(pending_idx[sl], vecs):
                    out[j] = vec
                    if self.cache is not None:
                        self.cache.put(self._cache_key(ids[j]), vec)
                LOG.info("RNA-FM encoded %d/%d", min(start + self.batch_size,
                         len(pending_ids)), len(pending_ids))
        else:
            for j in pending_idx:
                out[j] = _fallback_vector(ids[j], self.embed_dim)
                if self.cache is not None:
                    self.cache.put(self._cache_key(ids[j]), out[j])

        return out

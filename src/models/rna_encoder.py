"""RNA-FM sequence encoder with caching.

Produces a fixed-size embedding per RNA by mean-pooling RNA-FM's final-layer
token representations.  Sequences longer than ``max_len`` are truncated (RNA-FM
positional limit).  When a sequence is missing, cannot be embedded (e.g. it
reduces to an empty string after cleaning), or the model cannot be loaded, the
feature row is left as zeros and ``encoded_mask`` is ``False`` at that index --
a per-id hash fallback would give every no-sequence node a distinct, trivially
separable fingerprint (see the ``has_sequence`` + learned per-subtype fallback
embedding in ``src.models.hetero_gnn`` for how those rows are actually filled).
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

import numpy as np

from ..utils.cache import DiskCache
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)

_EMBED_DIM = 640  # rna_fm_t12 representation width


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
        self.encoded_mask: Optional[np.ndarray] = None

    def _cache_key(self, identifier: str, sequence: Optional[str] = None) -> str:
        # The sequence digest is part of the key on purpose: keying on the id
        # alone lets a vector cached while the sequence was still unavailable be
        # served forever after the sequence is added.
        digest = (
            hashlib.sha1(sequence.encode("utf-8")).hexdigest()[:16]
            if sequence
            else "noseq"
        )
        return f"rnafm::L{self.layer}::M{self.max_len}::{digest}::{identifier}"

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
        except Exception as exc:  # noqa: BLE001 - any failure -> zero-row fallback
            LOG.warning("RNA-FM unavailable (%s); affected rows will be zero", exc)
            self._load_failed = True
            return False

    def _embed_batch(
        self, ids: Sequence[str], seqs: Sequence[str]
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Return (vectors, encoded_mask) for one batch.

        ``encoded_mask[i]`` is ``False`` when the sequence reduces to empty
        after cleaning (no valid RNA-FM tokens); that row stays zeros.
        """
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
        vectors = np.zeros((len(data), self.embed_dim), dtype=np.float32)
        encoded = np.zeros(len(data), dtype=bool)
        for i, (_, seq) in enumerate(data):
            # Exclude BOS (pos 0) and EOS (pos len+1); average real tokens.
            length = len(seq)
            if length == 0:
                continue
            token_reps = reps[i, 1 : length + 1]
            vectors[i] = token_reps.mean(dim=0).cpu().numpy().astype(np.float32)
            encoded[i] = True
        return vectors, encoded

    def encode(
        self, ids: Sequence[str], sequences: Sequence[Optional[str]]
    ) -> np.ndarray:
        """Return an (N, embed_dim) matrix aligned to ``ids``."""
        n = len(ids)
        out = np.zeros((n, self.embed_dim), dtype=np.float32)
        # Per-node provenance: True only where the vector is a genuine RNA-FM
        # forward pass, so callers can report encoded counts rather than the
        # weaker "a sequence was resolved" count.
        encoded = np.zeros(n, dtype=bool)

        pending_idx: List[int] = []
        pending_ids: List[str] = []
        pending_seqs: List[str] = []

        for i, (identifier, seq) in enumerate(zip(ids, sequences)):
            key = self._cache_key(identifier, seq)
            if seq and self.cache is not None and self.cache.has(key):
                out[i] = self.cache.get(key)
                encoded[i] = True
                continue
            if not seq:
                # No resolved sequence: leave the zero row, encoded_mask False.
                continue
            pending_idx.append(i)
            pending_ids.append(identifier)
            pending_seqs.append(seq)

        if pending_ids and self._ensure_model():
            for start in range(0, len(pending_ids), self.batch_size):
                sl = slice(start, start + self.batch_size)
                vecs, batch_encoded = self._embed_batch(pending_ids[sl], pending_seqs[sl])
                for j, seq, vec, was_encoded in zip(
                    pending_idx[sl], pending_seqs[sl], vecs, batch_encoded
                ):
                    if not was_encoded:
                        continue  # cleaned sequence was empty; zero row stays
                    out[j] = vec
                    encoded[j] = True
                    if self.cache is not None:
                        # Only genuine embeddings are cached; caching a zero
                        # row would make it sticky across runs.
                        self.cache.put(self._cache_key(ids[j], seq), vec)
                LOG.info("RNA-FM encoded %d/%d", min(start + self.batch_size,
                         len(pending_ids)), len(pending_ids))
        # else: model unavailable -- pending rows stay zero, encoded_mask False.

        self.encoded_mask = encoded
        return out

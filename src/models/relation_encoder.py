"""Text encoder for relation (link-type) descriptions.

Embeds each relation's curated description with a local BioBERT-style model
(mean-pooled token states).  Falls back to a deterministic per-text vector when
the model cannot be loaded offline, so relation embeddings are always available.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from typing import List, Optional, Sequence

import numpy as np

from ..utils.cache import DiskCache
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)

_DEFAULT_DIM = 768  # BERT-base hidden size


def _fallback_vector(text: str, dim: int) -> np.ndarray:
    seed = int(hashlib.sha1(text.encode("utf-8")).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    return rng.standard_normal(dim).astype(np.float32) * 0.01


class TextEncoder:
    def __init__(
        self,
        model_name: str = "microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract",
        max_tokens: int = 64,
        device: str = "auto",
        cache_dir: Optional[Path | str] = None,
        embed_dim: int = _DEFAULT_DIM,
    ) -> None:
        self.model_name = model_name
        self.max_tokens = max_tokens
        self.device = device
        self.embed_dim = embed_dim
        self.cache = DiskCache(cache_dir) if cache_dir else None
        self._model = None
        self._tokenizer = None
        self._torch = None
        self._load_failed = False

    def _cache_key(self, text: str) -> str:
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
        return f"text::{self.model_name}::{digest}"

    def _ensure_model(self) -> bool:
        if self._model is not None:
            return True
        if self._load_failed:
            return False
        try:
            import torch
            from transformers import AutoModel, AutoTokenizer

            self._torch = torch
            self._tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            model = AutoModel.from_pretrained(self.model_name)
            dev = ("cuda" if torch.cuda.is_available() else "cpu") \
                if self.device == "auto" else self.device
            self._model = model.to(dev).eval()
            self._dev = dev
            self.embed_dim = int(model.config.hidden_size)
            LOG.info("Loaded text encoder %s on %s", self.model_name, dev)
            return True
        except Exception as exc:  # noqa: BLE001 - any failure -> fallback path
            LOG.warning("Text encoder unavailable (%s); using fallback", exc)
            self._load_failed = True
            return False

    def _embed_batch(self, texts: Sequence[str]) -> np.ndarray:
        torch = self._torch
        enc = self._tokenizer(
            list(texts),
            padding=True,
            truncation=True,
            max_length=self.max_tokens,
            return_tensors="pt",
        ).to(self._dev)
        with torch.no_grad():
            out = self._model(**enc)
        hidden = out.last_hidden_state  # (B, T, H)
        mask = enc["attention_mask"].unsqueeze(-1).type_as(hidden)
        summed = (hidden * mask).sum(dim=1)
        counts = mask.sum(dim=1).clamp(min=1e-9)
        pooled = (summed / counts).cpu().numpy().astype(np.float32)
        return pooled

    def encode(
        self, texts: Sequence[str], ids: Optional[Sequence[str]] = None
    ) -> np.ndarray:
        """Return an (N, embed_dim) matrix aligned to ``texts``."""
        n = len(texts)
        cached: List[Optional[np.ndarray]] = [None] * n
        pending_idx: List[int] = []
        for i, text in enumerate(texts):
            if self.cache is not None and self.cache.has(self._cache_key(text)):
                cached[i] = self.cache.get(self._cache_key(text))
            else:
                pending_idx.append(i)

        if pending_idx and self._ensure_model():
            pend_texts = [texts[i] for i in pending_idx]
            vecs = self._embed_batch(pend_texts)
            for k, i in enumerate(pending_idx):
                cached[i] = vecs[k]
                if self.cache is not None:
                    self.cache.put(self._cache_key(texts[i]), vecs[k])
        else:
            for i in pending_idx:
                cached[i] = _fallback_vector(texts[i], self.embed_dim)
                if self.cache is not None:
                    self.cache.put(self._cache_key(texts[i]), cached[i])

        return np.vstack([c for c in cached]).astype(np.float32)

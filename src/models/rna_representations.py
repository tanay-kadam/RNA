"""Frozen encoder adapters and overlap-corrected full-sequence representations."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

import numpy as np
import torch


def sequence_windows(length: int, window: int, stride: int, treatment: str) -> list[tuple[int, int]]:
    """Cover every nucleotide without shifting the terminal window past the sequence."""
    if length < 1 or window < 1 or not 0 < stride <= window:
        raise ValueError('invalid sequence/window/stride')
    if treatment == 'prefix':
        return [(0, min(length, window))]
    if treatment != 'windows':
        raise ValueError(treatment)
    if length <= window:
        return [(0, length)]
    starts = list(range(0, length - window + 1, stride))
    if starts[-1] != length - window:
        starts.append(length - window)
    return [(start, start + window) for start in starts]


def pool_sequence(sequence: str, windows: list[tuple[int, int]], forward: Callable[[str], np.ndarray]) -> np.ndarray:
    """Give each covered nucleotide one unit mass, split over its contextual copies."""
    multiplicity = np.zeros(len(sequence), dtype=np.int32)
    for start, end in windows:
        multiplicity[start:end] += 1
    total = None
    for start, end in windows:
        values = np.asarray(forward(sequence[start:end]), dtype=np.float32)
        if values.ndim != 2 or len(values) != end - start or not np.isfinite(values).all():
            raise ValueError('encoder returned invalid nucleotide representations')
        weights = 1.0 / multiplicity[start:end]
        subtotal = (values * weights[:, None]).sum(0, dtype=np.float64)
        total = subtotal if total is None else total + subtotal
    if total is None:
        raise ValueError('no encoded sequence windows')
    return (total / np.count_nonzero(multiplicity)).astype(np.float32)


class FrozenRNAEncoder:
    """Expose nucleotide representations and reject tokenizer alignment discrepancies."""

    def __init__(self, name: str, cfg: dict, root: Path) -> None:
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA required for encoder extraction')
        self.name = name
        self.device = torch.device('cuda')
        self.metadata: dict = {'encoder':name, 'device':torch.cuda.get_device_name(0)}
        if name == 'rna_fm':
            import fm
            checkpoint = root / cfg['rna_fm_checkpoint']
            self.model, self.alphabet = fm.pretrained.rna_fm_t12(str(checkpoint))
            self.converter = self.alphabet.get_batch_converter()
            self.metadata['checkpoint'] = str(checkpoint)
        elif name == 'rinalmo':
            from rinalmo.config import model_config
            from rinalmo.data.alphabet import Alphabet
            from rinalmo.model.model import RiNALMo
            config = model_config('giga')
            self.model = RiNALMo(config)
            self.alphabet = Alphabet(**config['alphabet'])
            checkpoint = root / 'data/models/integrated_ncrna/rinalmo_giga_pretrained.pt'
            state = torch.load(checkpoint, map_location='cpu', weights_only=False)
            self.model.load_state_dict(state, strict=True)
            self.metadata.update(checkpoint=str(checkpoint), model='giga-v1', attention='official flash attention')
        elif name == 'rnaernie':
            from transformers import AutoModel
            from rnaernie_author.rnaernie.tokenization_rnaernie import RNAErnieTokenizer
            snapshot = root / 'data/models/integrated_ncrna/rnaernie'
            self.alphabet = RNAErnieTokenizer.from_pretrained(snapshot, local_files_only=True)
            self.model = AutoModel.from_pretrained(snapshot, local_files_only=True)
            self.metadata.update(checkpoint=str(snapshot), model=cfg['rnaernie_model'])
        else:
            raise ValueError(name)
        self.model.to(self.device).eval()
        for parameter in self.model.parameters():
            parameter.requires_grad_(False)

    def nucleotide_embeddings(self, sequence: str) -> np.ndarray:
        """Return one vector per nucleotide, omitting all special tokens."""
        with torch.inference_mode():
            if self.name == 'rna_fm':
                _, _, tokens = self.converter([('rna', sequence)])
                value = self.model(tokens.to(self.device), repr_layers=[12])['representations'][12][0,1:len(sequence)+1]
            elif self.name == 'rinalmo':
                tokens = torch.tensor(self.alphabet.batch_tokenize([sequence]),device=self.device)
                with torch.autocast('cuda',dtype=torch.bfloat16):
                    value = self.model(tokens)['representation'][0,1:len(sequence)+1]
            else:
                encoded = self.alphabet(sequence, return_tensors='pt', return_special_tokens_mask=True)
                special = encoded.pop('special_tokens_mask')[0].bool()
                if int((~special).sum()) != len(sequence):
                    raise ValueError('RNAErnie tokenizer does not yield one token per nucleotide')
                if torch.any(encoded['input_ids'][0][~special]==self.alphabet.unk_token_id):
                    raise ValueError('RNAErnie tokenizer produced unknown nucleotide tokens')
                encoded = {k:v.to(self.device) for k,v in encoded.items()}
                value = self.model(**encoded).last_hidden_state[0,~special.to(self.device)]
            return value.float().cpu().numpy()

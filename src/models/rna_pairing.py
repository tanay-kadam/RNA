"""Accession-linked mature-arm pairing features and a shared RNA graph decoder."""
from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
from html.parser import HTMLParser
from itertools import product
from pathlib import Path
from urllib.parse import unquote

import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

from src.models.protein_context import MeanSAGE


class ReferenceText(HTMLParser):
    """Recover text from the official download server's p/br wrapper only."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"br", "p"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag == "p":
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def reference_text(path: Path) -> str:
    """Decode an HTML-wrapped reference while leaving ordinary FASTA/GFF intact."""
    text = path.read_text(encoding="utf-8")
    if text.lstrip().startswith("<"):
        parser = ReferenceText()
        parser.feed(text)
        text = "".join(parser.parts)
    return text.strip() + "\n"


def normalize_sequence(sequence: str) -> str:
    """Use the RNA alphabet without changing unknown nucleotides into real bases."""
    sequence = "".join(sequence.upper().split()).replace("T", "U")
    if not sequence or set(sequence) - set("ACGUN"):
        raise ValueError("empty or unsupported RNA reference sequence")
    return sequence


def mature_references(fasta: str, gff: str, prefix: str) -> tuple[dict[str, list[str]], dict[str, int]]:
    """Map precursor/mature accessions through GFF Derives_from, never guessed names."""
    if not fasta.startswith(">") or not gff.startswith("##gff-version 3"):
        raise ValueError("reference format validation failed")
    sequences: dict[str, str] = {}
    human_ids: set[str] = set()
    key, chunks, human = "", [], False

    def retain() -> None:
        if key and human:
            seq = normalize_sequence("".join(chunks))
            if key in sequences and sequences[key] != seq:
                raise ValueError("conflicting mature accession sequences")
            sequences[key] = seq

    for line in fasta.splitlines():
        if line.startswith(">"):
            retain()
            fields = line[1:].split()
            if len(fields) < 2:
                raise ValueError("malformed mature FASTA header")
            key, chunks, human = fields[1], [], fields[0].startswith(prefix)
        elif line.strip():
            chunks.append(line.strip())
    retain()
    links: dict[str, set[str]] = defaultdict(set)
    for line in gff.splitlines():
        if not line or line.startswith("#"):
            continue
        row = line.split("\t")
        if len(row) != 9:
            raise ValueError("malformed miRBase GFF row")
        attrs = {part.split("=", 1)[0]: unquote(part.split("=", 1)[1]) for part in row[8].split(";") if "=" in part}
        if row[2] == "miRNA" and attrs.get("Name", "").startswith(prefix):
            accession = attrs["ID"]
            if accession not in sequences:
                continue
            human_ids.add(accession)
            links[accession].add(accession)
            for parent in attrs.get("Derives_from", "").split(","):
                if parent:
                    links[parent].add(accession)
    output = {key: sorted({sequences[mature] for mature in values}) for key, values in links.items()}
    if not output:
        raise ValueError("no accession-linked human mature sequences")
    return output, {"human_mature_sequences": len(sequences), "gff_linked_mature_ids": len(human_ids),
                    "mapped_accessions": len(output), "precursor_accessions": sum(k.startswith("MI") and not k.startswith("MIMAT") for k in output)}


def dinucleotide_shuffle(sequence: str, seed: int) -> str:
    """Random Euler trails preserve length, endpoints, and every dinucleotide count."""
    rng = np.random.default_rng(seed)
    adjacency: dict[str, list[str]] = defaultdict(list)
    for a, b in zip(sequence, sequence[1:]):
        adjacency[a].append(b)
    for values in adjacency.values():
        rng.shuffle(values)
    stack, trail = [sequence[0]], []
    while stack:
        if adjacency[stack[-1]]:
            stack.append(adjacency[stack[-1]].pop())
        else:
            trail.append(stack.pop())
    result = "".join(reversed(trail))
    if len(result) != len(sequence) or Counter(zip(result, result[1:])) != Counter(zip(sequence, sequence[1:])):
        raise AssertionError("dinucleotide shuffle failed")
    return result


def reverse_complement(sequence: str) -> str:
    """Return Watson-Crick complement; N remains unknown."""
    return sequence.translate(str.maketrans("ACGUN", "UGCAN"))[::-1]


def count_sites(sequence: str, motif: str) -> int:
    """Count overlapping exact sites; unknown bases never match a canonical motif."""
    count, position = 0, sequence.find(motif)
    while position >= 0:
        count += 1
        position = sequence.find(motif, position + 1)
    return count


def unary_composition(sequences: list[str], arms: list[list[str]]) -> np.ndarray:
    """Give all conditions the same full-sequence composition, length and coverage."""
    kmers = ["".join(v) for v in product("ACGU", repeat=3)]
    rows = []
    for sequence, mature in zip(sequences, arms):
        total = max(1, len(sequence) - 2)
        counter = Counter(sequence[i:i + 3] for i in range(len(sequence) - 2))
        rows.append([np.log1p(len(sequence)), sequence.count("G") / len(sequence), sequence.count("C") / len(sequence),
                     sequence.count("A") / len(sequence), sequence.count("U") / len(sequence), float(bool(mature))]
                    + [counter[kmer] / total for kmer in kmers])
    return np.asarray(rows, dtype=np.float32)


class SeedEvidence:
    """Symmetric mature-arm seed scans over full sequences with independent decoys."""

    def __init__(self, sequences: list[str], arms: list[list[str]], prefix_length: int,
                 decoys: int, seed: int) -> None:
        if decoys < 3:
            raise ValueError("one observed decoy plus at least two reference decoys required")
        self.sequences, self.arms, self.prefix_length = sequences, arms, prefix_length
        self.decoys = decoys
        self.scrambled = {}
        rng = np.random.default_rng(seed)
        for sequence in sorted({s for node in arms for s in node}):
            self.scrambled[sequence] = [dinucleotide_shuffle(sequence, int(rng.integers(2 ** 31))) for _ in range(decoys)]

    @lru_cache(maxsize=1000000)
    def scan(self, target: int, mature: str) -> tuple[float, ...]:
        """Canonical seed channels, densities, and additional full-versus-prefix sites."""
        if len(mature) < 8 or "N" in mature[:8]:
            return (0.,) * 12
        six, seven = reverse_complement(mature[1:7]), reverse_complement(mature[1:8])
        motifs = [six, seven, six + "A", seven + "A"]
        sequence = self.sequences[target]
        counts = np.asarray([count_sites(sequence, motif) for motif in motifs], dtype=float)
        prefix = np.asarray([count_sites(sequence[:self.prefix_length], motif) for motif in motifs], dtype=float)
        return tuple(np.concatenate([np.log1p(counts), counts * 1000 / len(sequence), np.log1p(np.maximum(0, counts - prefix))]))

    def features(self, pairs: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Aggregate both orientations and all accession-linked mature arms symmetrically."""
        observed = np.zeros((len(pairs), 12), dtype=np.float32)
        nulls = np.zeros((self.decoys, len(pairs), 12), dtype=np.float32)
        for row, (a, b) in enumerate(pairs):
            for query, target in [(int(a), int(b)), (int(b), int(a))]:
                for mature in self.arms[query]:
                    observed[row] = np.maximum(observed[row], self.scan(target, mature))
                    for k, scrambled in enumerate(self.scrambled[mature]):
                        nulls[k, row] = np.maximum(nulls[k, row], self.scan(target, scrambled))
        return observed, nulls


def pairing_channels(observed: np.ndarray, decoys: np.ndarray, condition: str) -> np.ndarray:
    """Matched 48-dimensional ablations with an independent observed decoy."""
    if condition == "unary":
        return np.zeros((len(observed), 48), dtype=np.float32)
    if condition == "raw_seed":
        return np.pad(observed, ((0, 0), (0, 36)))
    actual = decoys[0] if condition == "decoy_seed" else observed
    if condition not in {"decoy_seed", "excess_seed"}:
        raise ValueError(condition)
    mean, sd = decoys[1:].mean(0), decoys[1:].std(0, ddof=1)
    z = np.clip((actual - mean) / np.maximum(sd, .1), -10, 10)
    return np.concatenate([actual, mean, sd, z], axis=1).astype(np.float32)


class PairingPredictor(nn.Module):
    """Joint RNA graph encoder and availability-gated pairing-evidence branch."""

    def __init__(self, input_dim: int, hidden: int, layers: int, dropout: float) -> None:
        super().__init__()
        self.projection = nn.Linear(input_dim, hidden)
        self.encoder = MeanSAGE(hidden, layers, dropout)
        self.decoder = nn.Sequential(nn.Linear(2 * hidden, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, 1))
        self.evidence = nn.Sequential(nn.Linear(48, hidden), nn.ReLU(), nn.Dropout(dropout), nn.Linear(hidden, 1))
        self.gate = nn.Sequential(nn.Linear(2 * hidden + 2, hidden), nn.ReLU(), nn.Linear(hidden, 1))

    def encode(self, x: torch.Tensor, adjacency: torch.Tensor) -> torch.Tensor:
        """Use training RNA structure only; no entity-ID parameters."""
        return self.encoder(F.relu(self.projection(x)), adjacency)

    def score(self, z: torch.Tensor, pairs: torch.Tensor, channels: torch.Tensor,
              mature_flags: torch.Tensor) -> torch.Tensor:
        """The same architecture is used for genuine, zeroed and decoy channels."""
        a, b = z[pairs[:, 0]], z[pairs[:, 1]]
        rep = torch.cat([a * b, (a - b).abs()], dim=1)
        flags = mature_flags[pairs]
        mask = flags.max(dim=1).values
        gate = torch.sigmoid(self.gate(torch.cat([rep, flags.sum(1, keepdim=True), (flags[:, :1] - flags[:, 1:]).abs()], dim=1))).squeeze(1)
        return self.decoder(rep).squeeze(1) + mask * gate * self.evidence(channels).squeeze(1)

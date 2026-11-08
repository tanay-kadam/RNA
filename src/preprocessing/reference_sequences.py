"""Resolve reference transcript FASTAs without relying on live REST responses."""
from __future__ import annotations

from collections import defaultdict
import gzip
from pathlib import Path
import re
from typing import Iterator, Sequence


def compressed_fasta(path: Path) -> Iterator[tuple[str, str]]:
    """Read complete FASTA headers and sequences, including the final record."""
    header, chunks = "", []
    with gzip.open(path, "rt") as handle:
        for line in handle:
            if line.startswith(">"):
                if header:
                    yield header, "".join(chunks)
                header, chunks = line[1:].strip(), []
            else:
                chunks.append(line.strip())
    if header:
        yield header, "".join(chunks)


def reference_keys(header: str) -> tuple[str, list[str]]:
    """Parse gene/transcript identifiers and symbols from GENCODE/Ensembl."""
    first = header.split()[0]
    if "|" in first:
        fields = first.split("|")
        if len(fields) < 6:
            raise ValueError("GENCODE FASTA header has fewer than six fields")
        gene = fields[1].split(".")[0]
        return gene, [gene, fields[0].split(".")[0], fields[5]]
    match = re.search(r"(?:^| )gene:([^ ]+)", header)
    if match is None:
        raise ValueError("Ensembl FASTA header has no gene identifier")
    gene = match.group(1).split(".")[0]
    symbol = re.search(r"(?:^| )gene_symbol:([^ ]+)", header)
    return gene, [gene, first.split(".")[0]] + ([symbol.group(1)] if symbol else [])


def resolve_reference_sequences(nodes: Sequence[dict], paths: Sequence[Path]) -> dict[str, dict]:
    """Select the longest transcript of one unambiguous matched reference gene.

    Linear reference transcripts cannot establish circular RNA sequences.
    """
    needed = {key.casefold() for row in nodes if row["node_type"] != "circRNA"
              for key in [row["node_id"].split(".")[0], row["name"]]}
    candidates: dict[str, dict[str, dict]] = defaultdict(dict)
    for path in paths:
        for header, sequence in compressed_fasta(path):
            gene, aliases = reference_keys(header)
            for key in {a.casefold() for a in aliases} & needed:
                previous = candidates[key].get(gene)
                if previous is None or len(sequence) > len(previous["sequence"]):
                    candidates[key][gene] = {"sequence": sequence, "source": path.name,
                        "reference_gene": gene, "reference_transcript": header.split()[0].split("|")[0]}
    resolved = {}
    for i, row in enumerate(nodes):
        if row["node_type"] == "circRNA":
            continue
        for key in [row["node_id"].split(".")[0].casefold(), row["name"].casefold()]:
            matches = candidates.get(key, {})
            if len(matches) == 1:
                resolved[str(i)] = next(iter(matches.values()))
                break
    return resolved

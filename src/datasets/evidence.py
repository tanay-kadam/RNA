"""Canonical source witnesses for the integrated ncRNA graph."""
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
from hashlib import sha256
import io
import re
from pathlib import Path
from typing import Iterable, Iterator
import zipfile
import xml.etree.ElementTree as ET

from src.preprocessing.id_normalization import normalize_rna_type


@dataclass(frozen=True)
class EvidenceRecord:
    """One database row; publication witnesses remain separate from graph pairs."""

    subject: str
    object: str
    relation: str
    source: str
    source_row: str
    publications: tuple[str, ...]
    subject_type: str = "ncRNA"
    object_name: str = ""
    organism: str = ""
    context: str = ""
    evidence: str = ""

    def to_dict(self) -> dict:
        """Return a JSON-compatible source-faithful record."""
        return asdict(self)


def publication_ids(value: str) -> tuple[str, ...]:
    """Parse PMID fields without interpreting years or DOIs as PubMed identifiers."""
    values = re.split(r"[;,|\s]+", value.strip())
    output = set()
    for token in values:
        token = re.sub(r"^(?:PMID:|pubmed:)", "", token, flags=re.I)
        if re.fullmatch(r"[1-9][0-9]{3,8}", token):
            output.add(token)
    return tuple(sorted(output, key=int))


def _column(row: dict[str, str], aliases: Iterable[str], required: bool = False) -> str:
    for alias in aliases:
        key = re.sub(r"[^a-z0-9]", "", alias.lower())
        if key in row and row[key].strip() not in {"", "-", "NA", "N/A"}:
            return row[key].strip()
    if required:
        raise ValueError(f"missing required source field: {list(aliases)}")
    return ""


def iter_rnadisease(path: Path, organism: str, allowed_types: Iterable[str]) -> Iterator[EvidenceRecord]:
    """Read official experimental TSV/CSV archives, rejecting unexpected schemas."""
    allowed = set(allowed_types)
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            members = sorted(n for n in archive.namelist() if not n.endswith("/") and not n.startswith("__MACOSX"))
            for name in members:
                if name.lower().endswith(".xlsx"):
                    yield from _rnadisease_rows(iter_xlsx_rows(io.BytesIO(archive.read(name))), organism, allowed, name)
                    continue
                if not name.lower().endswith((".txt", ".tsv", ".csv")):
                    raise ValueError(f"unsupported RNADisease archive member {name}")
                yield from _rnadisease_text(archive.read(name).decode("utf-8-sig"), organism, allowed, name)
    else:
        yield from _rnadisease_text(path.read_text(encoding="utf-8-sig"), organism, allowed, path.name)


def _rnadisease_text(text: str, organism: str, allowed: set[str], member: str) -> Iterator[EvidenceRecord]:
    first = text.splitlines()[0] if text else ""
    delimiter = "\t" if "\t" in first else ","
    yield from _rnadisease_rows(csv.reader(io.StringIO(text), delimiter=delimiter), organism, allowed, member)


def iter_xlsx_rows(stream: io.BytesIO) -> Iterator[list[str]]:
    """Stream source worksheet cells, retaining empty columns and shared strings."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    with zipfile.ZipFile(stream) as book:
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            for _, node in ET.iterparse(book.open("xl/sharedStrings.xml"), events=["end"]):
                if node.tag == ns + "si":
                    strings.append("".join(v.text or "" for v in node.iter(ns + "t")))
                    node.clear()
        for _, row in ET.iterparse(book.open("xl/worksheets/sheet1.xml"), events=["end"]):
            if row.tag != ns + "row":
                continue
            values = []
            for cell in row:
                letters = re.sub(r"[^A-Z]", "", cell.get("r", ""))
                index = 0
                for char in letters:
                    index = index * 26 + ord(char) - 64
                while len(values) < index:
                    values.append("")
                node = cell.find(ns + "v")
                value = node.text or "" if node is not None else "".join(v.text or "" for v in cell.iter(ns + "t"))
                if cell.get("t") == "s":
                    value = strings[int(value)]
                if index:
                    values[index - 1] = value
            yield values
            row.clear()


def _rnadisease_rows(rows: Iterable[list[str]], organism: str, allowed: set[str], member: str) -> Iterator[EvidenceRecord]:
    iterator = iter(rows)
    header = next(iterator, None)
    if not header:
        raise ValueError("empty RNADisease table")
    keys = {re.sub(r"[^a-z0-9]", "", k.lower()) for k in header}
    if not keys.intersection({"rnasymbol", "rnaname", "rna"}) or not keys.intersection({"disease", "diseasename"}):
        raise ValueError(f"unrecognized RNADisease schema: {header}")
    if not keys.intersection({'species', 'specise', 'organism'}):
        raise ValueError(f"missing organism column in RNADisease schema: {header}")
    for line, values in enumerate(iterator, 2):
        row = {re.sub(r"[^a-z0-9]", "", k.lower()): v or "" for k, v in zip(header, values) if k}
        species = _column(row, ["species", "specise", "organism"])
        if species.casefold() != organism.casefold():
            continue
        rna_type = normalize_rna_type(_column(row, ["RNA type", "RNA category"]))
        if rna_type not in allowed:
            continue
        symbol = _column(row, ["RNA symbol", "RNA name", "RNA"], True)
        disease = _column(row, ["disease name", "disease"], True)
        doid = _column(row, ["DO ID", "DOID", "Disease Ontology ID"])
        if doid and not doid.startswith("DOID:") and doid.isdigit():
            doid = "DOID:" + doid
        yield EvidenceRecord(symbol, doid or disease, "rna_disease", "rnadisease_v4_experimental",
            f"{member}:{line}:{_column(row, ['RDID', 'ID'])}",
            publication_ids(_column(row, ["PMID", "PubMed ID", "PubMed"])),
            rna_type, disease, species, _column(row, ["tissue", "cell line"]),
            _column(row, ["evidence", "description", "experiment"]))


def stable_hash(value: str) -> str:
    """Use reproducible lexical keys rather than Python's randomized hash."""
    return sha256(value.encode()).hexdigest()


def assertion_witnesses(records: Iterable[EvidenceRecord]) -> dict[tuple[str, str, str], tuple[str, ...]]:
    """Deduplicate copied assertions/publications while retaining every source row elsewhere."""
    result: dict[tuple[str, str, str], set[str]] = {}
    for row in records:
        a, b = row.subject, row.object
        if row.relation in {"rna_rna", "rna_protein", "protein_protein"}:
            a, b = sorted((a, b))
        result.setdefault((a, b, row.relation), set()).update(row.publications)
    return {key: tuple(sorted(values)) for key, values in sorted(result.items())}


def publication_split(assertions: dict[tuple[str, str], tuple[str, ...]], fractions: list[float], seed: int) -> tuple[dict[str, str], dict[str, int]]:
    """Keep publications sharing an assertion in one indivisible split component."""
    import numpy as np
    if len(fractions) != 3 or abs(sum(fractions) - 1) > 1e-8 or min(fractions) <= 0:
        raise ValueError("three positive split fractions must sum to one")
    parent: dict[str, str] = {}

    def find(value: str) -> str:
        parent.setdefault(value, value)
        while parent[value] != value:
            parent[value] = parent[parent[value]]
            value = parent[value]
        return value

    for pubs in assertions.values():
        for pub in pubs:
            a, b = find(pubs[0]), find(pub)
            parent[max(a, b)] = min(a, b)
    weights: dict[str, int] = {}
    for pubs in assertions.values():
        if pubs:
            group = find(pubs[0])
            weights[group] = weights.get(group, 0) + 1
    groups = sorted(weights)
    np.random.default_rng(seed).shuffle(groups)
    counts = np.zeros(3, dtype=int)
    targets = np.asarray(fractions) * sum(weights.values())
    mapping = {}
    for group in sorted(groups, key=lambda g: -weights[g]):
        idx = int(np.argmax((targets - counts) / np.maximum(targets, 1)))
        mapping[group] = ("train", "validation", "test")[idx]
        counts[idx] += weights[group]
    return {pub: mapping[find(pub)] for pub in sorted(parent)}, {
        "publication_components": len(groups), "largest_component_assertions": max(weights.values(), default=0),
        **dict(zip(("train", "validation", "test"), counts.tolist()))}

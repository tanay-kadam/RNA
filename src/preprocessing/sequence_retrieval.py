"""Retrieve RNA sequences for graph nodes.

Resolution order for a node:
  1. miRBase FASTA (local, offline) -- covers miRNAs by name or accession.
  2. RNAcentral (online) -- direct URS lookup, or EBI Search to resolve an
     external id (NONCODE / Ensembl / gene symbol) to an RNAcentral URS.

Results (including "not found", stored as an empty string) are cached on disk so
repeated runs do not re-hit the network.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Sequence, Tuple

import requests

from ..utils.cache import DiskCache
from ..utils.logging_utils import get_logger

LOG = get_logger(__name__)

_VALID_RNA = re.compile(r"^[ACGUN]+$")
_URS_RE = re.compile(r"^URS[0-9A-F]+", re.IGNORECASE)
_ENSG_RE = re.compile(r"^ENSG[0-9]+", re.IGNORECASE)
# HGNC-style gene symbol (e.g. MRPL23-AS1, XIST, RP11-90E5); excludes NONCODE ids.
_SYMBOL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9\-\.]{1,24}$")
_NONHSAT_RE = re.compile(r"NONHSAT\d+", re.IGNORECASE)  # NONCODE transcript
_NONHSAG_RE = re.compile(r"NONHSAG\d+", re.IGNORECASE)  # NONCODE gene
_CIRC_RE = re.compile(r"hsa[_-]circ[_-]?\d+", re.IGNORECASE)  # circBase id


def _to_rna(seq: str) -> str:
    return seq.strip().upper().replace("T", "U")


def iter_fasta(path: Path | str) -> Iterator[Tuple[str, str]]:
    """Yield (header, sequence) pairs from a FASTA file."""
    header: Optional[str] = None
    chunks: list[str] = []
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            line = line.rstrip("\n")
            if line.startswith(">"):
                if header is not None:
                    yield header, "".join(chunks)
                header = line[1:]
                chunks = []
            else:
                chunks.append(line)
    if header is not None:
        yield header, "".join(chunks)


@dataclass
class LocalFastaIndex:
    """Case-insensitive sequence index keyed by accession (upper) and name (lower)."""

    by_name: Dict[str, str] = field(default_factory=dict)  # lowercased name
    by_acc: Dict[str, str] = field(default_factory=dict)   # upper accession

    def __len__(self) -> int:
        return len(self.by_acc) + len(self.by_name)

    def lookup(self, key: str) -> Optional[str]:
        if not key:
            return None
        token = key.strip()
        hit = self.by_acc.get(token.upper())
        if hit:
            return hit
        return self.by_name.get(token.lower())

    def add_acc(self, acc: str, seq: str, keep_longest: bool = False) -> None:
        acc = acc.upper()
        if keep_longest and len(self.by_acc.get(acc, "")) >= len(seq):
            return
        self.by_acc[acc] = seq


# Backwards-compatible alias (miRBase was the first local FASTA source).
MiRBaseIndex = LocalFastaIndex


def load_mirbase(*fasta_paths: Path | str, species_prefix: str = "") -> MiRBaseIndex:
    """Build a miRBase index from mature/hairpin FASTA files.

    Header format: ``>hsa-miR-93-3p MIMAT0004509 Homo sapiens miR-93-3p``.
    """
    index = MiRBaseIndex()
    for path in fasta_paths:
        p = Path(path)
        if not p.exists():
            LOG.warning("miRBase FASTA not found: %s", p)
            continue
        for header, seq in iter_fasta(p):
            parts = header.split()
            if not parts:
                continue
            name = parts[0]
            if species_prefix and not name.lower().startswith(species_prefix.lower()):
                continue
            rna = _to_rna(seq)
            index.by_name[name.lower()] = rna
            if len(parts) >= 2 and parts[1].upper().startswith(("MIMAT", "MI0")):
                index.by_acc[parts[1].upper()] = rna
    LOG.info("miRBase index: %d accessions, %d names", len(index.by_acc), len(index.by_name))
    return index


def load_noncode(
    fasta_path: Path | str, mapping_path: Optional[Path | str] = None
) -> LocalFastaIndex:
    """Index NONCODE lncRNA sequences, exposing lookups by gene (NONHSAG) id.

    The FASTA is keyed by transcript (``NONHSAT``); node ids in the graph are
    genes (``NONHSAG``).  We index transcripts directly, and also map each gene
    to its longest transcript sequence -- using gene ids embedded in the FASTA
    header when present, and/or a gene<->transcript mapping file (any layout;
    we regex ``NONHSAG``/``NONHSAT`` tokens per line).
    """
    index = LocalFastaIndex()
    p = Path(fasta_path)
    if not p.exists():
        LOG.warning("NONCODE FASTA not found: %s", p)
        return index
    tx_seq: Dict[str, str] = {}
    for header, seq in iter_fasta(p):
        rna = _to_rna(seq)
        if not rna or not _VALID_RNA.match(rna):
            continue
        m = _NONHSAT_RE.search(header)
        tid = (m.group(0) if m else header.split()[0]).upper()
        tx_seq[tid] = rna
        index.add_acc(tid, rna)
        g = _NONHSAG_RE.search(header)
        if g:
            index.add_acc(g.group(0), rna, keep_longest=True)

    if mapping_path and Path(mapping_path).exists():
        with open(mapping_path, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                genes = _NONHSAG_RE.findall(line)
                txs = _NONHSAT_RE.findall(line)
                if not genes or not txs:
                    continue
                best = ""
                for t in txs:
                    s = tx_seq.get(t.upper(), "")
                    if len(s) > len(best):
                        best = s
                if best:
                    for gid in genes:
                        index.add_acc(gid, best, keep_longest=True)
    LOG.info("NONCODE index: %d entries (%d transcripts)", len(index.by_acc), len(tx_seq))
    return index


def load_circbase(fasta_path: Path | str) -> LocalFastaIndex:
    """Index circBase spliced circRNA sequences by circBase id (``hsa_circ_...``)."""
    index = LocalFastaIndex()
    p = Path(fasta_path)
    if not p.exists():
        LOG.warning("circBase FASTA not found: %s", p)
        return index
    for header, seq in iter_fasta(p):
        rna = _to_rna(seq)
        if not rna or not _VALID_RNA.match(rna):
            continue
        first = header.split()[0].split("|")[0]
        index.add_acc(first, rna, keep_longest=True)
        index.by_name[first.lower()] = rna
        m = _CIRC_RE.search(header)
        if m:
            index.add_acc(m.group(0).replace("-", "_"), rna, keep_longest=True)
    LOG.info("circBase index: %d entries", len(index.by_acc))
    return index


class SequenceFetcher:
    """Resolve node ids/names to RNA sequences with on-disk caching."""

    def __init__(
        self,
        cache_dir: Path | str,
        mirbase: Optional[LocalFastaIndex] = None,
        noncode: Optional[LocalFastaIndex] = None,
        circbase: Optional[LocalFastaIndex] = None,
        use_rnacentral: bool = True,
        timeout: int = 20,
    ) -> None:
        self.cache = DiskCache(cache_dir)
        self.mirbase = mirbase
        self.noncode = noncode
        self.circbase = circbase
        self.use_rnacentral = use_rnacentral
        self.timeout = timeout

    def fetch(self, node_id: str, name: str = "") -> Optional[str]:
        """Return an RNA sequence for the node, or None if unresolved."""
        return self.fetch_with_source(node_id, name)[0]

    def fetch_with_source(self, node_id: str, name: str = "") -> Tuple[Optional[str], str]:
        """Return (sequence, source) for the node; source is '' when unresolved.

        Local indexes are consulted first (instant, authoritative) so newly added
        sources take effect even if a stale negative result is cached.
        """
        key = f"seq::{node_id}::{name}"
        src_key = f"src::{node_id}::{name}"

        seq, src = self._resolve_local(node_id, name)
        if seq:
            self.cache.put(key, seq)
            self.cache.put(src_key, src)
            return seq, src

        if self.cache.has(key):
            cached = self.cache.get(key) or None
            if cached:
                src = self.cache.get(src_key, "") or (
                    "ensembl" if self.cache.has(f"enstried::{node_id}::{name}") else "mirbase"
                )
                return cached, src
            # negative cache: only remote lookups remain to be tried

        seq, src = self._resolve_remote(node_id, name)
        self.cache.put(key, seq or "")
        if seq:
            self.cache.put(src_key, src)
        return seq, src

    def _resolve_local(self, node_id: str, name: str) -> Tuple[Optional[str], str]:
        for label, index in (
            ("mirbase", self.mirbase),
            ("noncode", self.noncode),
            ("circbase", self.circbase),
        ):
            if index is None:
                continue
            for key in (node_id, name):
                hit = index.lookup(key)
                if hit and _VALID_RNA.match(hit):
                    return hit, label
        return None, ""

    def _resolve_remote(self, node_id: str, name: str) -> Tuple[Optional[str], str]:
        if self.use_rnacentral:
            for key in (node_id, name):
                if not key:
                    continue
                seq = self._rnacentral(key)
                if seq:
                    return seq, "rnacentral"
        return None, ""

    def _rnacentral(self, identifier: str) -> Optional[str]:
        try:
            urs = identifier.strip()
            if not _URS_RE.match(urs):
                urs = self._resolve_urs(identifier)
            if not urs:
                return None
            urs = urs.split("_")[0]
            url = f"https://rnacentral.org/api/v1/rna/{urs}.json"
            resp = requests.get(url, timeout=self.timeout)
            if resp.status_code != 200:
                return None
            seq = _to_rna(resp.json().get("sequence", ""))
            return seq if seq and _VALID_RNA.match(seq) else None
        except (requests.RequestException, ValueError) as exc:
            LOG.debug("RNAcentral lookup failed for %s: %s", identifier, exc)
            return None

    def _resolve_urs(self, external_id: str) -> Optional[str]:
        """Resolve an external id to an RNAcentral URS via EBI Search."""
        try:
            url = (
                "https://www.ebi.ac.uk/ebisearch/ws/rest/rnacentral/entry"
                f"?query={requests.utils.quote(external_id)}&format=json&size=1"
            )
            resp = requests.get(url, timeout=self.timeout)
            if resp.status_code != 200:
                return None
            entries = resp.json().get("entries", [])
            return entries[0]["id"] if entries else None
        except (requests.RequestException, ValueError, KeyError, IndexError):
            return None


def looks_like_ensg(identifier: str) -> bool:
    return bool(_ENSG_RE.match(identifier or ""))


def looks_like_symbol(name: str) -> bool:
    if not name or _ENSG_RE.match(name) or name.upper().startswith("NONHSAG"):
        return False
    return bool(_SYMBOL_RE.match(name))


class EnsemblResolver:
    """Batch-resolve Ensembl gene ids / HGNC symbols to spliced cDNA sequences.

    Uses the Ensembl REST POST endpoints (server-side batching) so ~12k nodes
    resolve in a few hundred requests rather than one-by-one:
      symbol/id  -> canonical transcript (lookup, expand=1)
      transcript -> cDNA sequence (sequence/id, type=cdna)
    """

    SERVER = "https://rest.ensembl.org"
    _HEADERS = {"Content-Type": "application/json", "Accept": "application/json"}

    def __init__(
        self, timeout: int = 60, max_retries: int = 5, pause: float = 0.0, workers: int = 8
    ) -> None:
        self.timeout = timeout
        self.max_retries = max_retries
        self.pause = pause
        self.workers = workers

    def _post(self, path: str, payload: dict) -> Optional[object]:
        for attempt in range(self.max_retries):
            try:
                resp = requests.post(
                    f"{self.SERVER}{path}", headers=self._HEADERS,
                    data=json.dumps(payload), timeout=self.timeout
                )
            except requests.RequestException as exc:
                LOG.debug("Ensembl POST %s failed (%s); retrying", path, exc)
                time.sleep(1.0 + attempt)
                continue
            if resp.status_code == 429:
                wait = float(resp.headers.get("Retry-After", 1.0))
                time.sleep(wait + 0.5)
                continue
            if resp.status_code != 200:
                LOG.debug("Ensembl POST %s -> HTTP %s", path, resp.status_code)
                return None
            if self.pause:
                time.sleep(self.pause)
            try:
                return resp.json()
            except ValueError:
                return None
        return None

    def _post_batches(self, path: str, key: str, values: Sequence[str], chunk: int):
        """Run many POST batches concurrently, yielding each batch's response."""
        from concurrent.futures import ThreadPoolExecutor

        batches = [values[s : s + chunk] for s in range(0, len(values), chunk)]
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for resp in pool.map(lambda b: self._post(f"{path}?expand=1", {key: b}), batches):
                yield resp

    @staticmethod
    def _canonical_transcript(gene: object) -> Optional[str]:
        if not isinstance(gene, dict):
            return None
        txs = gene.get("Transcript", []) or []
        for t in txs:
            if t.get("is_canonical"):
                return t.get("id")
        return txs[0]["id"] if txs else None

    def _lookup(self, path: str, key: str, values: Sequence[str], chunk: int) -> Dict[str, str]:
        """Return mapping value -> canonical transcript id."""
        out: Dict[str, str] = {}
        uniq = sorted({v for v in values if v})
        done = 0
        for data in self._post_batches(path, key, uniq, chunk):
            done += chunk
            if isinstance(data, dict):
                for name, gene in data.items():
                    enst = self._canonical_transcript(gene)
                    if enst:
                        out[name] = enst
            LOG.info("Ensembl %s resolved %d (scanned ~%d/%d)", key, len(out),
                     min(done, len(uniq)), len(uniq))
        return out

    def lookup_symbols(self, symbols: Sequence[str]) -> Dict[str, str]:
        # expand=1 payloads are large; keep batches small to avoid server timeouts.
        return self._lookup("/lookup/symbol/homo_sapiens", "symbols", symbols, chunk=50)

    def lookup_ids(self, ids: Sequence[str]) -> Dict[str, str]:
        return self._lookup("/lookup/id", "ids", ids, chunk=50)

    def fetch_cdna(self, transcript_ids: Sequence[str]) -> Dict[str, str]:
        from concurrent.futures import ThreadPoolExecutor

        out: Dict[str, str] = {}
        uniq = sorted(set(transcript_ids))
        batches = [uniq[s : s + 50] for s in range(0, len(uniq), 50)]
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for data in pool.map(
                lambda b: self._post("/sequence/id?type=cdna", {"ids": b}), batches
            ):
                if not isinstance(data, list):
                    continue
                for item in data:
                    seq = _to_rna(item.get("seq", ""))
                    if item.get("id") and seq and _VALID_RNA.match(seq):
                        out[item["id"]] = seq
                LOG.info("Ensembl cDNA fetched %d/%d", len(out), len(uniq))
        return out

    def resolve(self, items: Sequence[Tuple[str, str, str]]) -> Dict[str, str]:
        """Resolve nodes to sequences.

        ``items`` are (node_key, ensembl_gene_id_or_empty, symbol_or_empty).
        Returns node_key -> RNA sequence for those that resolved.
        """
        id_to_key: Dict[str, str] = {}
        sym_to_key: Dict[str, str] = {}
        for key, gene_id, symbol in items:
            if gene_id and looks_like_ensg(gene_id):
                id_to_key.setdefault(gene_id, key)
            elif symbol and looks_like_symbol(symbol):
                sym_to_key.setdefault(symbol, key)

        enst_map: Dict[str, str] = {}  # node_key -> transcript
        if id_to_key:
            for gid, enst in self.lookup_ids(list(id_to_key)).items():
                enst_map[id_to_key[gid]] = enst
        if sym_to_key:
            for sym, enst in self.lookup_symbols(list(sym_to_key)).items():
                enst_map[sym_to_key[sym]] = enst

        seqs = self.fetch_cdna(list(enst_map.values()))
        return {key: seqs[enst] for key, enst in enst_map.items() if enst in seqs}

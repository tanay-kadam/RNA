"""Retrieve RNA sequences for graph nodes.

Resolution order for a node:
  1. miRBase FASTA (local, offline) -- covers miRNAs by name or accession.
  2. RNAcentral (online) -- direct URS lookup, or EBI Search to resolve an
     external id (NONCODE / Ensembl / gene symbol) to an RNAcentral URS.

Results (including "not found", stored as an empty string) are cached on disk so
repeated runs do not re-hit the network.
"""
from __future__ import annotations

import bisect
import json
import re
import time
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Sequence, Tuple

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
        hit = self.by_name.get(token.lower())
        if hit:
            return hit
        # circBase id variants: hsa_circ-4099 / hsa_circ_4099 / hsa_circ_0004099
        # also circRNA_100290 / hsa-circ-0001821
        norm = token.replace("-", "_")
        circ = _CIRC_RE.search(token) or _CIRC_RE.search(norm)
        num = None
        if circ:
            raw = circ.group(0).replace("-", "_")
            num_m = re.search(r"(\d+)$", raw)
            num = int(num_m.group(1)) if num_m else None
        else:
            m2 = re.search(r"(?:circrna|circ)[_-]?(\d{4,})", token, re.IGNORECASE)
            if m2:
                num = int(m2.group(1))
        if num is not None:
            candidates = [
                f"hsa_circ_{num:07d}",
                f"HSA_CIRC_{num:07d}",
                f"hsa_circ_{num}",
                f"HSA_CIRC_{num}",
            ]
            for c in candidates:
                hit = self.by_acc.get(c.upper()) or self.by_name.get(c.lower())
                if hit:
                    return hit
        return None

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
    fasta_path: Path | str,
    mapping_path: Optional[Path | str] = None,
    xref_paths: Iterable[Path | str] = (),
) -> LocalFastaIndex:
    """Index NONCODE lncRNA sequences, exposing lookups by gene (NONHSAG) id.

    The FASTA is keyed by transcript (``NONHSAT``); node ids in the graph are
    genes (``NONHSAG``).  We index transcripts directly, then attach each gene
    to its longest transcript.  The gene<->transcript link is recovered from
    the BED annotation, which stores gene and transcript records on *separate*
    lines, so it has to be joined on genomic interval rather than by finding
    both ids on one line.  Extra ``xref_paths`` (e.g. the RNAcentral NONCODE
    id-mapping TSV) are joined per line where both id types are present.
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
        tx_seq[_strip_version(tid)] = rna
        index.add_acc(tid, rna)
        index.add_acc(_strip_version(tid), rna)
        g = _NONHSAG_RE.search(header)
        if g:
            index.add_acc(_strip_version(g.group(0)), rna, keep_longest=True)

    gene_to_tx = _noncode_gene_to_transcripts(mapping_path, xref_paths)
    linked = 0
    for gid, tids in gene_to_tx.items():
        best = ""
        for t in tids:
            s = tx_seq.get(t, "")
            if len(s) > len(best):
                best = s
        if best:
            index.add_acc(gid, best, keep_longest=True)
            linked += 1
    LOG.info(
        "NONCODE index: %d entries (%d transcripts, %d genes linked to a transcript)",
        len(index.by_acc), len(tx_seq), linked,
    )
    return index


def _strip_version(acc: str) -> str:
    return acc.split(".")[0].upper()


def _noncode_gene_to_transcripts(
    bed_path: Optional[Path | str] = None,
    xref_paths: Iterable[Path | str] = (),
) -> Dict[str, List[str]]:
    """Map ``NONHSAG`` gene ids to their ``NONHSAT`` transcript ids.

    Two independent sources are unioned: genomic-interval containment in the
    NONCODE BED, and any id-mapping file that lists a gene and a transcript on
    the same line.
    """
    gene_to_tx: Dict[str, List[str]] = defaultdict(list)

    if bed_path and Path(bed_path).exists():
        genes: List[Tuple[str, str, int, int, str]] = []
        tx_by_locus: Dict[Tuple[str, str], List[Tuple[int, int, str]]] = defaultdict(list)
        with open(bed_path, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 6:
                    continue
                chrom, name, strand = parts[0], parts[3], parts[5]
                try:
                    start, end = int(parts[1]), int(parts[2])
                except ValueError:
                    continue
                if _NONHSAG_RE.match(name):
                    genes.append((chrom, strand, start, end, _strip_version(name)))
                elif _NONHSAT_RE.match(name):
                    tx_by_locus[(chrom, strand)].append((start, end, _strip_version(name)))
        for key in tx_by_locus:
            tx_by_locus[key].sort()
        for chrom, strand, gstart, gend, gid in genes:
            arr = tx_by_locus.get((chrom, strand))
            if not arr:
                continue
            # Transcripts are sorted by start; scan from the first that could
            # overlap and stop once starts run past the gene end.
            lo = bisect.bisect_left(arr, (gstart, -1, ""))
            while lo > 0 and arr[lo - 1][1] >= gstart:
                lo -= 1
            for tstart, tend, tid in arr[lo:]:
                if tstart > gend:
                    break
                # Containment, not overlap: neighbouring loci on the same strand
                # overlap often enough that a looser rule attaches transcripts
                # from the wrong gene.
                if tstart >= gstart and tend <= gend:
                    gene_to_tx[gid].append(tid)

    for xref in xref_paths:
        path = Path(xref)
        if not path.exists():
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                g = _NONHSAG_RE.search(line)
                t = _NONHSAT_RE.search(line)
                if g and t:
                    gene_to_tx[_strip_version(g.group(0))].append(_strip_version(t.group(0)))

    return gene_to_tx


def load_circbase(fasta_path: Path | str) -> LocalFastaIndex:
    """Index circBase spliced circRNA sequences by circBase id (``hsa_circ_...``).

    Also registers zero-padded / hyphen variants so ``hsa_circ-4099`` and
    ``hsa_circ_0004099`` resolve to the same entry.
    """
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
        keys = {first, first.lower(), first.upper().replace("-", "_")}
        m = _CIRC_RE.search(header) or _CIRC_RE.search(first)
        if m:
            raw = m.group(0).replace("-", "_")
            keys.add(raw)
            keys.add(raw.lower())
            # Zero-pad numeric suffix to 7 digits (circBase canonical width).
            num = re.search(r"(\d+)$", raw)
            if num:
                padded = f"hsa_circ_{int(num.group(1)):07d}"
                keys.add(padded)
                keys.add(padded.upper())
                keys.add(f"hsa_circ_{int(num.group(1))}")  # unpadded
        for key in keys:
            if key.upper().startswith("HSA_CIRC") or key.lower().startswith("hsa_circ"):
                index.add_acc(key, rna, keep_longest=True)
            index.by_name[key.lower()] = rna
    LOG.info("circBase index: %d entries", len(index.by_acc))
    return index


def load_rnacentral_xrefs(
    *tsv_paths: Path | str, taxids: Optional[Sequence[int]] = (9606,)
) -> Dict[str, str]:
    """Build external-id -> URS map from RNAcentral database_mappings TSVs.

    TSV columns: ``URS  DATABASE  EXTERNAL_ID  TAXID  RNA_TYPE  NAME``.
    For NONCODE, the NAME column often holds the gene id (``NONHSAGxxxx.N``).
    """
    taxid_set = {str(t) for t in (taxids or [])} if taxids is not None else None
    mapping: Dict[str, str] = {}
    for path in tsv_paths:
        p = Path(path)
        if not p.exists():
            LOG.warning("RNAcentral xref TSV missing: %s", p)
            continue
        n = 0
        with open(p, "r", encoding="utf-8", errors="replace") as handle:
            for line in handle:
                parts = line.rstrip("\n").split("\t")
                if len(parts) < 3:
                    continue
                urs, _db, ext = parts[0], parts[1], parts[2]
                tax = parts[3] if len(parts) > 3 else ""
                if taxid_set is not None and tax and tax not in taxid_set:
                    if not ext.lower().startswith(("hsa-", "nonhsa")):
                        continue
                for token in _xref_tokens(ext, parts[5] if len(parts) > 5 else ""):
                    mapping.setdefault(token, urs)
                    n += 1
        LOG.info("RNAcentral xrefs from %s: %d tokens -> %d unique ids",
                 p.name, n, len(mapping))
    return mapping


def _xref_tokens(external_id: str, name: str = "") -> List[str]:
    """Normalize xref identifiers into lookup keys (upper, strip versions)."""
    out: List[str] = []
    for raw in (external_id, name):
        if not raw:
            continue
        token = raw.strip()
        out.append(token.upper())
        # Strip version suffix: NONHSAG048195.2 -> NONHSAG048195
        base = re.sub(r"\.\d+$", "", token)
        out.append(base.upper())
        # miRNA name forms
        out.append(token.lower())
        out.append(base.lower())
    # dedupe preserve order
    seen: set[str] = set()
    uniq: List[str] = []
    for t in out:
        if t and t not in seen:
            seen.add(t)
            uniq.append(t)
    return uniq


def fetch_urs_sequences(
    urs_ids: Sequence[str],
    timeout: int = 30,
    workers: int = 16,
) -> Dict[str, str]:
    """Fetch RNA sequences for URS accessions from the RNAcentral REST API."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    def _one(urs: str) -> Tuple[str, Optional[str]]:
        u = urs.split("_")[0]
        try:
            resp = requests.get(
                f"https://rnacentral.org/api/v1/rna/{u}.json", timeout=timeout
            )
            if resp.status_code != 200:
                return urs, None
            seq = _to_rna(resp.json().get("sequence", ""))
            if seq and _VALID_RNA.match(seq):
                return urs, seq
        except (requests.RequestException, ValueError, KeyError):
            return urs, None
        return urs, None

    uniq = sorted({u.split("_")[0] for u in urs_ids if u})
    out: Dict[str, str] = {}
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = [pool.submit(_one, u) for u in uniq]
        for fut in as_completed(futs):
            urs, seq = fut.result()
            done += 1
            if seq:
                out[urs] = seq
            if done % 500 == 0 or done == len(uniq):
                LOG.info("RNAcentral sequences fetched %d/%d (hits %d)",
                         done, len(uniq), len(out))
    return out


def _mirna_name_aliases(name: str) -> List[str]:
    """Expand loose miRNA labels (``miR-379``) to miRBase-style names."""
    if not name:
        return []
    raw = name.strip()
    out = [raw]
    m = re.match(r"^(?:hsa-)?(mir|miR|MI)[-_]?(.+)$", raw, re.IGNORECASE)
    if not m:
        return out
    rest = m.group(2)
    out.extend([
        f"hsa-miR-{rest}",
        f"hsa-mir-{rest}",
        f"hsa-miR-{rest.lower()}",
        f"hsa-mir-{rest.lower()}",
        f"miR-{rest}",
        f"mir-{rest}",
    ])
    return out


def build_rnacentral_fasta_index(
    xref_map: Dict[str, str],
    needed_keys: Sequence[str],
    timeout: int = 30,
    workers: int = 16,
) -> LocalFastaIndex:
    """Resolve needed node ids/names via RNAcentral xrefs into a local index."""
    want_urs: Dict[str, List[str]] = {}
    expanded: List[str] = []
    for key in needed_keys:
        if not key:
            continue
        expanded.append(key)
        expanded.extend(_mirna_name_aliases(key))
    for key in expanded:
        for token in _xref_tokens(key, ""):
            urs = xref_map.get(token)
            if urs:
                want_urs.setdefault(urs.split("_")[0], []).append(key)
                break
    LOG.info("RNAcentral xref hits for keys -> %d URS (from %d input keys)",
             len(want_urs), len(needed_keys))
    seqs = fetch_urs_sequences(list(want_urs), timeout=timeout, workers=workers)
    index = LocalFastaIndex()
    for urs, keys in want_urs.items():
        seq = seqs.get(urs)
        if not seq:
            continue
        for key in keys:
            index.add_acc(key, seq, keep_longest=True)
            index.by_name[key.lower()] = seq
            for token in _xref_tokens(key, ""):
                index.add_acc(token, seq, keep_longest=True)
                index.by_name[token.lower()] = seq
            for alias in _mirna_name_aliases(key):
                index.by_name[alias.lower()] = seq
    LOG.info("RNAcentral sequence index: %d accessions", len(index.by_acc))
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

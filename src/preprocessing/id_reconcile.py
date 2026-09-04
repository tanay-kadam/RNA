"""Reconcile canonical RNA ids from disease datasets to graph node keys.

The RNA-RNA graph keys nodes by NPInter raw identifiers (miRNA -> miRBase
accession like ``MI0000095``; lncRNA/circRNA -> a lowercased name or a NONCODE
id).  The processed disease datasets key RNAs canonically (``mirbase:hsa-mir-40``,
``hgnc:ARHGAP5-AS1``).  This module builds a crosswalk so RNA-disease edges
attach to existing RNA nodes instead of creating orphan ``unknown`` nodes.

Matching is tiered by confidence:
  1. full canonical form of a node's id / name (``src:cid``)
  2. exact node id / name (case-insensitive)
  3. bare canonical id (``cid`` without the source prefix)
  4. miRBase name<->accession bridge (precursor names -> ``MI...`` accessions)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, Optional, Tuple

import networkx as nx

from ..utils.logging_utils import get_logger
from .id_normalization import canonicalize_rna_id
from .sequence_retrieval import iter_fasta

LOG = get_logger(__name__)


def build_mirbase_name_to_acc(*fasta_paths: Path | str) -> Dict[str, str]:
    """Map lowercased miRBase names to their MI/MIMAT accession.

    Header format: ``>hsa-mir-93 MI0000095 Homo sapiens miR-93 ...``.
    """
    out: Dict[str, str] = {}
    for path in fasta_paths:
        p = Path(path)
        if not p.exists():
            continue
        for header, _seq in iter_fasta(p):
            parts = header.split()
            if len(parts) < 2:
                continue
            name, acc = parts[0], parts[1]
            if acc.upper().startswith(("MI0", "MIMAT")):
                out.setdefault(name.lower(), acc.upper())
    LOG.info("miRBase name->accession map: %d names", len(out))
    return out


@dataclass
class RnaCrosswalk:
    """Resolve a canonical disease-RNA id to an existing graph node key."""

    canon_map: Dict[str, str] = field(default_factory=dict)   # "src:cid" -> node
    exact_map: Dict[str, str] = field(default_factory=dict)   # UPPER(id/name) -> node
    bare_map: Dict[str, str] = field(default_factory=dict)    # UPPER(cid) -> node
    mirbase_name_to_acc: Dict[str, str] = field(default_factory=dict)

    def resolve(self, canonical_id: str) -> Optional[str]:
        """Return a graph node key for ``source:cid``, or None if unmatched."""
        if not canonical_id:
            return None
        source, _, bare = canonical_id.partition(":")
        if not bare:
            source, bare = "", canonical_id

        hit = self.canon_map.get(canonical_id)
        if hit:
            return hit

        bare_u = bare.upper()
        hit = self.exact_map.get(bare_u) or self.bare_map.get(bare_u)
        if hit:
            return hit

        if source == "mirbase":
            acc = self.mirbase_name_to_acc.get(bare.lower())
            if acc:
                hit = self.exact_map.get(acc.upper()) or self.bare_map.get(acc.upper())
                if hit:
                    return hit
        return None


def build_crosswalk(
    graph: nx.Graph,
    mirbase_fastas: Iterable[Path | str] = (),
) -> RnaCrosswalk:
    """Build an :class:`RnaCrosswalk` from the RNA nodes of ``graph``."""
    xwalk = RnaCrosswalk(
        mirbase_name_to_acc=build_mirbase_name_to_acc(*mirbase_fastas)
        if mirbase_fastas
        else {}
    )
    for node, attrs in graph.nodes(data=True):
        if attrs.get("node_kind", "rna") != "rna":
            continue
        node_id = str(node)
        name = str(attrs.get("name", "") or "")

        for raw in (node_id, name):
            if not raw:
                continue
            src, cid = canonicalize_rna_id(raw)
            if cid:
                xwalk.canon_map.setdefault(f"{src}:{cid}", node_id)
                xwalk.bare_map.setdefault(cid.upper(), node_id)
            xwalk.exact_map.setdefault(raw.upper(), node_id)
    LOG.info(
        "crosswalk: %d canonical, %d exact, %d bare keys",
        len(xwalk.canon_map), len(xwalk.exact_map), len(xwalk.bare_map),
    )
    return xwalk


def _read_canonical_ids(path: Path) -> Tuple[list, list]:
    """Read (idx-ordered) canonical ids and display names from a *_ids.tsv."""
    canon: list = []
    display: list = []
    with open(path, "r", encoding="utf-8") as handle:
        next(handle, None)
        for line in handle:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2:
                canon.append(parts[1])
                display.append(parts[2] if len(parts) >= 3 else parts[1])
    return canon, display

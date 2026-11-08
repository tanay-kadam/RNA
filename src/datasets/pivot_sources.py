"""Format readers for provenance-preserving RNA pivot eligibility audits."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import re
from typing import Any
import xml.etree.ElementTree as ET


def parse_geo_metadata(text: str) -> list[dict[str, Any]]:
    """Read SOFT metadata without conflating repeated characteristics or tables."""
    records: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in text.splitlines():
        if line.startswith('^') and ' = ' in line:
            kind, accession = line[1:].split(' = ', 1)
            current = {'kind':kind, 'accession':accession, 'metadata':defaultdict(list)}
            records.append(current)
        elif current is not None and line.startswith('!') and ' = ' in line:
            key, value = line[1:].split(' = ', 1)
            current['metadata'][key].append(value)
    return records


def sample_characteristics(record: dict[str, Any]) -> dict[str, list[str]]:
    """Retain all repeated characteristic values under their own key."""
    result: dict[str, list[str]] = defaultdict(list)
    for value in record['metadata'].get('Sample_characteristics_ch1', []):
        key, separator, content = value.partition(':')
        if separator:
            result[key.strip().lower()].append(content.strip())
    return dict(result)


def article_media(xml_text: str) -> list[dict[str, Any]]:
    """Discover unique supplementary objects and official cloud paths in JATS."""
    root = ET.fromstring(xml_text)
    result: dict[str, dict[str, Any]] = {}
    for node in root.iter('media'):
        href = node.attrib.get('{http://www.w3.org/1999/xlink}href', '')
        if href:
            result[href] = {'name':href, 'label':''.join(node.itertext()).strip()}
    for path in re.findall(r'<\?cloudpmc-path\s+([^?]+)\?>', xml_text):
        path = path.strip()
        name = path.rsplit('/', 1)[-1]
        if name in result:
            result[name]['cdn_url'] = 'https://cdn.ncbi.nlm.nih.gov/pmc/blobs/' + path
    return list(result.values())


def parse_sprite_cluster(line: str) -> tuple[str, tuple[str, ...]]:
    """Parse one tab-separated barcode cluster without inventing pair labels."""
    fields = line.strip().split('\t')
    if len(fields) < 2 or not fields[0]:
        raise ValueError('expected barcode followed by at least one molecule')
    return fields[0], tuple(dict.fromkeys(x for x in fields[1:] if x))


def annotated_rna_identity(feature: str, allowed_classes: set[str]) -> str | None:
    """Accept only reads whose annotation identifies one allowed RNA entity."""
    if not feature.startswith('RPM[') or ']' not in feature:
        return None
    annotations = feature[4:feature.index(']')].split(';')
    entities: dict[str, set[str]] = defaultdict(set)
    for annotation in annotations:
        parts = annotation.rsplit('.', 2)
        if len(parts) == 3:
            entities[parts[0]].add(parts[1])
    if len(entities) != 1:
        return None
    name, classes = next(iter(entities.items()))
    return name if classes.intersection(allowed_classes) else None

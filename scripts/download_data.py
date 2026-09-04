"""Download structured RNA-RNA interaction sources (no LLM, no scraping).

We fetch:
  * NPInter v5 per-RNA-type interaction tables -- the source of RNA-RNA links.
  * Rfam ``family.txt`` -- used to categorize RNA nodes by family.

NPInter serves files with a ``.gz`` suffix that are in fact ZIP archives, so we
detect the container from the magic bytes (``PK`` = zip, ``\\x1f\\x8b`` = gzip)
and extract the inner text file into ``data/raw/<source>/``.

Usage:
    python scripts/download_data.py
    python scripts/download_data.py --only npinter
    python scripts/download_data.py --config configs/rna_interaction.yaml
"""
from __future__ import annotations

import argparse
import gzip
import io
import shutil
import sys
import time
import zipfile
from pathlib import Path
from typing import Optional

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils import get_logger, load_config, setup_logging  # noqa: E402

LOG = get_logger(__name__)

MANUAL_INSTRUCTIONS = """
Manual fallback instructions
----------------------------
NPInter v5 (RNA-RNA interactions):
  Open http://bigdata.ibp.ac.cn/npinter5/download/ and download the per-RNA-type
  interaction files (lncRNA/miRNA/circRNA/snoRNA/snRNA). Each download is a ZIP
  archive named *.txt.gz containing a single .txt. Extract the inner .txt into
  data/raw/npinter/ (keep the .txt name, e.g. lncRNA_interaction.txt).

Rfam families (node categorization):
  Download https://ftp.ebi.ac.uk/pub/databases/Rfam/CURRENT/database_files/family.txt.gz
  (a real gzip), gunzip it, and place family.txt into data/raw/rfam/.

NONCODE (lncRNA sequences, optional -- boosts real feature coverage):
  From https://v7.noncode.org/download.php get the human transcript FASTA
  (NONCODEv6_human.fa.gz) and the gene/transcript annotation
  (NONCODEv6_hg38.lncAndGene.bed.gz); place both into data/raw/noncode/.
  The old v6 domain (noncode.org/datadownload) returns 403; use the v7 mirror.

circBase (circRNA sequences, optional):
  From http://www.circbase.org/cgi-bin/downloads.cgi get the human spliced
  sequence FASTA (human_hg19_circRNAs_putative_spliced_sequence.fa[.gz]) and
  place it into data/raw/circbase/.

miRBase (miRNA sequences + name<->accession crosswalk, optional):
  From https://www.mirbase.org/download/ get mature.fa and hairpin.fa (gzipped)
  and place them into data/raw/mirbase/ (as mature.fa, hairpin.fa).

HMDD v4 (miRNA-disease associations, optional):
  From https://www.cuilab.cn/hmdd download the full association table and place
  it at data/raw/hmdd/alldata_v4.txt (tab-separated: code, PMID, miRNA,
  disease, description).

LncRNADisease (lncRNA/circRNA-disease associations, optional):
  From http://www.rnanut.net/lncrnadisease/ download the full information table
  and place it at data/raw/lncrna_disease/all_ncrna_disease_information.tsv.

Disease Ontology (disease grounding, optional):
  Download HumanDO.obo from
  https://github.com/DiseaseOntology/HumanDiseaseOntology (src/ontology) and
  place it at data/raw/disease_ontology/HumanDO.obo.
"""


def _download_bytes(url: str, timeout: int = 120, retries: int = 3) -> Optional[bytes]:
    """GET a URL and return the raw body, or None after exhausting retries."""
    for attempt in range(retries):
        try:
            LOG.info("GET %s (attempt %d/%d)", url, attempt + 1, retries)
            resp = requests.get(url, timeout=timeout)
            if resp.status_code != 200:
                LOG.warning("status=%s for %s", resp.status_code, url)
                time.sleep(2 ** attempt)
                continue
            if not resp.content:
                LOG.warning("empty body for %s", url)
                time.sleep(2 ** attempt)
                continue
            return resp.content
        except requests.RequestException as exc:
            LOG.warning("RequestException: %s", exc)
            time.sleep(2 ** attempt)
    return None


def _extract_to_text(body: bytes, dest_txt: Path) -> bool:
    """Write decompressed text to ``dest_txt``.

    Handles ZIP archives (NPInter), gzip streams (Rfam), and plain text by
    inspecting the leading magic bytes.
    """
    dest_txt.parent.mkdir(parents=True, exist_ok=True)
    magic = body[:2]
    try:
        if magic == b"PK":  # ZIP archive
            with zipfile.ZipFile(io.BytesIO(body)) as zf:
                inner = next(
                    (n for n in zf.namelist() if not n.endswith("/")), None
                )
                if inner is None:
                    LOG.error("ZIP archive has no file entries")
                    return False
                with zf.open(inner) as src, open(dest_txt, "wb") as out:
                    shutil.copyfileobj(src, out)
        elif magic == b"\x1f\x8b":  # gzip stream
            with gzip.GzipFile(fileobj=io.BytesIO(body)) as gz, open(
                dest_txt, "wb"
            ) as out:
                shutil.copyfileobj(gz, out)
        else:  # assume plain text
            with open(dest_txt, "wb") as out:
                out.write(body)
    except (zipfile.BadZipFile, OSError) as exc:
        LOG.error("Failed to extract %s: %s", dest_txt.name, exc)
        return False
    ok = dest_txt.exists() and dest_txt.stat().st_size > 0
    if ok:
        LOG.info("Extracted %s (%d bytes)", dest_txt, dest_txt.stat().st_size)
    return ok


def _fetch_source(
    source: str, base_url: str, files: list[str], raw_dir: Path
) -> tuple[list[str], list[str]]:
    """Download every declared file for a source. Returns (ok_paths, failed_urls)."""
    ok: list[str] = []
    failed: list[str] = []
    for fname in files:
        # Inner text name: strip a trailing .gz; everything else is preserved.
        stem = fname[:-3] if fname.endswith(".gz") else fname
        dest_txt = raw_dir / source / stem
        if dest_txt.exists() and dest_txt.stat().st_size > 0:
            LOG.info("Already present: %s", dest_txt)
            ok.append(str(dest_txt))
            continue
        url = f"{base_url.rstrip('/')}/{fname}"
        body = _download_bytes(url)
        if body is not None and _extract_to_text(body, dest_txt):
            ok.append(str(dest_txt))
        else:
            failed.append(url)
    return ok, failed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--config", default=str(REPO_ROOT / "configs" / "rna_interaction.yaml")
    )
    parser.add_argument(
        "--only",
        default=None,
        help="Comma-separated source name(s) to fetch (e.g. 'npinter' or "
        "'mirbase,hmdd,disease_ontology'). Defaults to all non-optional sources.",
    )
    args = parser.parse_args()

    setup_logging("INFO")
    cfg = load_config(args.config)
    raw_dir = REPO_ROOT / cfg["paths"]["raw_dir"]
    raw_dir.mkdir(parents=True, exist_ok=True)

    sources_cfg = cfg["sources"]
    if args.only:
        requested = [s.strip() for s in args.only.split(",") if s.strip()]
        unknown = [s for s in requested if s not in sources_cfg]
        if unknown:
            LOG.error("unknown source(s): %s; known: %s",
                      unknown, sorted(sources_cfg))
            sys.exit(2)
        selected = requested
    else:
        # Optional sources (large FASTAs, disease tables) are only fetched on request.
        selected = [s for s, spec in sources_cfg.items() if not spec.get("optional")]

    summary: dict[str, dict[str, list[str]]] = {}
    optional_flags: dict[str, bool] = {}
    for source in selected:
        spec = sources_cfg[source]
        optional_flags[source] = bool(spec.get("optional"))
        files = list(spec.get("files", []))
        if source == "npinter" and spec.get("include_all"):
            files.append(spec["all_file"])
        LOG.info("=" * 72)
        LOG.info("Source: %s (%d files)", source, len(files))
        ok, failed = _fetch_source(source, spec["base_url"], files, raw_dir)
        summary[source] = {"ok": ok, "failed": failed}

    print("\n==== Download summary ====")
    for source, rep in summary.items():
        tag = " (optional)" if optional_flags.get(source) else ""
        print(f"[{source}]{tag} ok={len(rep['ok'])} failed={len(rep['failed'])}")
        for url in rep["failed"]:
            print(f"    FAILED: {url}")

    required_failed = any(
        rep["failed"] and not optional_flags.get(source)
        for source, rep in summary.items()
    )
    if any(rep["failed"] for rep in summary.values()):
        print(MANUAL_INSTRUCTIONS)
    if required_failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

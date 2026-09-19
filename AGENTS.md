# Agent / contributor rules for this repo

## Repo conventions

- **Never commit raw data** under `data/raw/` or `data/processed/` beyond the
  `.gitkeep` markers.  Those directories are populated by
  `scripts/download_data.py` + `scripts/build_graph.py` on first run.
- **Never commit large artifacts** (downloaded databases, generated graphs).
  The `.gitignore` is authoritative; extend it if you add new artifact types.
- **Configs drive runs.**  A run is defined by a YAML under `configs/`
  (currently `configs/rna_interaction.yaml`).  Do not bake parameters such as
  RNA-type filters, organisms, or thresholds into scripts.
- **Every run writes to `results/runs/<run_name>/`** with `summary.json`,
  `links_report.txt`, and per-script logs.

## Coding conventions

- Python 3.10+, type hints on all public functions.
- No comments that merely narrate what the code does; use comments only
  for non-obvious intent, trade-offs, or constraints.
- Tests for every parsing and graph-construction routine; see
  `tests/test_npinter_parser.py` and `tests/test_graph_build.py`.
- Randomness: `src.utils.seed.set_seed(seed)` at every script entry; never
  use `np.random.seed` directly.
- Logging: `from src.utils import get_logger; LOG = get_logger(__name__)`.
  Do not use `print` except for CLI summary at end of a script.

## Pipeline hygiene

- Primary graph is **RNA-RNA** (NPInter). Disease is optional later via
  `graph.include_disease` (off by default).
- Rebuild end to end with
  `python scripts/download_data.py && python scripts/build_graph.py && python scripts/report_links.py`
  on a machine with network access to NPInter and Rfam.
- Remember NPInter serves ZIP archives with a `.gz` suffix; the downloader
  detects this from magic bytes. Do not assume gzip.
- Rfam supplies RNA *families*, not interactions; use it only to categorize
  nodes, never as an edge source.
- Before training, confirm `data/embeddings/.../feature_coverage.json` has
  `rna_fm_used: true`.
- Run `pytest tests/ -q` and confirm all tests pass.

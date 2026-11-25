"""Render the final report's KG construction and prediction diagram."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)


def main() -> None:
    """Write the editable-vector PDF used by the NeurIPS report."""
    set_seed(20261125)
    fig, ax = plt.subplots(figsize=(6.5, 3.5))
    ax.set(xlim=(0, 10), ylim=(0, 6))
    ax.axis("off")
    def box(x: float, y: float, w: float, h: float, value: str) -> None:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08", facecolor="#E8EFF1", edgecolor="#087F8C", linewidth=1))
        ax.text(x+w/2, y+h/2, value, ha="center", va="center", fontsize=8.7, color="#19323D")
    def arrow(a: tuple[float, float], b: tuple[float, float]) -> None:
        ax.annotate("", xy=b, xytext=a, arrowprops={"arrowstyle": "->", "color": "#087F8C", "lw": 1.5})
    box(.1, 4.3, 2.4, 1.35, "NPInter interactions\nRfam annotations\nmiRBase sequences")
    box(3.3, 4.3, 2.8, 1.35, "Normalize IDs / evidence\nFilter and deduplicate\nAttributed RNA KG")
    box(7.0, 4.3, 2.8, 1.35, "Training-safe projection\nRNA adjacency\nRetained provenance")
    arrow((2.6, 5), (3.2, 5)); arrow((6.2, 5), (6.9, 5))
    box(.1, 1.55, 2.4, 1.2, "RNA sequences\nRNA-FM features")
    box(3.3, 1.55, 2.8, 1.2, "GraphSAGE-style encoder\nSymmetric pair decoder")
    box(7.0, 1.55, 2.8, 1.2, "Interaction logit\nGraph + gated pairing")
    arrow((2.6, 2.15), (3.2, 2.15)); arrow((6.2, 2.15), (6.9, 2.15))
    arrow((8.4, 4.2), (8.4, 3.3)); arrow((8.4, 3.3), (4.7, 3.3)); arrow((4.7, 3.3), (4.7, 2.85))
    box(3.3, .1, 2.8, .85, "Mature-arm mapping\nFull-target pairing scan")
    arrow((6.2, .55), (8.4, .55)); arrow((8.4, .55), (8.4, 1.45))
    ax.text(.12, .45, "Rfam supplies annotations,\nnot interaction edges.", fontsize=8, color="#607380")
    fig.subplots_adjust(left=.01, right=.99, bottom=.02, top=.98)
    out = ROOT / "paper/figures/final_project/kg_method.pdf"
    fig.savefig(out, metadata={"Title": "RNA KG construction and prediction pipeline"})
    plt.close(fig)
    LOG.info("Wrote %s", out)


if __name__ == "__main__":
    main()

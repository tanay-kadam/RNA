"""Package the final report's complete self-contained Overleaf source."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.utils import get_logger, set_seed

LOG = get_logger(__name__)


def main() -> None:
    """Bundle all LaTeX dependencies, figures and a compiled reference PDF."""
    set_seed(20261125)
    out = ROOT / "output/final_project/RNA_Knowledge_Graph_Overleaf.zip"
    members: dict[str, bytes] = {"main.tex": b"\\input{course_project.tex}\n"}
    for name in ["course_project.tex", "arm_training_results.tex", "generated_results.tex", "neurips_2024.sty", "style_source.json"]:
        members[name] = (ROOT / "paper" / name).read_bytes()
    for path in sorted((ROOT / "paper/figures/final_project").glob("*.pdf")):
        members[path.relative_to(ROOT / "paper").as_posix()] = path.read_bytes()
    members["preview/final_report.pdf"] = (ROOT / "output/final_project/final_report.pdf").read_bytes()
    members["project_documentation/README_GITHUB.md"] = (ROOT / "README.md").read_bytes()
    members["project_documentation/CODE_INVENTORY.md"] = (ROOT / "docs/CODE_INVENTORY.md").read_bytes()
    members["README_OVERLEAF.txt"] = (
        "RNA Knowledge Graph - final report\n\n"
        "1. In Overleaf, create a new project using Upload Project and select this ZIP.\n"
        "2. Set the main document to main.tex.\n"
        "3. Set the compiler to XeLaTeX (matching the verified local build).\n"
        "4. Recompile, review the report, then download its PDF.\n"
        "5. Submit only the PDF; its abstract contains the GitHub repository link.\n\n"
        "The ZIP includes every required .tex/.sty file and figure. No Python, data,\n"
        "model weights, credentials or bibliography download is required to compile.\n"
        "References are embedded in course_project.tex; no BibTeX run is needed.\n"
        "preview/final_report.pdf is the already compiled reference copy.\n"
        "project_documentation/ contains the GitHub README and code inventory for\n"
        "reference; they are not LaTeX compilation dependencies. Source links in\n"
        "that copied inventory refer to paths in the GitHub code repository.\n\n"
        "Presentation slide 12 future-work items without completed evidence are\n"
        "explicitly marked as pending in the report, not reported as successes.\n"
    ).encode()
    manifest = {name: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                for name, data in members.items()}
    members["MANIFEST.json"] = (json.dumps(manifest, indent=2) + "\n").encode()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members.items():
            z.writestr(name, data)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        for name, receipt in manifest.items():
            assert hashlib.sha256(z.read(name)).hexdigest() == receipt["sha256"]
    LOG.info("Created %s: %d members, %d bytes", out, len(members), out.stat().st_size)
    print(str(out))


if __name__ == "__main__":
    main()

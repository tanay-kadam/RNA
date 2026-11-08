"""Run the frozen extractor with the FlashAttention padding API adapter."""
from __future__ import annotations

from pathlib import Path
import runpy
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    """Retain the official kernels while accepting the added padding return value."""
    import rinalmo.model.attention as attention
    from src.utils.integrated_artifacts import digest

    original = attention.unpad_input

    def compatible_unpad(*args: object, **kwargs: object) -> tuple:
        result = original(*args, **kwargs)
        if len(result) not in {4, 5}:
            raise RuntimeError(f"unexpected FlashAttention padding result: {len(result)}")
        return result[:4]

    attention.unpad_input = compatible_unpad
    import src.models.rna_representations as representations
    original_encoder = representations.FrozenRNAEncoder

    class CompatibleEncoder(original_encoder):
        def __init__(self, name: str, cfg: dict, root: Path) -> None:
            super().__init__(name, cfg, root)
            self.metadata.update(padding_adapter_sha256=digest(Path(__file__)),
                                 padding_api="first four return values; optional used_seqlens omitted")

    representations.FrozenRNAEncoder = CompatibleEncoder
    sys.argv[0] = str(ROOT / "scripts/extract_integrated_embeddings.py")
    runpy.run_path(sys.argv[0], run_name="__main__")


if __name__ == "__main__":
    main()

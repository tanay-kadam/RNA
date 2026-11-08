"""Wait for a real dependency result while propagating recorded ancestor failures."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(os.environ.get("RNA_PROJECT_ROOT", Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(ROOT))
from src.models.author_linkpred import load_module
from src.utils import set_seed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", required=True)
    parser.add_argument("--after", required=True)
    args = parser.parse_args()
    set_seed(0)
    plan = json.loads((ROOT / args.plan).read_text())
    terminal = load_module("wait_frozen_verifier", ROOT / plan["verification_controller"]).terminal_state
    while (status := terminal(ROOT / args.after, plan["dependency_edges"])) == "waiting":
        time.sleep(30)
    print(json.dumps({"dependency":args.after,"status":status}))
    raise SystemExit(0 if status == "completed" else 1)


if __name__ == "__main__":
    main()

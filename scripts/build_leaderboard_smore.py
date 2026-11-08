"""Compile pinned native algorithms with graph-size and deterministic-seed adapters."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import set_seed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    args = parser.parse_args()
    cfg = yaml.safe_load(Path(args.config).read_text())
    set_seed(cfg["seed"])
    source = ROOT / "third_party/leaderboard/cnclabs__smore"
    hpe = ROOT / "third_party/leaderboard/chang861224__HPE_OGB"
    out = ROOT / "third_party/leaderboard_builds/smore_project_v1"
    if (out / "build_manifest.json").exists():
        print("Native SMORe build already exists")
        return
    out.mkdir(parents=True, exist_ok=True)
    for name, src in [("smore", source), ("hpe", hpe)]:
        target = out / name
        target.mkdir(exist_ok=True)
        tracked = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "HEAD"], cwd=src, text=True).splitlines()
        for relative in tracked:
            file = src / relative
            if file.is_file() and (file.suffix in {".cpp", ".h"} or file.name == "Makefile"):
                dest = target / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(file, dest)
    patches = {}
    random = out / "smore/src/random.cpp"
    before = random.read_text()
    random.write_text(before.replace('#include "random.h"', '#include "random.h"\n#include <cstdlib>')
        .replace('new mt19937( rd() )', 'new mt19937(std::getenv("RNA_NATIVE_SEED") ? std::stoul(std::getenv("RNA_NATIVE_SEED")) : 0)'))
    patches[str(random.relative_to(out))] = "Seed native sampling from RNA_NATIVE_SEED; execute one thread for reproducibility."
    for relative in ["smore/cli/hoprec.cpp", "hpe/src/command-line/HPE.cpp"]:
        file = out / relative
        text = file.read_text().replace('int main(int argc, char **argv){',
            'int main(int argc, char **argv){\n    srand(std::getenv("RNA_NATIVE_SEED") ? std::stoul(std::getenv("RNA_NATIVE_SEED")) : 0);')
        file.write_text(text)
        patches[relative] = "Seed native rand() initialization from RNA_NATIVE_SEED."
    model = out / "hpe/src/model/HPE.cpp"
    model.write_text(model.read_text().replace("2927963", 'pnet.MAX_vid').replace('vec[i].resize(128)', 'vec[i].resize(dim)')
        .replace('j < 128', 'j < dim').replace('d < 128', 'd < dim')
        .replace('vec[stol(pnet.vertex_hash.keys[vid])][d]', 'vec[vid][d]'))
    patches[str(model.relative_to(out))] = "Replace citation2 node/feature constants with graph vertex count and configured dimension; initialization rows follow native vertex encounter order."
    (out / "hpe/smore").symlink_to(out / "smore", target_is_directory=True)
    commands = [(["make", "-j4"], out / "smore/src"), (["make", "hoprec"], out / "smore/cli"), (["make", "HPE"], out / "hpe/src")]
    for index, (command, cwd) in enumerate(commands):
        with (out / f"build_{index}.log").open("w") as log:
            subprocess.run(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, check=True)
    files = {str(file.relative_to(out)): digest(file) for file in out.rglob("*") if file.is_file() and not file.is_symlink()}
    write_json(out / "build_manifest.json", {"status": "completed", "patches": patches,
        "author_commits": {str(p.relative_to(ROOT)): subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=p, text=True).strip() for p in [source, hpe]},
        "files_sha256": files, "compiler": subprocess.check_output(["g++", "--version"], text=True).splitlines()[0]})
    print(json.dumps({"status": "completed", "build": str(out)}))


if __name__ == "__main__":
    main()

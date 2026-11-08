"""Freeze and detach the remaining RNA/PPI experiments and their final verification."""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, load_inputs, write_json
from src.models.leaderboard_variants import resolve_adapter
from src.utils import get_logger, set_seed, setup_logging

LOG = get_logger(__name__)
REMAINING = ["GraphGPT(SMTP)", "HyperFusion", "TopoLink", "CFLP (w/ JKNet)",
    "GraphSAGE+anchor distance", "GraphGPT(d1n30)", "CFG", "AGDN w/GraphSAINT",
    "NeighborSampling (SAGE aggr)", "ClusterGCN (GCN aggr)", "GraphSAINT (GCN aggr)"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--test-record", required=True)
    parser.add_argument("--tag", default="remaining_extension_v2")
    args = parser.parse_args()
    cfg = yaml.safe_load((ROOT / args.config).read_text())
    set_seed(cfg["seed"])
    test_record = json.loads((ROOT / args.test_record).read_text())
    if test_record["exit_code"] != 0:
        raise RuntimeError("required repository tests did not pass")
    load_inputs(yaml.safe_load((ROOT / cfg["base_config"]).read_text()))
    suite = ROOT / "results/runs" / cfg["run_name"]
    out = suite / args.tag
    out.mkdir(parents=True, exist_ok=True)
    if (out / "plan.json").exists():
        raise RuntimeError("extension already exists; inspect it instead of launching duplicates")
    setup_logging("INFO", log_file=out / "queue.log")
    source_hashes = {}
    def freeze(source: str, target: Path) -> str:
        shutil.copy2(ROOT / source, target)
        relative = str(target.relative_to(ROOT))
        source_hashes[relative] = digest(target)
        return relative
    helpers = {name:freeze("scripts/" + source, out / source) for name, source in {
        "extension":"execute_leaderboard_extension.py", "verification":"execute_leaderboard_verification.py",
        "batch":"execute_leaderboard_batch.py", "circles":"cache_leaderboard_circles.py",
        "audit":"audit_leaderboard_variants.py", "replay":"replay_leaderboard_checkpoints.py",
        "coverage":"update_leaderboard_coverage.py"}.items()}
    project_files = {name:freeze("src/models/" + name, out / name) for name in ["leaderboard_remaining.py", "graphgpt_author.py"]}
    all_new = set(REMAINING) | {"CFG [v1 swing]", "GraphGPT(SMTP) [citation medium]",
        "GraphGPT(SMTP) [2B architecture]", "HyperFusion [collab experts]"}
    if not all_new <= (set(cfg["adapters"]) | set(cfg["ensembles"])):
        raise RuntimeError("a requested variant still has no adapter")
    batches = [("sampled_native_26", cfg["batches"]["sampled_native_26"]),
        ("cflp_native_27", ["CFLP (w/ JKNet)"]), ("topolink_native_28", ["TopoLink"]),
        ("cfg_native_29", ["CFG", "CFG [v1 swing]"]),
        ("graphgpt_native_30_base", ["GraphGPT(SMTP)"]),
        ("graphgpt_native_30_medium", ["GraphGPT(SMTP) [citation medium]"]),
        ("graphgpt_native_30_d1n30", ["GraphGPT(d1n30)"]),
        ("graphgpt_large_31", ["GraphGPT(SMTP) [2B architecture]"])]
    stages, batch_records = [], []
    for batch, names in batches:
        circles_required = batch == "cfg_native_29"
        batch += "_remaining_r2"
        phase = suite / "batches" / batch
        if (phase / "config.yaml").exists():
            raise RuntimeError(f"refusing to overwrite an existing batch: {batch}")
        phase.mkdir(parents=True, exist_ok=True)
        factory = freeze("src/models/leaderboard_variants.py", phase / "adapters.py")
        freeze("scripts/run_leaderboard_variant.py", phase / "run_variant.py")
        frozen_cfg = copy.deepcopy(cfg)
        frozen_cfg["adapter_module"] = factory
        frozen_cfg["batches"][batch] = names
        for name in names:
            spec = resolve_adapter(name, cfg["adapters"])
            project = [project_files[Path(relative).name] for relative in spec.get("project_sources", [])]
            spec["project_sources"] = project
            if spec["kind"] == "author_seal" and spec.get("architecture") == "topolink":
                spec["project_auxiliary_module"] = project_files["leaderboard_remaining.py"]
            elif project:
                spec["project_adapter_module"] = project[0]
            if spec["kind"] == "author_sampled_agdn":
                spec["native_factory_file"] = factory
            frozen_cfg["adapters"][name] = spec
        config = phase / "config.yaml"
        config.write_text(yaml.safe_dump(frozen_cfg, sort_keys=False))
        source_hashes[str(config.relative_to(ROOT))] = digest(config)
        if circles_required:
            stages.append(dict(name="circle_preprocessing", arguments=[helpers["circles"],"--config",str(config.relative_to(ROOT))]))
        stages.append(dict(name=batch, arguments=[helpers["batch"],"--config",str(config.relative_to(ROOT)),"--batch",batch],
                           requires=["circle_preprocessing"] if circles_required else []))
        batch_records.append(dict(batch=batch, variants=names, expected_full_runs=12*len(names), config=str(config)))
    frozen_config = out / "config.yaml"
    frozen_config.write_text(yaml.safe_dump(cfg, sort_keys=False))
    source_hashes[str(frozen_config.relative_to(ROOT))] = digest(frozen_config)
    old = ["structural_graphormer_18r2", "structural_node_19", "posplus_20", "surel_21",
           "searched_star_22", "nodepiece_v2_24", "astar_23", "eps_sage_25"]
    path_for = lambda name: str((suite / "batches" / name / "summary.json").relative_to(ROOT))
    dependencies = {path_for(name):[path_for(parent)] for name,parent in zip(old,["seal_05",*old[:-1]])}
    relens = str((suite / "auxiliary/relens/summary.json").relative_to(ROOT))
    hyperfusion = str((suite / "auxiliary/hyperfusion/summary.json").relative_to(ROOT))
    dependencies[relens] = [path_for("searched_star_22")]
    dependencies[hyperfusion] = [path_for("gidn_filter_17")]
    plan = dict(sealed=True, status="queued", created_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        host="seeklab", project=str(ROOT), requested_named_variants=REMAINING, batch_records=batch_records,
        new_gpu_full_runs=sum(batch["expected_full_runs"] for batch in batch_records), new_cpu_full_runs=24,
        extension_after=path_for(old[-1]), extension_stages=stages, dependency_edges=dependencies,
        wait_for=[*(path_for(name) for name in old),str((suite / "extension_queue/summary.json").relative_to(ROOT)),relens,hyperfusion],
        verification_scripts={name:helpers[name] for name in ["coverage","audit","replay"]},
        verification_controller=helpers["verification"], files_sha256=source_hashes,
        required_tests={"record":str(ROOT / args.test_record),"sha256":digest(ROOT / args.test_record),
                        "log_sha256":digest(Path(test_record["log"]))},
        policy="Smoke tests precede full GPU runs; each independent extension batch retains its own failure status. Verification cannot pass with missing applicable entries.",
        scientific_caveats={name:cfg["ensembles"][name]["note"] for name in ["HyperFusion","HyperFusion [collab experts]"]})
    write_json(out / "plan.json", plan)
    environment = {**os.environ, "RNA_PROJECT_ROOT":str(ROOT),
                   "PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}", "OMP_NUM_THREADS":"4"}
    commands = {
        "extension":[sys.executable,"-u",helpers["extension"],"--config",str(frozen_config.relative_to(ROOT)),"--plan",str((out / "plan.json").relative_to(ROOT))],
        "hyperfusion":[sys.executable,"-u","scripts/execute_leaderboard_auxiliary.py","--config",str(frozen_config.relative_to(ROOT)),
            "--name","hyperfusion","--after",path_for("gidn_filter_17"),"--kind","ensemble","--variants","HyperFusion","HyperFusion [collab experts]"],
        "verification":[sys.executable,"-u",helpers["verification"],"--config",str(frozen_config.relative_to(ROOT)),"--plan",str((out / "plan.json").relative_to(ROOT))]}
    processes = []
    for name, command in commands.items():
        if name == "hyperfusion":
            completed = suite / "auxiliary/hyperfusion/summary.json"
            if completed.exists() and json.loads(completed.read_text())["status"] == "completed":
                processes.append(dict(name=name,status="completed_before_queue",summary=str(completed)))
                continue
        with (out / (name + "_console.log")).open("w") as log:
            process = subprocess.Popen(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        processes.append(dict(name=name,pid=process.pid,command=command))
    write_json(out / "processes.json",dict(status="launched", processes=processes))
    (out / "links_report.txt").write_text(f"Frozen plan: {out / 'plan.json'}\nDetached controllers: {out / 'processes.json'}\n")
    print(json.dumps(dict(status="queued",new_full_runs=plan["new_gpu_full_runs"]+24,named_variants=len(REMAINING),plan=str(out / "plan.json"),processes=processes)))


if __name__ == "__main__":
    main()

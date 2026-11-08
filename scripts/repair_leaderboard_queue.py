"""Reconnect an OOM-stopped batch without changing completed or active experiments."""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.run_meeting_benchmark import digest, write_json
from src.utils import set_seed


def main() -> None:
    set_seed(0)
    suite = ROOT / "results/runs/leaderboard_variants_20261024"
    prior = suite / "remaining_extension_v2"
    out = suite / "remaining_extension_v3"
    test = suite / "s3grl_sparse_repair_tests_exit.json"
    assert json.loads(test.read_text())["exit_code"] == 0
    if out.exists():
        raise RuntimeError("repair already exists; inspect it rather than relaunching")
    plan = copy.deepcopy(json.loads((prior / "plan.json").read_text()))
    for relative, expected in plan["files_sha256"].items():
        assert digest(ROOT / relative) == expected, relative
    out.mkdir()
    frozen = {}
    for name in ["execute_leaderboard_extension.py", "execute_leaderboard_verification.py"]:
        shutil.copy2(prior / name, out / name)
        frozen[name] = str((out / name).relative_to(ROOT))
    shutil.copy2(ROOT / "scripts/wait_leaderboard_dependency.py", out / "wait_leaderboard_dependency.py")
    phase = suite / "batches/posplus_20_sparse_r2"
    phase.mkdir()
    old = suite / "batches/posplus_20"
    cfg = yaml.safe_load((old / "config.yaml").read_text())
    cfg["adapters"]["S3GRL (PoS Plus)"]["revision"] = 2
    cfg["adapters"]["S3GRL (PoS Plus)"]["note"] += " Equivalent sparse matrix multiplication avoids materializing edge-by-feature messages; optimizer, pair batch size and training budget are unchanged."
    cfg["batches"][phase.name] = ["S3GRL (PoS Plus)"]
    cfg["adapter_module"] = str((phase / "adapters.py").relative_to(ROOT))
    (phase / "config.yaml").write_text(yaml.safe_dump(cfg, sort_keys=False))
    shutil.copy2(ROOT / "src/models/leaderboard_variants.py", phase / "adapters.py")
    shutil.copy2(old / "run_variant.py", phase / "run_variant.py")
    for path in [*out.glob("*.py"), *phase.glob("*")]:
        plan["files_sha256"][str(path.relative_to(ROOT))] = digest(path)
    relative = lambda path: str(path.relative_to(ROOT))
    batch_runner = relative(prior / "execute_leaderboard_batch.py")
    stages = [
        dict(name=phase.name, arguments=[batch_runner,"--config",relative(phase / "config.yaml"),"--batch",phase.name]),
        dict(name="surel_21", arguments=[batch_runner,"--config",relative(suite / "batches/surel_21/config.yaml"),"--batch","surel_21"]),
        dict(name="wait_original_tail", arguments=[relative(out / "wait_leaderboard_dependency.py"),"--plan",relative(out / "plan.json"),
                                                   "--after",relative(suite / "batches/eps_sage_25/summary.json")])]
    stages += plan["extension_stages"][3:]
    plan.update(extension_stages=stages, extension_after=relative(suite / "batches/topolink_native_28_remaining_r2/summary.json"),
        verification_controller=frozen["execute_leaderboard_verification.py"],
        supersedes=str(prior / "plan.json"), repair="S3GRL edge-message allocation OOM: algebraically equivalent sparse diffusion, tested against native preprocessing. Failed smoke evidence retained; completed and active runs unchanged.",
        repair_test_record=str(test),repair_test_sha256=digest(test), repaired_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
    plan["dependency_edges"][relative(suite / "batches/surel_21/summary.json")] = [relative(phase / "summary.json")]
    plan["wait_for"].extend([relative(phase / "summary.json"),relative(suite / "batches/topolink_native_28_remaining_r2/summary.json")])
    write_json(out / "plan.json", plan)
    processes = json.loads((prior / "processes.json").read_text())["processes"]
    owners = [process for process in processes if process["name"] in {"extension","verification"}]
    for process in owners:
        command = Path(f"/proc/{process['pid']}/cmdline").read_bytes().decode().replace("\0"," ")
        assert "remaining_extension_v2/execute_leaderboard_" in command, command
    extension = next(process for process in owners if process["name"] == "extension")
    os.kill(extension["pid"], signal.SIGSTOP)
    state = json.loads((suite / "extension_queue/summary.json").read_text())
    if state.get("active_stage") != "topolink_native_28_remaining_r2":
        os.kill(extension["pid"], signal.SIGCONT)
        raise RuntimeError("queue moved beyond the inspected stage; re-evaluate before replacing it")
    verifier = json.loads((suite / "final_verification/summary.json").read_text())
    if verifier["status"] != "waiting":
        os.kill(extension["pid"], signal.SIGCONT)
        raise RuntimeError("verification is already active")
    write_json(out / "replaced_controller_state.json", dict(extension=state,verification=verifier,processes=owners))
    for process in owners:
        os.kill(process["pid"], signal.SIGTERM)
        if process["name"] == "extension":
            os.kill(process["pid"], signal.SIGCONT)
    environment = {**os.environ,"RNA_PROJECT_ROOT":str(ROOT),"PYTHONPATH":f"{ROOT / '.leaderboard_deps'}:{ROOT / '.meeting_deps'}","OMP_NUM_THREADS":"4"}
    launched = []
    for name, script in [("extension","execute_leaderboard_extension.py"),("verification","execute_leaderboard_verification.py")]:
        command = [sys.executable,"-u",frozen[script],"--config",relative(prior / "config.yaml"),"--plan",relative(out / "plan.json")]
        with (out / (name + "_console.log")).open("w") as stream:
            process = subprocess.Popen(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
        launched.append(dict(name=name,pid=process.pid,command=command))
    write_json(out / "processes.json",dict(status="launched",processes=launched))
    manifest = json.loads((suite / "persistent_queue_manifest.json").read_text())
    manifest.update(extension_plan=str(out / "plan.json"),extension_processes=launched,queue_repair=str(out / "replaced_controller_state.json"))
    write_json(suite / "persistent_queue_manifest.json",manifest)
    (out / "links_report.txt").write_text(f"Repair plan: {out / 'plan.json'}\nPrevious controller evidence: {out / 'replaced_controller_state.json'}\n")
    print(json.dumps(dict(status="requeued",plan=str(out / "plan.json"),processes=launched)))


if __name__ == "__main__":
    main()

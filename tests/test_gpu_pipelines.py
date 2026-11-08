"""Smoke-to-training continuation must keep its GPU and honor per-run failure."""
import json
import os
from pathlib import Path
import sys

from scripts.run_smoke_then_train import run_pipeline


def test_smoke_and_full_training_use_the_same_gpu(tmp_path:Path,monkeypatch) -> None:
    monkeypatch.setenv("CUDA_VISIBLE_DEVICES","7")
    command=[sys.executable,"-c","import os; assert os.environ['CUDA_VISIBLE_DEVICES']=='7'"]
    assert run_pipeline(dict(smoke_command=command,training_command=command),tmp_path)==0
    record=json.loads((tmp_path / "summary.json").read_text())
    assert record["gpu"]=="7" and record["status"]=="completed"
    assert [stage["phase"] for stage in record["stages"]]==["smoke","training"]


def test_failed_smoke_does_not_start_its_full_run(tmp_path:Path) -> None:
    marker=tmp_path / "should_not_exist"
    assert run_pipeline(dict(smoke_command=[sys.executable,"-c","raise SystemExit(3)"],
        training_command=[sys.executable,"-c",f"from pathlib import Path; Path({str(marker)!r}).touch()"]),tmp_path)==3
    assert not marker.exists()
    assert json.loads((tmp_path / "summary.json").read_text())["failed_stage"]=="smoke"

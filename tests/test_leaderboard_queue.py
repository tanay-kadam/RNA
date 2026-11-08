"""Verification must distinguish pending work, dependency failure, and completion."""
import json
from pathlib import Path

import pytest

from scripts.execute_leaderboard_verification import terminal_state


def test_dependency_failure_is_terminal_without_fabricating_child_results(tmp_path: Path) -> None:
    parent, child = tmp_path / "parent.json", tmp_path / "child.json"
    parent.write_text(json.dumps({"status":"running"}))
    dependencies = {"child.json":["parent.json"]}
    assert terminal_state(child,dependencies,tmp_path) == "waiting"
    parent.write_text(json.dumps({"status":"failed"}))
    assert terminal_state(child,dependencies,tmp_path) == "blocked"
    assert not child.exists()
    child.write_text(json.dumps({"status":"completed"}))
    assert terminal_state(child,dependencies,tmp_path) == "completed"


def test_verification_rejects_dependency_cycle(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="cyclic"):
        terminal_state(tmp_path / "a.json", {"a.json":["b.json"],"b.json":["a.json"]},tmp_path)

"""GPU admission must honor each model's own real smoke outcomes."""
from scripts.execute_parallel_graphgpt import ready_jobs


def test_smoke_gates_are_independent_and_failures_block_full_training() -> None:
    jobs=[dict(id="a",requires=["s1","s2"]),dict(id="b",requires=["s3"]),dict(id="smoke")]
    ready,blocked=ready_jobs(jobs,[dict(id="s1",exit_code=0),dict(id="s3",exit_code=1)])
    assert [job["id"] for job in ready]==["smoke"]
    assert [job["id"] for job in blocked]==["b"]
    ready,blocked=ready_jobs(jobs,[dict(id="s1",exit_code=0),dict(id="s2",exit_code=0)])
    assert [job["id"] for job in ready]==["a","smoke"]
    assert not blocked

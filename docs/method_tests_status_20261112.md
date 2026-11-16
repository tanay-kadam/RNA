# Five-method execution status, November 12

**Completed after the user's retry:** all five methods were fitted and verified under `rna_method_tests_20261112_v4`. There are **186 real-data fits, 93 replayed selected checkpoints, 216 independently recomputed score arrays, 39 passing focused checks and 582 passing repository tests** (zero failures/errors/skips). No candidate passed the accuracy screen. Family budgets have a small uncertain gain and a working constraint, with a negative stress comparison. See [the completed scientific report](method_tests_results_20261112.md) for all five outcomes. No experiment remains running. V1/v2 preparation failures and the stopped v3 audit attempt remain preserved. All zero-fit/blocked statements below describe the earlier local-only stage.

## Earlier local-only stage

Real-data evaluation was blocked by Seeklab DNS. All five implementations and the execution/verification workflow were prepared, but the real sequence bank, grouped cohort and genuine RNA-FM features were on that server and absent from this checkout. The earlier local checks did not establish scientific success or failure.

## Completed local software checks

- Isolated Python 3.12.10 environment in `.method_env/`; it and download caches are excluded from Git.
- Pinned NumPy 2.2.6, SciPy 1.15.3, scikit-learn 1.7.2 and CPU PyTorch 2.5.1.
- **38 focused test cases passed**, including canonical-site parsing, duplicate/nested-site handling, edit correspondence, matching sham composition, additive-term cancellation, complete-arm record order, overlapping family budgets, graph-only neighborhoods, capacity-one assignments, exact interval sums against independent enumeration and gradients.
- The integration test exercises preparation, two optimization steps, validation selection, selected-checkpoint saving, prediction export and replay for all 31 model modes on **explicitly synthetic fixtures**. It verifies 31 selected synthetic checkpoints. These fixtures do not supply evidence that an idea improves real RNA prediction.
- All newly added Python files compile.
- Full local repository suite: **464 passed, 115 skipped, 2 failed** out of 581 collected cases. The two failures import missing DGL in legacy native-graph tests. The skipped cases chiefly require author sources stored on Seeklab; one requires `torch_cluster`. The attempted DGL 1.1.3 install has no CPython 3.12 wheel. This is not a fresh full-suite pass.

Local receipts/logs: `results/runs/rna_method_correctness_20261112/`. The scientific plan is [method_tests_plan_20261112.md](method_tests_plan_20261112.md), with [YAML](../configs/rna_method_tests_20261112.yaml).

Small preserved receipts are in [completed_experiments/method_correctness_20261112/summary.json](completed_experiments/method_correctness_20261112/summary.json). A bounded three-minute launch retry ended with the same DNS error, before source upload or any real-data fits. No background scientific job was started.

## Earlier planned execution

The comparison below was planned before connectivity returned and has now completed. It contains **186 fits**, three seeds and two settings per mode, with 93 selected checkpoints. Every condition uses validation selection; all five selections were locked before final test scoring. The historical table records the pre-retry access block; it is superseded by the completed report linked above.

| Idea | Implementation | Real-data verdict |
|---|---|---|
| Paired/sham edit regularization | Implemented; synthetic correctness checks pass | Untested: remote data unavailable |
| Arm-coherent matched-null pooling | Implemented; synthetic correctness checks pass | Untested: remote data unavailable |
| Overlapping seed-family graph budgets | Implemented; synthetic correctness checks pass | Untested: remote data unavailable |
| Joint constrained candidate assignment | Implemented; synthetic correctness checks pass | Untested: remote data unavailable |
| Exclusion-aware candidate-site pooling | Implemented; synthetic correctness checks pass | Untested: remote data unavailable |

## Resume without repeating implementation

`scripts/start_method_tests.ps1` verifies the existing Seeklab host key, obtains the server address from a successful SSH session, uploads only the new source/config/test files, and detaches the complete remote workflow. It does not weaken host-key checks or copy credentials into the repository. A working IP can be passed using `-Server`; the saved Seeklab host identity is still required.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_method_tests.ps1
```

The execution-policy override is process-local for this inspected repository script; it does not change the laptop's persistent policy. Default invocation attempts once. `-WaitMinutes` enables a bounded retry interval. No remote fits start until SSH identity verification succeeds.

Current remote target: `/home/tkadam/rna_remote/results/runs/rna_method_tests_20261112_v4/`. Source data and historical runs are preserved. Inspect `orchestration_status.json` and retrieve verified evidence using `scripts/package_method_tests.py`. A running workflow and completed summaries are protected against an accidental second launch.

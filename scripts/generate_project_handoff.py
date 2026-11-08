"""Create one portable Markdown handoff and preserve small verified run receipts."""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from typing import Any

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.utils import get_logger, set_seed

LOG=get_logger(__name__)
TARGET=ROOT/'docs/PROJECT_HANDOFF_2026-11-07.md'


def read_json(path: Path) -> dict[str,Any]:
    """Read a required saved record rather than infer completion from logs."""
    return json.loads(path.read_text(encoding='utf-8'))


def main() -> None:
    """Consolidate current state, recovery instructions and the complete note archive."""
    set_seed(20261107)
    run=ROOT/'results/runs/rna_pivot_screen_20261107_v1'
    evidence=ROOT/'docs/completed_experiments/pivot_screen_20261107'
    evidence.mkdir(parents=True,exist_ok=True)
    copies={
        'prepared.json':'prepared.json','gpu/summary.json':'gpu_summary.json',
        'gpu/environment.json':'gpu_environment.json','gpu/contacts.json':'contact_metrics.json',
        'gpu/folding.json':'folding_metrics.json','gpu/execution_manifest.json':'execution_manifest.json',
        'smoke/summary.json':'smoke_summary.json','source_receipts.json':'source_receipts.json',
        'retry_receipts.json':'retry_receipts.json','media_receipts.json':'media_receipts.json',
        'links_report.txt':'links_report.txt','gpu/run.log':'gpu_run.log','prepare.log':'prepare.log',
    }
    receipts=[]
    for source,destination in copies.items():
        path=run/source
        if path.exists():
            target=evidence/destination;shutil.copy2(path,target)
            receipts.append({'path':str(target.relative_to(ROOT)).replace('\\','/'),'sha256':hashlib.sha256(target.read_bytes()).hexdigest(),'source':str(path.relative_to(ROOT)).replace('\\','/')})
    (evidence/'backup_manifest.json').write_text(json.dumps({'created_utc':datetime.now(timezone.utc).isoformat(),'files':receipts,'scope':'Small locally available receipts; excludes raw inputs, diagnostic arrays and checkpoints.'},indent=2)+'\n',encoding='utf-8')
    contact=read_json(run/'gpu/contacts.json');fold=read_json(run/'gpu/folding.json');summary=read_json(run/'gpu/summary.json')
    linear=fold['test']['linear']['mean_macro_mae'];mlp=fold['test']['mlp']['mean_macro_mae']
    relative=(linear-mlp)/linear*100
    parent=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    sections=[f'''# RNA project: complete laptop-return handoff

Saved November 7, 2026 (America/Indianapolis). This is the main restoration and research-memory document. It combines a current status summary with the full saved Markdown research notes below. Historical recommendations in the appendices are superseded by this current-status section when they conflict. This is a project record, not a verbatim chat transcript or a claim that all hypotheses succeeded.

## Restore the code on another computer

Existing repository: https://github.com/tanay-kadam/RNA

```sh
git clone https://github.com/tanay-kadam/RNA.git
cd RNA
git log -1 --oneline
```

Open this file and `AGENTS.md` first. The backup was prepared on branch `main`; the pre-backup parent commit was `{parent}`. Use the latest commit from GitHub, rather than checking out that old parent. The final chat reply supplies the verified pushed commit if the network push succeeds.

The user requested committing and pushing all project code and documenting every idea because this laptop is being returned. Existing changes were preserved. Code, configs, tests, research reports, presentation source/artifacts permitted by `.gitignore`, small result summaries, scratch Python utilities and saved canvas source are included. Raw data, processed graphs, embeddings, model checkpoints, installed packages, large evidence archives, temporary transfer archives, caches and credentials are excluded in accordance with `AGENTS.md` and `.gitignore`.

GitHub CLI verified on November 7 that the existing repository is private and its default branch is `main`. Existing repository access rules determine who can view it; no visibility or permission change was made.

## Where the data and models live

- Seeklab SSH alias: `seeklab`. Remote project directory: `/home/tkadam/rna_remote`.
- Most project data: `/home/tkadam/rna_remote/data/`; models and detailed run artifacts are in `/home/tkadam/rna_remote/results/runs/`.
- November 7 primary study: `/home/tkadam/rna_remote/results/runs/rna_pivot_screen_20261107_v1/`.
- November 7 optimization controls: `/home/tkadam/rna_remote/results/runs/rna_pivot_controls_20261107_v1/`.
- New public assay inputs: `/home/tkadam/rna_remote/data/raw/rna_pivot_screen_20261107/`.
- Existing verified RNA-FM receipt: `/home/tkadam/rna_remote/data/embeddings/meeting_20261022/feature_coverage.json` (`rna_fm_used: true`).
- Historical detailed run names and evidence archives are described in the appendices. Large archives currently on this laptop are not guaranteed to have a separate remote copy unless their report says so. Never infer that an ignored local artifact was saved merely because code was pushed.

SSH alias configuration and private keys are machine-specific and are deliberately absent from Git. On a replacement laptop, obtain authorized Seeklab access through the lab. If the alias is not configured, reconstruct it using the lab's approved connection instructions. Do not copy credentials into the repository.

Recovery example once the new laptop has lab access:

```sh
ssh seeklab
cd /home/tkadam/rna_remote
cat results/runs/rna_pivot_screen_20261107_v1/gpu/summary.json
cat results/runs/rna_pivot_controls_20261107_v1/summary.json
```

Recover a specific run to a fresh local directory if necessary:

```sh
scp -r seeklab:/home/tkadam/rna_remote/results/runs/rna_pivot_controls_20261107_v1 ./recovered_controls
```

No remote files were deleted as part of the backup. Seeklab had about 62 GB free on `/home` at inspection; `/tmp` was a different filesystem with about 189 GB free. These are historical capacity observations, not current guarantees.

## Environment and commands

Code targets Python 3.10+. The November 7 GPU runs used `/usr/bin/python3` on Seeklab, PyTorch `2.5.1+cu121` and an NVIDIA L40S. The local scientific interpreter used in this session was `C:/Users/kadam/AST/.venv/Scripts/python.exe`; that external environment is not backed up here. Read `requirements.txt` and the encoder-environment YAMLs before installing; the default repository requirements were not newly validated as a replacement for the known Seeklab environment.

Seeklab commands for the November 7 work:

```sh
cd /home/tkadam/rna_remote
PYTHONPATH=.meeting_deps:.integrated_deps:.pivot_deps python3 scripts/fetch_rna_pivot_sources.py --config configs/rna_pivot_screen_20261107.yaml
PYTHONPATH=.meeting_deps:.integrated_deps:.pivot_deps python3 scripts/inspect_rna_pivot_sources.py --config configs/rna_pivot_screen_20261107.yaml
PYTHONPATH=.meeting_deps:.integrated_deps:.pivot_deps python3 scripts/audit_rna_pivot_eligibility.py --config configs/rna_pivot_screen_20261107.yaml
```

Training scripts refuse to overwrite completed smoke/full output directories. To repeat a fit, create a fresh config/run name, preserve original outputs, run preparation and smoke, then full training. `scripts/launch_rna_pivot_diagnostics.py` detaches the main job with the configured GPU. Both GPU models use assay-specific features; the existing RNA-FM receipt is a repository precondition, not a claim that the new assay RNAs were all embedded.

The optional spreadsheet reader was installed in remote `.pivot_deps` (`openpyxl` and `et-xmlfile`). Existing `.meeting_deps`, `.integrated_deps`, `.leaderboard_deps`, `.leaderboard_envs` and `third_party` dependencies remain machine-specific and excluded from Git. Comparator sources and setup references are in configs and setup/inventory scripts. GraphGPT requires its isolated Transformers 4.38.2 environment; prepending unrelated encoder dependencies can break the full test suite.

## Project outcome and user preferences

The professor-approved course deliverable remains an ncRNA knowledge graph plus evaluated RNA–RNA link prediction. A new IJCAI method is optional research exploration. Do not replace the course deliverable with a novelty claim that has not passed controls.

The user prefers a useful role for the existing KG in a new project, but it need not be central and may be dropped if no suitable direction remains. They authorize acting, implementing, testing and reporting rather than repeatedly asking for permission. They want clear, honest conclusions about which ideas work and how to pivot. Preserve negative results, source failures and superseded recommendations.

The covered demonstration graph has 9,835 RNAs and 82,160 RNA–RNA associations. The original graph has 15,427 RNAs; optional protein context exists. Historical internal AP gains and all their source/identity/split caveats are reproduced in the appendices. These counts are not independent evidence of a new architecture or a new biological interaction.

Latest professor-meeting deck: `docs/completed_experiments/ncRNA_KG_professor_meeting_splits_20261103.pptx`. It removes the CASC21 example and explains the sequence-cluster splits. Preserve the submitted proposal and original presentation. Some previously open PPT files were locked; use the newest filename identified in the relevant report.

## Every research direction and its disposition

1. **Protein context / protein-residual modeling:** completed controlled studies; a reliable protein-specific advantage was not established. Keep as optional context, not the principal novelty claim.
2. **RNA pairing features, ensembles and cold-RNA training:** positive internal results exist with explicit limitations; original partitions were inspected, and corrected-label/external evaluation remains important. Read the pairing, ensemble and cold-training reports.
3. **Alternative RNA encoders / full-length pooling:** 54 fits in the saved comparison; alternatives did not consistently improve the fixed downstream recipe.
4. **Identity/source contamination benchmark:** useful evidence-audit direction; 94 prior-source flags among 3,595 selected candidates are not a global error rate or new biological discoveries. Corrected rankings after label changes were not established.
5. **Uncertain molecular identities / prediction specificity:** tested prototype largely abstained; the stronger selective-prediction claim was unsupported.
6. **Provenance/observation-aware PU prediction:** completed prototype did not outperform ordinary nnPU; duplication invariance is also achieved by deduplication.
7. **Paid identity versus interaction verification:** initial simulator gain was explained by a grouping-only stronger control. Biological outcomes were not verified; retire the stronger claim.
8. **Robustness to failure of whole evidence sources:** tested structural prototype failed its continuation gate; no established robust-learning contribution.
9. **Ranking under bounded observation bias / partial identification:** benefit appeared under constructed finite-world assumptions, without justified realistic source assumptions.
10. **Allocating reusable computation / full-window branch:** tested expensive branch was worse; no supported allocation contribution.
11. **Mutation-and-rescue generalization:** required independently checked rescue labels were unavailable; not empirically validated.
12. **Separating assay response from biological context:** lacked a same-pair crossed assay/context design; not empirically validated.
13. **Compositional miRNA binding transfer:** source tables were downloaded and hashed (258,675 rows, only seven guide sequences). The novelty audit failed the proposal as specified because chimeras, factor models and mechanistic-map ingredients have close precedents and the new algorithm was undefined. No predictor was trained for that direction.
14. **RNA-molecule versus locus perturbation:** November 7 audit found zero shared cell contexts between the downloaded CasRx and reanalyzed CRISPRi tables. CasRx contexts: LN18, LN229, A549, NCIH460, KP4 and MIAPACA2. CRISPRi contexts: HeLa, K562, MCF7, MDAMB231 and U87. The proposed matched contrast cannot be estimated from this pairing. No GPU fit of that claim was performed.
15. **Higher-order multi-RNA contacts:** actual SPRITE clusters were downloaded and two narrower GPU diagnostics were run; results and unresolved optimization controls are detailed below. Independent-replicate generalization remains unverified.
16. **Direct ASO off-target versus downstream response:** GSE293987 metadata contain 53 samples: 16 untreated, 17 for ASO1 and 20 for one control ASO. This is insufficient multiple-reagent/multiple-target diversity for the proposed decomposition. No GPU fit of that claim was performed.
17. **Joint target repression and miRNA degradation:** the TDMD experimental validation sheet has 39 nonempty records and does not establish the required paired-outcome/intervention cohort. Hybrid/prediction rows are not joint degradation ground truth. No GPU fit of that claim was performed.
18. **Transcription-history-dependent folding:** three known family systems, two ligand conditions and replicate profiles support a narrower measurement-forecast diagnostic. A small ZTP NTP-concentration experiment also exists; broad unseen-sequence/schedule generalization was not tested.
19. **Integrated disease study / contextual duplex transfer:** preparation and designs exist, but the full integrated study and stronger disease/duplex claims were not completed. The optional disease layer remains off by default for the primary graph.

Several directions overlap or refine each other. This inventory preserves them rather than counting each reformulation as a distinct successful idea. Full designs, literature links, baselines and stop conditions are in the appendices.

## November 7 actual GPU results and pending verification

Primary config: `configs/rna_pivot_screen_20261107.yaml`. Saved completion record: `{summary['contacts_fits']} contact fits and {summary['folding_fits']} folding fits`, across five seeds and four equal optimizer settings, following successful CUDA smokes. Device: `{summary['device']}`. Selected checkpoints were replayed inside the execution script. This is same-author verification, not an independent review.

**Contact diagnostic, initial Adam fits:** DMSO test has 10,631 eligible barcode clusters and ACTD test has 31,285. Vocabulary: 28S, 18S, 5.8S, 5S, U2, U1, U4, U5, U6 and 7SK, chosen only from DMSO training. Pairwise DMSO NLL = {contact['test']['dmso']['models']['2']['mean_nll']:.9f}; pairwise-plus-triple NLL = {contact['test']['dmso']['models']['3']['mean_nll']:.9f}. Triple-over-pair gain = {contact['test']['dmso']['triple_over_pair_nll_gain']:.9f} nats/cluster (negative is worse). ACTD gain = {contact['test']['actd']['triple_over_pair_nll_gain']:.9f}. Exact state normalization conditions on selected RNA cardinality and full-cluster read-count bin. Barcode bootstrap intervals are conditional sampling intervals, not independent-library biological uncertainty.

**Important unresolved follow-up:** 12 GPU L-BFGS contact fits and four GPU ridge controls completed under `configs/rna_pivot_controls_20261107.yaml`, but final test artifacts were not retrieved or audited before the laptop-return request. Observed console validation NLLs for orders 1/2/3 were 2.081033 / 1.922808 / 1.903669, with maximum gradients around 1e-7. This materially improved optimization and means the initial Adam contact comparison is insufficient for a final negative verdict. Retrieve `contacts.json`, `contact_probabilities.npz`, `summary.json` and checkpoints from the remote controls run. Recompute test NLL and examine treatment transfer before saying this direction works or fails. A lower validation NLL is not a verified test improvement.

**Folding measurement forecast:** 30,963 training, 17,925 validation and 23,983 test nucleotide/length rows across six conditions in three known RNA systems. Replicate 1 early lengths train, its middle lengths tune, and replicate 2 late lengths test. Inputs are the three preceding observed unsmoothed profiles. Mean condition-macro MAE: training-mean {fold['test']['training_mean']['mean_macro_mae']:.9f}; persistence {fold['test']['persistence']['mean_macro_mae']:.9f}; Adam linear {linear:.9f}; MLP {mlp:.9f}. MLP improvement over Adam linear is {relative:.3f}%, below the planned 5% threshold. The post-pilot exact ridge control printed test MAE 0.00309747, but its saved artifact was not retrieved; treat that number as an observed console value, not an audited final result. This endpoint forecasts measurements in known systems, not molecular states or unseen transcription schedules.

**Source correction:** the earlier Cas13 paper PMC11682925 was retracted. Retraction notice: https://pubmed.ncbi.nlm.nih.gov/41344327/. Exclude that paper from eligible evidence. It was incorrectly cited in the earlier shortlist; the correction was added to the source audit. The separate Montero CasRx study is not that retracted paper.

**Test status:** seven new source/parser/normalization tests passed on Seeklab. The full repository suite was attempted: local collection lacked optional PyG/Hyperopt packages; the first remote suite failed in GraphGPT's required isolated Transformers environment. A rerun with pinned GraphGPT dependencies was started, but its final receipt was not recovered. Do not report a fresh all-tests-pass result. Historical 442-test success belongs to an earlier study and does not replace this missing current result.

**Transfer/access status:** SSH was intermittently unavailable. A permission prompt for retrieving the final control artifacts was denied before the user switched to the urgent laptop-return backup. The remote runs were not deleted or knowingly terminated. Re-establish authorized access on the replacement laptop, inspect process status, and fetch the completed receipts rather than rerunning blindly.

## Immediate continuation after restoration

1. Verify the GitHub clone contains this file, the new configs/scripts/tests and the small `docs/completed_experiments/pivot_screen_20261107/` receipts.
2. Restore authorized Seeklab access and fetch the optimization-control results plus `eligibility.json` and the final pinned test log from the primary run. Compare config/code hashes before interpreting them.
3. Audit the refitted contact test gain and treatment transfer. If real, next require independent library replication, finer detection controls and comparison to the originating paper's null. The current human KG was not validated by these mouse SPRITE contacts.
4. Keep Ideas 1/3/4 marked data-gated for the checked sources; additional GPU capacity does not supply missing intervention labels.
5. If contact controls fail, a possible data-first pivot is single-assay CasRx context-dependent lncRNA dependency prediction using the six observed cell contexts, rather than an unidentifiable cross-modality causal contrast. This is a proposed next task, not a novelty pass or a trained result. Audit current essential-lncRNA predictors and annotation mapping before investing in a new model. A KG role requires checked identifier mapping and no-KG controls.
6. Preserve the course KG deliverable regardless of research-pivot outcomes. No new biological interaction, causal mechanism or IJCAI-ready method has been established by these pilots.

## Small evidence saved in Git

The following receipts were copied from local completed-run artifacts and hashed. They are sufficient to read the initial results without this laptop's ignored run directories, but not to reproduce raw-data training without Seeklab/public source downloads.

''']
    for record in receipts:
        sections.append(f"- `{record['path']}` — SHA-256 `{record['sha256']}`\n")
    sections.append('\n## Complete saved Markdown notes\n\nThe appendices reproduce every saved project Markdown note under `docs/` except this generated file and templates. The original source paths are stated explicitly. Dates and recommendations inside them are historical; the current-status section above controls.\n')
    sources=sorted(p for p in (ROOT/'docs').rglob('*.md') if p!=TARGET and 'templates' not in p.parts)
    sources=[ROOT/'AGENTS.md',ROOT/'README.md']+sources
    attachment=Path('C:/Users/kadam/.codex/attachments/27c97b34-c441-48b2-9c93-17941a539d2d/Pasted text.txt')
    for index,source in enumerate(sources,1):
        label=str(source.relative_to(ROOT)).replace('\\','/')
        sections.append(f'\n\n---\n\n# Appendix {index}: {label}\n\nOriginal file: `{label}`.\n\n'+source.read_text(encoding='utf-8',errors='replace')+'\n')
    if attachment.exists():
        sections.append('\n\n---\n\n# Original user-provided research-idea attachment\n\nThis appendix preserves the initial pasted idea brief supplied by the user; its claims are historical and require the later audits above.\n\n'+attachment.read_text(encoding='utf-8',errors='replace')+'\n')
    sections.append('\n\n---\n\n# Portable code and configuration inventory\n\n')
    for directory,extensions in [('configs',{'.yaml','.yml'}),('scripts',{'.py','.ps1','.sh','.mjs','.js','.ts'}),('src',{'.py'}),('tests',{'.py'}),('slurm',{'.slurm','.sh'}),('tmp',{'.py','.tsx'})]:
        paths=sorted(p for p in (ROOT/directory).rglob('*') if p.is_file() and p.suffix in extensions and '__pycache__' not in p.parts) if (ROOT/directory).exists() else []
        sections.append(f'\n## {directory}\n\n')
        sections.extend(f'- `{str(p.relative_to(ROOT)).replace(chr(92),chr(47))}`\n' for p in paths)
    TARGET.write_text(''.join(sections),encoding='utf-8')
    print(f'Created {TARGET.relative_to(ROOT)} ({TARGET.stat().st_size:,} bytes), with {len(sources)} source notes and {len(receipts)} copied evidence receipts.')


if __name__=='__main__':main()

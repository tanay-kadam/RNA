import json
from pathlib import Path

root = Path('results/runs/rna_followup_pilots_20261111_v1')
report = {}
for task in ['splicing_ir', 'splicing_five', 'decay', 'frameshift']:
    report[task] = {}
    for folder in sorted((root / task).glob('seed_*')):
        if (folder / 'summary.json').exists():
            report[task][folder.name] = json.loads((folder / 'summary.json').read_text())
        if (folder / 'classical_summary.json').exists():
            report[task][folder.name + '_classical'] = json.loads((folder / 'classical_summary.json').read_text())
(root / 'all_pilot_metrics.json').write_text(json.dumps(report, indent=2) + '\n')
for task, seeds in report.items():
    print(task)
    for seed, models in seeds.items():
        print(seed, {m: {p: r['metrics'][p] for p in ['validation', 'test']} for m,r in models.items()})

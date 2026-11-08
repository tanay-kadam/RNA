import json
from pathlib import Path
import numpy as np

root = Path('/home/tkadam/rna_remote')
for relative in ['results/runs/protein_residual_20261102_v1/inputs.npz',
                 'results/runs/rna_pairing_20261102_v1/inputs.npz']:
    with np.load(root / relative) as data:
        print(relative, [(key, data[key].shape, str(data[key].dtype)) for key in data.files])
bank = json.loads((root / 'results/runs/rna_pairing_20261102_v1/sequence_bank.json').read_text())
print('sequence bank', {key: (len(value), str(value[:1])[:180]) for key, value in bank.items()})
print('coverage', (root / 'data/embeddings/meeting_20261022/feature_coverage.json').read_text())

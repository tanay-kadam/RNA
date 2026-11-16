import json
import zipfile
from pathlib import Path
import pandas as pd

raw = Path('data/raw/followup_pilots_20261111')
report = {}
for name in ['splicing_ir.xlsx', 'splicing_five.xlsx']:
    frame = pd.read_excel(raw / name)
    report[name] = {'shape': list(frame.shape), 'columns': list(frame.columns),
                    'subsets': frame['subset'].value_counts().to_dict(),
                    'parents': int(frame['gene name'].nunique()),
                    'reference_rows': frame.loc[frame['subset'].str.endswith('_filtered'), ['library index','gene name','sequence']].head(3).to_dict('records')}
frame = pd.read_csv(raw / 'frameshift.csv')
report['frameshift'] = {'shape': list(frame.shape), 'columns': list(frame.columns),
                        'subsets': frame['subset'].value_counts().to_dict(),
                        'parents': frame['fsevent'].value_counts().to_dict(),
                        'change_examples': frame.dropna(subset=['changes']).groupby('subset')['changes'].apply(lambda x: x.head(4).tolist()).to_dict()}
for name in ['decay_training.zip','decay_testing.zip']:
    if (raw / name).exists():
        with zipfile.ZipFile(raw / name) as archive:
            member = [n for n in archive.namelist() if n.endswith('.csv')][0]
            frame = pd.read_csv(archive.open(member), nrows=2)
        report[name] = {'members': archive.namelist(), 'shape_head': list(frame.shape), 'columns': list(frame.columns), 'preview': frame.iloc[:1,:8].to_dict('records')}
for path in raw.glob('mirror_source*.xlsx'):
    try:
        book = pd.ExcelFile(path)
        report[path.name] = {s: pd.read_excel(book, sheet_name=s, nrows=2, header=None).fillna('').astype(str).values.tolist() for s in book.sheet_names}
    except Exception as exc:
        report[path.name] = str(exc)
print(json.dumps(report, indent=2, default=str))

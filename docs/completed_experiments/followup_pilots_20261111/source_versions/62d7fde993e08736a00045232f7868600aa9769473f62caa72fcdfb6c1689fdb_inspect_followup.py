import json
import re
from pathlib import Path
import pandas as pd

raw = Path('data/raw/followup_pilots_20261111')
report = {}
for name in ['decay_measurements.xlsx', 'splicing_ir.xlsx', 'splicing_five.xlsx', 'ir_sorted.xlsx', 'five_sorted.xlsx', 'ir_bin_values.xlsx']:
    if not (raw / name).exists():
        continue
    book = pd.ExcelFile(raw / name)
    report[name] = {}
    for sheet in book.sheet_names:
        frame = pd.read_excel(book, sheet_name=sheet, nrows=5, header=None)
        report[name][sheet] = frame.fillna('').astype(str).values.tolist()
for name in ['frameshift.csv', 'frameshift_events.csv', 'ir_counts.tab', 'five_counts.tab', 'mirror_editing_example.csv']:
    if (raw / name).exists():
        report[name] = (raw / name).read_text().splitlines()[:4]
for name in ['mirror_paper.html', 'cluster_paper.html', 'splicing_paper.html', 'frameshift_paper.html']:
    text = (raw / name).read_text()
    report[name] = sorted(set(re.findall(r'(?:https?:)?//[^\s<>"\x27]+(?:xlsx|zip|pdf|csv)', text)))
    report[name + '_local_links'] = sorted(set(re.findall(r'href="([^"]+(?:xlsx|zip|csv)[^"]*)"', text)))
print(json.dumps(report, indent=2))

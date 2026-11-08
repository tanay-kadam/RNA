import gzip,json,zipfile
from pathlib import Path
p=Path('/home/tkadam/rna_remote/data/raw/rna_pivot_screen_20261107')
for condition in ['dmso','actd']:
    with gzip.open(p/f'sprite_{condition}.txt.gz','rt') as f:
        for i in range(3):
            a=next(f).strip().split('\t'); r=[s for s in a[1:] if s.startswith('RPM')]
            print(condition,i,a[0],len(a)-1,'rna_n',len(r),'first_rna',r[:15])
v=json.loads((p/'table_inventory.json').read_text())
for k,sheets in v.items():
    if isinstance(sheets,dict) and ('2190' in k or 'S3R' in k or 'MOESM4_ESM.xlsx' in k and 'translation' in k):
        print(k,json.dumps(sheets,default=str)[:9000])
print('folding profiles:',len(v['folding_groups']))
with zipfile.ZipFile(p/'folding_processed.zip') as z:
    a=[n for n in z.namelist() if '01_TECprobeML_separate/ZTP/ZTP_BzCN_0mM_Rep1/analysis/' in n and n.endswith('_profile.txt') and not n.startswith('__MACOSX')]
    print('ZTPprofilecount',len(a),'firstpaths',a[:3])

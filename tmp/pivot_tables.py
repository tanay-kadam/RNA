import io,json,re,zipfile
from pathlib import Path
import openpyxl
p=Path('/home/tkadam/rna_remote/data/raw/rna_pivot_screen_20261107')
out={}
def visit(blob,prefix,depth=0):
    if depth>2:return
    z=zipfile.ZipFile(blob)
    for m in z.infolist():
        if m.filename.startswith('__MACOSX') or m.is_dir():continue
        name=prefix+'!'+m.filename
        if m.filename.endswith('.zip'):
            visit(io.BytesIO(z.read(m)),name,depth+1)
        if m.filename.endswith('.xlsx'):
            w=openpyxl.load_workbook(io.BytesIO(z.read(m)),read_only=True,data_only=True)
            out[name]={s.title:{'rows':s.max_row,'cols':s.max_column,'preview':list(s.iter_rows(min_row=1,max_row=5,max_col=12,values_only=True))} for s in w}
for name in ['casrx_supplements.zip','tdmd_supplements.zip','translation_supplements.zip','folding_supplements.zip']:
    if (p/name).exists():visit(p/name,name)
z=zipfile.ZipFile(p/'folding_processed.zip')
out['folding_groups']=sorted(set('/'.join(x.split('/')[:4]) for x in z.namelist() if x.endswith('_profile.txt') and not x.startswith('__MACOSX')))
(p/'table_inventory.json').write_text(json.dumps(out,indent=2,default=str))
print(json.dumps({k:({s:{'rows':v['rows'],'cols':v['cols']} for s,v in vals.items()} if isinstance(vals,dict) else vals) for k,vals in out.items()},indent=2,default=str))

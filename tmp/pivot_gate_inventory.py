import csv,io,json,zipfile
from pathlib import Path
import openpyxl
p=Path('/home/tkadam/rna_remote/data/raw/rna_pivot_screen_20261107')
result={}
with zipfile.ZipFile(p/'casrx_supplements.zip') as outer:
    result['casrx_outer']=[{'name':x.filename,'bytes':x.file_size} for x in outer.infolist() if not x.is_dir() and 'MOESM' in x.filename]
    name=next(x.filename for x in outer.infolist() if x.filename.endswith('MOESM4_ESM.zip'))
    with zipfile.ZipFile(io.BytesIO(outer.read(name))) as inner:
        result['casrx_tables']=[{'name':x.filename,'bytes':x.file_size} for x in inner.infolist() if not x.is_dir()]
        result['readme']=inner.read('Supplementary_tables/Read_me.txt').decode(errors='replace')
        for number in [12,14,18]:
            with inner.open(f'Supplementary_tables/Supplementary_table{number}.csv') as f:
                reader=csv.reader(io.TextIOWrapper(f));rows=[]
                for i,row in enumerate(reader):
                    if i<4:rows.append(row)
                    if i>=4:break
                result[f'table{number}_firstrows']=rows
        for m in inner.infolist():
            if m.filename.endswith('.xlsx') and any(f'{i:02}' in m.filename or f' {i}.' in m.filename for i in [12,13,14,18]):
                w=openpyxl.load_workbook(io.BytesIO(inner.read(m)),read_only=True,data_only=True)
                result[m.filename]={s.title:{'rows':s.max_row,'cols':s.max_column,'preview':list(s.iter_rows(min_row=1,max_row=6,max_col=15,values_only=True))} for s in w}
(p/'casrx_gate_inventory.json').write_text(json.dumps(result,indent=2,default=str))
print(json.dumps(result,indent=2,default=str))

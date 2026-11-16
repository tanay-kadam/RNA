import json
from pathlib import Path
import zipfile
import pandas as pd
raw=Path('data/raw/followup_pilots_20261111')
out={}
f=pd.read_csv(raw/'frameshift.csv')
out['frameshift_references']=f.loc[f.subset=='fsmain',['fsevent','changes','varseq162','gfpm_wt','numberreadsm_wt','peaksm_wt']].fillna('').to_dict('records')
with zipfile.ZipFile(raw/'decay_training.zip') as z:
    f=pd.read_csv(z.open('TrainingDataset.csv'),usecols=['Index','Design_Group','UTR_Designed_Sequence','RNA_T0_Counts','RNA_T2_Counts','RNA_T4_Counts','RNA_T8_Counts','RNA_T16_Counts','DNA_Counts'])
out['decay_groups']=f.Design_Group.value_counts().to_dict()
out['decay_head']=f.head(2).to_dict('records')
for name in ['splicing_ir.xlsx','splicing_five.xlsx']:
    f=pd.read_excel(raw/name)
    out[name]={'sequence_lengths': f.sequence.str.len().value_counts().to_dict(),'annotated_by_subset':f.groupby('subset')['gene name'].count().to_dict()}
for sheet in ['Table3','Table4','Table7']:
    f=pd.read_excel(raw/'mirror_source3.xlsx',sheet_name=sheet,header=None).fillna('').astype(str)
    out[sheet]=f.values.tolist()
print(json.dumps(out,indent=2,default=str))

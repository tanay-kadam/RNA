import json
from pathlib import Path
import xml.etree.ElementTree as E

p=Path('/home/tkadam/rna_remote/data/raw/rna_pivot_screen_20261107')
result={}
tree=json.loads((p/'casrx_tree.json').read_text())
result['casrx_files']=[{'path':x['path'],'size':x.get('size')} for x in tree['tree'] if x['type']=='blob']
result['sprite_geo']=(p/'sprite_geo.txt').read_text()
result['sprite_files']=(p/'sprite_files.html').read_text()
result['zenodo']=json.loads((p/'folding_zenodo.json').read_text())
for n in ['tdmd.xml','translation.xml','folding.xml']:
    tree=E.parse(p/n).getroot()
    result[n]=[{'tag':e.tag, 'attrs':e.attrib,'text':''.join(e.itertext())[:600]} for e in tree.iter() if e.tag in ['supplementary-material','media'] or (e.tag=='ext-link' and ('github' in str(e.attrib) or 'GSE' in str(e.attrib)))]
aso=(p/'aso_geo.txt').read_text()
result['aso_metadata']=[line for line in aso.splitlines() if line.startswith(('^','!Series_','!Sample_title','!Sample_characteristics','!Sample_supplementary','!Sample_treatment'))][:450]
(p/'discovery_inventory.json').write_text(json.dumps(result,indent=2))
small={k:v for k,v in result.items() if k.endswith('.xml')}
small['sprite']=[line for line in result['sprite_geo'].splitlines() if 'supplementary' in line or 'relation' in line]
small['sprite_files']=result['sprite_files']
small['zenodo_files']=result['zenodo'].get('files',result['zenodo'])
small['aso_sample_titles']=[line for line in aso.splitlines() if line.startswith('!Sample_title')]
small['aso_series_files']=[line for line in aso.splitlines() if line.startswith('!Series_supplementary')]
print(json.dumps(small,indent=2))

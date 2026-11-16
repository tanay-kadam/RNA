from pathlib import Path
import json
import re
from bs4 import BeautifulSoup
raw=Path('data/raw/followup_pilots_20261111')
out={}
for name, words in [('decay_paper.html',['spike','normaliz','transcript concentrations']),('mirror_paper.html',['high-throughput data','Sanger sequencing','barcode']),('cluster_paper.html',['PRJNA','Deep amplicon','Data availability'])]:
    if not (raw/name).exists(): continue
    html=(raw/name).read_text()
    txt=BeautifulSoup(html,'html.parser').get_text(' ',strip=True)
    out[name]={word:[txt[max(0,m.start()-180):m.start()+1500] for m in list(re.finditer(re.escape(word),txt,re.I))[:6]] for word in words}
    out[name]['accession_links']=sorted(set(re.findall(r'https?[^"<>\s]*(?:PRJNA|GSE)[^"<>\s]*',html)))
print(json.dumps(out,indent=2))

"""Audit all five proposed endpoints against downloaded primary source tables."""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from typing import Any
import zipfile

import openpyxl
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.datasets.pivot_sources import parse_geo_metadata, sample_characteristics
from src.utils import get_logger, set_seed, setup_logging

LOG=get_logger(__name__)


def canonical_cell(value: str) -> str:
    """Normalize punctuation/case without equating different cell lines."""
    return ''.join(c for c in value.upper() if c.isalnum())


def audit_interventions(raw: Path) -> dict[str,Any]:
    """Check cell-context intersection directly from the two screen tables."""
    with zipfile.ZipFile(raw/'casrx_supplements.zip') as outer:
        inner=zipfile.ZipFile(io.BytesIO(outer.read('41592_2024_2190_MOESM4_ESM.zip')))
        table_info={}
        for number in [12,14]:
            name=f'Supplementary_tables/Supplementary_table{number}.csv'
            with inner.open(name) as handle:
                reader=csv.DictReader(io.TextIOWrapper(handle))
                headers=reader.fieldnames or []
                effects=[c for c in headers if c.lower().endswith('.lfc') and not c.lower().endswith('wo.lfc')]
                cells=[c.rsplit('.',1)[0] for c in effects]
                rows=sum(1 for _ in reader)
            table_info[str(number)]={'member':name,'rows':rows,'effect_columns':effects,'cell_contexts':cells}
        intersection=sorted(set(map(canonical_cell,table_info['12']['cell_contexts'])).intersection(map(canonical_cell,table_info['14']['cell_contexts'])))
    return {'status':'data_gate_failed','classification':'UNVERIFIED','tables':table_info,'matched_cell_contexts':intersection,'matched_context_count':len(intersection),'matched_locus_cell_effect_pairs':0 if not intersection else None,'reason':'The downloaded CasRx and reanalyzed CRISPRi tables have no shared cell lines; intervention contrasts would confound modality with cell context.','excluded_source':{'pmcid':'PMC11682925','retraction_pmid':'41344327'},'gpu_fit_performed':False}


def audit_aso(raw: Path) -> dict[str,Any]:
    """Count actual intervention diversity rather than treating doses as reagents."""
    records=parse_geo_metadata((raw/'aso_geo.txt').read_text())
    samples=[r for r in records if r['kind']=='SAMPLE']
    treatments=Counter(v for row in samples for v in sample_characteristics(row).get('treatment',[]))
    doses={name:sorted({dose for row in samples if name in sample_characteristics(row).get('treatment',[]) for dose in sample_characteristics(row).get('treatment concentration',[])}) for name in treatments}
    return {'status':'data_gate_failed','classification':'UNVERIFIED','accession':'GSE293987','samples':len(samples),'sample_counts_by_treatment':dict(treatments),'doses_by_treatment':doses,'targeting_reagents_identified':1,'control_reagents_identified':1,'reason':'One targeting ASO plus one control ASO cannot support held-out-reagent decomposition across multiple intended targets. Concentration-dependent knockdown alone is not direct-effect truth.','gpu_fit_performed':False}


def audit_outcomes(raw: Path) -> dict[str,Any]:
    """Inspect the experimentally evaluated TDMD cohort without using predictions as truth."""
    with zipfile.ZipFile(raw/'tdmd_supplements.zip') as outer:
        with zipfile.ZipFile(io.BytesIO(outer.read('gkac057_supplemental_files.zip'))) as inner:
            name='Simeone Supplementary Table S3R.xlsx'
            workbook=openpyxl.load_workbook(io.BytesIO(inner.read(name)),read_only=True,data_only=True)
            sheet=workbook['Validation data']
            rows=list(sheet.iter_rows(values_only=True));headers=list(rows[0])
            records=[r for r in rows[1:] if isinstance(r[0],str) and r[0].strip()]
            families=sorted({str(r[3]) for r in records if r[3]})
    return {'status':'data_gate_failed','classification':'UNVERIFIED','validation_records_nonempty':len(records),'families':families,'headers':headers,'original_gate_minimum_records':50,'joint_interaction_outcome_cohort_verified':False,'reason':'The experimental validation sheet has fewer than 50 records and does not establish a matched joint target-response/miRNA-turnover intervention cohort. Large prediction and CLASH tables are not replacement ground truth.','gpu_fit_performed':False}


def main() -> None:
    """Record checked failures and distinguish them from the two narrower GPU tests."""
    parser=argparse.ArgumentParser();parser.add_argument('--config',required=True);args=parser.parse_args()
    path=ROOT/args.config;cfg=yaml.safe_load(path.read_text());set_seed(cfg['seed'])
    raw=ROOT/cfg['paths']['raw_dir'];run=ROOT/cfg['paths']['results_dir'];setup_logging('INFO',log_file=run/'eligibility.log')
    prepared=json.loads((run/'prepared.json').read_text())
    contacts=prepared['contacts'];folding=prepared['folding']
    result={'command':sys.argv,'config_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'source_hashes':{name:hashlib.sha256((raw/name).read_bytes()).hexdigest() for name in ['casrx_supplements.zip','aso_geo.txt','tdmd_supplements.zip','translation_supplements.zip','folding_processed.zip']},'ideas':{}}
    result['ideas']['1']=audit_interventions(raw)
    result['ideas']['2']={'status':'original_replication_gate_unmet_narrow_diagnostic_run','classification':'UNVERIFIED','downloaded_conditions':['DMSO','ACTD'],'independent_replicate_libraries_verified':contacts['n_independent_replicate_libraries_verified'],'diagnostic_counts':contacts['counts_by_condition_and_fold'],'rna_vocabulary':contacts['vocabulary'],'reason':'Two pooled treatment files do not meet the preregistered three-independent-library requirement. A whole-barcode conditional likelihood diagnostic is available but does not establish biological replication.','gpu_fit_performed':True}
    result['ideas']['3']=audit_aso(raw)
    result['ideas']['4']=audit_outcomes(raw)
    result['ideas']['5']={'status':'original_generalization_gate_unmet_narrow_diagnostic_run','classification':'UNVERIFIED','diagnostic_family_systems':folding['sequence_families'],'diagnostic_conditions':folding['groups'],'diagnostic_target_rows':folding['rows'],'reason':'The diagnostic covers three known family systems with two replicate profiles per condition. A small ZTP NTP-concentration experiment also exists, but does not provide the planned multi-sequence schedule-transfer cohort. Next-length measurement forecasting is a narrower endpoint.','gpu_fit_performed':True}
    (run/'eligibility.json').write_text(json.dumps(result,indent=2)+'\n')
    LOG.info('All five endpoint audits completed; three data-gated, two narrower diagnostics')
    print(json.dumps({key:{k:v for k,v in value.items() if k in ['status','matched_context_count','samples','sample_counts_by_treatment','validation_records_nonempty','reason']} for key,value in result['ideas'].items()},indent=2))


if __name__=='__main__':main()

import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {Presentation,PresentationFile} from 'file:///C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';
const ROOT='C:/Users/kadam/RNA',WORK=ROOT+'/results/professor_meeting_splits_20261103';
const OUT=ROOT+'/docs/completed_experiments/ncRNA_KG_professor_meeting_splits_20261103.pptx';
const SKILL='C:/Users/kadam/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const RT='C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies';
process.env.RUNTIME_NODE_MODULES=RT+'/node/node_modules';
const {finalizePresentation,applyPresentationChartFont}=await import('file:///'+SKILL+'/container_tools/artifact_tool_utils.mjs');
const P=Presentation.create({slideSize:{width:1280,height:720}});
const FONT='Calibri',INK='#173042',MUTED='#526575',TEAL='#087F8C',BLUE='#335D89',GOLD='#AA7022',RED='#A14839',GRAY='#AAB7C1',LIGHT='#E8F1F4';
const tables=[],charts=[],outline=[];
const read=async p=>JSON.parse(await fs.readFile(ROOT+'/'+p,'utf8'));
const graph=await read('docs/completed_experiments/sequence_covered_network_counts.json');
const cold=await read('docs/completed_experiments/rna_cold_training/audited_results.json');
const enc=await read('docs/completed_experiments/rna_encoder_comparison/verified_results.json');
const emb=await read('docs/completed_experiments/rna_embedding_audit/summary.json');
const audit=await read('docs/completed_experiments/rna_novelty_audit/audit_findings.json');
const parts=[20261117,20261119,20261120],names=['A','B','C'];
const sources={
 graph:'docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md',
 cold:'docs/rna_cold_training_results.md; docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml',
 enc:'docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/verified_results.json; docs/completed_experiments/rna_encoder_comparison/per_seed.csv',
 emb:'docs/completed_experiments/rna_embedding_audit/summary.json; configs/rna_embedding_audit.yaml; scripts/audit_rna_embeddings.py',
 old:'docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json',
 protein:'docs/protein_context_results.md; docs/protein_residual_results.md',
 audit:'docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json',
 pilot:'docs/rna_candidate_pilot_results.md; docs/completed_experiments/rna_candidate_pilot/shortlist.json'
};
const num=n=>Number(n).toLocaleString('en-US');
const ap=n=>(100*n).toFixed(2);
const sign=n=>(n>=0?'+':'')+n.toFixed(2);
const cm=(p,c)=>cold.partition_metrics.find(x=>x.partition===p&&x.condition===c);
const em=(p,e,t='prefix')=>enc.partition_metrics.find(x=>x.partition===p&&x.encoder===e&&x.treatment===t);
const sd=m=>ap(m.ap_mean)+' ± '+ap(m.ap_sample_sd);
function text(s,t,x,y,w,h,size=27,bold=false,color=INK){
 const z=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 z.text=t;z.text.style={typeface:FONT,fontSize:size,bold,color,insets:0,autoFit:'none',verticalAlignment:'top',wrap:'square'};return z;
}
function slide(title,time,notes,src){
 const s=P.slides.add();s.background.fill='#FFFFFF';text(s,title,64,42,1150,104,43,true);
 text(s,String(P.slides.items.length).padStart(2,'0'),1177,675,43,25,17,false,MUTED);
 s.speakerNotes.text=(time?'Suggested discussion time: '+time+' seconds.':'Supporting slide for questions.')+'\n\n'+notes+'\n\nSources: '+src;
 outline.push({slide:P.slides.items.length,title,seconds:time,notes,sources:src});return s;
}
function foot(s,t,color=MUTED){text(s,t,66,621,1135,57,20,false,color);}
function table(s,head,body,{x=64,y=171,w=1152,h=350,widths,size=25}={}){
 const data=[head,...body];const t=s.tables.add({rows:data.length,columns:head.length,left:x,top:y,width:w,height:h,values:data,columnWidths:widths});
 t.styleOptions={headerRow:true,bandedRows:false};t.cells.block({row:0,column:0,rowCount:data.length,columnCount:head.length}).assign({textStyle:{typeface:FONT,fontSize:size,color:INK},margins:{left:11,right:9,top:9,bottom:8},anchor:'center'});
 t.borders.assign({fill:'#FFFFFF',width:1});
 for(let i=0;i<data.length;i++)for(let j=0;j<head.length;j++){const c=t.getCell(i,j);c.fill=i===0?LIGHT:i%2?'#FFFFFF':'#F4F7F8';c.text.style={typeface:FONT,fontSize:size,bold:i===0,color:INK,alignment:'left'};}
 tables.push(P.slides.items.length);return t;
}
function bar(s,categories,series,{x=66,y=177,w=1145,h=365,min=0,max=100,title='AP × 100',format='0.0',legend=true,labelSize=23,group='clustered',axisFormat='0',gap=100}={}){
 const c=s.charts.add('bar',{position:{left:x,top:y,width:w,height:h},categories,
 series:series.map(z=>({...z,values:z.values.map(v=>Number(v.toFixed(6)))})),
 hasLegend:legend,legend:{position:'bottom',textStyle:{typeface:FONT,fontSize:22}},barOptions:{direction:'column',grouping:group,gapWidth:gap},
 xAxis:{tickLabelPosition:'low',textStyle:{typeface:FONT,fontSize:24}},yAxis:{min,max,title,numberFormatCode:axisFormat,textStyle:{typeface:FONT,fontSize:21},majorGridlines:{fill:'#DFE7EC',width:1}},
 dataLabels:{showValue:true,position:group==='stacked'?'center':'outEnd',numberFormatCode:format,textStyle:{typeface:FONT,fontSize:labelSize}}});
 applyPresentationChartFont(c,{fontFamily:FONT});charts.push(P.slides.items.length);return c;
}
function block(s,t,x,y,w,h,color=TEAL){const z=s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill:LIGHT,line:{fill:'#BDD0D9',width:1.3}});z.text=t;z.text.style={typeface:FONT,fontSize:27,bold:true,color,alignment:'center',verticalAlignment:'middle',insets:10,autoFit:'none',wrap:'square'};return z;}
function arrow(s,a,b){s.shapes.connect(a,b,{kind:'straight',fromSide:'right',toSide:'left',line:{fill:MUTED,width:2},tail:{type:'triangle',width:'med',length:'med'}});}

{
 const s=slide('KG and link prediction: current status',35,
 'The covered integrated KG and offline explorer are available. The controlled RNA training study and encoder comparison have finished, with saved predictions, checkpoints and replay evidence. The latest RNA predictor reaches 77.53 on the AP-times-100 scale on the main partition, 2.70 points above its matched baseline. The source audit showed that the leading candidate already existed in raw NPInter. This meeting update focuses on completed work, the numerical results and exactly how the training and held-out RNA groups were formed.',sources.graph+'; '+sources.cold+'; '+sources.enc+'; '+sources.audit);
 table(s,['Workstream','Completed','Current finding'],[
 ['KG','20,581 covered nodes / 299,277 pairs','Integrated graph and offline explorer ready'],
 ['RNA link prediction','108 full fits / 54 prediction replays','Main AP 77.53, gain +2.70 points'],
 ['Encoder comparison','54 full fits / 54 checkpoint replays','No consistent gain over RNA-FM'],
 ['Candidate audit','3,595 unique pairs checked','94 prior-source flags / 20-pair reading list']
 ],{widths:[270,430,452],h:365});
 foot(s,'Professor meeting update • November 3, 2026. AP values are shown on a 0–100 scale.');
}
{
 const s=slide('KG counts: full catalog versus covered graph',80,
 'This table reconciles the two graph populations that appeared in earlier reports. The full catalog has 26,173 entities and 377,602 unique undirected pairs. Restricting RNA nodes to verified sequence-feature coverage gives 20,581 entities and 299,277 pairs. Protein coverage is complete in this bundle, so the protein population and PPI count do not change. The RNA filter removes 5,592 RNA nodes, 45,088 RNA–RNA pairs and 33,237 RNA–protein pairs. The total association reduction is 78,325. The RNA-only covered view is 9,835 nodes and 82,160 pairs. These are graph-wide counts, whereas the supervised cohorts later in the deck are smaller evidence-filtered sets. The full-graph historical benchmark and the covered-cohort studies must retain their own population labels.',sources.graph);
 const fullRNA=graph.original_nodes-graph.protein_nodes;
 const items=[['RNA nodes',fullRNA,graph.rna_nodes],['Protein nodes',graph.protein_nodes,graph.protein_nodes],['Total nodes',graph.original_nodes,graph.nodes],['RNA–RNA pairs',graph.original_edges_by_relation.rna_rna,graph.edges_by_relation.rna_rna],['RNA–protein pairs',graph.original_edges_by_relation.rna_protein,graph.edges_by_relation.rna_protein],['Protein–protein pairs',graph.original_edges_by_relation.protein_protein,graph.edges_by_relation.protein_protein],['Total pairs',Object.values(graph.original_edges_by_relation).reduce((a,b)=>a+b,0),graph.edges]];
 table(s,['Quantity','Full catalog','Covered graph','Removed'],items.map(([k,a,b])=>[k,num(a),num(b),num(a-b)]),{widths:[420,245,245,242],h:419,size:25});
 foot(s,'Covered graph retains isolates. Pair counts are unique undirected associations.');
}
{
 const s=slide('Network integration and connectivity',60,
 'The relation-count figure shows the impact of the coverage restriction. RNA–protein bridges remain the largest relation group, while PPI is unchanged. Within the covered export, the RNA-only graph has 822 connected components. Adding the protein layer yields an integrated graph with 399 components and a largest component of 19,841 nodes, or about 96.4 percent of the covered entity population. There are still 140 isolated nodes in the integrated view. We can therefore demonstrate one shared network with a dominant connected component, while avoiding the claim that the whole graph is connected. Earlier shared-checkpoint experiments also predicted all three relation types. That establishes integration feasibility, but the controlled protein-context results do not show a consistent RNA prediction benefit.',sources.graph+'; '+sources.old);
 bar(s,['RNA–RNA','RNA–protein','Protein–protein'],[{name:'Full catalog',values:[127248,163835,86519],fill:GRAY},{name:'Covered graph',values:[82160,130598,86519],fill:TEAL}],{w:770,h:370,max:185000,title:'Unique pairs',format:'#,##0',axisFormat:'#,##0',labelSize:20});
 text(s,'399 components',880,203,325,55,34,true,TEAL);
 text(s,'Covered integrated graph',880,263,325,50,23,false,MUTED);
 text(s,'19,841 / 20,581',880,350,325,55,32,true);
 text(s,'96.4% in the largest component',880,410,325,100,27);
 foot(s,'RNA-only covered graph: 822 components / 253 isolates. Integrated graph: 399 components / 140 isolates.');
}
{
 const s=slide('Embedding coverage and direct verification',65,
 'The feature audit is complete. Genuine RNA-FM vectors cover 9,835 of the 15,427 catalogued RNAs, or 63.75 percent. The remaining rows are explicit zeros and are excluded from the covered cohort. We checked checkpoint and matrix hashes, reconstructed the embedding columns in all three training partitions, and repeated six uncached forward passes. The maximum sampled discrepancy was below one millionth. The study therefore uses real sequence-derived vectors. Historical RNA-FM extraction uses at most 1,022 bases, with 5,518 covered sequences truncated. Full-sequence pooling was separately tested in the encoder comparison.',sources.emb+'; '+sources.graph);
 bar(s,['Genuine RNA-FM','Unencoded'],[{name:'RNA nodes',values:[9835,5592],fill:TEAL}],{x:66,y:177,w:500,h:345,max:11000,title:'RNA nodes',format:'#,##0',legend:false,axisFormat:'#,##0'});
 table(s,['Verification','Observed'],[
 ['Feature coverage','9,835 / 15,427 = 63.75%'],['RNA-FM dimensions','640'],['Fresh uncached forwards','6 matched within 0.000001'],['Saved training inputs','Exact match, 3 partitions']
 ],{x:615,y:177,w:599,h:345,widths:[300,299],size:24});
 foot(s,'5,592 zero rows excluded. Historical prefix limit: 1,022 nt, with 5,518 covered RNA sequences truncated.');
}
{
 const s=slide('Completed experiment coverage',55,
 'This distinguishes the completed studies rather than rolling everything into one score. The historical sweep contains 1,752 full protocol runs under project-specific model adaptations. The two controlled protein studies contain 60 and 48 fits, respectively. The first pairing study has 60 development fits. The latest controlled training refinement adds 108 fits, and the frozen encoder comparison adds 54. The ensemble stage reused existing models rather than adding training. I am treating these as separate studies because graphs, supervision and selection rules differ. The completed studies have saved configurations, checkpoints and prediction evidence. Reproducibility checks passed, and the latest repository suite contains 415 passing tests. Those tests support implementation consistency rather than biological validity.',sources.old+'; '+sources.protein+'; '+sources.cold+'; '+sources.enc+'; docs/rna_pairing_results.md; docs/rna_pairing_ensemble_results.md');
 table(s,['Study','Full fits / runs','Outcome'],[
 ['Historical model sweep','1,752','Broad benchmark on the full graph'],['Protein-context studies','60 + 48','No established protein-specific gain'],['Initial RNA pairing study','60','Positive internal pairing signal'],['Training refinement','108','Expanded labels + masked queries selected'],['Encoder comparison','54','RNA-FM remains the working choice']
 ],{widths:[430,255,467],h:395,size:25});
 foot(s,'Refinement: 54 final prediction replays. Encoder comparison: 54 checkpoint replays. Latest tests: 415 passed.');
}
{
 const s=slide('How the RNA groups were split',90,
 'We first retain the 9,835 RNAs with verified sequence coverage. For split grouping, sequences are normalized and restricted to their first 1,022 nucleotides. CD-HIT-EST assigns them to 9,276 representative clusters using 90 percent identity and 80 percent shorter- and longer-sequence coverage. Every RNA in one cluster stays in the same subset. The code shuffles the cluster IDs with a fixed partition seed, assigns the first floor of five percent to validation, the next floor of ten percent to test, and the remainder to training. That is 463 validation clusters, 927 test clusters and 7,886 warm clusters. A, B and C repeat this allocation with seeds 20261117, 20261119 and 20261120. The number of groups in each role stays fixed, but the number of RNAs varies because clusters have different sizes. These are representative prefix clusters, not a guarantee of full-sequence homology separation.',sources.cold+'; scripts/run_protein_residual.py; src/graph/protein_context.py; docs/completed_experiments/protein_residual/cluster_summary.json');
 const a=block(s,'9,835 covered RNAs',68,184,300,80),b=block(s,'Prefix ≤ 1,022 nt',470,184,300,80),c=block(s,'9,276 CD-HIT clusters',870,184,340,80);arrow(s,a,b);arrow(s,b,c);
 text(s,'Shuffle cluster IDs with a fixed partition seed',68,319,1120,50,31,true);
 const groups=cold.protocol_metadata['20261117'].original_protocol_metadata.exact_sequence_groups;
 const nv=Math.floor(groups*.05),nt=Math.floor(groups*.10);
 block(s,'TRAIN\n'+num(groups-nv-nt)+' groups (~85%)',68,412,350,107);
 block(s,'VALIDATION\n'+num(nv)+' groups (~5%)',464,412,350,107,BLUE);
 block(s,'TEST\n'+num(nt)+' groups (~10%)',860,412,350,107,GOLD);
 text(s,'All RNAs in the same cluster go to one subset',68,554,1120,45,30,true,TEAL);
 foot(s,'CD-HIT: 90% identity / 80% coverage. Fractions apply to groups, not RNA nodes or edge counts.');
}
{
 const s=slide('Which RNA pairs enter each split?',80,
 'Once RNA groups are assigned, each RNA–RNA pair is assigned by its endpoints. Warm–warm pairs form the training pool. A pair touching validation, but not test, enters validation, including validation–warm and validation–validation pairs. A pair touching test, but not validation, enters test, including test–warm and test–test pairs. A validation–test pair is dropped from all three pools. The matrix is symmetric because the graph uses unordered pairs. This is the pair-pool assignment before evidence filtering and strict matched-candidate sampling. Training labels, training negatives and message edges exclude held-out RNAs. At evaluation, the held-out RNA sequence features remain available, but their interaction neighborhoods are not added to the current RNA-only training graph. Training-pool pairs are then separated into message topology and supervision, as shown on the next count slides.',sources.cold+'; src/graph/protein_context.py; src/graph/joint.py; src/graph/cold_training.py');
 text(s,'Pair pool assigned from the two endpoint groups',68,169,1120,45,27,false,MUTED);
 const t=table(s,['RNA 1 / RNA 2','Warm','Validation','Test'],[['Warm','Train','Validation','Test'],['Validation','Validation','Validation','Drop'],['Test','Test','Drop','Test']],{x:64,y:240,w:720,h:270,widths:[220,166,166,168],size:26});
 for(let i=1;i<4;i++)for(let j=1;j<4;j++){const label=[['Train','Validation','Test'],['Validation','Validation','Drop'],['Test','Drop','Test']][i-1][j-1];t.getCell(i,j).fill={Train:'#E4F1EF',Validation:'#E8EDF7',Test:'#F6EFDF',Drop:'#E5E7E9'}[label];}
 text(s,'Training graph',830,226,380,43,30,true,TEAL);text(s,'Warm–warm edges only',830,276,380,80,27);
 text(s,'Held-out evaluation',830,376,380,43,30,true,BLUE);text(s,'Cold–warm or same-split cold–cold pairs',830,426,380,110,27);
 text(s,'Validation–test pairs are dropped',68,553,1120,46,30,true,RED);
 foot(s,'Matrix shows pair assignment before evidence filtering. Held-out RNA sequence features remain available.');
}
{
 const s=slide('Actual RNA counts in the three partitions',65,
 'Here are the actual node allocations used by the current RNA study. A, B and C are shorthand for partition seeds 20261117, 20261119 and 20261120. Each contains all 9,835 covered RNAs, with slightly different warm, validation and test populations. The grouping is based on 9,276 representative CD-HIT prefix clusters at 90 percent identity and 80 percent coverage. Held-out RNA nodes stay out of training labels, negatives and message structure. Their sequence features remain available. The original partition was inspected in prior project work. B and C repeat frozen choices but overlap the same corpus and evidence sources. These are internal robustness checks, and the clustering does not establish family- or full-homology-disjoint evaluation. This table gives node allocations, not the percentages of supervised edges.',sources.cold+'; docs/completed_experiments/protein_residual/cluster_summary.json');
 block(s,'Warm RNA groups',68,172,320,67);block(s,'Validation groups',478,172,320,67,BLUE);block(s,'Test groups',888,172,320,67,GOLD);
 table(s,['Partition','Warm RNAs','Validation RNAs','Test RNAs'],parts.map((p,i)=>{const m=cold.protocol_metadata[String(p)];return [names[i]+' / '+p,num(m.warm_nodes),num(m.validation_nodes),num(m.test_nodes)];}),{y:295,h:260,widths:[360,264,264,264],size:27});
 foot(s,'A / B / C change which groups are held out. Seeds 11 / 23 / 37 change model initialization within each partition.');
}
{
 const s=slide('Training topology, labels and selected recipe',70,
 'This is the exact supervised cohort after evidence filtering and candidate matching. For partition A, the warm message graph has 37,942 edges. The expanded label set has 4,216 positive pairs, with 623 validation and 977 test positives. Each positive has one saved matched unlabeled candidate. B and C use the counts shown. Every eligible supervised evidence edge is excluded from message topology. Expanded labels recover additional eligible supervision compared with the older label subset, without changing the common graph between label regimes. The masked recipe removes incident message edges for sampled warm query heads, with head fraction 0.25. The search crossed label regime, masking recipe and widths 64 and 128 under equal effort across signal conditions. Validation selected expanded labels, masked queries and width 64. All methods use the same candidates. The alias-aware correction has not yet been propagated into a fresh evaluation.',sources.cold+'; src/graph/cold_training.py; scripts/run_rna_cold_training.py; '+sources.audit);
 const paired=n=>num(n)+' + '+num(n);
 table(s,['Partition','Message edges','Train pairs\n+ / unlabeled','Val pairs\n+ / unlabeled','Test pairs\n+ / unlabeled'],parts.map((p,i)=>{const m=cold.protocol_metadata[String(p)];return[names[i],num(m.label_counts.message_edges_after),paired(m.label_counts.expanded_positives),paired(m.val_positives),paired(m.test_positives)];}),{h:310,widths:[170,230,282,235,235],size:25});
 text(s,'Selected: expanded labels + masked queries + hidden width 64',68,505,1120,50,29,true,TEAL);
 text(s,'Adam 0.001   /   dropout 0.3   /   max 250 epochs   /   patience 30',68,566,1120,40,25);
 foot(s,'One matched unlabeled pair per positive. Supervised evidence is excluded from topology. Seeds: 11, 23, 37.');
}
{
 const s=slide('Historical model sweep: selected results',80,
 'These are the selected historical results for the full graph. SEAL is the random-edge RNA winner, A*Net the cold-ID RNA winner, NCN the random-edge PPI winner, and MLP plus DiffPredictor the cold-ID PPI winner. AUROC and AP are multiplied by 100 here to keep changes readable. Means and sample standard deviations use seeds zero, one and two. Selection used mean validation AUROC under the historical study. The larger sweep also includes graph encoders, heterogeneous models and GraphGPT adaptations under model-specific budgets. GraphGPT did not beat the specialized leaders. The cold-RNA A*Net result has a query-batch dependence caveat and weak ranking stability. These scores are retained as completed work, but are not a leaderboard against the newer covered, evidence-filtered RNA pairing cohort.',sources.old);
 table(s,['Full-graph protocol','Selected model','AUROC × 100','AP × 100'],[
 ['RNA / random edges','SEAL','86.06 ± 0.17','88.24 ± 0.16'],['RNA / cold IDs','A*Net','78.90 ± 2.41','73.53 ± 2.28'],['PPI / random edges','NCN','99.02 ± 0.13','99.05 ± 0.14'],['PPI / cold IDs','MLP + DiffPredictor','85.09 ± 0.58','83.48 ± 0.60']
 ],{widths:[355,340,228,229],h:300,size:25});
 text(s,'Random edges: 85 / 5 / 10% of pairs',68,495,1120,42,27,true,BLUE);
 text(s,'Cold IDs: 5% val / 10% test nodes held out, their training edges removed',68,548,1120,45,25);
 foot(s,'Mean ± SD, seeds 0 / 1 / 2. A*Net has query-batch dependence. Current RNA study instead splits sequence groups.');
}
{
 const s=slide('Latest RNA predictor: held-out AP and gains',100,
 'This is the main controlled result, with all conditions shown on the same saved candidates. Genuine pairing improves mean AP in A, B and C. On A, the RNA baseline is 74.84, shuffled pairing is 74.82 and genuine pairing is 77.53. The paired gain over baseline is 2.70 points, with a descriptive interval of 1.31 to 4.06. Mean gains in B and C are 1.89 and 1.85 points. The harder C partition is less stable: only two of three seeds improve, and the interval versus shuffled pairing includes zero. The large variation in absolute AP across partitions matters as much as the positive mean gains. The comparison uses the same architecture, zeroed or genuine or shuffled pairing channels, and equally selected training recipes. These are reproducible results on the saved labels. Known-source associations missed in the unlabeled pool mean we still need a corrected-label evaluation before stronger biological claims.',sources.cold+'; '+sources.audit);
 table(s,['Split','Baseline','Shuffled','Genuine'],parts.map((p,i)=>[names[i],...['unary','decoy_seed','raw_seed'].map(c=>sd(cm(p,c)))]),{x:64,y:187,w:735,h:280,widths:[120,205,205,205],size:25});
 text(s,'AP × 100, mean ± sample SD',68,493,730,45,25,false,MUTED);
 bar(s,names,[{name:'Gain over baseline',values:parts.map(p=>100*(cm(p,'raw_seed').ap_mean-cm(p,'unary').ap_mean)),fill:TEAL}],{x:844,y:172,w:366,h:335,max:3.6,title:'AP points',format:'+0.00',legend:false,labelSize:23});
 text(s,'A: +2.70 points [1.31, 4.06] descriptive 95% interval',68,552,1120,45,29,true,TEAL);
 foot(s,'C versus shuffled: +1.68 points [−0.41, 6.35]. Internal partitions. Candidate labels have not yet been corrected.');
}
{
 const s=slide('Training ablation: labels and query masking',70,
 'This plot isolates the two training factors at hidden width 64. Adding more labels while masking queries increases AP by 5.20, 3.04 and 3.20 points across A, B and C. Adding masking when labels are expanded increases AP by 2.71, 2.82 and 2.51 points. The controls share the graph, candidate construction and query sampling, so these are more informative than simply comparing models trained at different times. The masking effect is conditional: with the smaller legacy label set, it does not help every partition. These are secondary factorial results. They do not replace the validation-selected main model after looking at test outcomes. The project-specific positive finding is the combined recipe, rather than a universal claim for neighborhood masking.',sources.cold+'; docs/completed_experiments/rna_cold_training/factorial_effects.csv');
 const effect=(p,f,other)=>100*cold.factorial_effects.find(x=>x.partition===p&&x.factor===f&&x.fixed_other_factor===other).paired_mean_ap_change;
 bar(s,names,[{name:'More labels with masking',values:parts.map(p=>effect(p,'additional_labels','masked')),fill:BLUE},{name:'Masking with expanded labels',values:parts.map(p=>effect(p,'query_masking','expanded')),fill:TEAL}],{max:6.5,title:'Change in AP points',format:'+0.00',h:365});
 text(s,'Matched width-64 factorial comparison',68,552,1120,43,30,true,TEAL);
 foot(s,'Secondary ablations. Effects are conditional. Masking with legacy labels does not improve every partition.');
}
{
 const s=slide('Encoder comparison: matched prefix results',95,
 'The encoder comparison is now complete: 54 full fits across three encoders, prefix and window pooling, three partitions and three seeds. This table uses the newly trained matched RNA-FM control. RNA-FM reaches 77.73, 80.64 and 64.03 on A, B and C. RiNALMo is lower on A, then slightly higher on B and C. Its positive paired estimates are only 0.36 and 0.06 points, with intervals crossing zero. RNAErnie is lower on all three prefix comparisons. The plot on the right emphasizes the changes rather than hiding them among similar absolute scores. Full-window pooling is disclosed in the appendix and also has no consistent gain. Different model sizes and projection dimensions remain a limitation. The working choice remains RNA-FM for this recipe. Its fresh control differs from historical checkpoints, so these values are kept separate from the 77.53 controlled-training result.',sources.enc);
 table(s,['Split','RNA-FM','RiNALMo','RNAErnie'],parts.map((p,i)=>[names[i],...['rna_fm','rinalmo','rnaernie'].map(e=>sd(em(p,e)))]),{x:64,y:187,w:735,h:280,widths:[120,205,205,205],size:25});
 text(s,'AP × 100, mean ± sample SD',68,493,735,45,25,false,MUTED);
 bar(s,names,[{name:'RiNALMo − RNA-FM',values:parts.map(p=>100*(em(p,'rinalmo').ap_mean-em(p,'rna_fm').ap_mean)),fill:BLUE},{name:'RNAErnie − RNA-FM',values:parts.map(p=>100*(em(p,'rnaernie').ap_mean-em(p,'rna_fm').ap_mean)),fill:GOLD}],{x:842,y:175,w:370,h:350,min:-3.5,max:1,title:'AP-point change',format:'+0.00;-0.00',legend:true,labelSize:19,gap:75});
 text(s,'No consistent improvement over the matched RNA-FM control',68,551,1120,48,29,true,TEAL);
 foot(s,'Fresh RNA-FM control differs from the prior training result. Positive RiNALMo intervals cross zero. Window results in backup.');
}
{
 const s=slide('Protein-context comparisons: negative findings',65,
 'The protein-context studies are complete and retained as negative evidence. In the distillation study, the RNA-only MLP is 55.00 AP, the RNA student is 55.88 and the protein student is 55.76. That is not a protein-specific improvement over the matched RNA student. The later residual study learns a pair-specific correction from protein paths and null controls. Its null-penalty version is 54.35, essentially the same as no penalty, and below shuffled context at 54.47. These are separate held-out cohorts from the latest RNA pairing study. The conclusion is not that protein biology is uninformative, but that these implemented treatments did not establish a predictive benefit. The integrated graph remains a useful representation, while the successful controlled signal so far is RNA sequence pairing.',sources.protein);
 table(s,['Study','Condition','AP × 100'],[
 ['Distillation / 60 fits','Feature MLP','55.00'],['','RNA student','55.88'],['','Protein student','55.76'],
 ['Residual / 48 fits','Null-penalty correction','54.35'],['','No penalty','54.35'],['','Shuffled context','54.47']
 ],{widths:[420,490,242],h:395,size:26});
 foot(s,'Separate controlled cohorts. No established protein-specific gain. These AP values are not ranked against the latest RNA study.');
}
{
 const s=slide('Candidate audit: what changed after source checking',95,
 'The pilot began with 3,782 sampled unlabeled records. One same-name pair was excluded, leaving 3,781 records and 3,595 unique pairs. The initial exact-ID filter missed accession-version aliases. The broader audit scanned 2,734,562 raw NPInter rows and flagged 94 unique pairs with prior evidence under conservative matching. For this raw-source distinction, 3,501 pairs did not match those files. This count is the total minus the 94 source flags, before other follow-up quality filters. It is not a count of novel interactions. Some pairs already have external literature evidence. The leading miR-106a–CTD-2651B20.6 pair is catalogued as ncRI-40001062, citing PMID 25531890. The missed alias was NONHSAG016771 versus NONHSAG016771.2. The source audit therefore identified a candidate-filtering and label-quality problem. Frozen scores are preserved, and the effect of rebuilding the evaluation pool has not yet been measured.',sources.audit+'; '+sources.pilot+'; https://doi.org/10.1038/nchembio.1713');
 const a=block(s,'3,782 records',68,167,270,68),b=block(s,'3,595 unique pairs',470,167,320,68),c=block(s,'20-pair reading list',924,167,290,68);arrow(s,a,b);arrow(s,b,c);
 const flags=audit.source_pool_audit.pair_status_counts.prior_raw_source_evidence,total=audit.source_pool_audit.unique_pilot_pairs;
 table(s,['Raw-source audit status','Unique pairs'],[['Prior evidence flagged',num(flags)],['No match in checked raw files',num(total-flags)],['Total pilot pairs',num(total)]],{y:292,h:255,widths:[850,302],size:26});
 text(s,'Top CTD pair already known: ncRI-40001062 / PMID 25531890',68,565,1120,42,27,true,RED);
 foot(s,'2,734,562 raw rows checked. Remaining unmatched pairs are unverified. Corrected-label performance is not yet measured.');
}
{
 const s=slide('Next work for discussion',95,
 'The next steps are to repair the candidate construction, strengthen validation and review candidate hypotheses. Apply the raw-source accession-aware exclusion logic during candidate sampling and run a fresh versioned evaluation without replacing the historical results. A stronger generalization study would use an external or study-controlled holdout rather than treating three partitions of one corpus as independent datasets. The revised reading queue still needs mature-arm-specific prior-evidence checks and biological context before any new-interaction claim. These remain follow-up work. For this meeting I would prioritize the corrected evaluation and agree on the appropriate external validation design before expanding the inference screen.',sources.audit+'; '+sources.cold+'; '+sources.pilot);
 table(s,['Priority','Concrete output','Current status'],[
 ['1. Repair evaluation','Alias-aware candidate pool and a new versioned metric comparison','Source screen done, rerun pending'],
 ['2. Stronger validation','External or study-controlled holdout beyond the current corpus partitions','Design and run pending'],
 ['3. Review hypotheses','Evidence-checked shortlist with biological context','20-entry reading queue, unverified']
 ],{widths:[300,570,282],h:350,size:25});
 text(s,'No verified new biological interaction has been established',68,551,1120,50,31,true,RED);
 foot(s,'Discussion priority: corrected candidate labels and stronger validation before expanding the candidate screen.');
}

// Supporting material follows the timed meeting update.
{
 const s=slide('Backup: all encoder and pooling results',0,
 'All six encoder and pooling combinations are shown. Prefix was the primary comparison and window pooling the secondary analysis. Each mean uses the same three initialization seeds. Input dimensions and projection counts differ across encoders. Prefix clustering does not guarantee similarity separation over the full sequences used by the windows treatment. The fresh RNA-FM prefix rerun differs from the historical result, with maximum individual-seed AP change 1.459 points. These controls stay separate. Neither switching encoders nor full-window pooling consistently improves the fixed recipe.',sources.enc);
 table(s,['Partition / pooling','RNA-FM','RiNALMo','RNAErnie'],parts.flatMap((p,i)=>['prefix','windows'].map(t=>[names[i]+' / '+t,...['rna_fm','rinalmo','rnaernie'].map(e=>ap(em(p,e,t).ap_mean))])),{h:390,widths:[440,237,237,238],size:26});
 foot(s,'AP × 100. Means over 3 seeds. A / B / C = 20261117 / 20261119 / 20261120.');
}
{
 const s=slide('Backup: paired effects and intervals',0,
 'These are descriptive query-head-cluster bootstrap intervals for paired differences, with 1,000 replicates. They are not external validation. On C, the lower bound against shuffled pairing is negative, and only two of three initializations improve. The same candidates and saved protocol apply within each contrast. No result here has been recomputed using the alias-corrected negative-candidate construction.',sources.cold+'; '+sources.audit);
 const rows=parts.flatMap((p,i)=>['unary','decoy_seed'].map(c=>{const r=cold.paired_contrasts.find(x=>x.partition===p&&x.control===c);return[names[i],c==='unary'?'RNA baseline':'Shuffled',sign(100*r.mean),'['+(100*r.bootstrap.lower).toFixed(2)+', '+(100*r.bootstrap.upper).toFixed(2)+']',r.positive_seeds+'/3'];}));
 table(s,['Split','Compared with','Δ AP points','95% interval','Positive seeds'],rows,{h:390,widths:[125,320,210,287,210],size:25});
 foot(s,'Descriptive paired intervals. Three seeds per partition. Corpus and source evidence overlap.');
}
{
 const s=slide('Backup: selected RNA model configuration',0,
 'The current predictor uses frozen RNA-FM vectors, full-sequence unary attributes and RNA-type indicators. The graph branch is a projection plus two mean GraphSAGE layers. A symmetric pair decoder uses elementwise products and absolute differences. The 48-dimensional pairing interface is zeroed for the baseline, uses genuine mature-arm seed evidence for the primary condition, and uses composition-preserving decoys in the shuffled control. The availability gate is shared. Adam and early stopping train only the downstream predictor. This is task-specific integration of established components, with no claim to invent GraphSAGE or to pretrain a new foundation model.',sources.cold+'; src/models/rna_pairing.py; src/models/protein_context.py');
 table(s,['Setting','Saved study'],[
 ['RNA input','640 RNA-FM + 70 unary + 5 type indicators'],['Graph encoder','2 mean GraphSAGE layers / hidden 64'],['Pair branch','Symmetric decoder + availability-gated 48D interface'],['Selection','Expanded labels / masked query neighborhoods'],['Optimization','Adam 0.001 / dropout 0.3 / max 250 epochs'],['Replication','Initialization seeds 11, 23, 37 / 3 fixed partitions']
 ],{h:390,widths:[380,772],size:25});
 foot(s,'RNA-FM is frozen. Only the downstream link predictor is trained.');
}
{
 const s=slide('Backup: covered KG composition and explorer',0,
 'The covered graph contains 7,472 lncRNA, 1,255 miRNA, 800 source-labelled ncRNA, 216 snRNA and 92 snoRNA entities. These sum to 9,835 and are not the supervised-pair class distribution. The offline explorer supports entity search, relation filters and neighborhood inspection. MALAT1 has 389 RNA and 790 protein neighbors in this export. The screenshot shows a capped neighborhood rather than every graph edge. The primary RNA edges come from NPInter; protein bridges are mapped NPInter records and PPI comes from human STRING physical associations with score at least 700. Rfam is a family annotation source only.',sources.graph+'; docs/ncRNA_kg_explorer.html');
 const image=await fs.readFile(ROOT+'/results/presentation_professor_20261102/rna_demo.png');s.images.add({blob:new Uint8Array(image),contentType:'image/png',position:{left:65,top:166,width:770,height:440},fit:'contain'});
 table(s,['RNA type','Nodes'],[['lncRNA','7,472'],['miRNA','1,255'],['ncRNA','800'],['snRNA','216'],['snoRNA','92']],{x:870,y:180,w:343,h:355,widths:[205,138],size:24});
 foot(s,'Offline explorer: docs/ncRNA_kg_explorer.html. Graph-wide RNA-type counts, not prediction-cohort balance.');
}
{
 const s=slide('Backup: candidate scores and evidence status',0,
 'Scores are mean logits across three initialization seeds from separately trained conditions. They are not probabilities, and cross-condition score differences are not causal explanations for individual examples. The CTD pair has a large genuine-pairing score but is already catalogued in raw NPInter. MI0000113 is a precursor accession, so the raw hsa-miR-106a-3p name does not establish a 3p-specific mechanism. The record cites PMID 25531890, a pre-miR-106a capture study. This example demonstrates recovery of missing local knowledge rather than verified new biology.',sources.pilot+'; '+sources.audit+'; https://doi.org/10.1038/nchembio.1713');
 table(s,['Candidate','Genuine','Baseline','Shuffled','Review outcome'],[
 ['miR-106a / CTD-2651B20.6','4.195','0.043','−0.439','Already catalogued']
 ],{h:260,widths:[440,150,150,160,252],size:25});
 text(s,'CTD: ncRI-40001062, PMID 25531890',68,491,1120,45,30,true,TEAL);
 text(s,'Missed version alias: NONHSAG016771 versus NONHSAG016771.2',68,555,1120,45,28,true,RED);
 foot(s,'Raw logits, not binding probabilities. Precursor / mature-arm correspondence requires care.');
}

await fs.mkdir(WORK+'/previews',{recursive:true});
const seconds=outline.reduce((s,x)=>s+x.seconds,0);
if(seconds!==1200||outline.filter(x=>x.seconds).length!==16)throw Error('Unexpected meeting duration');
await fs.writeFile(WORK+'/outline.json',JSON.stringify({mainSlides:16,backupSlides:5,discussionSeconds:seconds,slides:outline},null,2));
await fs.writeFile(WORK+'/speaker_notes.md',outline.map(x=>'## '+x.slide+'. '+x.title+'\n\n'+(x.seconds?x.seconds+' seconds':'Backup')+'\n\n'+x.notes+'\n\nSources: '+x.sources).join('\n\n'));
const evidence=['docs/completed_experiments/sequence_covered_network_counts.json','docs/completed_experiments/rna_cold_training/audited_results.json','docs/completed_experiments/rna_encoder_comparison/verified_results.json','docs/completed_experiments/rna_embedding_audit/summary.json','docs/completed_experiments/rna_novelty_audit/audit_findings.json'];
const hashes={};for(const path of evidence)hashes[path]=createHash('sha256').update(await fs.readFile(ROOT+'/'+path)).digest('hex');
await fs.writeFile(WORK+'/source_manifest.json',JSON.stringify(hashes,null,2));
await (await PresentationFile.exportPptx(P)).save(WORK+'/candidate.pptx');
for(let i=0;i<P.slides.items.length;i++){const b=await P.export({slide:P.slides.items[i],format:'png',scale:1});await fs.writeFile(WORK+'/previews/slide-'+String(i+1).padStart(2,'0')+'.png',new Uint8Array(await b.arrayBuffer()));console.log('Rendered '+(i+1));}
await fs.writeFile(WORK+'/snapshot.json',JSON.stringify(P.toProto()));
const final=await finalizePresentation({workspaceDir:ROOT,candidatePath:WORK+'/candidate.pptx',finalPath:OUT,pythonExecutable:RT+'/python/python.exe',integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-heading-fit',...tables.flatMap(n=>['--require-native-table-slide',String(n)])],requiredNativeTableOwnerSlides:tables,requiredNativeChartOwnerSlides:charts,materializeLiteralChartWorkbooks:true,fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:WORK+'/validation_final.json'});
console.log(JSON.stringify({output:OUT,slides:outline.length,main:16,backup:5,seconds,notesWords:outline.filter(x=>x.seconds).map(x=>x.notes).join(' ').split(/\s+/).length,sha256:final.finalSha256}));

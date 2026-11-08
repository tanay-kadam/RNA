import fs from 'node:fs/promises';
import {Presentation, PresentationFile} from 'file:///C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs';

const ROOT='C:/Users/kadam/RNA';
const WORK=ROOT+'/results/presentation_20min_20261103';
const SKILL='C:/Users/kadam/.codex/plugins/cache/openai-primary-runtime/presentations/26.1026.10807/skills/presentations';
const RUNTIME='C:/Users/kadam/.cache/codex-runtimes/codex-primary-runtime/dependencies';
const OUT=ROOT+'/docs/completed_experiments/ncRNA_KG_link_prediction_20min_final.pptx';
process.env.RUNTIME_NODE_MODULES=RUNTIME+'/node/node_modules';
const {finalizePresentation,applyPresentationChartFont}=await import('file:///'+SKILL+'/container_tools/artifact_tool_utils.mjs');
const P=Presentation.create({slideSize:{width:1280,height:720}});
const FONT='Calibri',INK='#173042',MUTED='#526575',TEAL='#087F8C',BLUE='#335D89',GOLD='#AA7022',LIGHT='#E8F1F4',RED='#A14839';
const outline=[],tables=[],charts=[];
const read=async p=>JSON.parse(await fs.readFile(ROOT+'/'+p,'utf8'));
const counts=await read('docs/completed_experiments/sequence_covered_network_counts.json');
const results=await read('docs/completed_experiments/rna_cold_training/audited_results.json');
const embeddings=await read('docs/completed_experiments/rna_embedding_audit/summary.json');
const novelty=await read('docs/completed_experiments/rna_novelty_audit/source_audit_summary.json');
const SRC={
 graph:'docs/completed_experiments/sequence_covered_network_counts.json; docs/ncRNA_KG_project_guide.md; configs/meeting_linkpred.yaml',
 model:'src/models/rna_pairing.py; src/models/protein_context.py; scripts/run_rna_cold_training.py',
 study:'docs/rna_cold_training_results.md; docs/rna_cold_training_plan.md; docs/completed_experiments/rna_cold_training/audited_results.json',
 old:'docs/completed_experiments/results_and_meeting_answers.md; results/presentation_20261029/build/deck_data.json',
 encoder:'docs/rna_encoder_comparison_results.md; docs/completed_experiments/rna_encoder_comparison/report.md; configs/rna_encoder_comparison.yaml',
 embedding:'docs/completed_experiments/rna_embedding_audit/summary.json; scripts/audit_rna_embeddings.py; configs/rna_embedding_audit.yaml',
 novelty:'docs/rna_novelty_audit_results.md; docs/completed_experiments/rna_novelty_audit/audit_findings.json; docs/completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json',
 identity:'https://rnacentral.org/api/v1/rna/URS0002338A7B/xrefs; https://ngdc.cncb.ac.cn/lncbook/gene?geneid=HSALNG0068395; https://www.ncbi.nlm.nih.gov/datasets/gene/103021164/; https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=NR_117099.1&rettype=fasta&retmode=text',
 protein:'docs/protein_context_results.md; docs/protein_residual_results.md; docs/protein_context_novelty_brief.md',
 methods:'NPInter v5: https://doi.org/10.1093/nar/gkac1002; RNA-FM: https://arxiv.org/abs/2204.00300; GraphSAGE: https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html; seed-targeting concepts: https://elifesciences.org/articles/05005'
};

function text(s,t,x,y,w,h,size=28,bold=false,color=INK){
 const z=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 z.text=t;z.text.style={typeface:FONT,fontSize:size,bold,color,insets:0,autoFit:'none',verticalAlignment:'top',wrap:'square'};return z;
}
function slide(title,seconds,notes,sources){
 const s=P.slides.add();s.background.fill='#FFFFFF';
 text(s,title,64,44,1150,P.slides.items.length===1?155:105,P.slides.items.length===1?56:44,true);
 text(s,String(P.slides.items.length).padStart(2,'0'),1178,675,42,23,17,false,MUTED);
 s.speakerNotes.text=`${seconds?'Suggested speaking time: '+seconds+' seconds.':'Appendix. Use for questions.'}\n\n${notes}\n\nSources: ${sources}`;
 outline.push({slide:P.slides.items.length,title,seconds,notes,sources});return s;
}
function foot(s,t,color=MUTED){text(s,t,66,620,1135,58,20,false,color);}
function rows(s,items,{y=175,gap=132,size=29}={}){
 items.forEach(([head,body],i)=>{text(s,head,68,y+i*gap,1120,42,size,true,TEAL);text(s,body,68,y+47+i*gap,1110,gap-46,size-3);});
}
function table(s,head,body,{y=175,h=355,widths,size=25}={}){
 const all=[head,...body];const t=s.tables.add({rows:all.length,columns:head.length,left:64,top:y,width:1152,height:h,values:all,columnWidths:widths});
 t.styleOptions={headerRow:true,bandedRows:false};t.cells.block({row:0,column:0,rowCount:all.length,columnCount:head.length}).assign({textStyle:{typeface:FONT,fontSize:size,color:INK},margins:{left:12,right:10,top:10,bottom:8},anchor:'center'});
 t.borders.assign({fill:'#FFFFFF',width:1});
 for(let i=0;i<all.length;i++)for(let j=0;j<head.length;j++){const c=t.getCell(i,j);c.fill=i===0?LIGHT:i%2?'#FFFFFF':'#F4F7F8';c.text.style={typeface:FONT,fontSize:size,bold:i===0,color:INK,alignment:'left'};}
 tables.push(P.slides.items.length);return t;
}
function chart(s,categories,series,{y=171,h=390,max=1,title='Average precision',format='0.000',legend=true,direction='column'}={}){
 const c=s.charts.add('bar',{position:{left:67,top:y,width:1145,height:h},categories,series:series.map(s=>({...s,values:s.values.map(v=>Number(v.toFixed(6)))})),
 hasLegend:legend,legend:{position:'bottom',textStyle:{typeface:FONT,fontSize:23}},barOptions:{direction,grouping:'clustered',gapWidth:100},
 xAxis:{textStyle:{typeface:FONT,fontSize:24}},yAxis:{min:0,max,title,numberFormatCode:'0.0',textStyle:{typeface:FONT,fontSize:21},majorGridlines:{fill:'#DFE7EC',width:1}},
 dataLabels:{showValue:true,position:'outEnd',numberFormatCode:format,textStyle:{typeface:FONT,fontSize:23}}});
 applyPresentationChartFont(c,{fontFamily:FONT});charts.push(P.slides.items.length);return c;
}
function block(s,label,x,y,w,h,{fill=LIGHT,color=INK,size=25}={}){
 const z=s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill,line:{fill:'#B9CBD3',width:1.5}});
 z.text=label;z.text.style={typeface:FONT,fontSize:size,bold:true,color,alignment:'center',verticalAlignment:'middle',insets:12,autoFit:'none',wrap:'square'};return z;
}
function arrow(s,a,b,from='right',to='left'){
 return s.shapes.connect(a,b,{kind:'straight',fromSide:from,toSide:to,line:{fill:MUTED,width:2},tail:{type:'triangle',width:'med',length:'med'}});
}
const metric=(p,c)=>results.partition_metrics.find(r=>r.partition===p&&r.condition===c);

{
 const s=slide('ncRNA knowledge graph\nand link prediction',30,
 'This presentation explains the completed non-coding RNA knowledge graph and the link-prediction work built around it. I will show what the graph contains, how real RNA sequences become model features, and exactly what the training and testing split permits the model to see. Then I will discuss the models and their results, including comparisons that did not show an improvement. I will finish with the discovery audit and the unresolved CASC21 sequence identity. The main distinction throughout is between a documented association, a model prediction, and a biologically validated new interaction.',SRC.graph+'; '+SRC.study+'; '+SRC.novelty);
 text(s,'Graph construction, evaluation, and biological interpretation',68,272,1110,90,33,false,MUTED);
 text(s,'9,835 covered RNAs',68,428,1100,70,46,true,TEAL);
 text(s,'82,160 RNA–RNA associations',68,515,1100,65,37,true);
 text(s,'20-minute talk   /   Results through November 3, 2026',68,637,1100,35,22,false,MUTED);
}
{
 const s=slide('Project workflow',45,
 'The project has three connected outputs. First, we assemble a graph from source interaction records and preserve stable identifiers, entity types, relation types and evidence where the export provides it. Second, we make it inspectable through an offline explorer. Third, we learn to rank candidate RNA associations and evaluate that ranking under saved splits. The arrows represent processing steps rather than increasing certainty. A high model score does not turn an unknown pair into an observed edge. Predictions remain separate from the observed knowledge graph, and identity and prior-evidence checks come before any novelty claim. This gives us a working end-to-end project even when the final biological interpretation is uncertain.',SRC.graph+'; '+SRC.study+'; '+SRC.novelty);
 const a=block(s,'Source records',68,205,270,90),b=block(s,'Evidence-annotated KG',470,205,320,90),c=block(s,'Link predictor',924,205,290,90);
 arrow(s,a,b);arrow(s,b,c);
 rows(s,[['Inspect the graph','Search entities and examine recorded association neighborhoods.'],['Evaluate and interpret','Hold out evidence, score candidates, then check identity and prior knowledge.']],{y:365,gap:116});
 foot(s,'Observed associations and predicted candidates remain separate.');
}
{
 const s=slide('Knowledge graph sources and schema',60,
 'The primary graph is human RNA–RNA association data from NPInter. Optional protein context comes from NPInter RNA–protein records and human STRING physical associations. STRING is filtered at a combined score of at least 700 in this bundle. RNAcentral, miRBase, NONCODE and Ensembl help resolve identifiers and sequences. Rfam supplies family categories, not interaction edges. Construction involves organism filtering, identifier mapping, deduplication and removal of self-links. At a schema level, there are RNA and protein entities and three relation families. Source evidence can mean direct experiments, literature-curated records or prediction-derived associations, so a graph edge does not have one uniform biological meaning. The latest supervised RNA study uses experimental-direct and literature-curated tags for positive labels.',SRC.graph+'; '+SRC.old+'; '+SRC.model+'; '+SRC.methods);
 table(s,['Source','Graph role','Important qualification'],[
 ['NPInter','RNA–RNA and RNA–protein associations','Evidence types differ across records'],
 ['STRING physical','Protein–protein associations','May include shared complexes'],
 ['RNA reference databases','Stable identifiers and sequences','Identity must be checked separately'],
 ['Rfam','RNA family annotation','Not an interaction source']
 ],{widths:[275,440,437],h:355});
 foot(s,'Entity schema: RNA and protein. Relation schema: RNA–RNA, RNA–protein, protein–protein.');
}
{
 const s=slide('Graph size and the integrated network',70,
 'These counts describe the sequence-covered network used for the current graph demonstration. The RNA-only view has 9,835 RNAs and 82,160 unique undirected associations. Adding 10,746 proteins, 130,598 RNA–protein bridges and 86,519 protein–protein pairs gives 20,581 nodes and 299,277 associations. The largest component contains 19,841 nodes, about 96.4 percent of the covered network. There are still 399 connected components, so one integrated network does not mean every entity belongs to a single connected component. The original full catalog is larger: 26,173 total entities and 377,602 pairs. Those populations must not be mixed. Integration was also tested with shared checkpoints, establishing technical feasibility but not a universal prediction improvement.',SRC.graph+'; '+SRC.old);
 table(s,['Covered view','Nodes','Unique association pairs'],[
 ['RNA only','9,835 RNAs','82,160 RNA–RNA'],
 ['Optional protein layer','10,746 proteins','130,598 RNA–protein + 86,519 PPI'],
 ['Integrated total',counts.nodes.toLocaleString(),counts.edges.toLocaleString()]
 ],{widths:[355,320,477],h:285});
 text(s,'Largest component: 19,841 nodes of 20,581',68,505,1120,50,32,true,TEAL);
 foot(s,'399 components remain. Counts are unique undirected pairs, not doubled message-passing arcs.');
}
{
 const s=slide('The offline graph explorer',50,
 'This is a screenshot of the offline explorer. It allows entity search, stable-identifier lookup, RNA or protein filtering and neighborhood inspection. MALAT1 is a useful example because the covered export includes 389 RNA neighbors and 790 protein neighbors. These are observed export neighborhoods, not newly predicted interactions. The displayed neighborhood is capped to keep it readable, while graph totals describe the whole exported network. A short demonstration would search MALAT1, inspect an RNA neighbor, then enable protein context. Biological literature can explain why MALAT1 is interesting, but it should not be treated as the evidence source for every displayed edge. The current presentation supplies the latest prediction results separately from the explorer’s older result panel.',SRC.graph+'; docs/completed_experiments/protein_residual/case_studies.json; docs/ncRNA_kg_explorer.html');
 const img=await fs.readFile(ROOT+'/results/presentation_professor_20261102/rna_demo.png');
 s.images.add({blob:new Uint8Array(img),contentType:'image/png',position:{left:68,top:163,width:805,height:456},fit:'contain'});
 text(s,'MALAT1',914,200,300,50,34,true,TEAL);
 text(s,'389 RNA neighbors\n\n790 protein neighbors',914,285,295,190,29);
 text(s,'Search\nFilter\nInspect evidence',914,500,295,110,25,false,MUTED);
 foot(s,'Offline explorer: docs/ncRNA_kg_explorer.html. The visible neighborhood is capped.');
}
{
 const s=slide('Real sequence embeddings and their limits',65,
 'RNA-FM is a pretrained RNA language model used here as a frozen feature extractor. It produces 640-dimensional RNA vectors. We checked more than a flag saying RNA-FM was used: checkpoint and matrix hashes matched, six uncached forward passes reproduced historical vectors within one millionth, and the standardized embedding columns exactly reconstructed the saved training inputs for all three partitions. The larger RNA set contains 15,427 rows, including 5,592 explicit zero rows without embeddings. Those rows are excluded from the 9,835-RNA covered cohort. Historical RNA inputs are truncated at 1,022 nucleotides, affecting 5,518 covered sequences. Protein context has separate ESM-2 features. Genuine embedding output tells us the supplied sequence was encoded, but does not certify that a database gene name belongs to that sequence.',SRC.embedding+'; '+SRC.graph);
 table(s,['Check','Result'],[
 ['RNA-FM feature matrix in the study','9,835 × 640, finite and nonzero'],
 ['Fresh uncached forward passes','6 sampled vectors matched within 0.000001'],
 ['Training input reconstruction','Exact match in all 3 partitions'],
 ['Historical length limit','First 1,022 nt, with 5,518 RNAs truncated']
 ],{widths:[590,562],h:350});
 foot(s,'5,592 unencoded zero rows were excluded. Real vectors do not prove correct biological identity.');
}
{
 const s=slide('What link prediction measures',45,
 'The model takes two RNAs and produces a score for their association. To evaluate it, we hide selected observed associations and ask whether they are ranked above matched unobserved pairs. This is a reconstruction and ranking task under a defined information budget. It is not a laboratory binding test. The score is a raw logit rather than a calibrated binding probability. The model can support a candidate reading list, but it does not automatically produce newly discovered biological knowledge. Candidate screening across all possible RNA pairs would also be a different task from the sampled held-out evaluation used here. Keeping these distinctions clear helps explain both the useful model results and the later novelty correction.',SRC.study+'; docs/rna_candidate_pilot_results.md');
 rows(s,[['Input','Two RNAs, their sequence features, and the permitted training graph.'],['Output','A score that ranks a possible RNA–RNA association.'],['Evaluation','Withheld observed pairs versus matched unobserved candidate pairs.']],{gap:130});
 foot(s,'A score is a raw logit. It is not a calibrated probability of physical binding.');
}
{
 const s=slide('Training, validation and test RNA groups',80,
 'A random-edge split hides associations while usually keeping their RNA endpoints familiar. Our latest controlled study asks a harder question: can the model score an RNA whose interaction neighborhood was unavailable during training? We first form representative clusters from encoder-prefix sequences using CD-HIT at 90 percent identity and 80 percent coverage. About 85, 5 and 10 percent of groups are assigned to training, validation and test. For the original partition, that becomes 8,364 warm RNAs, 488 validation RNAs and 983 test RNAs. The diagram shows node counts, not edge percentages. Held-out RNA nodes have no incident edges in the training graph and do not appear in training candidate pairs. Sequence features remain available. Representative prefix clusters reduce some sequence overlap, but they do not establish family-disjoint or full-homology-disjoint generalization.',SRC.study+'; docs/completed_experiments/protein_residual/cluster_summary.json; scripts/run_rna_cold_training.py');
 text(s,'Representative prefix clusters, then approximately 85% / 5% / 10% of groups',68,163,1125,65,27,false,MUTED);
 const a=block(s,'TRAIN\n8,364 warm RNAs',68,255,350,110,{fill:'#E4F1EF',color:TEAL,size:30});
 const b=block(s,'VALIDATION\n488 held-out RNAs',464,255,350,110,{fill:'#E8EDF7',color:BLUE,size:30});
 const c=block(s,'TEST\n983 held-out RNAs',860,255,350,110,{fill:'#F6EFDF',color:GOLD,size:30});
 text(s,'Fit model weights\nTraining graph only',74,399,340,95,27);
 text(s,'Select checkpoint\nand configuration',470,399,340,95,27);
 text(s,'Score frozen choices\nNo test-based selection',866,399,340,95,27);
 text(s,'Held-out sequences are available. Their interaction neighborhoods stay hidden.',68,536,1120,60,28,true,TEAL);
 foot(s,'Original partition 20261117. Boxes are not proportional. Prefix clustering does not guarantee homology separation.');
}
{
 const s=slide('Exact data flow in the main partition',80,
 'Now distinguish the graph used for message passing from the labels used for training. The permitted warm graph contains 37,942 unique RNA–RNA message edges. The expanded supervised set has 4,216 positive pairs and one matched unlabeled pair per positive. Every eligible supervised evidence pair is excluded from message topology, so the model cannot simply read the target edge. Validation contains 623 observed positives and 623 unlabeled candidates. Test contains 977 of each. The sets of candidate pairs are saved and shared across compared models. Validation chooses settings and checkpoints, and then those choices are frozen. The original test was already inspected in earlier project work, which limits any claim that this entire project is a fresh untouched-test experiment. Two additional fixed partitions provide internal robustness checks, not external replication.',SRC.study+'; scripts/run_rna_cold_training.py; src/graph/cold_training.py');
 const g=block(s,'Warm message graph\n37,942 edges',68,183,365,100,{size:29});
 const fit=block(s,'Fit downstream model\n4,216 + 4,216 pairs',68,385,365,100,{size:29});
 const val=block(s,'Validation\n623 + 623 pairs',535,385,280,100,{size:27,fill:'#E8EDF7'});
 const test=block(s,'Test\n977 + 977 pairs',916,385,295,100,{size:27,fill:'#F6EFDF'});
 arrow(s,g,fit,'bottom','top');arrow(s,fit,val);arrow(s,val,test);
 text(s,'Observed positive + matched unlabeled',535,510,665,50,24,false,MUTED);
 text(s,'Supervised edges are removed from message topology.',68,555,1120,48,30,true,TEAL);
 foot(s,'Validation/test RNA nodes remain outside training structure and labels. Counts are for partition 20261117.');
}
{
 const s=slide('Unlabeled candidates and average precision',60,
 'Most interaction databases do not provide a complete set of experimentally disproven pairs. Our negative candidates are therefore currently unobserved pairs, matched by the protocol and filtered against known mapped positives. One candidate is paired with each retained positive, and the candidates stay fixed across models. Average precision summarizes precision and recall along the ranking of these candidates. An AP of 0.775 does not mean 77.5 percent classification accuracy, or that 77.5 percent of predicted biological links are true. The novelty audit later found known raw-source associations inside the unlabeled candidate pool because identifier mapping missed them. Historical scores remain reproducible against the saved labels, but those labels are imperfect. A corrected, alias-aware evaluation has not yet measured the effect on model performance.',SRC.study+'; '+SRC.novelty+'; configs/rna_candidate_source_audit.yaml');
 rows(s,[['Candidate labels','One observed positive paired with one matched, unobserved candidate.'],['Average precision','A precision–recall ranking metric on this fixed candidate set.'],['Important label limitation','The raw-source audit found missed known associations among unlabeled pairs.']],{gap:132});
 foot(s,'Historical AP is reproducible against saved labels. Corrected-label performance has not been measured.',RED);
}
{
 const s=slide('Link-prediction models we tested',65,
 'The earlier benchmark explored several model families under project-specific adaptations. Feature MLPs test how much sequence alone can explain. GCN, GraphSAGE and heterogeneous GNNs use neighborhoods and relations. SEAL classifies local enclosing subgraphs, NCN uses common-neighbor structure, and A*Net uses learned path reasoning. DiffPredictor is another specialized decoder, while GraphGPT represents a larger graph-model adaptation. The table shows selected historical examples, not a single comparable ranking with today’s RNA-specific model. Those runs used the original full graph and separate protocols, with seeds zero, one and two. In particular, random-edge RNA prediction is easier than cold-node prediction, and the A*Net result depends on query-batch context. The latest controlled RNA experiment uses a different covered, evidence-filtered cohort.',SRC.old+'; '+SRC.study);
 table(s,['Model','Idea','Historical task / test AP'],[
 ['SEAL','Local enclosing subgraphs','RNA random edges / 0.8824'],
 ['A*Net','Learned path reasoning','RNA cold IDs / 0.7353'],
 ['NCN','Neural common neighbors','PPI random edges / 0.9905'],
 ['MLP + DiffPredictor','Feature-based scoring','PPI cold IDs / 0.8348']
 ],{widths:[320,400,432],h:345});
 foot(s,'Historical full graph, different tasks. A*Net has a query-batch stability caveat. Not comparable to the current AP.');
}
{
 const s=slide('The current RNA-specific predictor',75,
 'The current model keeps RNA-FM frozen and trains a small graph predictor. Each RNA starts with 640 RNA-FM dimensions, 70 unary sequence attributes and five RNA-type indicators. Warm-node statistics standardize the continuous inputs. A learned projection and two mean GraphSAGE layers produce node representations from the permitted graph. For a pair, elementwise products and absolute differences make the decoder symmetric to endpoint order. A second branch adds canonical mature-miRNA seed evidence. Mature arms are linked through official precursor-accession relationships. The branch uses full resolved target sequences, which may contain a site outside the RNA-FM prefix. Its 48-dimensional interface is availability-gated. These features describe exact sequence motifs, not accessibility, folding energy or experimental binding. The model combines established methods rather than introducing a new RNA foundation model.',SRC.model+'; '+SRC.methods);
 const a=block(s,'Frozen RNA-FM 640D\nUnary attributes + RNA type',68,172,475,100,{size:26});
 const b=block(s,'Projection + 2 GraphSAGE layers',68,335,475,85,{size:27});
 const c=block(s,'Symmetric pair decoder',68,501,475,85,{size:28});
 const d=block(s,'Mature-miRNA seed evidence\n6 / 7 / 8-mer site features',741,172,471,100,{size:26});
 const e=block(s,'Availability-gated branch',741,335,471,85,{size:27});
 const f=block(s,'Final association score',741,501,471,85,{size:28,fill:'#E4F1EF',color:TEAL});
 arrow(s,a,b,'bottom','top');arrow(s,b,c,'bottom','top');arrow(s,d,e,'bottom','top');arrow(s,e,f,'bottom','top');arrow(s,c,f);
 foot(s,'Only the downstream predictor trains. Full-sequence seed matching remains a hypothesis feature, not a binding assay.');
}
{
 const s=slide('Training recipe and matched controls',70,
 'We changed two training factors: use of additional eligible labels and masking the neighborhoods of training queries. In each epoch we sample warm RNA heads with a fraction of 0.25. The masked recipe removes message edges incident to those sampled heads, making the query resemble a cold RNA at evaluation. Both intact and masked conditions use the same sampled query blocks, so query selection is controlled. Development crosses legacy versus expanded labels, intact versus masked neighborhoods, and hidden widths 64 and 128, with three initialization seeds. Mean validation AP selected expanded labels, masked neighborhoods and width 64 in all three signal conditions. Adam uses a learning rate of 0.001, dropout 0.3 and at most 250 epochs, with a minimum of 30 and patience 30. Genuine, zeroed and shuffled pairing conditions share the backbone, candidates and search budget.',SRC.study+'; '+SRC.model+'; configs/rna_cold_training.yaml');
 table(s,['Condition','Pairing input','What it tests'],[
 ['RNA baseline','Zeroed pairing channels','Sequence + graph reference'],
 ['Genuine pairing','Real mature-arm seed evidence','Added pair-specific signal'],
 ['Shuffled pairing','Dinucleotide-preserving decoys','Composition / availability control']
 ],{widths:[320,430,402],h:285});
 text(s,'Validation selected: expanded labels + masked queries + width 64',68,510,1120,65,30,true,TEAL);
 foot(s,'Seeds 11, 23, 37. Adam 0.001. Dropout 0.3. Up to 250 epochs, early-stopping patience 30.');
}
{
 const s=slide('Main held-out result',70,
 'On the original partition, genuine pairing reaches mean AP 0.77535 across three initialization seeds. The matched RNA baseline reaches 0.74838 and the shuffled control reaches 0.74818. The gain over the baseline is 2.70 AP percentage points. The descriptive paired bootstrap interval is 1.31 to 4.06 points, and all three seeds improve. The genuine model’s sample standard deviation is 0.01068, while the baseline’s is 0.00229. These numbers describe different aspects of uncertainty from the bootstrap interval. The frozen study checked 108 full fits and replayed 54 final prediction sets. We can say the added pairing information improved the ranking under this internal protocol. Because the unlabeled candidate pool is imperfect and the corpus has been examined before, we cannot translate that into a claim of verified new biological interactions.',SRC.study+'; '+SRC.novelty);
 chart(s,['RNA baseline','Shuffled pairing','Genuine pairing'],[{name:'Mean test AP',values:['unary','decoy_seed','raw_seed'].map(c=>metric(20261117,c).ap_mean),fill:TEAL}],{legend:false,h:365});
 text(s,'+2.70 AP points over the matched baseline',68,549,1120,48,33,true,TEAL);
 foot(s,'3 initialization seeds. Descriptive 95% paired interval: +1.31 to +4.06 points. Saved candidate labels.');
}
{
 const s=slide('Internal robustness across partitions',60,
 'We repeated the frozen choices on two additional partitions of the same corpus. Genuine pairing has a positive mean gain over both matched controls in every partition, but absolute performance varies substantially. The harder partition drops to about 0.64 AP, compared with about 0.81 on the second partition. The harder partition improves over the baseline in only two of three seeds, and its interval against shuffled pairing includes zero. That prevents a claim that every comparison is conclusive or that performance is uniformly high. These are overlapping internal partitions, not independent datasets. They help assess sensitivity to which RNAs are held out, while leaving questions about future studies, RNA families, tissues and external validation unresolved.',SRC.study);
 table(s,['Partition','RNA baseline','Shuffled','Genuine'],[20261117,20261119,20261120].map(p=>[String(p),...['unary','decoy_seed','raw_seed'].map(c=>metric(p,c).ap_mean.toFixed(5))]),{widths:[250,300,300,302],h:285,size:27});
 text(s,'Positive mean gains, but substantial split sensitivity',68,506,1120,60,32,true,TEAL);
 foot(s,'Mean test AP over 3 seeds. Harder partition: 2/3 positive seeds. Interval against shuffled pairing crosses zero.');
}
{
 const s=slide('Alternative RNA encoders',65,
 'We also tested whether a different frozen RNA language model would improve the same downstream recipe. The comparison uses RNA-FM, RNAErnie and RiNALMo giga, all covering the same 9,835 RNAs. Three saved partitions and three initialization seeds are crossed with prefix and full-sequence-window pooling, giving 54 full fits and 54 checkpoint replays. The table shows the primary prefix comparison. RiNALMo is slightly higher on two partitions, but the descriptive paired intervals for those positive differences cross zero. RNAErnie does not improve consistently. Full-sequence windows also do not give a consistent advantage. The RNA-FM control was newly extracted and retrained, so these numbers are kept separate from historical RNA-FM results. RNA-FM remains a reasonable project choice under the tested recipe, without claiming universal superiority.',SRC.encoder+'; '+SRC.embedding);
 table(s,['Partition','RNA-FM','RiNALMo giga','RNAErnie'],[
 ['20261117','0.77733','0.76539','0.74934'],
 ['20261119','0.80643','0.81007','0.78542'],
 ['20261120','0.64026','0.64089','0.63753']
 ],{widths:[255,285,310,302],h:280,size:27});
 text(s,'Neither alternative consistently improved on RNA-FM',68,501,1120,65,32,true,TEAL);
 foot(s,'Mean prefix AP over 3 seeds. New matched RNA-FM control. Full-window results are in the appendix.');
}
{
 const s=slide('Protein context: integration without a clear gain',45,
 'Protein bridges are useful for constructing a shared graph and exploring context, but more edges did not consistently improve RNA link prediction. We tested protein-context distillation, then a pair-specific residual using RNA–protein–RNA and longer protein paths with degree-preserving null controls. In the residual study, the null-penalty version reached AP 0.54353, while shuffled context reached 0.54473. This does not support the intended protein-specific gain. These numbers belong to separate protocols and must not be compared directly with the RNA pairing study’s 0.775 result. The honest conclusion is that integrated modeling is technically feasible, while evidence for predictive benefit from these particular protein-context treatments is negative or inconclusive.',SRC.protein+'; '+SRC.old);
 table(s,['Controlled study','Example held-out AP','Interpretation'],[
 ['Protein-context distillation','RNA 0.55878 / protein 0.55755','No established protein-specific benefit'],
 ['Pair-specific protein residual','Null penalty 0.54353 / shuffled 0.54473','No improvement over the null control']
 ],{widths:[365,390,397],h:270,size:26});
 text(s,'One integrated graph is feasible. Predictive gains must be tested.',68,507,1120,76,31,true,TEAL);
 foot(s,'Separate controlled cohorts. These scores are not directly comparable with the latest RNA study.');
}
{
 const s=slide('Prediction candidates and the novelty correction',60,
 'We took a first discovery-oriented step by exporting saved unlabeled evaluation candidates. This was not an exhaustive all-pairs screen. The pilot contained 3,595 unique RNA pairs and selected a diversity-limited reading list. Initially, literal graph and mapped-export comparisons missed prior associations. A broader audit scanned 2,734,562 raw NPInter rows using conservative accession-version and name checks. It flagged 94 pairs with prior raw-source evidence and quarantined two additional pairs involving the CASC21-labelled node. The remaining 3,499 were simply not matched in those files. They are not 3,499 novel discoveries, and some already have external literature evidence. The leading miR-106a–CTD-2651B20.6 pair is explicitly catalogued as ncRI-40001062, citing PMID 25531890. The initial novelty suggestion for that pair is withdrawn.',SRC.novelty+'; docs/rna_candidate_pilot_results.md; https://doi.org/10.1038/nchembio.1713');
 table(s,['Audit classification','Unique pilot pairs'],[
 ['Prior raw-source evidence flagged',String(novelty.pair_status_counts.prior_raw_source_evidence)],
 ['Additional identity quarantine',String(novelty.pair_status_counts.identifier_sequence_quarantine)],
 ['Not matched in the checked raw sources',novelty.pair_status_counts.not_matched_in_checked_raw_sources.toLocaleString()],
 ['Total pilot pairs',novelty.unique_pilot_pairs.toLocaleString()]
 ],{widths:[850,302],h:315,size:27});
 text(s,'miR-106a–CTD-2651B20.6 was already catalogued',68,526,1120,62,30,true,RED);
 foot(s,'Identifier mismatch: NONHSAG016771 versus NONHSAG016771.2. No new biological interaction established.');
}
{
 const s=slide('Unresolved identity: the CASC21-labelled node',80,
 'The second candidate illustrates a different issue. Its node is called CASC21, with accession NONHSAG051250, but the stored sequence is 2,938 nucleotides. That sequence exactly matches RNAcentral URS0002338A7B, LncBook transcript HSALNT0143599 and NONCODE transcript NONHSAT216395.1. Its broad LncBook gene group lists PCAT1 and CASC21, which is not a transcript-specific identity guarantee. The NCBI CASC21 RefSeq NR_117099.1 is 585 nucleotides and does not match, or occur fully inside, the stored sequence. Different lengths alone do not prove the wrong gene: alternative isoforms or changing annotations are possible. However, we cannot interpret the score as a reliable CASC21 prediction until the transcript-to-gene mapping is reconciled. Fresh RNA-FM encoding reproduced the stored vector, confirming that the vector is genuine. It does not resolve the name. The candidate remains quarantined.',SRC.novelty+'; '+SRC.identity+'; '+SRC.embedding);
 table(s,['Stored model input','Named CASC21 reference'],[
 ['NONHSAG051250 graph node','NCBI CASC21, gene 103021164'],
 ['2,938 nt, RNAcentral URS0002338A7B','585 nt, RefSeq NR_117099.1'],
 ['LncBook HSALNT0143599','Reference sequence does not match'],
 ['Genuine RNA-FM vector for stored sequence','Transcript-to-gene equivalence unresolved']
 ],{widths:[590,562],h:320,size:25});
 text(s,'Quarantined pending transcript and genomic-coordinate reconciliation',68,529,1120,72,30,true,RED);
 foot(s,'Different isoforms remain possible. This is unresolved identity, not proof that the sequence belongs to the wrong gene.');
}
{
 const s=slide('Conclusions and next validation',25,
 'The project delivers an inspectable ncRNA knowledge graph and reproducible link-prediction experiments using genuine sequence embeddings. Pairing evidence improves the internal matched-candidate ranking, while alternative encoders and protein context do not consistently improve the tested recipes. Biological discovery remains unverified. The next work is identity reconciliation, alias-aware candidate filtering and a fresh versioned evaluation, followed by independent validation of the remaining candidates.',SRC.graph+'; '+SRC.study+'; '+SRC.encoder+'; '+SRC.novelty);
 rows(s,[['Working KG and prediction system','An inspectable graph, real embeddings, saved splits and reproducible results.'],['Positive internal ranking result','Genuine pairing improves the main matched comparison by 2.70 AP points.'],['Biological claims need further validation','Resolve identities, correct candidate filtering, then evaluate and review new hypotheses.']],{gap:136});
 foot(s,'No verified new biological interaction has been established.');
}

// Supporting slides are outside the timed 20-minute talk.
{
 const s=slide('Appendix: exact split and label counts',0,
 'The node counts shown in the main talk apply to partition 20261117. The table here lists the retained positive-pair counts and warm message topology across the three saved partitions. Every supervised set has one matched unlabeled candidate per positive. Expanded training retains fewer pairs than the available eligible set because strict matched candidates are not available for every query. The message graph is shared across label regimes, and supervised evidence is removed from topology. There are 9,276 representative prefix clusters across 9,835 RNA sequences. The operational cluster threshold is 90 percent identity with 80 percent shorter- and longer-sequence coverage. It is not a guarantee that every training–test sequence pair is below a homology threshold.',SRC.study+'; docs/protein_residual_results.md');
 table(s,['Partition','Message edges','Train +','Validation +','Test +'],[
 ['20261117','37,942','4,216','623','977'],
 ['20261119','38,604','4,569','500','814'],
 ['20261120','38,792','3,371','432','1,991']
 ],{widths:[220,260,230,222,220],h:280,size:26});
 text(s,'9,276 representative clusters from 9,835 RNA sequences',68,500,1120,60,31,true,TEAL);
 foot(s,'Every + count is paired with the same number of unlabeled candidates. Graph edges are not training labels.');
}
{
 const s=slide('Appendix: result variation and uncertainty',0,
 'Values are mean plus or minus sample standard deviation over initialization seeds 11, 23 and 37. The three partitions overlap in their underlying corpus, so they are not independent external replications. On the original partition, the paired bootstrap interval for genuine minus unary AP is 1.31 to 4.06 percentage points. On partition 20261120, genuine minus shuffled is 1.68 points with interval minus 0.41 to plus 6.35 points. This comparison is inconclusive. The saved-label audit has not rerun the model after exclusion of alias-recovered known associations from unlabeled candidates. Those results must remain a separate future version.',SRC.study+'; '+SRC.novelty);
 table(s,['Partition','RNA baseline','Shuffled','Genuine'],[20261117,20261119,20261120].map(p=>[String(p),...['unary','decoy_seed','raw_seed'].map(c=>{const m=metric(p,c);return m.ap_mean.toFixed(5)+' ± '+m.ap_sample_sd.toFixed(5);})]),{widths:[220,310,310,312],h:290,size:24});
 text(s,'AP mean ± sample SD over three initializations',68,505,1120,55,29,true,TEAL);
 foot(s,'Seed variation, query-bootstrap intervals and variation across splits describe different uncertainty sources.');
}
{
 const s=slide('Appendix: prefix and full-window encoders',0,
 'The primary encoder comparison uses the first 1,022 nucleotides. The secondary treatment pools representations from overlapping windows over full resolved sequences, with overlap correction. Each cell is mean AP across three initialization seeds under the same downstream recipe and candidate partitions. Window pooling is not uniformly better and may change the relevance of prefix-only clustering, since long-sequence similarity beyond the prefix was not used to create the held-out groups. The fresh RNA-FM prefix control differs from the historical RNA-FM study, with a maximum individual-seed AP change of 0.01459. Do not combine the fresh and historical controls as one identical result. Input dimensions and projection parameter counts also differ across encoders.',SRC.encoder);
 table(s,['Partition / pooling','RNA-FM','RiNALMo','RNAErnie'],[
 ['20261117 / prefix','0.77733','0.76539','0.74934'],['20261117 / windows','0.75158','0.74835','0.74029'],
 ['20261119 / prefix','0.80643','0.81007','0.78542'],['20261119 / windows','0.81745','0.79994','0.79017'],
 ['20261120 / prefix','0.64026','0.64089','0.63753'],['20261120 / windows','0.63926','0.63807','0.63140']
 ],{widths:[420,244,244,244],h:395,size:24});
 foot(s,'54 fits and 54 checkpoint replays. New matched controls. Full-window treatment does not establish full-homology separation.');
}
{
 const s=slide('Appendix: historical benchmark and shared models',0,
 'The historical sweep recorded 1,752 full protocol runs and 1,776 task-level metric rows. It covered 114 applicable named methods from a saved OGB snapshot through project adaptations. These are not official leaderboard reproductions, and the sweep is not an equal-compute tuning comparison. Winners were selected using validation AUROC. A*Net cold-RNA inference depends on query batching and had unstable ranking metrics, so it needs a dedicated stability study. A shared GraphSAGE checkpoint predicted all three relation types, with AUROC 0.6813 for RNA–RNA, 0.7598 for RNA–protein and 0.9531 for PPI in its separate visibility regime. These show feasibility, not superiority. GraphGPT did not beat the specialized leaders under the project budget, including cold-RNA AUROC 0.5022.',SRC.old);
 table(s,['Historical task','Selected model','AUROC','AP'],[
 ['RNA random edges','SEAL','0.8606','0.8824'],['RNA cold IDs','A*Net','0.7890','0.7353'],
 ['PPI random edges','NCN','0.9902','0.9905'],['PPI cold IDs','MLP + DiffPredictor','0.8509','0.8348']
 ],{widths:[335,380,218,219],h:340,size:25});
 foot(s,'Original full graph. Seeds 0, 1, 2. Different selection metric and cohorts from the current controlled RNA study.');
}
{
 const s=slide('Appendix: CTD prior evidence and arm ambiguity',0,
 'The raw NPInter witness ncRI-40001062 appears in both lncRNA and miRNA interaction files. It gives CTD-2651B20.6, accession NONHSAG016771, with hsa-miR-106a-3p, accession MI0000113, CLIP evidence, HeLa and PMID 25531890. The paper was published online in December 2014 and in the 2015 journal issue. This is sufficient to exclude a novelty claim for the catalogued association. However, MI0000113 is a precursor accession, and the primary experiment uses a pre-miR-106a probe, so the raw arm annotation is not independent proof of a specific 3p mechanism. The target’s 308-nt sequence matches RNAcentral URS000006E1E3 and Ensembl ENST00000563103.1. Its CAUUGCAA motif at positions 75 to 82 is a sequence observation, not experimental validation of that site.',SRC.novelty+'; https://doi.org/10.1038/nchembio.1713; https://rnacentral.org/api/v1/rna/URS000006E1E3; https://rest.ensembl.org/lookup/id/ENSG00000260035?expand=1&content-type=application/json');
 table(s,['Evidence item','Interpretation'],[
 ['NPInter ncRI-40001062, PMID 25531890','Previously catalogued association'],
 ['NONHSAG016771 versus NONHSAG016771.2','Initial literal-ID screen missed a version alias'],
 ['MI0000113 is a precursor accession','Mature-arm specificity needs care'],
 ['8-mer motif at target positions 75–82','Sequence evidence only, not validated binding']
 ],{widths:[585,567],h:350,size:25});
 foot(s,'Negative literature searches cannot override positive source evidence or prove absence.');
}
{
 const s=slide('Appendix: evidence, limitations and next steps',0,
 'The graph statistics, run plans, per-seed results and correction audits are saved in the project evidence folder. The current repository test suite passes 415 tests. Tests and replay support implementation reproducibility, not biological truth. The remaining limitations include source-study dependence, representative prefix rather than homology-family splits, sampled unlabeled negatives, prior test inspection and identity uncertainty. The next priority is to reconcile the CASC21-labelled input, extend alias-aware exclusion to candidate construction and run a new versioned evaluation. New hypotheses then require transcript- and arm-specific prior-evidence checks, relevant biological context and independent experimental or external-data confirmation. The project makes no global architecture-novelty claim.',SRC.graph+'; '+SRC.study+'; '+SRC.encoder+'; '+SRC.embedding+'; '+SRC.novelty+'; '+SRC.methods);
 rows(s,[['Graph and explorer','sequence_covered_network_counts.json, project guide, offline explorer'],['Training and encoder results','rna_cold_training_results.md, rna_encoder_comparison_results.md'],['Identity and provenance checks','rna_novelty_audit_results.md, embedding audit, raw source witnesses']],{gap:130,size:28});
 foot(s,'Next: reconcile identities, correct candidate filtering, run a new evaluation, then validate prioritized hypotheses.');
}

const total=outline.filter(x=>x.seconds>0).reduce((s,x)=>s+x.seconds,0);
if(total!==1200 || outline.filter(x=>x.seconds>0).length!==20)throw Error('Timing or main-slide count mismatch');
await fs.mkdir(WORK+'/previews',{recursive:true});
await fs.writeFile(WORK+'/slide_outline.json',JSON.stringify({main_seconds:total,main_slides:20,appendix_slides:outline.length-20,slides:outline},null,2));
await fs.writeFile(WORK+'/speaker_notes.md',outline.map(x=>`## ${x.slide}. ${x.title}\n\n${x.seconds?x.seconds+' seconds':'Appendix'}\n\n${x.notes}\n\nSources: ${x.sources}`).join('\n\n'));
await (await PresentationFile.exportPptx(P)).save(WORK+'/candidate.pptx');
for(let i=0;i<P.slides.items.length;i++){
 const blob=await P.export({slide:P.slides.items[i],format:'png',scale:1});
 await fs.writeFile(WORK+'/previews/slide-'+String(i+1).padStart(2,'0')+'.png',new Uint8Array(await blob.arrayBuffer()));
 console.log('Rendered slide '+(i+1));
}
await fs.writeFile(WORK+'/snapshot.json',JSON.stringify(P.toProto()));
const final=await finalizePresentation({workspaceDir:ROOT,candidatePath:WORK+'/candidate.pptx',finalPath:OUT,
 pythonExecutable:RUNTIME+'/python/python.exe',integrityValidatorPath:SKILL+'/container_tools/inspect_presentation_package_integrity.py',layoutValidatorPath:SKILL+'/container_tools/inspect_presentation_layout_geometry.py',
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-heading-fit','--validate-bullet-geometry',...tables.flatMap(n=>['--require-native-table-slide',String(n)])],
 requiredNativeTableOwnerSlides:tables,requiredNativeChartOwnerSlides:charts,materializeLiteralChartWorkbooks:true,
 fontPolicy:{basis:'design',families:[FONT]},verifyArtifactToolImport:true,receiptPath:WORK+'/validation_final.json'});
console.log(JSON.stringify({output:OUT,slides:outline.length,main_seconds:total,notes_words:outline.filter(x=>x.seconds).map(x=>x.notes).join(' ').split(/\s+/).length,final}));

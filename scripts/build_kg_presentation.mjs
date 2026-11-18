import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath,pathToFileURL} from 'node:url';

const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const deps=path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies');
const runtime=process.env.RUNTIME_NODE_MODULES??path.join(deps,'node/node_modules');
process.env.RUNTIME_NODE_MODULES=runtime;
const skill=process.env.PRESENTATION_SKILL_DIR??path.join(os.homedir(),'.codex/plugins/cache/openai-primary-runtime/presentations/26.1112.11217/skills/presentations');
const {Presentation,PresentationFile,FileBlob}=await import(pathToFileURL(path.join(runtime,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const {finalizePresentation,resolvePresentationFont,applyPresentationChartFont}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const d=JSON.parse(await fs.readFile(path.join(root,'output/final_project/project_results.json'),'utf8'));
const build=path.join(root,'results/final_presentation_kg_20261118',path.basename(process.argv[2]??'presentation_knowledge_graph.pptx','.pptx'));
const final=path.resolve(root,process.argv[2]??'output/final_project/presentation_knowledge_graph.pptx');
await fs.mkdir(path.join(build,'previews'),{recursive:true});
const C={ink:'#19323D',teal:'#087F8C',gold:'#B88631',purple:'#765A9D',gray:'#607380',pale:'#E8EFF1',white:'#FFFFFF',edge:'#B4C5CC'};
const font=resolvePresentationFont({fontFamily:'Arial'});
const p=Presentation.create({slideSize:{width:1280,height:720}});
function shape(s,geometry,x,y,w,h,fill=C.pale,line='none',rotation=0){return s.shapes.add({geometry,position:{left:x,top:y,width:w,height:h,rotation},fill,line:{fill:line,width:line==='none'?0:1.5}});}
function text(s,value,x,y,w,h,size=27,color=C.ink,bold=false){const t=shape(s,'textbox',x,y,w,h,'none');t.text=value;t.text.style={fontFamily:font,fontSize:size,color,bold,verticalAlignment:'top'};t.text.insets=0;return t;}
function slide(title,notes,appendix=false){const s=p.slides.add();s.background.fill=C.white;text(s,title,64,40,1152,90,43,C.ink,true);shape(s,'rect',64,137,1152,3,C.teal);text(s,appendix?'Appendix | RNA knowledge graph':'RNA knowledge graph for interaction prediction',66,676,1060,24,15,C.gray);text(s,String(p.slides.items.length).padStart(2,'0'),1150,676,64,24,15,C.gray);s.speakerNotes.text=notes;return s;}
function box(s,title,body,x,y,w,h,color=C.teal){shape(s,'roundRect',x,y,w,h,C.pale);text(s,title,x+18,y+16,w-36,64,27,color,true);text(s,body,x+18,y+88,w-36,h-98,24);}
function arrow(s,x,y,w=45){shape(s,'rightArrow',x,y,w,25,C.teal);}
function edge(s,x1,y1,x2,y2){const length=Math.hypot(x2-x1,y2-y1);shape(s,'rect',(x1+x2)/2-length/2,(y1+y2)/2-2,length,4,C.edge,'none',Math.atan2(y2-y1,x2-x1)*180/Math.PI);}
function network(s,x,y,scale=1){
 const ns=[[80,80,'lncRNA A',C.teal],[320,55,'miRNA B',C.gold],[210,225,'circRNA C',C.purple],[450,225,'lncRNA D',C.teal],[65,335,'miRNA E',C.gold]];
 for(const [a,b] of [[0,1],[0,2],[1,2],[1,3],[2,3],[2,4]])edge(s,x+ns[a][0]*scale,y+ns[a][1]*scale,x+ns[b][0]*scale,y+ns[b][1]*scale);
 for(const [nx,ny,label,color] of ns){shape(s,'ellipse',x+(nx-44)*scale,y+(ny-44)*scale,88*scale,88*scale,color);text(s,label,x+(nx-78)*scale,y+(ny+50)*scale,170*scale,40*scale,22*scale,C.ink,true);}
}
function table(s,values,{top=175,height=365,widths=null,size=24}={}){const t=s.tables.add({rows:values.length,columns:values[0].length,left:72,top,width:1136,height,values,...(widths?{columnWidths:widths}:{})});t.borders.assign({fill:'#D4DFE3',width:1,style:'solid'});for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){const cell=t.getCell(r,c);cell.fill=r===0?C.ink:r%2===0?'#F4F7F8':C.white;cell.text.style={fontFamily:font,fontSize:size,color:r===0?C.white:C.ink,bold:r===0};}return t;}
function chart(s,categories,series,{top=169,height=420,title='Test average precision',legend=true}={}){const ch=s.charts.add('bar',{position:{left:72,top,width:1136,height},title,titleTextStyle:{typeface:font,fontSize:24,fill:C.ink},categories,series:series.map(r=>({...r,values:r.values.map(v=>Number(v.toPrecision(10)))})),hasLegend:legend,legend:{position:'bottom',textStyle:{typeface:font,fontSize:20,fill:C.ink}},barOptions:{direction:'column',grouping:'clustered',gapWidth:100},xAxis:{textStyle:{typeface:font,fontSize:21,fill:C.ink}},yAxis:{min:0,max:1,numberFormatCode:'0.00',textStyle:{typeface:font,fontSize:20,fill:C.gray},majorGridlines:{fill:'#DDE5E9',width:1}},dataLabels:{showValue:!legend,position:'outEnd',numberFormatCode:'0.000',textStyle:{typeface:font,fontSize:23,fill:C.ink}},chartFill:C.white,plotAreaFill:C.white});applyPresentationChartFont(ch,{fontFamily:font});}
const srcKG='Repository sources: src/graph/build.py, src/graph/evidence.py, scripts/download_data.py, scripts/build_graph.py, scripts/report_links.py and configs/rna_interaction.yaml. NPInter supplies RNA interactions; Rfam supplies family annotations, never interaction edges. Optional disease integration exists but is off for the RNA results. Edge metadata are retained where supplied; missing annotations remain missing. NPInter: https://doi.org/10.1093/nar/gkac1002.';
const srcCold='Evidence: docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml. Selected expanded-label/masked-neighborhood recipe, hidden width 64, three seeds 11/23/37. Same NPInter corpus, not external biological validation. AP is not classification accuracy. The primary partition label 20261117 is a numeric split identifier, not a claimed experiment date.';
const srcGrouped='Evidence: docs/completed_experiments/one_week_tests_20261110/leakage_summary.json; configs/rna_one_week_tests_20261110_leakage.yaml. Combined grouping is approximate: full-sequence sketch candidates plus conservative alignments, shared seeds and verified mature/processing relationships. Different cohort and smaller architecture than the historical cold study; cross-study AP differences do not measure leakage causally.';
const srcArm='Evidence: docs/completed_experiments/arm_training_20261114/summary.json and selection.json; configs/rna_arm_training.yaml. Thirty fits, three seeds, trainable two-layer GraphSAGE width 32, no dropout; weights .03/.1 where applicable. Checkpoints and weights selected on validation before test scoring. This is a declared feature-mixture stress test, not measured arm expression. ExactLine and robust ranking are prior building blocks; no new general optimizer claimed.';

{
 const s=slide('An RNA Knowledge Graph for Interaction Prediction',srcKG+' Present this as the complete engineering and experimental project. Established RNA-FM and GraphSAGE are credited; the student implemented the data/evidence pipeline, RNA-specific integration and evaluation.');
 text(s,'RNA-FM, graph learning\nand mature-miRNA pairing',72,190,650,160,39,C.teal,true);
 text(s,'Tanay Kadam\nNCSU ECE 592 / CSC 591\nNovember 2026',76,430,630,125,27);
 network(s,750,210,0.84);text(s,'Illustrative RNA interaction subgraph',744,594,450,35,20,C.gray);
}
{
 const s=slide('The task: prioritize missing RNA interactions',srcKG+' Explain: a knowledge graph organizes entities, their recorded relationships, and source evidence. Here entities are RNAs with different biotypes. A database association need not prove direct physical binding. The target is candidate ranking, especially for RNAs absent from the training-node cohort.');
 network(s,72,190,0.92);
 box(s,'Known evidence','Recorded RNA associations form the graph.',675,178,525,155);
 box(s,'Prediction query','Given an RNA and a partner, estimate an interaction score.',675,355,525,175);
 text(s,'Application: prioritize candidates for further investigation.',690,563,490,74,27,C.teal,true);
}
{
 const s=slide('Knowledge graph schema and evidence',srcKG+' This is an attributed RNA knowledge graph, not a claim that the reported predictor is a multi-entity disease KG embedding model. lncRNA, miRNA and circRNA are biological categories of RNA nodes. Relationship categories and evidence are stored in attributes. The selected GraphSAGE model uses the filtered RNA adjacency, not every relation/provenance attribute as a learned input.');
 table(s,[['KG component','What we store'],['RNA entities','Identifiers, names, RNA biotype'],['RNA-RNA edges','Recorded interactions and interaction categories'],['Node annotations','Rfam family/category when available'],['Evidence provenance','Source, PubMed, method, tissue/cell when supplied']],{top:174,height:340,widths:[350,786]});
 text(s,'Learning uses an RNA-only projection of this KG. Disease layers are optional and were not used in these results.',80,550,1120,90,27,C.teal,true);
}
{
 const s=slide('Knowledge graph construction',srcKG+' Ownership: implement parsing, scope filters, identifier handling, symmetric edge deduplication, self-loop removal, normalized evidence tuples and exported graph/link reports. NPInter ZIP archives can carry .gz filenames; downloader checks magic bytes. Do not claim every public annotation is experimentally direct.');
 box(s,'1. Collect','NPInter interactions\nRfam annotations\nmiRBase sequences',68,200,260,280);
 arrow(s,338,326,42);
 box(s,'2. Normalize','RNA scope and IDs\nDuplicate pairs\nEvidence records',390,200,260,280);
 arrow(s,660,326,42);
 box(s,'3. Build KG','Annotated RNA nodes\nInteraction edges\nProvenance reports',712,200,260,280);
 arrow(s,982,326,42);
 text(s,'Model\ninputs',1045,294,160,105,33,C.teal,true);
 text(s,'Rfam categorizes nodes; miRBase resolves precursor/mature sequences. Neither is used as a new interaction source.',77,535,1125,88,26);
}
{
 const s=slide('The KG learning projection',srcCold+' Counts describe the sequence-covered primary learning projection and selected split, not a fresh census of every graph version. Known RNA message edges are not the number of eligible supervised labels. Query supervised edges are excluded from shared topology; held-out RNA IDs do not appear in training candidates or message edges. Cold nodes obtain sequence features without revealing test neighbors.');
 table(s,[['Primary experiment','Count'],['Sequence-covered RNA nodes','9,835'],['Known RNA message edges','37,942'],['Warm / validation / test nodes','8,364 / 488 / 983'],['Observed training pairs','4,216'],['Observed validation / test pairs','623 / 977']],{top:170,height:360,widths:[760,376]});
 text(s,'Evaluate recorded links against matched unreported candidates; an unreported pair is not a verified negative.',80,559,1120,78,26,C.teal,true);
}
{
 const s=slide('Model architecture: the KG supplies graph context',srcCold+' Model source: src/models/protein_context.py MeanSAGE; src/models/rna_pairing.py PairingPredictor and SeedEvidence. RNA-FM is an existing pretrained RNA transformer (640-dimensional representations), GraphSAGE is an established architecture. We implemented the task-specific pipeline and integration, not those published architectures. The selected model does not consume all KG edge metadata. RNA-FM https://arxiv.org/abs/2204.00300; GraphSAGE https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html.');
 box(s,'RNA sequences','RNA-FM embeddings',72,181,300,150);
 box(s,'RNA knowledge graph','Filtered adjacency\nKnown training context',72,369,300,188);
 arrow(s,392,263,52);arrow(s,392,442,52);
 box(s,'GraphSAGE encoder','Sequence features +\nneighborhood aggregation',466,263,340,215);
 arrow(s,826,351,54);
 box(s,'Pair decoder','Candidate interaction\nscore',901,280,305,175);
 text(s,'Mature-miRNA evidence adds a learned, availability-gated pairing score.',474,538,727,84,29,C.teal,true);
}
{
 const s=slide('Adding mature-miRNA pairing evidence',srcCold+' Source: src/models/rna_pairing.py and mature-arm accession mapping. A precursor can produce 5p and 3p mature sequences. Official accessions resolve the mappings; full resolved targets are scanned for canonical complementary seed evidence. Counts/densities and beyond-prefix features feed a learned head. Original policy pools channels by coordinate-wise maximum across directions/arms. This is sequence compatibility evidence, not proof of physical interaction. miRBase https://www.mirbase.org/download/.');
 box(s,'Accession mapping','Precursor record\nMature 5p / 3p arms',75,189,330,220);
 arrow(s,425,282,54);
 box(s,'Target scanning','Complementary seed sites\nCounts and densities',499,189,330,220);
 arrow(s,849,282,54);
 box(s,'Learned branch','Pairing head\nAvailability and gate',923,189,282,220);
 text(s,'Final score = graph decoder + gated pairing contribution',82,471,1110,80,34,C.teal,true);
 text(s,'Graph context captures recorded relationships; pairing supplies candidate-specific sequence evidence.',82,564,1100,76,26);
}
{
 const s=slide('Evaluation and matched controls',srcCold+' 108 historical full fits include factorial label/masking comparisons and replications. Genuine pairing is compared with channels set to zero and a dinucleotide-preserving shuffled sequence control. Select configuration using mean validation AP over three initialization seeds, then score test. Multiple split identifiers refer to overlapping data from one corpus, not independent external datasets.');
 table(s,[['Control','Question tested'],['Graph + RNA-FM baseline','What does the model predict without pairing?'],['Genuine mature-miRNA pairing','Does candidate-specific pairing help?'],['Shuffled pairing sequences','Is the gain more than adding feature channels?'],['Relation-grouped split','Does the pattern survive stronger grouping?']],{top:173,height:350,widths:[465,671],size:23});
 text(s,'Metric: average precision (AP). Three initialization seeds; settings selected on validation.',80,563,1110,77,28,C.teal,true);
}
{
 const s=slide('Pairing improves the primary KG-based predictor',srcCold+' Genuine pairing primary mean AP .7753466693, sample SD .0106814099; no-pairing baseline .7483821050, sample SD .0022930115; shuffled .7481764473, sample SD .0052104695. Across three overlapping split variants, do not claim independent biological replication or universal performance.');
 const ids=[20261117,20261119,20261120];
 chart(s,['Split A (primary)','Split B','Split C'],['unary','raw_seed','decoy_seed'].map((condition,j)=>({name:['Graph + RNA-FM','+ genuine pairing','+ shuffled pairing'][j],values:ids.map(q=>d.cold.find(r=>r.partition===q&&r.condition===condition).test_ap_mean),fill:[C.gray,C.teal,C.gold][j]})));
 text(s,'Primary AP: 0.74838 → 0.77535   |   +2.70 percentage points',80,606,1120,47,28,C.teal,true);
}
{
 const s=slide('Grouped evaluation separates graph and pairing effects',srcGrouped+' Under combined grouping: sequence .53626, sequence+pairing .63821, sequence+graph .55840, all .64756. Graph gains are modest beside pairing: +.02214 without pairing and +.00934 when pairing is present. This does not justify calling graph context the dominant numerical source of improvement. Grouping audit counts crossing constraints: processing/mature 9, seed 186, sequence similarity 14; 8556 combined groups.');
 const rows=d.grouped.filter(r=>r.split==='combined');
 chart(s,['Sequence','Sequence + pairing','Sequence + graph','All features'],[{name:'Grouped test AP',values:rows.map(r=>r.test_ap_mean),fill:C.teal}],{legend:false,height:389});
 text(s,'Graph + pairing: 0.64756   |   Graph without pairing: 0.55840',80,575,1120,49,27,C.teal,true);
 text(s,'Separate cohort and smaller architecture; AP values are not directly comparable with the primary experiment.',80,628,1120,35,19,C.gray);
}
{
 const s=slide('Arm-uncertainty training results',srcArm+' One shared p applies to all targets of the same precursor. Boundary search adds worst joint hinge-ranking loss to ordinary original-policy BCE. Validation gate required 10% less worst loss than strongest eligible control and AP drop at most .5 percentage points. Exact improves validation loss .2653% over grid, misses target; test worst loss is .2992% worse than grid. Do not transfer the .77535 AP from the historical recipe to these freshly trained smaller models.');
 text(s,'One precursor → two mature arms → one shared mixture across its targets',80,172,1120,84,30,C.teal,true);
 table(s,[['Fresh training comparison','Test AP','Worst-mixture loss ↓'],['Ordinary training','0.65962','0.80635'],['17-point grid training','0.65372','0.72684'],['Activation-boundary training','0.65397','0.72901']],{top:278,height:245,widths:[590,235,311]});
 text(s,'Thirty matched fits. Boundary search did not outperform grid training or retain the required AP margin.',80,561,1110,81,28);
}
{
 const s=slide('Demonstration: inspect candidate ranking stability','Open output/final_project/demo.html. Use a preselected saved query/checkpoint, show the candidate list, vary the shared feature-mixture slider, and inspect a worst-rank witness. This demo replays saved model curves; it does not query NPInter live or run new RNA-FM inference. The main predictive policy and the exploratory feature-mixture policy are distinct. Present for about 45 seconds; a saved offline backup avoids network dependence.');
 box(s,'1. Select a query','Saved RNA and model checkpoint',76,191,350,225);
 box(s,'2. Inspect targets','Current scores and candidate ranks',465,191,350,225);
 box(s,'3. Vary arm mixture','Compare current and worst ranks',854,191,350,225);
 text(s,'The KG-trained model supplies scores; the demo exposes the saved ranking analysis.',80,472,1110,90,31,C.teal,true);
 text(s,'Offline file: output/final_project/demo.html',80,599,1110,43,25,C.gray);
}
{
 const s=slide('What we implemented and what we reused',srcKG+' Implemented components: parsing/normalization/graph construction, experiment orchestration and split audit, pairing integration, sensitivity/training extension and demo. Established architectures are reused or locally implemented from known designs. AI assistance supported implementation, analysis and writing; the student is responsible for understanding and explaining the work. Do not say GraphSAGE or RNA-FM was invented in this project.');
 table(s,[['Project work','Established building blocks'],['KG construction and evidence normalization','NPInter, Rfam, miRBase resources'],['Sequence / graph / pairing integration','RNA-FM and GraphSAGE architectures'],['Matched controls and grouping audit','Standard AP and validation selection'],['Arm stress objective, analysis and demo','Robust ranking and activation-region analysis']],{top:177,height:360,widths:[590,546],size:24});
 text(s,'Contribution: an implemented RNA-specific KG prediction pipeline and controlled experimental study.',80,569,1120,78,28,C.teal,true);
}
{
 const s=slide('Takeaways and limitations',srcCold+' '+srcGrouped+' '+srcArm+' The professor approved presenting the current RNA results; this is not a claim of global research novelty. RNA associations are incomplete; candidate negatives are uncertain. Experiments reuse one source corpus, do not validate new physical interactions, and do not establish SOTA. The positive direct-evidence subset did not consistently beat shuffled controls in the earlier source breakdown, so do not generalize gains to every evidence type.');
 text(s,'Built an evidence-attributed RNA knowledge graph and a prediction pipeline.',80,177,1110,95,33,C.teal,true);
 text(s,'Pairing improved the internal graph-based predictor and remained useful under grouping.',80,294,1110,95,31);
 text(s,'The arm-training extension did not improve on grid training.',80,411,1110,78,31);
 text(s,'Limits: incomplete labels, one corpus, assumed arm mixtures, and no external biological confirmation.',80,527,1110,108,28,C.gray);
}
{
 const s=slide('Grouping audit and split safeguards',srcGrouped+' Supervised query links are excluded from message topology. Approximate full-sequence grouping uses 2087 sketch candidates and 1645 nonidentical alignments; 14 length exclusions and four overly frequent sketch k-mers were excluded. Constraints are not counts of all related pairs or mislabeled examples. Homology leakage is not proven eliminated.',true);
 table(s,[['Crossing relation in earlier split','Constraint links'],['Shared mature arm / processing','9'],['Shared mature six-base seed','186'],['Conservative full-sequence similarity','14'],['Combined grouping components','8,556']],{top:179,height:330,widths:[800,336]});
 text(s,'Keep declared related components together; report retained cohorts and approximation limits.',80,556,1110,85,28,C.teal,true);
}
{
 const s=slide('All six arm-training controls',srcArm+' Eligible stress queries: 300 training, 171 validation, 100 testing. Full RNA-FM, hidden width 32, two graph layers, no dropout. Three seeds and two augmented loss weights. Ordinary and no-pairing use weight 0. No-pairing has poor predictive AP despite low stress loss, so reducing stress by ignoring arms is not success.',true);
 const names={ordinary:'Ordinary',random:'Random mixtures',independent:'Independent mixtures',grid:'17-point grid',exact:'Boundary search',no_pairing:'No pairing'};
 table(s,[['Method','Weight','Test AP','Worst loss'],...Object.entries(d.arm_training.means).map(([mode,m])=>[names[mode],String(d.arm_training.selection.selected.find(r=>r.mode===mode).weight),m.test.ap.toFixed(5),m.test.stress_loss.toFixed(5)])],{top:168,height:392,widths:[480,150,250,256]});
 text(s,'Checkpoint and weight selection used validation only. The declared success gate failed.',80,597,1110,49,26,C.teal,true);
}
{
 const s=slide('Frozen-model sensitivity analysis','Evidence: docs/completed_experiments/final_project_20261114/summary.json and curves.npz. Exact shared-path analysis enumerates learned ReLU activation boundaries and score crossings, then evaluates cells/ties. Full interval [0,1], 32 biological queries reused across three checkpoints (96 evaluations), 64 targets each. Certificates describe model rank stability, not true biological interaction. The 401-point grid made no false acceptances here. Antecedents: ExactLine https://arxiv.org/abs/1908.06214 and uncertain top-k ranking https://www.vldb.org/pvldb/vol11/p866-mouratidis.pdf.',true);
 const a=d.sensitivity[0];
 table(s,[['Full arm-mixture interval','Count'],['Independent-score certificates',String(a.independent_certified)],['Pairwise-bound certificates',String(a.pairwise_certified)],['Finite-region top-five memberships',String(a.certified)],['Endpoint-only false acceptances',String(a.endpoint_false_certificates)],['401-point grid false acceptances',String(a.grid_false_certificates)]],{top:170,height:370,widths:[860,276]});
 text(s,'Sensitivity analysis is a separate counterfactual feature policy; its predictive AP was not measured.',80,572,1110,76,27,C.teal,true);
}
{
 const s=slide('Reproducibility and project files','Latest full repository suite: docs/completed_experiments/protein_adaptive_20261114/pytest.xml, 672 tests, no failures/errors/skips. This suite includes tests for an additional separate protein pilot, not RNA biological evidence. RNA arm-training validation has 18 checkpoint replays, 1800 direct model witnesses and 216 dense checks. Source and claims: docs/FINAL_PROJECT_REPRODUCTION.md; docs/FINAL_PROJECT_CLAIMS.md. NPInter, RNA-FM, GraphSAGE, miRBase and ExactLine sources appear in the relevant notes.',true);
 table(s,[['Available artifact','Purpose'],['672 passing repository tests','Software verification on Seeklab'],['YAML configs and evidence receipts','Reproduce and audit experiments'],['final_report.pdf / demo.html','Methods, results and offline demonstration'],['github.com/tanay-kadam/RNA','Source, results and presentation files']],{top:178,height:330,widths:[560,576]});
 text(s,'No raw databases, large trained weights or credentials are stored in the submission repository.',80,555,1110,90,27,C.gray);
}

const candidate=path.join(build,'candidate.pptx');
await(await PresentationFile.exportPptx(p)).save(candidate);
const tables=[3,5,8,11,13,15,16,17,18];
const result=await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:final,
 pythonExecutable:process.env.RUNTIME_PYTHON??path.join(deps,'python/python.exe'),
 integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',...tables.flatMap(n=>['--require-native-table-slide',String(n)])],
 explicitTotalSlideCount:18,requiredNativeTableOwnerSlides:tables,requiredNativeChartOwnerSlides:[9,10],
 materializeLiteralChartWorkbooks:true,fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,
 receiptPath:path.join(build,'validation.json')});
const rendered=await PresentationFile.importPptx(await FileBlob.load(final));
for(let i=0;i<rendered.slides.items.length;i++){const blob=await rendered.export({slide:rendered.slides.items[i],format:'png',scale:1});await fs.writeFile(path.join(build,'previews',`slide-${String(i+1).padStart(2,'0')}.png`),new Uint8Array(await blob.arrayBuffer()));}
await fs.writeFile(path.join(build,'render_receipt.json'),JSON.stringify({slides:rendered.slides.items.length,finalPath:final,allSlidesRendered:true},null,2));
console.log(JSON.stringify({slides:p.slides.items.length,finalPath:final,validated:result}));

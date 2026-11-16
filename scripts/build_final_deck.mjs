import fs from 'node:fs/promises';
import path from 'node:path';
import os from 'node:os';
import {pathToFileURL} from 'node:url';

const root=path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/(\w:)/,'$1')),'..');
const runtime=process.env.RUNTIME_NODE_MODULES ?? path.join(os.homedir(),'.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules');
process.env.RUNTIME_NODE_MODULES=runtime;
const skill=process.env.PRESENTATION_SKILL_DIR ?? path.join(os.homedir(),'.codex/plugins/cache/openai-primary-runtime/presentations/26.1110.11613/skills/presentations');
const {Presentation,PresentationFile,FileBlob}=await import(pathToFileURL(path.join(runtime,'@oai/artifact-tool/dist/artifact_tool.mjs')).href);
const {finalizePresentation,resolvePresentationFont,applyPresentationChartFont}=await import(pathToFileURL(path.join(skill,'container_tools/artifact_tool_utils.mjs')).href);
const data=JSON.parse(await fs.readFile(path.join(root,'output/final_project/project_results.json'),'utf8'));
const build=path.join(root,'results/final_presentation_arm_training_v1');
const final=path.resolve(root,process.argv[2]??'output/final_project/presentation.pptx');
await fs.mkdir(build,{recursive:true});
await fs.mkdir(path.join(build,'previews'),{recursive:true});
const font=resolvePresentationFont({fontFamily:'Arial'});
const p=Presentation.create({slideSize:{width:1280,height:720}});
const C={ink:'#19323D',teal:'#087F8C',gray:'#607380',light:'#E8EFF1',gold:'#B88631',white:'#FFFFFF'};

function text(slide,value,x,y,w,h,size=28,color=C.ink,bold=false){
 const s=slide.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
 s.text=value;s.text.style={fontFamily:font,fontSize:size,color,bold,verticalAlignment:'top'};return s;
}
function slide(title,notes){
 const s=p.slides.add();s.background.fill=C.white;
 text(s,title,66,44,1148,92,46,C.ink,true);
 text(s,'RNA prediction under arm uncertainty',68,672,1000,24,16,C.gray);
 text(s,String(p.slides.items.length).padStart(2,'0'),1150,672,70,24,16,C.gray);
 s.speakerNotes.text=notes;return s;
}
function paragraph(s,value,y=154,size=29,h=140){return text(s,value,72,y,1128,h,size)}
function lines(s,items,start=164,gap=104){items.forEach((v,i)=>text(s,v,78,start+i*gap,1110,gap-16,29))}
function table(s,values,{top=170,height=330,widths=null}={}){
 const t=s.tables.add({rows:values.length,columns:values[0].length,left:72,top,width:1136,height,values,...(widths?{columnWidths:widths}:{})});
 t.borders.assign({fill:'#D4DFE3',width:1,style:'solid'});
 for(let r=0;r<values.length;r++)for(let c=0;c<values[0].length;c++){
  const cell=t.getCell(r,c);cell.fill=r===0?C.ink:(r%2===0?'#F4F7F8':C.white);
  cell.text.style={fontFamily:font,fontSize:24,color:r===0?C.white:C.ink,bold:r===0};
 }
 return t;
}
function chart(s,categories,series,{top=160,height=430,yMax=1,yMin=0,title='Test average precision',line=false}={}){
 const ch=s.charts.add(line?'line':'bar',{position:{left:72,top,width:1136,height},title,
  titleTextStyle:{typeface:font,fontSize:24,fill:C.ink},categories,
  series:series.map(s=>({...s,values:s.values.map(v=>Number(v.toPrecision(10)))})),
  hasLegend:series.length>1,legend:{position:'bottom',textStyle:{typeface:font,fontSize:21,fill:C.ink}},
  ...(line?{lineOptions:{smooth:false}}:{barOptions:{direction:'column',grouping:'clustered',gapWidth:100}}),
  xAxis:{textStyle:{typeface:font,fontSize:21,fill:C.ink},line:{fill:'#BAC9CF',width:1}},
  yAxis:{min:yMin,max:yMax,numberFormatCode:line?'0.0':'0.00',textStyle:{typeface:font,fontSize:21,fill:C.gray},majorGridlines:{fill:'#DDE5E9',width:1}},
  dataLabels:{showValue:!line&&series.length===1,position:'outEnd',numberFormatCode:'0.000',textStyle:{typeface:font,fontSize:23,fill:C.ink}},
  chartFill:C.white,plotAreaFill:C.white});
 applyPresentationChartFont(ch,{fontFamily:font});return ch;
}
const srcCold='Sources: docs/completed_experiments/rna_cold_training/audited_results.json; configs/rna_cold_training.yaml.';
const srcGroup='Source: docs/completed_experiments/one_week_tests_20261110/leakage_summary.json. Approximate relation grouping, same NPInter corpus, unreported negatives.';
const srcSens='Sources: docs/completed_experiments/final_project_20261114/summary.json and curves.npz; configs/rna_final_project.yaml; docs/final_project_plan.md.';
const srcTraining='Sources: docs/completed_experiments/arm_training_20261114/summary.json, selection.json and local_verification.json; configs/rna_arm_training.yaml; docs/arm_training_plan.md. Same reused NPInter corpus. All 30 fits completed; validation selected settings before test scoring.';

{
 const s=slide('RNA prediction under arm uncertainty',
  'Course project by Tanay Kadam. Introduce the task as candidate ranking for non-coding RNA interactions. The project uses an RNA foundation encoder and graph models. It has no chat LLM or tool-using agent. This submission makes a bounded implementation contribution and does not establish a literature-first algorithm.');
 text(s,'Learning with uncertain mature-miRNA arms',74,200,1100,140,58,C.teal,true);
 text(s,'Tanay Kadam\nNorth Carolina State University\nECE 592 / CSC 591 · November 2026',76,400,1070,150,28);
}
{
 const s=slide('Prediction task', 'An observed database pair is a labeled association and may not be a direct physical binding measurement. Unreported pairs are unlabeled candidates, not experimentally established negatives. AP on a balanced candidate list is not accuracy or all-pairs precision. Source: NPInter v5 paper, https://doi.org/10.1093/nar/gkac1002.');
 lines(s,['Input: an RNA absent from the training graph and a candidate partner.',
  'Output: a model score that prioritizes recorded interaction candidates.',
  'Goal: combine sequence, known RNA context and mature-miRNA pairing evidence.',
  'Evaluation: average precision on observed versus matched unreported pairs.'],158,108);
}
{
 const s=slide('Data and cold-node evaluation',srcCold+' Official miRBase sequences and precursor mapping: https://www.mirbase.org/download/. RNA-FM: https://arxiv.org/abs/2204.00300. Counts are the expanded-label primary partition.');
 table(s,[['Primary partition 20261117','Count'],['Sequence-covered RNA nodes','9,835'],['Warm / validation / test nodes','8,364 / 488 / 983'],['Common RNA message edges','37,942'],['Expanded observed training pairs','4,216'],['Observed validation / test pairs','623 / 977']],{top:154,height:390,widths:[750,386]});
 paragraph(s,'Each evaluation positive has one matched unreported candidate. Held-out RNA IDs do not enter training candidates or message edges.',572,24,72);
}
{
 const s=slide('Learned pairing integration', 'Repository code: src/models/rna_pairing.py, PairingPredictor and SeedEvidence; src/models/protein_context.py, MeanSAGE. RNA-FM embeddings are 640-dimensional. Input descriptors include shared composition and subtype information. Genuine pairing scans full resolved targets, with log-count, density and beyond-prefix channels. Coordinate-wise max pools both directions and arms in the original predictive policy. GraphSAGE precedent: https://proceedings.neurips.cc/paper/2017/hash/5dd9db5e033da9c6fb5ba83c7a7ebea9-Abstract.html.');
 lines(s,['RNA-FM sequence features feed a two-layer graph encoder.',
 'Official accessions map precursors to mature-miRNA sequences.',
 'Full-target seed scans produce a learned pairing-evidence branch.',
 'Final logit = graph decoder + availability × learned gate × pairing head.'],154,108);
}
{
 const s=slide('Controls and training choices',srcCold+' Four factorial cells compare legacy/expanded labels and intact/masked neighborhoods. The selected recipe uses expanded labels, masked neighborhoods and width 64. Query masking samples 25 percent of warm nodes each epoch. Shared topology excludes eligible supervised evidence pairs. 108 full fits, including replication jobs.');
 table(s,[['Comparison','What changes'],['RNA baseline','Pairing evidence channels set to zero'],['Genuine pairing','Accession-linked mature-sequence channels'],['Shuffled pairing','Dinucleotide-preserving sequence control'],['Label / masking ablations','Shared graph, sampler and search budget']],{top:162,height:335,widths:[390,746]});
 paragraph(s,'Select by mean validation AP across seeds 11, 23 and 37. Preserve the selected configuration before test evaluation.',542,28,90);
}
{
 const s=slide('Pairing improves the internal cold-node task',srcCold+' Mean test AP across three initializations; exact SDs and per-seed results are in the report/CSV. Partitions overlap one corpus and are not external replications. Primary AP is .7753466693 versus .7483821050.');
 const partitions=[20261117,20261119,20261120];
 chart(s,partitions.map(String),['unary','raw_seed','decoy_seed'].map((condition,j)=>({name:['RNA baseline','Genuine pairing','Shuffled pairing'][j],values:partitions.map(q=>data.cold.find(r=>r.partition===q&&r.condition===condition).test_ap_mean),fill:[C.gray,C.teal,C.gold][j]})));
 paragraph(s,'Primary partition: AP 0.77535 versus 0.74838 without pairing. Split variability remains substantial.',606,24,54);
}
{
 const s=slide('Biological relationships cross the old partition',srcGroup+' These are recorded constraint links, not every related pair or a count of invalid labels. The alignment discovery is approximate: 2,087 sketch candidates, 1,645 nonidentical alignments, 14 length exclusions, four frequent sketch k-mers excluded.');
 table(s,[['Grouping relation','Crossing constraint links'],['Shared mature arm / processing','9'],['Shared mature six-base seed','186'],['Conservative full-sequence similarity','14']],{top:170,height:290,widths:[770,366]});
 paragraph(s,'Combined components create 8,556 groups. The new split holds these declared components together.',506,30,100);
}
{
 const s=slide('Pairing remains useful on the grouped cohort',srcGroup+' Separate small architecture comparison: 32-component sequence representation, fixed one-hop graph aggregation and neural decoder. This is not the historical larger GraphSAGE recipe. Mean test APs: .53626, .63821, .55840 and .64756. Cohorts differ and their AP gap is not a causal leakage estimate.');
 const rows=data.grouped.filter(r=>r.split==='combined');
 chart(s,['Sequence','Sequence + pairing','Sequence + graph','All features'],[{name:'Test AP',values:rows.map(r=>r.test_ap_mean),fill:C.teal}],{height:420});
 paragraph(s,'Graph + pairing: 0.64756 AP. Graph without pairing: 0.55840 AP. All three initialization differences are positive.',596,25,66);
}
{
 const s=slide('Query-shared arm uncertainty during training',srcTraining+' Contribution: an RNA-specific grouped stress objective added to the existing predictor. One common p applies to all targets of q. Convex hinge sums on each affine activation region attain their maxima at region endpoints; compute every hidden activation boundary and retain gradients through a selected moving root. This builds on ExactLine https://arxiv.org/abs/1908.06214, differentiable abstract interpretation https://proceedings.mlr.press/v80/mirman18b.html, and adversarial ranking https://arxiv.org/abs/2002.11293. It is not a new general robust optimizer.');
 lines(s,['One precursor has two mapped mature-arm sequences.',
 'One shared mixture p applies to every target of that precursor.',
 'Find the mixture with the largest joint recorded-versus-unreported ranking loss.',
 'Train with ordinary prediction loss + weighted worst-mixture loss.'],157,108);
}
{
 const arm=data.arm_training,names={ordinary:'Ordinary',random:'Random mixture',independent:'Independent mixtures',grid:'17-point grid',exact:'Boundary search',no_pairing:'No pairing'};
 const s=slide('Thirty fresh fits with matched controls',srcTraining+' Full RNA-FM features, width 32, two trainable graph layers, zero dropout, same initialization per seed. Eligible stress queries: 300 train / 171 validation / 100 test. Training and all targets warm; validation/test queries cold. Two weights .03/.1 for four augmented modes and three seeds each, plus ordinary and no-pairing for three seeds: 30 fits. Checkpoints and settings selected on validation. No-pairing is AP-ineligible. The 0.1 independent condition is ineligible for seed 23; .03 selected. All listed APs are means on the full supervised candidate sets.');
 table(s,[['Training method','Weight','Val AP','Test AP'],...Object.entries(arm.means).map(([mode,m])=>[names[mode],String(arm.selection.selected.find(r=>r.mode===mode).weight),m.validation.ap.toFixed(5),m.test.ap.toFixed(5)])],{top:155,height:400,widths:[452,150,267,267]});
 paragraph(s,'Same grouped partition and architecture. The no-pairing control exposes the cost of ignoring arm evidence.',585,25,66);
}
{
 const arm=data.arm_training,rows=Object.entries(arm.means);
 const s=slide('Boundary search does not beat grid training',srcTraining+' Declared success gate fails. Strongest eligible validation control is the 17-point grid. Exact validation loss improves by only .2653%, versus the 10% target. Test loss is .2992% worse than grid. Boundary versus grid paired query-group bootstrap loss difference interval [-.0092205,.0162450], including zero. Boundary test AP .653974 versus ordinary .659624, a .564987 percentage-point decline beyond the .5-point tolerance. Exact improves test stress loss 9.591% over ordinary; grid improves it further. No-pairing has lower loss but much worse AP.');
 chart(s,['Ordinary','Random','Independent','Grid','Boundary','No pairing'],[{name:'Test worst-mixture loss',values:rows.map(([,m])=>m.test.stress_loss),fill:C.teal}],{title:'Query-mean test worst-mixture hinge loss (lower is better)',height:405});
 paragraph(s,'Boundary search: 9.59% less loss than ordinary training, but a 0.565-point AP decline. The declared success gate fails.',587,25,70);
}
{
 const s=slide('Earlier frozen-model arm sensitivity',srcSens+' This separate frozen-checkpoint analysis predates the new training experiment. The original prediction policy pools arm features by coordinate-wise maximum. This exploratory policy instead interpolates separate arm feature vectors before the learned ReLU head. Original predictor AP does not transfer to this changed policy. p is not measured expression. Query and target choice uses SHA256 ordering without scores or labels.');
 paragraph(s,'A precursor may map to two different mature sequences. Target rankings can depend on which pairing features dominate.',160,31,120);
 text(s,'c(p) = p × c(arm A) + (1 − p) × c(arm B)',80,318,1120,80,38,C.teal,true);
 paragraph(s,'Hold graph context, gate and checkpoint fixed. Vary one shared feature-mixture weight across all 64 targets.',430,29,110);
 paragraph(s,'This is a defined counterfactual input path. Its accuracy has not been measured.',566,24,70);
}
{
 const s=slide('Finite-region rank sensitivity',srcSens+' For each target, enumerate every hidden activation boundary, then every competitor score crossing in every activation region. Evaluate boundaries and intervening open cells. Record maximum pessimistic rank and an attaining witness p. Algebraic completeness holds in exact real arithmetic. Float64 plus a conservative 1e-8 tie margin is not an interval-arithmetic proof. Established antecedents: https://www.vldb.org/pvldb/vol11/p866-mouratidis.pdf and https://arxiv.org/abs/1702.01135.');
 lines(s,['1. Find every point where a hidden ReLU switches activation.',
 '2. Find candidate score crossings inside each resulting linear region.',
 '3. Evaluate crossing points and the open cells between them.',
 '4. Certify top-five membership only if the worst rank is at most five.'],158,106);
}
{
 const s=slide('Tighter bounds and endpoint failures',srcSens+' Counts sum memberships across 96 query/checkpoint evaluations: 32 queries reused across three seeds. The pairwise and independent controls are conservative bounds. Endpoint-only and grid checks are approximations. Median enumeration time .148/.117 seconds. The 401-point grid makes no false acceptances here.');
 const a=data.sensitivity;
 table(s,[['Across 96 query / checkpoint evaluations','p in [0,1]','p in [.1,.9]'],
 ['Independent-score certificates',String(a[0].independent_certified),String(a[1].independent_certified)],
 ['Pairwise-bound certificates',String(a[0].pairwise_certified),String(a[1].pairwise_certified)],
 ['Finite-region memberships',String(a[0].certified),String(a[1].certified)],
 ['Endpoint-only false acceptances',String(a[0].endpoint_false_certificates),String(a[1].endpoint_false_certificates)],
 ['401-point grid false acceptances',String(a[0].grid_false_certificates),String(a[1].grid_false_certificates)]],{top:156,height:395,widths:[696,220,220]});
 paragraph(s,'Full range: 31 additional memberships over the pairwise bound. These certify model sensitivity, not biological truth.',582,25,66);
}
{
 const e=data.examples[0];
 const s=slide('The learned score changes inside the interval',srcSens+' Illustrative post-analysis example selected for endpoint failures, then endpoint-blend error: query '+e.query+', checkpoint seed '+e.seed+'. Curves show actual ReLU scores on 21 plotted points, not the complete solver probe set. The maximum endpoint-score-blend discrepancy across the analysis is .68321 logits. The plot is explanatory, not an accuracy test.');
 function values(pval){return e.base.map((b,t)=>b+e.weight[t].reduce((total,w,h)=>total+w*Math.max(0,e.offset[t][h]+pval*e.slope[t][h]),0));}
 const mid=values(.5);let ids=e.maximum_rank.map((m,i)=>i).filter(i=>e.endpoint_maximum_rank[i]<=5&&e.maximum_rank[i]>5);
 for(const i of mid.map((_,i)=>i).sort((a,b)=>mid[b]-mid[a]).slice(0,5))if(!ids.includes(i))ids.push(i);
 ids=ids.slice(0,5);const points=Array.from({length:21},(_,i)=>i/20),all=points.map(values),flat=all.flatMap(v=>ids.map(i=>v[i]));
 chart(s,points.map(v=>v.toFixed(2)),ids.map((i,j)=>({name:'Target '+e.targets[i],values:all.map(v=>v[i]),fill:[C.teal,C.gold,C.gray,'#865BA5','#A44448'][j]})),{line:true,yMin:Math.floor(Math.min(...flat)),yMax:Math.ceil(Math.max(...flat)),title:'Frozen model logits versus arm A feature-mixture weight p',height:430});
 paragraph(s,'Interpolating endpoint scores differs from evaluating the nonlinear learned pairing head.',606,25,50);
}
{
 const s=slide('Verification and reproducibility',srcTraining+' Latest XML confirms 646 tests, zero failures/errors/skips. New experiment: 18 selected validation replays, 1,800 actual-model mixture witnesses, 216 dense-grid comparisons and 147 model/test source fingerprints. Max analytical/direct double score error 2.8866e-15. Local metric checks: 144 and five paired query-component bootstrap intervals. Original sensitivity separately retains 122,880 neural probes and 12,288 worst-rank witnesses. A receipt-only NumPy boolean serialization correction was recorded after fits; training and evaluation functions were unchanged.');
 table(s,[['Completed check','Result'],['Repository test suite',`${data.tests.tests} passed`],['New selected validation checkpoint replays','18 passed'],['New actual-head mixture witnesses','1,800 matched'],['New dense-grid comparisons','216 passed'],['Earlier frozen-head rank witnesses','12,288 matched']],{top:158,height:395,widths:[810,326]});
 paragraph(s,'The submission includes report source, editable slides, evidence tables, logs, hashes and an offline demo.',588,25,64);
}
{
 const s=slide('Contribution and limits', 'The project implements a problem-specific integration and a learned-head sensitivity analysis. RNA-FM, GraphSAGE, seed complementarity, uncertain top-k ranking and ReLU verification are established methods. DeepLMI combines RNA-FM and graph learning: https://doi.org/10.1093/bioinformatics/btag145. MiRInter-Trans is a sequence foundation model approach: https://doi.org/10.1093/bioadv/vbag073. No reproduced published-author-code comparison or external biological confirmation supports an SOTA or literature-first claim. Source breakdown in docs/rna_pairing_results.md shows experimental-direct subset does not beat shuffled control.');
 lines(s,['Implemented method: query-shared worst-mixture training for the RNA graph predictor.',
 'Controlled outcome: a working objective, with no demonstrated advantage over grid training.',
 'Prior work supplies robust training, adversarial ranking and activation-region analysis.',
 'Research originality and course acceptance remain unestablished; the corpus and labels limit generalization.'],151,114);
}
{
 const s=slide('Offline demonstration and project files','Open output/final_project/demo.html in any modern browser. Select a saved query/checkpoint, vary p, inspect current ranks and full-interval worst ranks. The witness button evaluates the saved full-precision value even if its slider position is rounded. The browser computes saved curves, not a new RNA-FM inference. Full reproduction guide: docs/FINAL_PROJECT_REPRODUCTION.md. AI assistance supported implementation, orchestration, analysis and writing; review and explanation remain the student responsibility.');
 lines(s,['demo.html: compare newly trained models and inspect earlier rank stability.',
 'final_report.pdf: methods, controlled results, related work and limitations.',
 'code/: source snapshot, configuration, focused tests and compact evidence.',
 'Project repository: github.com/tanay-kadam/RNA'],164,105);
}

const candidate=path.join(build,'candidate.pptx');
await (await PresentationFile.exportPptx(p)).save(candidate);
const nodeBase=path.dirname(path.dirname(runtime));
const runtimeRoot=path.dirname(nodeBase);
const python=process.env.RUNTIME_PYTHON ?? path.join(runtimeRoot,'dependencies/python/python.exe');
const result=await finalizePresentation({workspaceDir:root,candidatePath:candidate,finalPath:final,
 pythonExecutable:python,
 integrityValidatorPath:path.join(skill,'container_tools/inspect_presentation_package_integrity.py'),
 layoutValidatorPath:path.join(skill,'container_tools/inspect_presentation_layout_geometry.py'),
 layoutArgs:['--expected-slide-size-emu','12192000,6858000','--validate-bullet-geometry','--validate-heading-fit',
             ...[3,5,7,10,14,16].flatMap(n=>['--require-native-table-slide',String(n)])],
 explicitTotalSlideCount:18,requiredNativeTableOwnerSlides:[3,5,7,10,14,16],
 requiredNativeChartOwnerSlides:[6,8,11,15],materializeLiteralChartWorkbooks:true,
 fontPolicy:{basis:'design',families:[font]},verifyArtifactToolImport:true,
 receiptPath:path.join(build,'validation.json')});
const rendered=await PresentationFile.importPptx(await FileBlob.load(final));
for(let i=0;i<rendered.slides.items.length;i++){
 const blob=await rendered.export({slide:rendered.slides.items[i],format:'png',scale:1});
 await fs.writeFile(path.join(build,'previews','slide-'+String(i+1).padStart(2,'0')+'.png'),new Uint8Array(await blob.arrayBuffer()));
}
await fs.writeFile(path.join(build,'final_render_receipt.json'),JSON.stringify({slides:rendered.slides.items.length,allSlidesRendered:true,finalPath:final},null,2));
console.log(JSON.stringify({slides:p.slides.items.length,finalPath:final,result}));

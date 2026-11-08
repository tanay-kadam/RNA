import { Button, Card, CardBody, CardHeader, Divider, H1, H2, Row, Stack, Table, Text, useCanvasAction, useHostTheme, useState } from "cursor/canvas";

const root = "C:/Users/kadam/RNA/";
const views = [
  {id:"question", label:"Research question", title:"Can familiar RNA components work in unfamiliar combinations?", text:"Train on natural guide RNAs. Test affinity ordering on experimentally measured guides made by swapping sequence regions or shifting their positions. The proposed contribution must improve transfer beyond the originating paper's mechanistic factor model.", limit:"The biological modularity and engineered variants are already published. Neither is our novelty. No new model has been trained."},
  {id:"audit", label:"Novelty objections", title:"Strong precedents are mandatory baselines", text:"McGeary already provides pairing, offset and mismatch models. scanMiR packages biochemical affinity prediction. miRBind2 and MiRformer predict binding from sequence. MAVE-NN and MoCHI already learn mechanistic and epistatic maps. mRNABench already tests compositional generalization.", limit:"A new encoder, a residual network, or a compositional split alone does not establish an IJCAI contribution."},
  {id:"gate", label:"Pilot gate", title:"The existing factor model gets the first chance to defeat the idea", text:"Reconstruct eligible sequence architectures and fit only natural-guide data. Compare transfer to both reciprocal chimeras. Proposed continuation gate: +0.10 macro Spearman over the strongest validation-selected baseline, positive on both chimeras, with no more than 0.05 mean correlation loss on shifted guides.", limit:"Thresholds are proposed screening rules, not results. Freeze executable settings before fitting. Seven guides in one study cannot establish broad generalization."},
  {id:"kg", label:"KG role", title:"Retain the graph as the evidence and candidate layer", text:"Keep sequence identity, compatible natural-RNA candidates and publication evidence navigable in the existing KG. A successful biochemical model could add clearly labeled hypothesis scores. Any later predictive KG input needs a separate no-KG, degree-only and randomized-graph comparison.", limit:"Do not map synthetic guides to natural nodes, claim in-vitro affinity is cellular repression, or assume the existing KG improves predictions."}
];

const files = [
  ["let-7a, purification 1", "30,468"],
  ["let-7a, purification 2", "29,628"],
  ["miR-155", "37,688"],
  ["miR-1", "32,942"],
  ["let-7a / miR-155 chimera", "35,429"],
  ["miR-155 / let-7a chimera", "31,159"],
  ["let-7a +1 shift", "30,827"],
  ["let-7a -1 shift", "30,534"]
];

export default function RNACompositionDirection() {
  const theme = useHostTheme();
  const dispatch = useCanvasAction();
  const [active, setActive] = useState("question");
  const selected = views.find(view => view.id === active) || views[0];
  const open = (path: string) => dispatch({type:"openFile", path:root + path});
  return <Stack gap={20} style={{padding:24,maxWidth:1080,margin:"0 auto",background:theme.bg.editor,color:theme.text.primary}}>
    <Stack gap={8}>
      <Text size="small" tone="secondary">RESEARCH DIRECTION REVIEW · NOVEMBER 4, 2026</Text>
      <H1>Predict RNA recognition after sequence recombination</H1>
      <Text>Superseded: FAIL AS SPECIFIED. Close precedents cover the proposed model ingredients, and a distinct algorithm remains undefined. Performance was not tested; the exact zero-shot protocol was not shown to be duplicated.</Text>
      <Row gap={12} wrap>
        <Button variant="primary" onClick={() => open("docs/novelty_gate_and_five_alternatives_20261104.md")}>Read final audit and five alternatives</Button>
        <Button onClick={() => open("results/runs/rna_composition_source_audit_20261104_v1/summary.json")}>Inspect download receipts</Button>
      </Row>
    </Stack>
    <Card><CardHeader>Reusable data assets; pilot recommendation withdrawn</CardHeader><CardBody>
      <Text>Experimental relative-affinity estimates and confidence bounds are already downloaded. We can test a biochemical prediction endpoint without inventing negatives or simulated rescue outcomes.</Text>
      <Text tone="secondary">258,675 table rows before filtering, but only seven guide sequences. Rows include related architectures and a repeat purification; they are not independent experiments.</Text>
    </CardBody></Card>
    <Text tone="secondary">The tabs below preserve the original proposal and unexecuted pilot plan for reference. The current decision and replacement hypotheses are in the final audit.</Text>
    <Row gap={8} wrap>{views.map(view => <Button key={view.id} variant={active === view.id ? "primary" : "ghost"} onClick={() => setActive(view.id)}>{view.label}</Button>)}</Row>
    <Stack gap={10}>
      <H2>{selected.title}</H2>
      <Text>{selected.text}</Text>
      <Text tone="secondary">{selected.limit}</Text>
    </Stack>
    <Divider />
    <Stack gap={10}>
      <H2>Downloaded affinity-table inventory</H2>
      <Table headers={["Guide / preparation", "Data rows before eligibility filtering"]} rows={files}/>
      <Text size="small" tone="secondary">Source: GEO GSE174715, retrieved November 4, 2026. Counts exclude the header and were recomputed locally. All tables have MLE, LowerCI and UpperCI columns. Also downloaded two native-guide coefficient tables and series metadata: 11 files total. Read-count files were not downloaded.</Text>
    </Stack>
    <Divider />
    <Stack gap={9}>
      <H2>Five replacement hypotheses, initially screened</H2>
      <Text>1. Predict RNA-molecule removal versus genomic-locus silencing. First priority: verify matched Cas13/CasRx and CRISPRi outcomes. KG role: intervention and genomic relationships.</Text>
      <Text>2. Learn higher-order RNA contacts beyond pairwise and abundance explanations. First gate: reproducible residual signal in independent RD-SPRITE libraries. KG role: optional relational prior.</Text>
      <Text>3. Separate direct ASO off-target effects from downstream responses. First gate: identifiable mechanisms across reagents and doses. KG role: augmented regulatory prior.</Text>
      <Text>4. Predict target repression and miRNA turnover jointly under perturbations. First gate: paired outcome labels beyond positive trigger anecdotes. KG role: typed outcome evidence.</Text>
      <Text>5. Predict folding under new transcription schedules. First gate: real schedule-resolved data and comparison with kinetic simulators. Existing KG role: peripheral.</Text>
      <Text tone="secondary">None of these five has passed a full novelty gate or empirical test. Each has close precedents documented in the report. Finalized November 5, 2026.</Text>
      <H2>Archived composition pilot requirements</H2>
      <Text>Pass sequence reconstruction and eligibility checks → reproduce training-only mechanistic transfer → run equal-budget comparisons and ablations → obtain external validation and establish a distinct algorithmic contribution.</Text>
      <Text tone="secondary">Stop if the published factor model already solves the task, the required sequence mapping fails, or apparent gains depend on target-specific fitting. Source acquisition is complete; all predictor experiments are pending.</Text>
    </Stack>
  </Stack>;
}

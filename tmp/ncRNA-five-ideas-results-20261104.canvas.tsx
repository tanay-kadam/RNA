import { Button, Card, CardBody, CardHeader, Divider, H1, H2, H3, Row, Stack, Table, Text, useCanvasAction, useHostTheme, useState } from "cursor/canvas";

const ideas = [
  { id: "1", title: "Source-group robustness", stage: "Structural prototype + exact reference", outcome: "Tested prototype missed its gate", claim: "Broader method unverified", evidence: "0/3 partitions improved; mean recovery change −0.091 percentage points.", detail: "Three publication-separated RNA splits, thirteen source-loss scenarios each. The source-aware common-neighbor bound matched or underperformed ordinary common-neighbor ranking. Degree-product ranking performed better in the reported stress minima. The score bound was sound in ten synthetic reference conditions, but this does not establish useful GNN certificates or biological truth.", missing: "Learned source-robust model, source-dropout/DRO and sequence-only controls, experiment-level lineage adjudication, and independent validation.", artifact: "A/20261104/metrics.json" },
  { id: "2", title: "Ranking under observation bias", stage: "200 finite-world optimization tests", outcome: "Conditional mechanism supported", claim: "RNA-discovery claim unverified", evidence: "+4.254 points in constructed coupled worlds; zero gain for rectangular uncertainty.", detail: "Exact maximin selection beat marginal lower-bound sorting under the specified coupled capture model. All 200 problems were verified by exhaustive evaluation of 1,820 possible shortlists each. A two-world example also showed identical observations with reversed true rankings. The optimization benefit depends on the chosen uncertainty assumptions; a generic optimizer can use the same assumptions.", missing: "Defensible RNA observation constraints, identified probabilities, independent outcomes, and a new method or theorem beyond existing robust optimization.", artifact: "B_worlds.json" },
  { id: "3", title: "Shared adaptive computation", stage: "9 matched model pairs + 108 replays", outcome: "Full-window branch missed its gate", claim: "General computation policy unverified", evidence: "Mean full-minus-prefix AP −0.525 points; positive mean in 1/3 partitions.", detail: "Recomputed archived RNA-FM prefix/full-window predictions and checked eighteen checkpoint hashes. Four acquisition policies shared identical caching and three node budgets. Every policy had a negative mean AP change from prefix-only prediction at every budget. The replay used uniform node-cost units and separately fitted models; it did not measure GPU savings or execute partially acquired embeddings.", missing: "A more expensive branch with a reliable quality benefit, a predictor supporting partial acquisition, and measured end-to-end cost.", artifact: "C_acquisition_replay.json" },
  { id: "4", title: "Mutation disruption and rescue", stage: "Primary mutation-source feasibility", outcome: "Required measured outcomes absent", claim: "Transfer claim unverified", evidence: "59 parent-pair designs, 14 families; no complete four-response/failed-rescue cohort in the checked tables.", detail: "Parsed the primary CopomuS article tables. The examples are published successful bacterial mutation designs. They do not provide the required four measured outcome values and unsuccessful rescues, and do not establish a transfer setup for the human ncRNA KG. No mutation-transfer predictor was fitted; predicted energies were not substituted for experimental truth.", missing: "Comparable measured wild-type, single-mutant and double-mutant outcomes, including failures, plus an eligible graph and family-separated evaluation.", artifact: "D_mutation_inventory.json" },
  { id: "5", title: "Assay effects versus cell context", stage: "Method/context design inventory", outcome: "Paired-design screen not met", claim: "Transport claim unverified", evidence: "2,231 annotation/context cells; zero same-pair complete crossed rectangles.", detail: "The eligible source ledger had 936 method strings, 1,662 context strings and 545 disconnected incidence components. Aggregate metadata contained crossings, but none of the individual RNA pairs had a complete two-assay/two-context rectangle. These strings are annotation groups, not verified independent assays or biological states. Systematic measured non-detections were not available. RIME release metadata were inspected; its full dataset/model was not run.", missing: "Paired assay/context outcomes, justified measurement assumptions, and common-endpoint transport baselines.", artifact: "E_assay_design.json" },
];

const root = "C:/Users/kadam/RNA/results/runs/rna_five_ideas_20261104_v2/";

export default function FiveIdeasResults() {
  const theme = useHostTheme();
  const dispatch = useCanvasAction();
  const [selected, setSelected] = useState("1");
  const item = ideas.find(x => x.id === selected) || ideas[0];
  const open = (path: string) => dispatch({ type: "openFile", path });
  return <Stack gap={20} style={{ padding: 24, maxWidth: 1120, margin: "0 auto", color: theme.text.primary, background: theme.bg.editor }}>
    <Stack gap={7}>
      <Text size="small" tone="secondary">NOVEMBER 4, 2026 · ncRNA KG · FEASIBILITY AND CLAIM AUDIT</Text>
      <H1>No broader research claim is established yet</H1>
      <Text>Feasible pilots and data checks completed for five directions. Two implementations missed their gates, one benefited under constructed assumptions, and two could not reach a performance test.</Text>
      <Row gap={12} wrap>
        <Button variant="primary" onClick={() => open("C:/Users/kadam/RNA/docs/rna_five_ideas_results_20261104.md")}>Open full results report</Button>
        <Button variant="secondary" onClick={() => open(root + "verification.json")}>Inspect verification receipt</Button>
      </Row>
    </Stack>
    <Card><CardHeader>What actually ran</CardHeader><CardBody>
      <Text>Local CPU structural and finite-world pilots; primary source parsing; archived prediction replays. No new GPU neural fits. SSH to seeklab timed out. Missing measurements remain explicit gaps.</Text>
      <Text size="small" tone="secondary">Run: rna_five_ideas_20261104_v2. All 14 new tests passed. Full repository suite: 345 passed, 21 failed, 2 errors, 92 skipped; optional author environments remain incomplete.</Text>
    </CardBody></Card>
    <Stack gap={9}>
      <H2>Five verdicts</H2>
      <Table headers={["Idea", "Test outcome", "Broader claim"]} rows={ideas.map(x => [<Button key={x.id} variant={x.id === selected ? "primary" : "ghost"} onClick={() => setSelected(x.id)}>{x.id} · {x.title}</Button>, x.outcome, x.claim])} />
      <Text size="small" tone="secondary">Select an idea for the evidence and remaining gap. A failed prototype does not rule out every implementation of the broader idea.</Text>
    </Stack>
    <Divider />
    <Stack gap={11}>
      <Text size="small" tone="secondary">IDEA {item.id} · {item.stage}</Text>
      <H2>{item.title}</H2>
      <Text weight="semibold">{item.evidence}</Text>
      <Text>{item.detail}</Text>
      <H3>What prevents the stronger claim</H3><Text>{item.missing}</Text>
      <Row gap={12} wrap><Button onClick={() => open(root + item.artifact)}>Open evidence artifact</Button><Button variant="ghost" onClick={() => open("C:/Users/kadam/RNA/docs/rna_five_ideas_test_plan_20261104.md")}>Read frozen test plan</Button></Row>
    </Stack>
    <Divider />
    <Stack gap={9}>
      <H2>Matched prefix versus full-window AP</H2>
      <Table headers={["Archived partition", "Full minus prefix AP (percentage points)"]} rows={[["20261117", "−2.575"], ["20261119", "+1.101"], ["20261120", "−0.100"], ["Mean of partition means", "−0.525"]]} />
      <Text size="small" tone="secondary">Source: C_matched_models.json; three initialization seeds per partition, RNA-FM, saved November 3 predictions rechecked November 4. Overlapping development partitions; no external confirmation.</Text>
      <H3>Scope of verification</H3>
      <Text tone="secondary">Saved-score metrics, source separation, finite-world optima, checkpoint hashes and acquisition visibility/cost bookkeeping passed artifact checks. This main-agent audit does not establish biological validity or global novelty. The full report documents the failed first attempt and unchanged-threshold repair.</Text>
    </Stack>
  </Stack>;
}

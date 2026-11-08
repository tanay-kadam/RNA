import { Button, Card, CardBody, CardHeader, Divider, H1, H2, H3, Link, Row, Stack, Table, Text, useCanvasAction, useHostTheme, useState } from "cursor/canvas";

const ideas = [
  {
    id: "A", title: "Predictions that survive a failed experiment", rank: "First investigation", fit: "Best reuse of evidence ledger", risk: "Moderate, unresolved", gate: "Usable experiment lineage and useful robustness beyond source dropout",
    question: "Which interaction predictions remain useful if an entire experiment's evidence is removed, including its copies across databases?",
    method: "Represent overlapping evidence witnesses, preserve edges with surviving support, and learn or bound ranking margins under a budget of source failures. The difficult part is obtaining useful bounds without enumerating every combination.",
    gap: "Candidate distinction: overlapping source failures and alternative surviving witnesses in relational ranking. Robustness, evidence lineage, and certification already exist separately; merely combining their names is insufficient.",
    test: "Compare source dropout, matched edge dropout, group DRO, RGIB, and a sequence-only model. Verify bounds by exact enumeration on small graphs. Measure retrieval quality, certified ordering coverage, and runtime together.",
    stop: "Stop if generic methods match the result, the bounds are vacuous, or lineage is inadequate. Frozen-model stability does not establish biological truth or remove information learned from a training source.",
    refs: [
      ["RGIB · NeurIPS 2023", "https://proceedings.neurips.cc/paper_files/paper/2023/hash/435986a8cc3e0667648df5d1c2d55c83-Abstract.html"],
      ["Collective certification · ICML 2024", "https://proceedings.mlr.press/v235/lai24a.html"],
      ["HDiff · Findings 2025", "https://aclanthology.org/2025.findings-emnlp.391/"],
    ],
  },
  {
    id: "B", title: "Rankings that expose observation assumptions", rank: "Theory alternative", fit: "Uses the PU problem already encountered", risk: "High identifiability risk", gate: "Defensible assumptions that yield informative rankings",
    question: "Which recommendations survive uncertainty about how research attention influences the interactions that get recorded?",
    method: "Bound plausible observation mechanisms instead of estimating one as truth. Characterize stable orderings or choose a shortlist with strong worst-case expected utility under shared source-selection uncertainty.",
    gap: "Partial identification and selection-biased PU learning already exist. A new contribution must exploit coupled graph/source constraints beyond ordinary interval sorting, with an explicit identifiability result.",
    test: "First test a mathematical example with known truth. Compare selection-biased PU, weighting, robust ranking, and lower-bound sorting. Then seek independently measured outcomes. Report where rankings become indeterminate.",
    stop: "Stop if useful outputs require unrealistic assumptions or all bounds are uninformative. Balanced sampled tests do not establish population probabilities. No automatic false-discovery guarantee is claimed.",
    refs: [
      ["Selection-biased PU · ICLR 2019", "https://masakat0.github.io/papers/pu-learning-selection-bias.html"],
      ["Conformal link prediction · TEST 2024", "https://link.springer.com/article/10.1007/s11749-024-00934-w"],
      ["Missingness assumptions · Du et al. 2026", "https://arxiv.org/html/2507.07025v2"],
    ],
  },
  {
    id: "C", title: "Allocate reusable computation across predictions", rank: "Computational alternative", fit: "Existing sequences and encoder infrastructure", risk: "High prior-art overlap", gate: "Expensive inference must add value beyond cached cascades",
    question: "Should the next GPU operation encode another RNA region, score a pair more deeply, or stop—and how many predictions benefit from that operation?",
    method: "Choose computations across a whole candidate batch, accounting for reusable embeddings, pair-specific work, prerequisites, and actual cached costs. Optimize the quality/time tradeoff including policy overhead.",
    gap: "Active feature acquisition already exists for molecular interactions. The candidate distinction is batch ranking with shared cached work and complementary prerequisites; it needs more than an uncertainty-based window selector.",
    test: "Compare uniform windows, cached two-stage screening, per-pair adaptation, group-size scheduling, and reusable-computation greedy selection. Give every baseline the same caching. Ablate reuse and prerequisites separately.",
    stop: "Stop if richer computation adds no quality, a simple cached cascade matches the frontier, or controller overhead erases savings. The local full-window pooling study found no consistent advantage.",
    refs: [
      ["Feature acquisition for PPI · 2012", "https://pmc.ncbi.nlm.nih.gov/articles/PMC3504800/"],
      ["Relational feature acquisition · 2023", "https://ml-research.github.io/papers/ramanan2023codscomad.pdf"],
      ["Learning to select computations · UAI 2018", "https://www.auai.org/uai2018/proceedings/papers/269.pdf"],
    ],
  },
  {
    id: "D", title: "Predict mutation disruption and rescue", rank: "Biological reserve", fit: "Requires a new intervention dataset", risk: "High data burden", gate: "Measured four-condition outcomes, including failed rescues",
    question: "Can a model predict when changes to either RNA break an interaction and when compensatory changes restore it?",
    method: "Transfer observational graph supervision into sequence-pair response prediction. Separate network popularity from measured responses across original/original, mutant/original, original/mutant, and mutant/mutant pairs.",
    gap: "Compensatory mutation design and RNA mutational-effect prediction already exist. The possible contribution is defensible transfer from observational graphs to unseen intervention families.",
    test: "Compare IntaRNA/CopomuS, a sequence predictor, graph-assisted prediction, and matched shuffled-graph supervision. Hold parent pairs, homologous families, and experimental sources together.",
    stop: "Stop if enough independent experimental labels cannot be assembled. Training and evaluating on the same thermodynamic simulator cannot establish biological generalization.",
    refs: [
      ["CopomuS · 2020", "https://pmc.ncbi.nlm.nih.gov/articles/PMC7311995/"],
      ["RNA mutation learning · 2022", "https://pmc.ncbi.nlm.nih.gov/articles/PMC9421044/"],
    ],
  },
  {
    id: "E", title: "Separate assay response from cell context", rank: "Refinement of earlier transfer idea", fit: "Requires crossed assay/context measurements", risk: "High identifiability risk", gate: "Assay and cell state must not be perfectly confounded",
    question: "Does a prediction transfer because it captures the biological endpoint, or because it recognizes how a particular assay records it?",
    method: "Specify an identifiable measurement model using crossed assays and contexts or justified anchors. Predict held-out assay/context combinations with a clearly defined endpoint.",
    gap: "Multitask assay models and cross-source evaluation already exist. A substantive result would identify when the latent endpoint can be separated from measurement, then improve transport under those conditions.",
    test: "Compare pooling, assay-specific predictors, multitask learning, and transfer baselines on held-out crossed combinations. Inventory overlap before implementation.",
    stop: "Stop if assay and cell state cannot be separated from the available data or ordinary multitask learning suffices. Observational associations alone do not identify protein mediation.",
    refs: [
      ["AGO CLIP/CLASH multitask model · 2016", "https://journals.plos.org/ploscompbiol/article?id=10.1371/journal.pcbi.1005026"],
      ["RIME · Nature Communications 2026", "https://www.nature.com/articles/s41467-026-68356-w"],
    ],
  },
];

export default function ResearchIdeasAudit() {
  const theme = useHostTheme();
  const dispatch = useCanvasAction();
  const [selected, setSelected] = useState("A");
  const idea = ideas.find(item => item.id === selected) || ideas[0];
  const openReport = () => dispatch({ type: "openFile", path: "C:/Users/kadam/RNA/docs/research_ideas_novelty_audit_20261104.md" });
  return (
    <Stack gap={20} style={{ padding: 24, maxWidth: 1140, margin: "0 auto", color: theme.text.primary, background: theme.bg.editor }}>
      <Stack gap={6}>
        <Text tone="secondary" size="small">NOVEMBER 4, 2026 · ncRNA KG · IJCAI research exploration</Text>
        <H1>Investigate source-group robustness first</H1>
        <Text>Five research directions, with the prior work that limits each claim. All are conditional proposals; none is an established novel method or measured improvement.</Text>
        <Row gap={10} wrap><Button variant="primary" onClick={openReport}>Open full novelty audit</Button><Text tone="secondary" size="small">Recommendation reflects fit and feasibility, not acceptance odds.</Text></Row>
      </Stack>
      <Card>
        <CardHeader>What the latest project results change</CardHeader>
        <CardBody><Text>The three earlier prototypes did not establish their stronger contributions after controls. Grouping explained the verification-policy gain; provenance weighting did not beat nnPU; the identity method mostly abstained. Full-sequence pooling also showed no consistent benefit.</Text><Text size="small" tone="secondary">Source: saved November 3 reliable-discovery final assessment and encoder comparison. Read for this audit; historical metrics were not recomputed.</Text></CardBody>
      </Card>
      <Stack gap={8}>
        <H2>Choose an idea to inspect</H2>
        <Table headers={["Direction", "Position", "First feasibility gate"]} rows={ideas.map(item => [<Button key={item.id} variant={selected === item.id ? "primary" : "ghost"} onClick={() => setSelected(item.id)}>{item.id} · {item.title}</Button>, item.rank, item.gate])} />
        <Text size="small" tone="secondary">Qualitative judgments from this audit. No numerical novelty scores are assigned. E refines an earlier proposal.</Text>
      </Stack>
      <Divider />
      <Stack gap={12}>
        <Text size="small" tone="secondary">{idea.id} · {idea.fit} · {idea.risk}</Text>
        <H2>{idea.title}</H2>
        <Text weight="semibold">{idea.question}</Text>
        <H3>What we would actually develop</H3><Text>{idea.method}</Text>
        <H3>What could remain new</H3><Text>{idea.gap}</Text>
        <Row gap={16} wrap>{idea.refs.map(([label, url]) => <Link key={url} href={url}>{label}</Link>)}</Row>
        <H3>Decisive comparison</H3><Text>{idea.test}</Text>
        <Card><CardHeader>Reason to stop</CardHeader><CardBody><Text>{idea.stop}</Text></CardBody></Card>
      </Stack>
      <Divider />
      <Stack gap={10}>
        <H2>Why the earlier specificity proposal is downgraded</H2>
        <Text>Reducing prediction specificity under uncertainty directly overlaps with hierarchical selective classification. A molecular hierarchy alone is insufficient; uncertain identity would have to introduce a materially different inference problem.</Text>
        <Row gap={16} wrap><Link href="https://proceedings.nips.cc/paper_files/paper/2024/file/c8b100b376a7b338c84801b699935098-Paper-Conference.pdf">Hierarchical Selective Classification · 2024</Link><Link href="https://arxiv.org/abs/2501.19038">Hierarchical conformal sets · 2025 / revised 2026</Link></Row>
        <H3>Scope of this review</H3>
        <Text tone="secondary" size="small">Targeted searches across seven literature areas, including 2026 work and foundational methods. Accessible primary text, abstracts, and author repositories were inspected at varying depth. No exhaustive priority guarantee, new training, or biological validation. The full report contains additional prior work, access limitations, experimental controls, and the search trail.</Text>
        <Button variant="secondary" onClick={openReport}>Read sources, assumptions, and experimental contract</Button>
      </Stack>
    </Stack>
  );
}

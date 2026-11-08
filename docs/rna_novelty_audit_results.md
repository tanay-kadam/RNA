# Candidate novelty audit — November 3, 2026

**The leading miR-106a–CTD-2651B20.6 candidate is already catalogued in the
original NPInter downloads. Its novelty suggestion is withdrawn. The CASC21
candidate is quarantined because its sequence-to-gene identity is unresolved.**

The initial pilot checked literal accession pairs in mapped exports. That was
insufficient: it missed an unversioned source identifier corresponding to a
versioned graph identifier. The broader raw-source audit below supersedes the
initial absence-based interpretation. Model scores and frozen historical runs
are preserved; no new biological interaction has been established.

## 1. CTD-2651B20.6: prior source evidence found

The raw NPInter record **ncRI-40001062** identifies:

- CTD-2651B20.6, source accession `NONHSAG016771`.
- `hsa-miR-106a-3p`, source accession `MI0000113`.
- CLIP evidence, human HeLa context, PMID **25531890**.

It occurs in both `lncRNA_interaction.txt` and `miRNA_interaction.txt` in the
existing downloads. The pilot used graph accession `NONHSAG016771.2`; the mapped
assertion export and literal-ID novelty screen did not recover this source row.
The database's arm label is not independent proof of an arm-specific mechanism:
`MI0000113` is a precursor accession, and the cited study describes a pre-miR-106a
capture experiment. [Primary study: Imig et al., published online December 22,
2014; 2015 journal issue](https://doi.org/10.1038/nchembio.1713).

The actual 308-nt feature sequence exactly matches active RNAcentral record
`URS000006E1E3` and Ensembl canonical transcript `ENST00000563103.1` of
`ENSG00000260035`. It contains `CAUUGCAA` at sequence positions **75–82**,
matching the model's miR-106a-3p 8-mer construction. This sequence observation
does not establish binding at that site and does not restore the novelty claim.
[RNAcentral sequence](https://rnacentral.org/api/v1/rna/URS000006E1E3),
[Ensembl record](https://rest.ensembl.org/lookup/id/ENSG00000260035?expand=1&content-type=application/json).

Claim classifications:

- Previously catalogued association: **SUPPORTED** by the raw record and PMID.
- Previously unknown interaction: **UNSUPPORTED**; prior source evidence exists.
- Sequence 8-mer at the stated position: **SUPPORTED**, as a sequence finding.
- Experimentally established 3p-specific binding at that site: **UNVERIFIED**.

## 2. CASC21: identity quarantine

The graph node is named CASC21 (`NONHSAG051250`), but the stored feature sequence
is **2,938 nt**, exactly matching `URS0002338A7B` / LncBook transcript
`HSALNT0143599` / NONCODE transcript `NONHSAT216395.1`. RNAcentral also links
that sequence to `ENSG00000309748`. Its LncBook gene group lists both PCAT1 and
CASC21 over a broad locus; this is not a transcript-specific equivalence.
[Stored sequence cross-references](https://rnacentral.org/api/v1/rna/URS0002338A7B/xrefs),
[LncBook gene group](https://ngdc.cncb.ac.cn/lncbook/gene?geneid=HSALNG0068395).

The NCBI CASC21 RefSeq `NR_117099.1` is **585 nt** and matches RNAcentral
`URS000075BF52`. It is not identical to, or a full substring of, the stored
2,938-nt sequence. Different transcript lengths alone do not prove an error;
the accession-to-gene relationship requires reconciliation before this score
can be interpreted as a CASC21 prediction.
[NCBI CASC21](https://www.ncbi.nlm.nih.gov/datasets/gene/103021164/),
[RefSeq sequence](https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=nuccore&id=NR_117099.1&rettype=fasta&retmode=text).

The stored sequence contains only a 6-mer miR-106a-5p motif at position 1,533,
with no corresponding 7-mer or 8-mer found. Baseline and shuffled models also
score this candidate highly. These observations do not establish a specific
pairing mechanism. Named CASC21 association and biological novelty are both
**UNVERIFIED**. All pilot pairs involving this node are quarantined from the
source-screened follow-up queue.

## 3. Broader correction to the pilot

A conservative source audit scanned **2,734,562 raw records** across the five
configured NPInter interaction files. It checks literal accessions, selected
accession-version variants and names without merging graph nodes or stripping
punctuation from clone names.

Of **3,595** unique pilot pairs:

- **94** have raw-source evidence under conservative identifier/alias matching.
  These are excluded from novel-candidate follow-up; ambiguous matches still
  require individual identity review.
- **2** additional pairs involve the quarantined CASC21 node.
- **3,499** were not matched in these checked raw sources. This is a follow-up
  pool, not a count of novel interactions. Some already have external literature
  evidence, including the previously discussed OIP5-AS1/miR-126 and prior
  computational CRNDE/miR-485 candidates.

The original unlabeled pool therefore includes known-source associations missed
by mapping/filtering. Historical metrics remain measurements against their
saved candidate labels; they should not be interpreted as performance against
biologically verified negatives. Alias-aware negative filtering and a fresh,
versioned evaluation are needed before stronger biological-generalization claims.
No model-performance effect of this correction has yet been measured.

All **415 repository tests passed**, including regression tests for versioned
NONCODE matching and preservation of clone-name punctuation. No historical
graph, checkpoint, split or result was overwritten.

## Search coverage and limits

Exact-name and alias-aware Europe PMC searches were performed. The CTD query
returned zero indexed co-occurrence hits despite the positive raw NPInter row:
this directly illustrates why a negative literature search cannot certify
novelty. The CASC21 query returned seven co-occurrence records; inspected text
did not establish the requested interaction. Open-access full text was fetched
where available; one full-text request failed.

ENCORI's miR-106a-5p query returned a valid table without either queried target.
Its miR-106a-3p query returned an unavailable/invalid-miRNA message, which is a
coverage failure, not an absence result. LncBase v2 is deprecated and its
filtered pages cannot substitute for a complete current-v3 search. These limits
are retained in the evidence receipts. None can override positive raw evidence.

## Evidence and safe presentation wording

- [Structured audit findings](completed_experiments/rna_novelty_audit/audit_findings.json)
- [Exact raw NPInter witness](completed_experiments/rna_novelty_audit/raw_npinter_alias_search.json)
- [Original shortlist with source-audit statuses](completed_experiments/rna_novelty_audit/original_shortlist_reviewed.json)
- [All pilot-pair source classifications](completed_experiments/rna_novelty_audit/pair_classifications.csv)
- [Raw-source audit summary](completed_experiments/rna_novelty_audit/source_audit_summary.json)
- [Raw-source-screened follow-up list; novelty unverified](completed_experiments/rna_novelty_audit/remaining_shortlist.json)

"An alias-aware source audit identified previously catalogued associations among
our initial predictions. We distinguish recovery of missing graph knowledge from
unvalidated candidate discovery, and quarantine unresolved sequence identities."

Full source responses, failures and checksums are retained in
`results/runs/rna_novelty_audit_20261103_v1/` on seeklab. The reproducible
candidate-source screen is defined by `configs/rna_candidate_source_audit.yaml`.

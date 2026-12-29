# Changelog

## 0.4.0

A front door for people who know a cancer but not a gene, and a calmer page around the fold.

- **Browse by cancer.** A region and cancer-type picker at the top of the page, built from
  `data/cancers.json`: 10 body regions, 26 cancer types, each listing the genes most often mutated
  in that tissue with their tumour counts and signature residues. Clicking a gene opens its fold.
- **Two kinds of number, kept apart.** Gene counts come from the cancerhotspots cohort; worldwide
  cases and deaths come from GLOBOCAN (IARC) and are cited per figure. The page says which is
  which, and the glossary explains the difference.
- **Full coverage for what the browser lists.** The precomputed set grows from 27 to 69 genes, so
  a cancer type lands on a fully analysed protein rather than a live-only one.
- **Plain-English card for every gene**, written from each gene's UniProt function entry.
- **Calmer shell.** The CRT scanline overlay, the title glitch, the clock and the boot log are
  gone. The fold is the centre of the page, colour mode is a segmented control on the stage, and
  the secondary tools sit in a right rail that remembers what the reader opened.
- **New story**: FLT3 in acute myeloid leukemia, covering the ITD, D835 and drug resistance.
- Shareable links now carry the cancer as well as the gene: `?region=blood&type=leukemia`.
- `scripts/precompute.py` caches the shared hotspot download across genes, takes `--no-embed`, and
  keeps the index intact on partial runs; very large proteins skip the structural stages
  (`pipeline.MAX_STRUCTURAL_RESIDUES`).

## 0.3.0

Credibility and reproducibility hardening.

- **Confidence-aware dynamics.** Structural criticality is now scaled by AlphaFold
  pLDDT confidence (read from the Cα B-factor column), so low-confidence disordered
  regions no longer register as structurally critical. `compute_dynamics` returns a
  per-residue `plddt` array.
- **Automated biology validation.** `tests/test_validation.py` asserts the committed
  rankings rediscover known drivers (TP53 R273/R248/R175, KRAS G12, BRAF V600,
  EGFR L858/T790, …) and validates the data schema, so the headline claim is now in CI.
- **Weight-sensitivity test.** Confirms a genuine driver tops the ranking under ±25%
  perturbation of each scoring axis.
- **Data provenance.** Each `data/{GENE}.json` records a `provenance` block
  (tool version, resolved AlphaFold model version, fetch date, sources).
- **Pinned dependencies** for reproducible dynamics output.
- **Limitations** surfaced in the dashboard and README; added `CITATION.cff`.

## 0.2.0

Target-discovery engine: ENM/NMA dynamics, AlphaMissense pathogenicity, LIGSITE-style
pocket detection, and the composite Target Priority Score across two front-ends.

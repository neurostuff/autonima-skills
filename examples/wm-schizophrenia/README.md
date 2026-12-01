# Working memory in schizophrenia (the default route)

Two maps of working-memory activation differences between adults with schizophrenia and
healthy controls: patients > controls, and controls > patients.

**Route:** NeuroStore records, combined mode, which is what the agent recommends in planning.
- **Search:** NeuroStore finds the candidates (`search.neurostore`). The query carries the
  topic's terms only, with no imaging clause.
- **Abstract screening:** judges read each candidate's PubMed abstract.
- **Records:** instead of the article, judges read NeuroStore's record of the study: each
  analysis, with the contrast, task, scope, participants and design NeuroStore extracted.
- **Combined mode** (`select_analyses: true`): in the same pass, the judge decides the
  full-text criteria and selects each analysis for each target.
- **Coordinates:** NeuroStore's (`extraction.neurostore: {}`). No article is downloaded and
  no table is read.

## Start it

```bash
mkdir wm_scz && cp autonima-skills/examples/wm-schizophrenia/review.yaml wm_scz/
```

> Use the cbma-review skill on ./wm_scz. Go through the review.yaml with me, then pilot.

## What to expect

- **The search:** NeuroStore's count, then the question about studies you know belong.
- **The pilot:** about 40 abstracts and 8 records. The agent shows you one record, so you
  see what the judges read.
- **On the review page,** the full-text tab is called **Full records**. Each analysis is
  shown with its block of features, and its in or out for each target.
- **Studies without a record** (NeuroStore has their coordinates but no extracted features)
  are reported as not retrieved, never excluded. `ledger.py status` counts them by reason.

## Change it for your question

- **Population and task:** the `screening` criteria and the `search.query` terms.
- **Targets:** one per map. A direction is a target; a single pooled
  "patients vs controls" target is rarely what you mean.
- **Studies without a record:** uncomment `- type: pmc` under `fulltext.sources` to read
  their articles from PMC instead. Coordinates still come from NeuroStore.
- **Selection as its own stage:** remove `select_analyses: true`. Records are still read,
  but screening and selection are judged separately.

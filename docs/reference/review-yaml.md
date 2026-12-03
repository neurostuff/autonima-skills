# `review.yaml`

`review.yaml` is the review's protocol: the question, the search, the criteria for each
stage, the sources, the targets and the meta-analysis. The agent drafts it with you in
planning. You can also write one from an [example](../../examples/).

**The full specification**, with every key and its default, is
[review-spec.md](../../skills/cbma-review/references/review-spec.md). This page is a map
of it.

`ledger.py init` validates the file, and **unknown keys are errors** at every level, so a
typo fails loudly instead of being ignored. Comments are not part of the protocol; every
other change is.

## Top-level keys

| Key | Holds | Notes |
|---|---|---|
| `name` | a short identifier | used in output names |
| `objective` | what the meta-analysis is for | **required**; shown to every judge |
| `judges` | `harness` and `model` | registered, and enforced by `run_stage.py` ([Harnesses](harnesses.md#the-judges-model)) |
| `search` | `query`, `date_from`, `date_to`, `pmids`, `pmids_file`, `email`, `neurostore` | leave the dates out for all years ([NeuroStore search](../guide/neurostore.md#search)) |
| `screening.abstract` | `inclusion` (required), `exclusion`, `objective`, `instructions` | lenient: exclude only on what the abstract clearly shows |
| `screening.fulltext` | the same, plus `text` and `select_analyses` | strict: include only when every inclusion criterion is met |
| `fulltext.sources` | a list of `pmc`, `local` and `neurostore` sources, tried in order | [Full text](../guide/full-text.md#sources), [records](../guide/neurostore.md#records-instead-of-full-text) |
| `extraction` | `drop_unverified`, `instructions`, `records`, `neurostore` | `neurostore` takes NeuroStore's analyses instead of judged extraction |
| `selection` | `global`, `targets`, `instructions`, `text` | one target per map ([Planning](../guide/planning.md#targets)) |
| `meta` | `estimator`, `corrector`, `estimator_args`, `corrector_args`, `unknown_space` | defaults: `mkdadensity`, `fdr`, `mni` |

## Criteria IDs

`init` numbers the criteria per stage, and prints them:

| Where | IDs |
|---|---|
| `screening.abstract`, `screening.fulltext` | `I1, I2, ...` and `E1, E2, ...`, separately per stage |
| `selection.global` | `GI1, ...` and `GE1, ...` |
| each target | `I1, ...` and `E1, ...` within the target |

`results/criteria.json` keeps them. Adding an abstract criterion never renumbers the
full-text ones.

**Criteria and instructions differ.** A criterion is true or false of a study or an
analysis, and each one gets a state (`met`, `not_met`, `unclear`). An instruction tells the
judge how to read the criteria. "Either an activation or a deactivation qualifies" is an
instruction; as a criterion it could only ever block an include.

## The modes, in keys

| Mode | Keys |
|---|---|
| **NeuroStore records, combined** (the default) | `search.neurostore`; `fulltext.sources: [{type: neurostore}]`; `extraction.neurostore: {}`; `screening.fulltext.select_analyses: true` |
| NeuroStore records, two passes | the same, without `select_analyses`; selection is its own stage |
| NeuroStore records, with an article fallback | `fulltext.sources: [{type: neurostore}, {type: pmc}]`, and any `local` folders |
| NeuroStore search, full text | `search.neurostore`; `fulltext.sources: [{type: pmc}, ...]`; `extraction.neurostore: {}` |
| PubMed, NeuroStore's coordinates | no `search.neurostore`; `fulltext.sources: [{type: pmc}, ...]`; `extraction.neurostore: {fallback: judged}` |
| PubMed, judged extraction | no `search.neurostore`, no `extraction.neurostore` |

Each mode has an example: [examples/](../../examples/).

## The smallest records review

```yaml
name: emotion_regulation
objective: >
  Task-fMRI studies in which participants are instructed to regulate their emotions, for a
  coordinate-based meta-analysis of down-regulation by reappraisal.
judges: {harness: claude, model: claude-sonnet-5-5}
search:
  query: '"emotion regulation"[tiab] OR "cognitive reappraisal"[tiab] OR reappraisal[tiab]'
  neurostore: {}
screening:
  abstract:
    inclusion: [Human participants, An instructed emotion regulation task]
  fulltext:
    inclusion: [Task-based fMRI, Whole-brain results]
    select_analyses: true
fulltext:
  sources: [{type: neurostore}]
extraction:
  neurostore: {}
selection:
  targets:
    - name: down_regulation
      inclusion: [Reappraisal to decrease emotion, against a non-regulation baseline]
```

## Changing it

- **Before anything is judged:** edit it, and the agent registers the next version.
- **After the first judgment:** an amendment, which you run (`ledger.py amend REVIEW
  --reason "..."`). It re-opens exactly the decisions the change could affect; see
  [How changes propagate](../../skills/cbma-review/references/review-spec.md#how-changes-propagate).

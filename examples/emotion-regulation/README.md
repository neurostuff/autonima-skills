# Emotion regulation (the default mode)

Three maps of instructed emotion regulation:
- **down-regulation:** decreasing an emotional response by reappraisal;
- **up-regulation:** increasing it by reappraisal;
- **maintain:** experiencing it without regulating.

This is a real review. A user new to the package planned it in a few sentences, and it is
the review in the screenshots throughout these docs. Its `review.yaml` is the protocol it ran
under, and its results were scored against NeuroMetaBench's expert meta-analysis of emotion
regulation.

**Mode:** NeuroStore records, with screening and selection in one pass, the default. See
[Choosing a mode](../../docs/modes.md).

## How it was planned

The whole exchange, condensed. The questions are the agent's, and the answers are the user's:

| | Asked | Answered |
|---|---|---|
| | *"I want to run a meta-analysis on emotional regulation"* | |
| Round 1 | Where should the studies come from? | NeuroStore (recommended) |
| | Which model should the judges use? | claude-sonnet-5-5 (recommended) |
| Round 2 | What should the judges read? | NeuroStore's records (recommended) |
| | Which contrasts should the meta-analysis target? | three: down-regulation, up-regulation, maintain |
| | Should adjacent paradigms be in scope? | pool clinical and healthy samples |
| | *In their own words:* | only fMRI; ROI and small-volume-corrected analyses out at selection; empathy and perspective-taking tasks out; no between-group contrasts; reappraisal as the strategy for both regulation targets |
| Search | 2,359 candidates, many from bare "up-/down-regulation" terms. Narrow the query? | narrow it (recommended): free, since nothing was judged yet |
| | Do you know studies that belong? | two PMIDs |

Then:
- **The pilot** judged 40 abstracts and 8 records.
- **On the review page,** the user read 74 of the pilot's decisions and agreed with all of
  them, so no amendment was needed. The 74 were 7 abstracts, 4 records and 63 analysis ×
  target cells.
- **The full run** paused once at the user's usage limit, and continued when it reset.

## What it found

| | Studies |
|---|---|
| Found in NeuroStore | 1,847 |
| Passed abstract screening | 628 |
| Had a NeuroStore record | 580 (48 without one: reported as not retrieved) |
| Included | 153 |

| Target | Studies | Analyses |
|---|---|---|
| `down_regulation` | 131 | 189 |
| `up_regulation` | 23 | 27 |
| `maintain` | 57 | 83 |

![The results page of this review](../../docs/assets/results-report.png)

## Against the benchmark

The comparison is with the experts' meta-analysis in NeuroMetaBench (88 included studies),
and with autonima's NeuroStore run on the same benchmark, which read full text:

| | This review | autonima, NeuroStore with full text |
|---|---|---|
| Experts' studies the search found | 0.90 | 0.75 |
| Experts' studies included | 0.53 | 0.74 |
| Map correlation with the experts' map: down-regulation | **0.91** | 0.82 |
| Map correlation: up-regulation | 0.66 | 0.66 |
| Map correlation: maintain | 0.71 | 0.76 |

- **The maps are as close to the experts' as autonima's, or closer.** For down-regulation,
  the significant voxels overlap the experts' with a Dice of 0.73, against autonima's 0.67.
- **Fewer of the experts' studies were included.** Of the 88:
  - 9 were not found by the search;
  - 5 were found but had no NeuroStore record;
  - 27 were judged out at full text.

  The review page lists each excluded study with the criterion that excluded it. Listing
  `- type: pmc` after `neurostore` would have read the articles of studies without a record.

## Run it

```bash
mkdir emotion_regulation && cp ns-compose-skills/examples/emotion-regulation/review.yaml emotion_regulation/
```

> Use the cbma-review skill on ./emotion_regulation. Go through the review.yaml with me, then pilot.

Or start from nothing, as in the [quick start](../../docs/quickstart.md): the agent asks the
same questions, and your answers make your own version.

## Change it for your question

- **Strategy:** the regulation targets require reappraisal. To pool strategies, or to give
  suppression its own map, change the targets' criteria.
- **Population:** this review pooled clinical and healthy samples, and excluded
  between-group contrasts at selection. A clinical comparison would be its own target, with
  the between-group exclusion removed.
- **Studies without a record:** add `- type: pmc` under `fulltext.sources`, after
  `neurostore`.

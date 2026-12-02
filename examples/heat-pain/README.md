# Experimental heat pain (PubMed with NeuroStore's coordinates)

One map: the response to painful heat in healthy adults, against rest or non-painful warmth.

**Mode:** PubMed, with NeuroStore's coordinates where it has the study.
- **Search:** PubMed, the whole literature. The query keeps its imaging clause and can use
  MeSH (`humans[mh]`).
- **Full text:** judges read each candidate's article, from PubMed Central.
- **Coordinates:** NeuroStore's, for the studies it holds.
  `extraction.neurostore.fallback: judged` has judges extract the others' coordinates from
  their tables. Every point they report must appear in its table row, or it is dropped.

Choose this mode when NeuroStore may not index the studies you need, such as recent
papers, or when you want the search to be PubMed's.

## Start it

```bash
mkdir heat_pain && cp ns-compose-skills/examples/heat-pain/review.yaml heat_pain/
```

> Use the cbma-review skill on ./heat_pain. Go through the review.yaml with me, then pilot.

## What to expect

- **More records to screen** than a NeuroStore search: PubMed returns studies NeuroStore
  does not index, and studies without coordinates.
- **Retrieval depends on PMC.** Folders of papers you have can be added as `local` sources
  ([Full text](../../docs/guide/full-text.md#local-folders)).
- **Extraction runs only for studies NeuroStore has nothing for.**
  `neurostore/unavailable.csv` lists them, with the reason NeuroStore had nothing usable.
  A parse you flag on the review page records who parsed the study: NeuroStore, or the
  review's judges.

## Change it for your question

- **Judges extract every study:** remove `extraction.neurostore`.
- **A date range:** add `search.date_from` and `date_to` (`YYYY/MM/DD`). Do so only when
  reproducing or updating a published review.
- **Modulations of pain as their own targets** (placebo, expectation): add a target per
  modulation, with its direction. The `instructions` line then needs to change, since it
  currently puts them out of scope.

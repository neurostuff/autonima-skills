# Planning a review

Planning happens once, before anything is judged, and it is the cheapest point to get
the review right: until the first judgment, every change is free.

## Starting

Ask the agent for a review and name its folder:

> Use the cbma-review skill to plan a meta-analysis of motor imagery in healthy adults in ./motor_imagery.

If the folder already holds a `review.yaml`, the agent checks it with `ledger.py init` and
continues from `ledger.py status` instead of planning again. To start from a file of your
own, copy one of the [examples](../../examples/) into the folder first and say so.

## The questions

The agent asks in up to three rounds, each asking only what your earlier answers left open.

| Round | Asked | Recommended |
|---|---|---|
| 1 | Where the studies come from | NeuroStore |
| 1 | The judges' model | Sonnet (`claude-sonnet-5-5`) in Claude Code; with Codex or Gemini CLI you name a model |
| 2 | After NeuroStore: what the judges read | NeuroStore's records |
| 2 | After PubMed: where the coordinates come from | NeuroStore's where it has the study, judges for the rest |
| 2 | The scope and targets | — |
| 3 | Where the articles come from (only if the judges read articles) | PMC, plus any folders of papers you have |

**Choosing the mode.** [Choosing a mode](../modes.md) compares the four on the benchmark.
- **NeuroStore** returns fewer records than PubMed, and its coordinates need no extraction.
  It only finds studies NeuroStore indexes: on the benchmark's queries, it recalled 0.71 of
  the experts' studies against PubMed's 0.85.
- **Records** go further: judges read NeuroStore's record of each study, not the article. A
  study NeuroStore has no extracted features for is unavailable, unless you list PMC or a
  folder after it.
- **PubMed with full text** is the most complete, and depends on how much full text you
  can get: PMC open access is often a minority of candidates.

See [NeuroStore](neurostore.md) and [Full text](full-text.md).

**The judges' model.** Never your orchestrator's model by default: a judge reads one batch
and answers once, so a larger model mostly uses more of your plan. The model is written to
`review.yaml` (`judges: {harness, model}`) and registered, so every stage, and every
resumed session, uses the same one.

## The defaults list

Everything else goes into the draft as a default, shown as one list you can change in a
single reply:
- **publication years:** all, unless you named a range. A cutoff matters mainly when
  reproducing a published review;
- **the coordinate source:** NeuroStore's analyses, when NeuroStore finds the studies;
- **what the judges read,** and for records, that studies without one are unavailable
  unless PMC is listed after NeuroStore;
- **full-text search:** off, with the number of records it would add;
- **the estimator:** MKDA density with FDR correction. ALE and KDA are available on request;
- **a pilot:** recommended.

## Writing criteria

`review.yaml` has criteria for each stage:
- `screening.abstract` and `screening.fulltext`: each with `inclusion` and `exclusion`;
- `selection.global`: applies to every target;
- one block per target in `selection.targets`.

`ledger.py init` numbers them `I1, I2, ...` and `E1, E2, ...`, per stage, so adding an
abstract criterion never renumbers the full-text ones.

**Each criterion is something true or false of a study or an analysis.** A judge gives
every criterion a state: `met`, `not_met` or `unclear`. An include needs every inclusion
criterion met. So:
- **Abstract criteria are lenient.** An abstract rarely states everything. Keep to what an
  abstract can show (population, task, imaging), and leave the rest to full text.
- **Full-text criteria are the eligibility rules:** the sample, the design, whole-brain
  coordinates.
- **Instructions are not criteria.** "Either an activation or a deactivation qualifies"
  tells the judge how to read a criterion; it belongs in the stage's `instructions`. As a
  criterion it could only ever block an include.
- **Eligibility is on evidence, not data.** A study whose results table is described but
  missing still qualifies; its coordinates are then unavailable, never a reason to exclude.

## Targets

A target is one map. Each target has:
- `name`;
- `description`: what the map shows;
- its own `inclusion` and `exclusion`, which apply to each analysis.

`selection.global` holds the criteria every target shares, such as "whole-brain analysis"
or "not a conjunction".

- **Give examples.** The agent proposes one or two contrasts each target would include
  and a near-miss it would not. You will correct a definition more reliably on examples
  than on its wording.
- **Decide neighbouring scope now.** When an adjacent paradigm shares your design, the
  agent asks once whether it is its own target, pooled, or out of scope. An example is
  action observation beside motor imagery. After registration this costs an amendment.
- **A direction is a target.** "Patients > controls" and "controls > patients" are two
  maps. One target pooling both directions is rarely what you mean.

The [examples](../../examples/) show full sets of criteria and targets.

## The search

**When NeuroStore finds the studies, the query carries only the topic's terms:** no fMRI, PET or
MRI clause. NeuroStore indexes neuroimaging studies only, and its coordinate filter already
requires coordinates. An imaging clause mostly drops studies whose abstract names the
method differently, or not at all. `ledger.py check` warns about imaging terms in a
NeuroStore query.

**A PubMed query keeps its imaging clause**, and uses PubMed syntax (`[tiab]`, `[mh]`,
truncation with `*`). For NeuroStore, a PubMed-syntax query is translated, and
what NeuroStore cannot express is reported, never silently dropped. See
[NeuroStore search](neurostore.md#search).

**Full-text search** (`search.neurostore.search_full_text: true`) matches the article text
as well as titles and abstracts. It finds a few more studies at a large cost in records to
screen: in one pilot, 4 times the records for 3% more of the experts' studies. The agent
runs `neurostore.py count` and gives you both numbers.

## Known studies

After the search, the agent asks once whether you know studies that belong. It is
optional, and worth it: give five to ten PMIDs from your own reading. Then:
- `check_known.py` says, for each study the search missed, why: not in PubMed, outside
  the dates, not matched by the query, or not indexed or without coordinates in NeuroStore.
  The agent proposes a query change for each, and re-runs the search on your answer.
- The pilot judges these studies first.
- The review page shows where each one ended up.

Don't paste the included list of a published review you are trying to reproduce: that
tunes the search on the answer.

## Registering

The agent runs `ledger.py init` (which rejects unknown keys, so a typo fails loudly) and
`ledger.py check`, which confirms:
- the packages;
- the judge CLI and its login;
- the query.

It then shows you the numbered criteria. When you confirm, it runs `ledger.py register`,
and the review is protocol v1. From the first judgment on, changes are amendments, which
you make yourself. See [Pilot](pilot.md#amending).

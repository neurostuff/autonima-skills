# How it works

A review has three kinds of participant:
- **You** decide the question, the criteria and the targets, and check the judgments.
- **The agent you talk to** (the *orchestrator*) plans the review with you, runs each
  stage, reads the reports, and asks you when something needs a decision. It does not
  judge studies itself.
- **The judges** make every judgment. Each is a fresh session of your agent's CLI. It is
  given one batch, the stage's skill and the complete inputs, with no tools, and it
  returns one JSON response.

Scripts in between do everything that must not depend on memory or good intentions:
- the search, with counts that must add up;
- normalizing articles;
- validating each judge's response against its inputs;
- writing decisions;
- the export.

## The stages

| Stage | Default mode (NeuroStore records) | PubMed modes |
|---|---|---|
| 1. Search | NeuroStore's index, then each study's PubMed record | PubMed, complete and de-duplicated |
| 2. Abstract screening | judges, 25 abstracts per batch | the same |
| 3. Retrieval | NeuroStore's record of each study, with its analyses | each article, from PMC and your folders |
| 4. Full-text screening | judges read each study's record and, in one pass, decide its criteria **and** select its analyses for each target (combined mode), two studies per batch | judges, two articles per batch |
| 5. Coordinates | NeuroStore's, already extracted | NeuroStore's where it has the study; judges extract the rest from tables |
| 6. Analysis selection | done in stage 4 | one judge per study, for each analysis × target |
| 7. Meta-analysis | NiMARE, one map per target | the same |

The mode is chosen in planning; [Choosing a mode](modes.md) compares them. You can also mix: NeuroStore search with full text, or
records with PMC as a fallback for studies NeuroStore has no record of. See
[NeuroStore](guide/neurostore.md) and [Full text](guide/full-text.md).

## The judges

A judge sees only what the stage gives it. That is:
- the stage's skill, which says how to apply criteria and what to answer;
- the numbered criteria;
- the batch's complete inputs: abstracts, a record, an article and its tables, or a study's
  analyses.

It cannot search, browse or read files, and it answers once. The judge's model and
reasoning effort are fixed per stage and registered with the protocol, so a review never
switches judges midway. See [Harnesses and judges](reference/harnesses.md).

**The cost is in your subscription.** Judges run under your CLI's own login, as ordinary
sessions of it. There is no API key, and no separate bill. They do count toward your plan's
usage limits. A runner that hits one stops cleanly, and you resume after the reset
([Running a review](guide/running.md#usage-limits)).

## The ledger

`ledger.py` is the only writer of decisions. A judge's response is checked before anything
is recorded:
- every item in the batch is answered;
- every criterion is given a state: `met`, `not_met` or `unclear`;
- an include has every inclusion criterion met;
- a full-text include quotes its evidence.

Anything that fails stays **pending** and is retried, up to three attempts. Each quote is
also matched against the text the judge read. A quote not found there is recorded with the
decision, and the review page puts those decisions first. Coordinates a
judge extracts are checked against the table they came from: a point whose x, y and z are
not in its table row is dropped, and listed as dropped in the export. Four rules
follow:
- **A failure is never a decision.** A timeout, malformed output or a rejected item is
  retried, never counted as an exclusion.
- **Unavailable is not excluded.** A study with no text or record is reported as not
  retrieved, separately in PRISMA.
- **A missing selection is never `false`.** An analysis without a selection decision is left
  out of the export, never exported as excluded.
- **Every decision records who made it:** the harness, model, effort and transport, for
  example `claude-code/claude-sonnet-5-5/effort-low/single-response-v3`.

## The protocol

`review.yaml` holds the question, the search, the criteria for each stage and the targets.
It takes effect only once **registered** as `protocol/v001.json`, and the agent registers
it only when you confirm the numbered criteria.
- **Before anything is judged,** revising is free: the agent registers the next version.
- **After the first judgment,** a change is an **amendment** that only you can make:
  `ledger.py amend`, in your own terminal, with a reason. It shows the difference and
  how many decisions it re-opens, and asks you to type to confirm.

Every version is kept and chained to the one before by hash, and the results carry the
whole record.

**What a change re-opens.** Each decision stores two hashes. A *criteria hash* covers the
stage's criteria, instructions and skill text. An *input hash* covers what the judge read.
A decision stays valid only while both match, so a change re-opens exactly the decisions it
could have affected:

| You change | Re-opened |
|---|---|
| an abstract criterion | abstract decisions only (criteria IDs are numbered per stage) |
| a full-text criterion | full-text decisions |
| a target's criteria | that stage's selection decisions |
| a study's text or record | that study's decisions from that stage on |

The full table is in the
[specification](../skills/cbma-review/references/review-spec.md#how-changes-propagate).

## The package lock

`install.sh` records every installed skill, script and judge setting, and the interpreter,
in `.ns-compose-skills.lock`. `ledger.py status` names any file edited since. The agent is
told never to edit the package, and in Claude Code the installed settings deny it. A change
to a judge's skill re-opens every decision of its stage, so finish a review on the version
it started with.

## What you get

`REVIEW/results/` holds:
- PRISMA counts, every criterion and the protocol record;
- a NiMADS studyset and annotation;
- NiMARE's maps, one folder per target;
- the results page, `report.html`.

The decisions themselves are in `REVIEW/decisions/`, with every judge's raw response under
`REVIEW/work/`. See [The review folder](reference/review-folder.md).

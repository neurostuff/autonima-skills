# Pilot and review page

## Why pilot

Criteria rarely survive first contact with real papers. A pilot runs every stage on a
small random sample, and you read the judgments before the full run. An amendment after a
pilot re-opens only the pilot's decisions, so this is where editing criteria is cheap.
The agent recommends one, and runs it unless you decline.

## What it runs

- **About 40 abstracts:** a seeded random sample (`run_stage.py --limit 40 --random`), not
  the lowest PMIDs, which are the oldest papers. Studies you named as known are judged
  first, up to half the sample.
- **Retrieval for those that pass:** NeuroStore's records, or the articles.
- **About 8 studies at full text:** the agent shows you one record, if the judges read
  records, so you see what they see.
- **Coordinates and selection** for the included studies.

The same seed gives the same sample, so after an amendment the pilot re-judges the same
studies.

## The review page

The agent starts `review_page.py`, which serves one page on your machine and opens it in
your browser. If no browser can be opened from where the agent runs, it gives you the
link. The page is the same for a pilot and for a complete run.

| Tab | What it shows | What you check |
|---|---|---|
| Overview | each stage's kept and dropped counts; your known studies and where each ended up; which criterion excluded how many | that the losses are the ones you intended |
| Abstracts | known studies, uncertain, borderline, excludes, then includes | studies dropped wrongly: an abstract exclude is final |
| Full texts (*Full records* in a records review, or *Records & texts* when some studies were read from their articles) | known studies, decisions whose quote was not found, borderline, excludes, includes, incomplete texts | exclusions, with the quote each rests on shown in its paragraph |
| Analyses | known studies, borderline, included studies from which nothing was selected, the rest; each analysis × target | studies that silently contribute to no map |
| Targets | one target at a time: the analyses it selected, why others were left out, its clusters and the studies behind them | that each map is built from the contrasts you meant |
| Findings | agreement per group, and your disagreements and notes by criterion | what to change |

The **?** button on each view starts a short tour of it. It also opens by itself the first time you visit a view; abstracts and full texts share one tour.

**Borderline** decisions are the ones a single reading could turn:
- a study included with a criterion left unclear;
- a study excluded on one criterion with another left unclear;
- an analysis selected on an unclear criterion;
- an analysis left out although no criterion failed.

### Verdicts

On each decision, choose **Agree** (key A) or **Disagree** (key D). A disagreement names
the criterion the judge got wrong, or carries a note on what the criterion should say.
- **Each button names the decision you stand for.** On an exclude, "Disagree — Include"
  means you think the study should have been included.
- **On the analyses × targets table,** a disagreement needs no reason: in or out says it.
  "Agree with all" accepts every cell of a study at once.
- **A verdict never changes a decision.** Only judges decide, under the registered
  criteria. A disagreement becomes a criteria edit, which you make (below).

### Parse flags

"Was this study parsed wrongly?" is a different question from a verdict:
- a verdict says a judge decided wrongly from what it read;
- a flag says what it read was wrong.

Flag a study whose analyses were merged or split, whose contrast or direction is wrong,
or which lost an analysis or has wrong coordinates. For a NeuroStore study, its extracted
features can also be wrong. No criteria edit fixes a parse. The agent offers to reparse a
NeuroStore study from its article ([Reparsing](neurostore.md#reparsing-a-study-from-its-article)),
and to write a report for NeuroStore.

### Finishing

**Finish review** stops the page and hands the agent your findings:
- agreement per stage and group;
- the disagreements and notes, by criterion;
- any parse flags.

They are also in `REVIEW/pilot/findings.md`. The page stops on its own after three hours
without a request. If a stage runs while it is open, select **Reload**.

The page writes only `REVIEW/pilot/`, and nothing else in the review changes.

**No browser at all**, as on a remote shell: the agent uses `pilot.py sheet`, `record` and
`summary` instead, which do the same in files and chat.

## Amending

The agent proposes one edit per criterion you disagreed on or noted, starting from your
note, and shows which pilot decisions each edit would change. It reads a paper itself
only to draft an edit, never to overrule a judge.

Because the pilot has judged items, an edit is an amendment. The agent puts the edits in
`review.yaml` and gives you the command, which you run in your own terminal:

```bash
.venv/bin/python ns-compose-skills/skills/cbma-review/scripts/ledger.py amend REVIEW --reason "Accept distancing as a reappraisal strategy"
```

It shows the difference and how many decisions it re-opens, and asks you to type to
confirm. It refuses to run without a terminal, so the agent cannot run it for you. The
agent then re-runs the re-opened decisions, and you review those again.

**No edits:** the full run continues under the same protocol version, and the pilot's
decisions stand.

## Auditing a complete run

After the full run, the agent offers the page again. With hundreds of decisions, read
where it points:
- **The Overview's "Worth a look" list** shows only the checks that fire. Examples:
  - studies probably lost for want of a full text;
  - one study supplying a large share of a target's analyses;
  - clusters supported by three or fewer studies.
- **The "What decided" blocks:** which criterion removed how many.
- **Targets:** what each map is made of.

Each group lists a random sample first, so the share you agree with estimates the group's.
Report the audit with its denominators: 10 agreed excludes out of 400 says little about the
other 390. A criterion that excluded far more than you expected matters more than any one
decision.

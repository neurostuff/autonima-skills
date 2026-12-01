# autonima-skills

Run a coordinate-based neuroimaging meta-analysis as a systematic review, inside the coding
agent you already use: Claude Code, Codex, or Gemini CLI.
- **The agent plans with you:** it plans the review, finds the studies in NeuroStore or
  PubMed, and runs every stage.
- **Judges decide:** fresh sessions of your agent's own CLI, running on your subscription,
  screen the studies and select their analyses.
- **Scripts keep the record:** every decision is validated and recorded under criteria you
  registered first.
- **You get maps:** one NiMARE map per target, and a results page to share.

New here? Start with the [quick start](quickstart.md), then [how it works](how-it-works.md).

## User guide

What to do, and what to expect, at each point of a review.

| Page | Covers |
|---|---|
| [Planning a review](guide/planning.md) | the planning questions, writing criteria and targets, the search, known studies, registration |
| [Pilot and review page](guide/pilot.md) | why to pilot, what the review page shows, turning disagreements into amendments |
| [Running a review](guide/running.md) | end-to-end runs, stage runners, usage limits, resuming, checking progress |
| [NeuroStore](guide/neurostore.md) | search, coordinates and records; what a record is; reparsing a study from its article |
| [Full text](guide/full-text.md) | PMC and local folders, when the judges read articles; text views |
| [Results](guide/results.md) | export, the meta-analysis, the results page, auditing a complete run |

## Reference

| Page | Covers |
|---|---|
| [`review.yaml`](reference/review-yaml.md) | every key, with a link to the full specification |
| [Commands](reference/commands.md) | every script and its options |
| [The review folder](reference/review-folder.md) | what each file holds and which you may touch |
| [Harnesses and judges](reference/harnesses.md) | Claude Code, Codex and Gemini CLI; models, efforts, batch sizes; what is recorded |
| [Troubleshooting](reference/troubleshooting.md) | error messages and exit codes, and what to do about each |

## Examples

[`examples/`](../examples/) has three complete reviews, one per route.

## The skills themselves

The agent reads the skills, not these pages; the skills are the authority on what it
does. They are written for an agent but readable:
- [`cbma-review`](../skills/cbma-review/SKILL.md), the orchestrator;
- the [`review.yaml` specification](../skills/cbma-review/references/review-spec.md);
- [`neurostore`](../skills/neurostore/SKILL.md) and
  [`fulltext-sources`](../skills/fulltext-sources/SKILL.md);
- the judges' skills: [`screen-studies`](../skills/screen-studies/SKILL.md),
  [`screen-and-select`](../skills/screen-and-select/SKILL.md),
  [`extract-coordinates`](../skills/extract-coordinates/SKILL.md) and
  [`select-analyses`](../skills/select-analyses/SKILL.md);
- [`cbma-nimare`](../skills/cbma-nimare/SKILL.md), for the export, maps and results page.

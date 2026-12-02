# Neurosynth Synthesizer

**Evidence synthesis for neuroimaging, run by your own agent.**

Run a coordinate-based neuroimaging meta-analysis as a systematic review, inside the coding
agent you already use: Claude Code, Codex, or Gemini CLI. You describe the question in a
sentence. The agent plans the review with you, judges screen the studies and select their
analyses, and you get one NiMARE map per target, with a page to check every decision.

![The results page of an emotion regulation review](assets/results-report.png)

*The results page of a real review of emotion regulation, planned by a user new to the
package. 1,847 records found, 153 studies included. Its down-regulation map correlates r = 0.91
with an expert meta-analysis's map ([the example](../examples/emotion-regulation/)).*

```bash
curl -fsSL https://raw.githubusercontent.com/neurostuff/synthesizer/main/install.sh | bash -s -- ~/reviews
```

Then start your agent in `~/reviews` and ask for a review. The **[quick start](quickstart.md)**
takes you through it.

- **No API key.** Judges are sessions of your agent's own CLI, so they run under your
  subscription. Long reviews can reach its usage limits; a run then stops cleanly and
  resumes.
- **Checked, not trusted.** Criteria are registered before anything is judged. Every
  decision is validated and recorded with its evidence, and only you can amend the protocol.
- **Reviewed by you.** A local review page shows each decision beside what the judge read,
  borderline ones first.

## Choosing a mode

| | **NeuroStore records** (default) | NeuroStore with full text | PubMed with NeuroStore's coordinates | PubMed with judged extraction |
|---|---|---|---|---|
| Studies found in | NeuroStore | NeuroStore | PubMed | PubMed |
| Judges read | NeuroStore's record of each study | each article | each article | each article |
| Coordinates from | NeuroStore | NeuroStore | NeuroStore, then judges | judges |
| You need the articles | no | yes | yes | yes |
| Use of your plan | lowest | moderate | higher | highest |

Across modes, maps match the experts' about equally well. The modes differ in recall, and in
how much is fetched and read. **[Choosing a mode](modes.md)** has the benchmark numbers and
when to pick each.

## Where to go

| | |
|---|---|
| [Quick start](quickstart.md) | install, a first review, and what each step shows you |
| [Choosing a mode](modes.md) | the four modes, compared on the benchmark |
| [How it works](how-it-works.md) | the stages, the judges, the ledger and the protocol |
| [Examples](../examples/) | two benchmarked reviews (emotion regulation; gray matter in PTSD) and two for the other modes |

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

## The skills themselves

The agent reads the skills, not these pages. The skills are the authority on what it does,
and they are written for an agent but readable:
- [`cbma-review`](../skills/cbma-review/SKILL.md), the orchestrator;
- the [`review.yaml` specification](../skills/cbma-review/references/review-spec.md);
- [`neurostore`](../skills/neurostore/SKILL.md) and
  [`fulltext-sources`](../skills/fulltext-sources/SKILL.md);
- the judges' skills: [`screen-studies`](../skills/screen-studies/SKILL.md),
  [`screen-and-select`](../skills/screen-and-select/SKILL.md),
  [`extract-coordinates`](../skills/extract-coordinates/SKILL.md) and
  [`select-analyses`](../skills/select-analyses/SKILL.md);
- [`cbma-nimare`](../skills/cbma-nimare/SKILL.md), for the export, maps and results page.

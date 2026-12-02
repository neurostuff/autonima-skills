# Neurosynth Synthesizer

**Evidence synthesis for neuroimaging, run by your own agent.**

Run a coordinate-based neuroimaging meta-analysis (CBMA) as a systematic review, inside
the coding agent you already use: Claude Code, Codex, or Gemini CLI. You describe the
question in a sentence. The agent plans the review with you, judges screen the studies and
select their analyses, and you get one NiMARE map per target, with a page to check every
decision.

![The results page of an emotion regulation review](docs/assets/results-report.png)

*The results page of a real review of emotion regulation, planned by a user new to the
package: 1,847 records found, 153 studies included. Its down-regulation map correlates
r = 0.91 with an expert meta-analysis's map ([the example](examples/emotion-regulation/)).*

- **No API key, no LLM client.** Judges are fresh sessions of your agent's own CLI
  (`claude -p`, `codex exec`, `gemini -p`), so they run under the subscription you are
  already logged in with. A long review can reach your plan's usage limits. The runner then
  stops cleanly, and you resume once the limit resets.
- **NeuroStore records by default.** Studies come from [NeuroStore](https://neurostore.org)'s
  index, with their coordinates already extracted. Judges read NeuroStore's record of
  each study's analyses rather than the article.
- **An audit trail, not a chat log.** Criteria are registered before anything is judged.
  Every decision is validated and recorded with the evidence it rests on, and only you can
  amend the protocol.

## Quick start

Install into a new folder for your reviews, in one line:

```bash
curl -fsSL https://raw.githubusercontent.com/neurostuff/synthesizer/main/install.sh | bash -s -- ~/reviews
```

Then start your agent there (`cd ~/reviews && claude`, or `codex`, or `gemini`) and ask:

> Use the cbma-review skill to plan a meta-analysis of emotion regulation in ./emotion_regulation

The agent asks two short rounds of questions and drafts `review.yaml`. It runs a pilot and
opens a review page in your browser, where you check its judgments. Then it runs the rest
and shows you the maps. The walk-through, with what the agent showed a real user at each
step, is the **[quick start](docs/quickstart.md)**. To clone first and read the script, see
there too.

## Choosing a mode

| | **NeuroStore records** (default) | NeuroStore with full text | PubMed with NeuroStore's coordinates | PubMed with judged extraction |
|---|---|---|---|---|
| Studies found in | NeuroStore | NeuroStore | PubMed | PubMed |
| Judges read | NeuroStore's record of each study | each article | each article | each article |
| Coordinates from | NeuroStore | NeuroStore | NeuroStore, then judges | judges |
| You need the articles | no | yes | yes | yes |
| Use of your plan | lowest | moderate | higher | highest |

Across modes, maps match the experts' about equally well. The modes differ in recall, and
in how much is fetched and read. [Choosing a mode](docs/modes.md) has the numbers.

## Documentation

The documentation is published at **[neurostuff.github.io/synthesizer](https://neurostuff.github.io/synthesizer/)**,
and is also readable here, in [`docs/`](docs/README.md):

| | |
|---|---|
| [Quick start](docs/quickstart.md) | install, a first review, and what each step shows you |
| [Choosing a mode](docs/modes.md) | the four modes, compared on the benchmark |
| [How it works](docs/how-it-works.md) | the stages, the judges, the ledger and the protocol, in one page |
| [User guide](docs/README.md#user-guide) | planning, piloting, running, NeuroStore, full text, results |
| [Reference](docs/README.md#reference) | `review.yaml`, every command, the review folder, harnesses, troubleshooting |
| [Examples](examples/) | two benchmarked reviews (emotion regulation; gray matter in PTSD) and two for the other modes |

## Benchmark

The package has been benchmarked against NeuroMetaBench's expert meta-analyses.

**PubMed with judged extraction:** three agent setups (two on Codex, one on Claude Code),
with the same criteria as autonima's best runs, over eight meta-analyses:

| | autonima | the three skills setups |
|---|---|---|
| Screening F1 against the experts' included studies | 0.42 | 0.42 to 0.45 |
| Mean correlation of each map with the expert map | 0.73 | 0.71 to 0.73 |

No difference was significant (Wilcoxon: screening F1 P ≥ 0.25, map r² P ≥ 0.16). Map r²
and final recall were slightly lower in all three setups.

**NeuroStore records, the default:** two reviews, each planned by a user new to the
package, compared with autonima's NeuroStore run on the same benchmark:

| | Experts' studies included | Map correlation with the experts' map |
|---|---|---|
| [Emotion regulation](examples/emotion-regulation/), down-regulation | 0.53 (autonima 0.74) | **0.91** (autonima 0.82) |
| [Gray matter in PTSD](examples/ptsd-vbm/), PTSD < controls | 0.71 (autonima 0.81) | **0.87** (autonima 0.83) |

Measured in autonima over nine meta-analyses, records gave maps on par with full text
(mean r² 0.52 against 0.51), with about 12% fewer of the experts' studies. The runs and
scoring are in [autonima-results](https://github.com/neurostuff/autonima-results).

## What the scripts enforce

The agent makes the judgments. Small, tested scripts do the bookkeeping an agent should
not do from memory. These are lessons from [autonima](https://github.com/neurostuff/autonima)'s
issue tracker, made mechanical:

| Rule | Autonima failure it prevents |
|---|---|
| esearch windows split past 9,999; retrieved must equal reported | silent truncation at 10k (#53) |
| every abstract section, full titles, the article's own DOI, string PMIDs | truncated abstracts and titles, wrong DOIs, integer PMIDs giving 0 studies (#56) |
| failures are never decisions; rejected output stays pending and is retried | failed screenings cached forever |
| unavailable ≠ excluded, reported separately in PRISMA | retrieval failures counted as exclusions |
| a missing selection decision is never exported as `false` | missing annotations exported as "exclude" |
| every extracted xyz must appear in its table row, or the point is dropped | sign errors and invented foci reaching the meta-analysis |
| duplicate tables flagged at normalization | double-weighted studies (#60) |
| reference lists removed from full text | bibliography sent to the model (#67) |
| unknown `review.yaml` keys are errors | typos silently ignored (#58) |
| criteria IDs numbered per stage; decisions keyed on hashes of criteria, skill text and input | renumbered IDs reusing stale decisions; hand-bumped prompt versions |
| full-text evidence quotes checked against the text | ungrounded reasons (#38) |
| installed files locked; status names any later edit | skills and judge settings changed mid-review without a record |
| nothing is judged under an unregistered or silently changed protocol; after the first judgment only the user, at a terminal, can amend it, with a reason | criteria revised after seeing results, with no record of when or why |

Issue numbers are [autonima's](https://github.com/neurostuff/autonima/issues). This package
does not import autonima; it is the skills-based implementation of the same review.

## Tests

```bash
uv run --group test --group meta pytest tests
```

The tests run offline, against fixtures and fake judge CLIs. They cover:
- PubMed parsing and date-window splitting;
- NeuroStore search and records;
- JATS and HTML normalization, and point verification;
- the stage runner on all three harnesses, and the package lock;
- one review through every stage;
- these docs: every example is a valid `review.yaml`, every documented flag exists, and
  every link resolves.

To preview the documentation site as you edit it:

```bash
uv run --group docs mkdocs serve
```

Pull requests build it with `--strict`, so a broken link or anchor fails the check. Main
publishes it to GitHub Pages (`.github/workflows/docs.yml`).

## Status

Under active development. Next:
- **Neurosynth Compose integration:** a Compose project opens in your agent ("Start Review
  with your Agent"), and its results go back to Compose;
- lower token use per stage.

The package was called autonima-skills until December 2026. Workspaces installed under that
name keep working: their clone and lock file are still recognised.

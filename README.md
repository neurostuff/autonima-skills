# autonima-skills

Run a coordinate-based neuroimaging meta-analysis (CBMA) as a systematic review, inside
the coding agent you already use: Claude Code, Codex, or Gemini CLI. You describe the
question. The agent then:
- plans the review with you;
- finds the studies;
- has judges screen them and select their analyses;
- fits one NiMARE map per target.

- **No API key, no LLM client.** Judges are fresh sessions of your agent's own CLI
  (`claude -p`, `codex exec`, `gemini -p`), so they run under the subscription you are
  already logged in with. A long review can reach your plan's usage limits. The runner then
  stops cleanly, and you resume once the limit resets.
- **NeuroStore records by default.** Studies come from [NeuroStore](https://neurostore.org)'s
  index, with their coordinates already extracted. Judges read NeuroStore's record of
  each study's analyses rather than the article. PubMed and full text are one answer away.
- **An audit trail, not a chat log.** Criteria are registered before anything is judged.
  Every decision is validated and recorded with the evidence it rests on, and only you can
  amend the protocol.

## Quick start

From the folder where you will keep your reviews:

```bash
git clone https://github.com/neurostuff/autonima-skills
autonima-skills/install.sh .
claude
```

Then ask:

> Use the cbma-review skill to plan a meta-analysis of working memory in schizophrenia in ./wm_scz.

The agent asks up to three short rounds of questions, then drafts `review.yaml`. It runs a
pilot and opens a review page in your browser, where you check its judgments. The full
walk-through, with what to expect at each step, is in
**[docs/quickstart.md](docs/quickstart.md)**.

## Documentation

The documentation is published at **[neurostuff.github.io/autonima-skills](https://neurostuff.github.io/autonima-skills/)**,
and is also readable here, in [`docs/`](docs/README.md):

| | |
|---|---|
| [Quick start](docs/quickstart.md) | install, a first review, and what each step shows you |
| [How it works](docs/how-it-works.md) | the stages, the judges, the ledger and the protocol, in one page |
| [User guide](docs/README.md#user-guide) | planning, piloting, running, NeuroStore, full text, results |
| [Reference](docs/README.md#reference) | `review.yaml`, every command, the review folder, harnesses, troubleshooting |
| [Examples](examples/) | three complete `review.yaml` files: the default records route, full text with a local folder, and PubMed |

## Benchmark

The package was benchmarked against NeuroMetaBench's expert meta-analyses, on the PubMed
route with full text, with the same criteria as autonima's best runs. Over eight
meta-analyses, three agent setups (two on Codex, one on Claude Code) matched autonima:

| | autonima | the three skills setups |
|---|---|---|
| Screening F1 against the experts' included studies | 0.42 | 0.42 to 0.45 |
| Mean correlation of each map with the expert map | 0.73 | 0.71 to 0.73 |

- **No difference was significant** (Wilcoxon: screening F1 P ≥ 0.25, map r² P ≥ 0.16).
  Map r² and final recall were slightly lower in all three setups.
- **The records route, now the default,** was measured in autonima over nine
  meta-analyses. Its maps matched full text's (mean r² 0.52 against 0.51), with about 12%
  fewer of the experts' studies selected.
- **In two naive-user pilots** with this package's records route, the maps were on par with
  autonima's NeuroStore baseline, and recall was lower.

The runs and scoring are in [autonima-results](https://github.com/neurostuff/autonima-results).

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

Under active development. Next: reading Neurosynth Compose projects and pushing results
back to them, and lower token use per stage.

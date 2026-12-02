# Commands

The agent runs these for you. They are listed here for checking a review, scripting one,
and debugging. Two of them are yours alone:
- `ledger.py amend`, the only way to change a protocol after judging began;
- `review_page.py`, when you want the page without asking the agent.

Run every script with the workspace's interpreter, from the workspace:

```bash
.venv/bin/python ns-compose-skills/skills/cbma-review/scripts/ledger.py status REVIEW
```

`REVIEW` is the review folder, the one holding `review.yaml`. Every script prints `-h` help.
Paths below are relative to `ns-compose-skills/skills/`.

## The order of a review

| Step | Command |
|---|---|
| check and number the criteria | `ledger.py init`, `ledger.py check` |
| search (NeuroStore modes) | `neurostore.py search`, then `pubmed_search.py` |
| search (PubMed modes) | `pubmed_search.py` |
| known studies | `check_known.py` |
| register | `ledger.py register` |
| abstract screening | `run_stage.py --stage abstract` |
| NeuroStore coordinates and records | `neurostore.py records` |
| retrieval | `ledger.py needs-fulltext`, then `gather_fulltext.py` |
| records, combined mode | `ledger.py import-analyses`, then `run_stage.py --stage fulltext` |
| full text, otherwise | `run_stage.py --stage fulltext`, then `ledger.py import-analyses` or `run_stage.py --stage extraction`, then `run_stage.py --stage selection` |
| review | `review_page.py` |
| results | `ledger.py export`, `run_meta.py`, `report.py` |

## cbma-review/scripts/ledger.py

The only writer of decisions. Subcommands, in the order a review uses them:

### ledger.py init

`init REVIEW` validates `review.yaml` (unknown keys are errors), creates the folders,
numbers the criteria, and writes `results/criteria.json`.

### ledger.py check

`check REVIEW [--harness claude|codex|gemini]` confirms the review can run:
- the workspace interpreter, NiMARE, and the Elsevier parser when a source needs it;
- the judge CLI, and that it is logged in;
- a NeuroStore query: that it translates, and whether it carries imaging terms.

The harness defaults to `judges.harness`.

### ledger.py register

`register REVIEW [--reason TEXT]` registers `review.yaml` as the next protocol version. It
works only while nothing has been judged under the current version.

### ledger.py amend

`amend REVIEW --reason TEXT` amends the protocol after judging began. It shows the
difference and the decisions it re-opens, and asks you to type to confirm. It runs only at
a terminal, so the agent cannot run it.

### ledger.py status

`status REVIEW [--json]` reports:
- the counts per stage, and the protocol version and amendments;
- retrieval by source, and the reasons studies were not retrieved;
- any drift from the package lock.

It writes `results/prisma.json`.

### ledger.py needs-fulltext

`needs-fulltext REVIEW` writes `fulltext/needed.txt`: the studies that passed abstract
screening and still need a text.

### ledger.py import-analyses

`import-analyses REVIEW [--agent AGENT]` turns records into analyses, in place of judged
extraction. The records are NeuroStore's, or a folder's (`extraction.records`).

### ledger.py export

`export REVIEW [--allow-pending] [--include-table-only]` writes the NiMADS studyset and
annotation to `results/nimads/`. It refuses while a study is pending.
- `--allow-pending` exports finished studies only; use it for pilots.
- `--include-table-only` also exports points found somewhere in their table but not within
  one row.

### ledger.py batches and ingest

`batches REVIEW --stage STAGE [--size N] [--limit N] [--discard]` and
`ingest REVIEW --stage STAGE [--agent AGENT]` write batch files and validate judges'
answers by hand. `run_stage.py` does both. Use them only for the fallback without a judge
CLI (see the [orchestrator skill](../../skills/cbma-review/SKILL.md)). `--discard` drops
batch outputs not yet ingested.

### ledger.py lock

`lock WORKSPACE` records the installed files and interpreter in `.ns-compose-skills.lock`.
`install.sh` runs it. Run it yourself only to accept a package change you intended.

## cbma-review/scripts/run_stage.py

Runs one judged stage: batches, one judge per batch, ingest, retries. It is resumable, and
it returns at its time budget.

```bash
.venv/bin/python ns-compose-skills/skills/cbma-review/scripts/run_stage.py REVIEW --stage fulltext --limit 8 --random
```

| Option | Default | Meaning |
|---|---|---|
| `--stage` | required | `abstract`, `fulltext`, `extraction` or `selection` |
| `--model` | `judges.model` | the judges' model; must match the registered one |
| `--harness` | `judges.harness`, else `claude` | `claude`, `codex` or `gemini` |
| `--size` | 25, 2, 1, 1 by stage | items per batch |
| `--limit` | none | batch at most this many items (pilots); retries never go beyond them |
| `--random` | off | with `--limit`, a seeded random sample; known studies first, up to half |
| `--seed` | 0 | the sample's seed |
| `--parallel` | 8 | judges at once |
| `--rounds` | 3 | dispatch rounds per call: the first, then retries |
| `--max-attempts` | 3 | attempts per unchanged item, across calls |
| `--time-budget` | 540 | seconds before the call returns |
| `--judge-timeout` | 900 | seconds per judge |
| `--cli` | the harness's | the CLI command; a wrapper that forwards its arguments works |

Its exit codes, and what each one asks of you, are in
[Troubleshooting](troubleshooting.md#exit-codes). It prints one JSON summary per call,
with:
- the counts accepted, rejected and pending;
- judge failures;
- the stage's cumulative usage, with any usage a CLI did not report counted as unknown.

## cbma-review/scripts/review_page.py

`review_page.py REVIEW [--port N] [--no-open] [--idle-minutes 180] [--seed 0]` serves the
review page on 127.0.0.1 and opens it in your browser.
- **Startup:** it prints one JSON line when it starts.
- **Finishing:** it prints the findings when you click Finish review, or after
  `--idle-minutes` without a request.
- **`--no-open`** prints the full link, token included, to open elsewhere.

It writes only `REVIEW/pilot/`.

## cbma-review/scripts/pilot.py

The review page's fallback, for when no browser can be opened. It also records what you
tell the agent in chat.

| Subcommand | Does |
|---|---|
| `sheet REVIEW --stage abstract\|fulltext\|selection [--excludes 10] [--seed S]` | writes `pilot/sheet_<stage>.md`: the stage's decisions to read |
| `record REVIEW --stage STAGE --pmid PMID [--analysis ID --target NAME] --verdict agree\|disagree [--criterion ID] [--note "..."]` | records one verdict |
| `summary REVIEW` | agreement per stage, and disagreements by criterion |
| `flag-parse REVIEW --pmid PMID --issue ISSUE [--analysis ID] [--note "..."]` | flags a wrong parse: `merged`, `split`, `contrast`, `missing`, `coordinates`, `features`, `other`; `none` withdraws |
| `parse-report REVIEW` | writes `results/parse_report.{json,md}`, every flag with NeuroStore's ids, for NeuroStore |

## cbma-review/scripts/trim.py

`trim.py REVIEW [--pmid PMID]` previews the trimmed full-text view: how much it would cut,
per source, or one document's trimmed text.

## pubmed-search/scripts/pubmed_search.py

`pubmed_search.py REVIEW [--query Q] [--pmids-file FILE] [--date-from YYYY/MM/DD] [--date-to YYYY/MM/DD] [--email ADDRESS]`
- **Records:** it writes `search/records.jsonl` and `search/search_log.json`, reading
  `search:` from `review.yaml` unless the options are given.
- **NeuroStore modes:** it fetches the records of NeuroStore's candidates.
- **Complete or nothing:** it splits large result sets into date windows, and fails if the
  count retrieved differs from the count reported.

Set `NCBI_API_KEY` to raise NCBI's rate limit from 3 to 10 requests a second; it is
optional.

## pubmed-search/scripts/check_known.py

`check_known.py REVIEW [--pmids PMID ...] [--file FILE]` reports, for each study you know
belongs, whether the search found it, and why not. The reasons are:
- `not_in_pubmed`, `outside_dates`, `query_does_not_match`;
- `not_in_neurostore`, `neurostore_no_coordinates`, `neurostore_query_does_not_match`.

It writes `search/known_check.json`, which the pilot and the review page use.

## neurostore/scripts/neurostore.py

| Command | Does |
|---|---|
| `neurostore.py search REVIEW` | runs `search.neurostore`, and writes `search/neurostore_pmids.txt` and the search log |
| `neurostore.py records REVIEW` | for studies that passed abstract screening: NeuroStore's analyses (`extraction.neurostore`) and, for a records review, each study's record |
| `neurostore.py count REVIEW` | how many studies the query finds in titles and abstracts, and in full text; writes nothing |

## fulltext-sources/scripts/gather_fulltext.py

`gather_fulltext.py REVIEW (--pmids-file FILE | --all | --index-only)` gathers texts from
`fulltext.sources`, in order, into `docs/<pmid>/` and `fulltext/index.jsonl`.
- `--pmids-file fulltext/needed.txt` is the usual call.
- `--index-only` only reports what the local folders hold, and downloads nothing.

## fulltext-sources/scripts/docnorm.py

`docnorm.py FILE --pmid PMID --out DIR [--format auto|jats|html|elsevier|text] [--source NAME]`
normalizes one article, for debugging a table.

## cbma-nimare/scripts/run_meta.py

`run_meta.py REVIEW [--targets NAME ...] [--estimator mkdadensity|ale|kda] [--corrector fdr|montecarlo|bonferroni] [--min-studies 10] [--unknown-space mni|exclude] [--output-dir results/meta]`
fits one meta-analysis per target from the export. The defaults come from `review.yaml`
`meta:`.

## cbma-nimare/scripts/report.py

`report.py REVIEW [--out FILE] [--map corrected|uncorrected] [--artifact]` writes the
results page, `results/report.html`. `--artifact` writes `results/report_artifact.html`
instead, for Claude's Artifact tool.

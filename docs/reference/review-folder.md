# The review folder

Everything a review knows is in its folder. The scripts create it; the agent keeps no state
of its own. That is why a review can resume after any interruption.

```
REVIEW/
  review.yaml                 the protocol you edit: question, search, criteria, sources, targets
  protocol/v001.json ...      registered versions, chained by hash (append-only)
  search/
    records.jsonl             one PubMed record per candidate
    search_log.json           what was asked, what was reported, what came back
    neurostore_pmids.txt      NeuroStore's candidates (NeuroStore modes)
    neurostore_search_log.json
    known_check.json          where your known studies are (check_known.py)
  neurostore/
    analyses.json             NeuroStore's analyses, frozen when first fetched
    features.json             NeuroStore's extracted features, frozen (records mode)
    records/<pmid>.md         each study's record, as the judges read it
    records/<pmid>.analyses.json
    text_records.json         which studies have a record, and why the others have none
    unavailable.csv           studies without usable analyses, with the reason
  fulltext/
    needed.txt                studies that passed abstract screening
    index.jsonl               retrieval outcome per study, with each source's attempt
    raw/                      cached downloads
  docs/<pmid>/                text.md, tables/<id>.json, meta.json: what the judges read
  work/<stage>/
    batch_*.json              batches waiting for judges
    judge_responses/          every attempt: input hashes, raw CLI output, parsed response
  decisions/<stage>.jsonl     accepted decisions (append-only)
  analyses/<pmid>.json        accepted analyses and their verified points
  pilot/
    feedback.jsonl            your verdicts
    criterion_notes.jsonl     your notes on criteria
    parse_flags.jsonl         studies you flagged as parsed wrongly
    findings.md               the review page's summary
  results/
    criteria.json             every numbered criterion
    prisma.json               the counts, and every protocol version
    nimads/                   studyset.json and annotation.json
    meta/<target>/            NiMARE's maps and summary.json
    report.html               the results page
    parse_report.{json,md}    flagged parses, for NeuroStore
```

## What you may touch

| | |
|---|---|
| `review.yaml` | yes: before registration freely, after it as an amendment (`ledger.py amend`) |
| `pilot/` | through the review page or `pilot.py`, not by hand |
| `results/` | regenerate rather than edit; every file is rewritten by its script |
| `decisions/`, `analyses/`, `protocol/` | **never**. The ledger is the only writer, and a hand edit breaks the record a review is for |
| `work/` | leave it: it is the audit trail of every judge call |
| `neurostore/features.json` | deleting it re-fetches NeuroStore's features; each changed record re-opens that study's decisions |
| `fulltext/raw/` | a cache; deleting it only means downloading again |

## Copying and sharing

The folder is self-contained, apart from local full-text sources outside it. To archive a
review, keep:
- the whole folder;
- the workspace's `.ns-compose-skills.lock`, which names the package version the review ran
  on.

`work/` can be large. Compress it rather than delete it: it holds every judge's raw
response.

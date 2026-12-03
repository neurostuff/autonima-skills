# Choosing a mode

One choice sets most of how a review runs: where the studies come from, what the judges
read, and where the coordinates come from. There are four modes. The agent asks about them
in the first two planning questions, and recommends the first.

## At a glance

| | **NeuroStore records** (default) | NeuroStore with full text | PubMed with NeuroStore's coordinates | PubMed with judged extraction |
|---|---|---|---|---|
| **Studies found in** | NeuroStore | NeuroStore | PubMed | PubMed |
| **Judges read** | NeuroStore's record of each study | each article | each article | each article |
| **Coordinates from** | NeuroStore | NeuroStore | NeuroStore; judges extract the rest from tables | judges, from each article's tables |
| **You need the articles** | no | yes: PMC and your folders | yes | yes |
| **Judgments per study after abstracts** | 1: screening and selection together | 2 | 2, plus extraction where NeuroStore has nothing | 3: screening, extraction, selection |
| **Records to screen** (the benchmark's nine queries) | 8.3k | 8.3k | 22.6k | 22.6k |
| **Use of your plan** | lowest | moderate | higher | highest |
| **Choose it when** | most reviews | your criteria need what only the article says | NeuroStore may not index your studies, or you want PubMed's search | you want this review to parse every table itself |
| **Example** | [emotion-regulation](../examples/emotion-regulation/), [ptsd-vbm](../examples/ptsd-vbm/) | [motor-imagery](../examples/motor-imagery/) | [heat-pain](../examples/heat-pain/) | heat-pain, without `extraction.neurostore` |

**In short:** across modes, the maps match the experts' about equally well. The modes
differ in how many of the experts' studies they include, and in how much has to be fetched
and read. The evidence is [below](#what-the-benchmark-says).

The modes also mix. The most useful mix is records with an article fallback: list `pmc`
after `neurostore`, and the studies NeuroStore has no record of are read from their
articles.

## NeuroStore records (the default)

NeuroStore indexes neuroimaging studies with their coordinates already extracted, and, for
most, the features of each analysis: the contrast, task, whole brain or region of interest,
participants and design. Judges read that record instead of the article, and in the same
pass decide whether the study is eligible and which of its analyses go into each map.

```yaml
search:
  query: '"emotion regulation"[tiab] OR reappraisal[tiab]'   # topic terms only
  neurostore: {}
screening:
  fulltext:
    select_analyses: true      # screening and selection in one pass
fulltext:
  sources:
    - type: neurostore
    # - type: pmc              # optional: read the articles of studies without a record
extraction:
  neurostore: {}
```

- **Nothing to download,** and the least to read: a record is a fraction of an article.
- **Studies without a record are not reviewed.** These are studies NeuroStore has
  coordinates for but has not extracted features from. They are reported as not retrieved,
  never excluded. On the benchmark's searches, 87% of candidates had a record, and 81% of
  the experts' studies the searches found. Add `pmc` after `neurostore` to read the others'
  articles instead.
- **A parse you disagree with** can be reparsed from the article for that study alone
  ([Reparsing](guide/neurostore.md#reparsing-a-study-from-its-article)).

## NeuroStore with full text

The same search and coordinates, but judges read each article. Use it when a criterion
depends on what only the paper says, such as medication status, a diagnostic instrument, or
overlapping samples.

```yaml
search:
  query: '"emotion regulation"[tiab] OR reappraisal[tiab]'
  neurostore: {}
fulltext:
  sources:
    - type: local              # your downloaded papers first, if you have them
      name: library_html
      path: papers
      pattern: "**/*.html"
      id_from: filename
      id_kind: pmid
    - type: pmc
extraction:
  neurostore: {}
```

It depends on how many articles you can get: PMC open access alone often covers a minority
of candidates. See [Full text](guide/full-text.md).

## PubMed with NeuroStore's coordinates

PubMed's search, with its imaging clause. Judges read each article, and NeuroStore supplies
the coordinates for the studies it holds. Judges extract the rest from the articles' tables,
and every point they extract is checked against its table row.

```yaml
search:
  query: '("emotion regulation"[tiab] OR reappraisal[tiab]) AND (fMRI[tiab] OR "functional magnetic resonance"[tiab])'
fulltext:
  sources:
    - type: pmc
extraction:
  neurostore:
    fallback: judged
```

Choose it when NeuroStore may not index the studies you need, such as very recent papers,
or when the review must use PubMed's search.

## PubMed with judged extraction

As above, without `extraction.neurostore`: judges extract every study's coordinates from its
tables. It is the most work, and it suits a review that must parse every table itself.

## What the benchmark says

All figures compare reviews with NeuroMetaBench's expert meta-analyses. Each comparison
gives every mode the same criteria, so the mode is the only difference.

**Where studies and coordinates come from** (autonima, nine meta-analyses, 35 maps):

| autonima run | Mode | Experts' studies the search found | Experts' studies included (mean) | Map r² with the experts' maps (mean) |
|---|---|---|---|---|
| best | PubMed with judged extraction | 0.85 | 0.53 | 0.51 |
| coords | PubMed with NeuroStore's coordinates | 0.85 | 0.58 | 0.49 |
| search | NeuroStore with full text | 0.71 | 0.56 | 0.48 |

NeuroStore's search finds fewer of the experts' studies but returns 37% of PubMed's
records. NeuroStore's coordinates cover studies whose tables an LLM could not parse, so
more studies are included.

**What the judges read** (autonima, nine meta-analyses, starting from the `search` run):

| autonima run | Mode | Experts' studies included | Map r² (mean of the nine) | Judge calls |
|---|---|---|---|---|
| search | NeuroStore with full text | 676 of 1,135 | 0.51 | 6,734 |
| rec-comb | NeuroStore records | 593 of 1,135 (−12%) | 0.52 | 4,250 (63%) |

- **Maps are on par.** Across the 35 maps, records were within 0.02 r of full text on 19,
  higher on 9 and lower on 7.
- **Where the 12% went:** 51 of the 125 lost studies had no NeuroStore record. On the three
  projects with the largest loss, adding the article fallback recovered all of them,
  leaving 5% fewer than full text.

**In this package:**
- **PubMed with judged extraction:** three agent setups (two on Codex, one on Claude Code)
  matched autonima across eight meta-analyses:
  - screening F1 0.42 to 0.45, against autonima's 0.42;
  - mean map r 0.71 to 0.73, against 0.73.
- **NeuroStore records:** in two reviews by users new to the package, the maps were as
  close to the experts' as autonima's, or closer, from fewer of their studies:
  - [emotion regulation](../examples/emotion-regulation/): down-regulation r 0.91 against
    autonima's 0.82;
  - [PTSD](../examples/ptsd-vbm/): r 0.87 against 0.83.

The runs and their scoring are in
[autonima-results](https://github.com/neurostuff/autonima-results).

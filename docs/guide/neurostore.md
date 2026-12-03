# NeuroStore

[NeuroStore](https://neurostore.org) is the study index behind Neurosynth Compose. It holds
neuroimaging studies with their activation coordinates already extracted. For most of them,
it also holds what its extraction pipeline found about each analysis: the contrast, the
task, whole brain or region of interest, participants and design. A review can use it in
three places:

| In `review.yaml` | Replaces | Default mode |
|---|---|---|
| `search.neurostore` | the PubMed search | yes |
| `extraction.neurostore` | judges extracting coordinates from tables | yes |
| `fulltext.sources: [{type: neurostore}]` | the article, at full-text screening and selection | yes |

The default mode uses all three, with combined mode
(`screening.fulltext.select_analyses: true`): judges read each study's record and, in one
pass, decide its eligibility and select its analyses for each target. A complete file is
[examples/emotion-regulation](../../examples/emotion-regulation/review.yaml).

## Search

```yaml
search:
  query: '"emotion regulation"[tiab] OR "cognitive reappraisal"[tiab] OR reappraisal[tiab]'
  neurostore:
    search_full_text: false   # true: match article text too, not only titles and abstracts
    data_type: coordinate     # coordinate (default) | image | both | null for every study
```

Give one query:
- **`search.query`, in PubMed syntax.** It is translated exactly as autonima translates it:
  - field tags are removed;
  - a MeSH heading inside an `OR` becomes a phrase;
  - truncation becomes the prefix with its common endings.

  What NeuroStore cannot express, such as `AND Humans[mh]`, publication types, languages
  and date tags, is reported as `dropped` or `approximated`, never silently lost.
- **`search.neurostore.query`, in NeuroStore's own syntax,** sent as written:
  - whole words after stemming;
  - quoted phrases, `AND`, `OR`, `NOT`, `-` and parentheses;
  - no field tags and no truncation.

**Topic terms only.** NeuroStore indexes neuroimaging studies only, so an fMRI or PET
clause mostly drops studies whose abstract names the method differently. `ledger.py check`
warns about imaging terms in a NeuroStore query.

**Full-text search** matches the article text too. `neurostore.py count` reports how many
studies the query finds both ways, without writing anything, so you can weigh the extra
records against the extra studies.

After `neurostore.py search`, `pubmed_search.py` fetches each candidate's PubMed record, so
every later stage reads the same record a PubMed search would give it. Studies NeuroStore
holds without a PMID are listed in the search log; the review cannot carry them.

## Coordinates

```yaml
extraction:
  neurostore: {}              # the defaults:
  # sources: [study_schema, nuextract-v21, llm, neurostore, pubget, nuextract-v19, neuroquery, neurosynth]
  # roles: [result]
  # fallback: none            # judged: judges extract the studies NeuroStore has nothing for
```

- **One extraction per study.** NeuroStore keeps one version of a study per extraction
  source. The review uses the first source in `sources` order that has coordinates, so a
  study never mixes two extractions.
- **Results only.** Analyses whose role is `result` are kept. Seed regions, coordinates
  cited from other papers and region definitions are left out.
- **Frozen once fetched.** NeuroStore updates its parses in place, so what each study used
  is saved in `neurostore/analyses.json` and reused on later runs.
- **Studies without usable analyses** are listed in `neurostore/unavailable.csv` with the
  reason (`not_in_neurostore`, `no_coordinates`, ...). They are reported, never excluded.
- **`fallback: judged`** hands exactly those studies to judges, who extract from the
  paper's tables. It suits a PubMed search, whose candidates NeuroStore may not index. It
  cannot be combined with combined mode.

## Records instead of full text

With `type: neurostore` as the first full-text source, judges read NeuroStore's **record**
of each study instead of its article. A record holds:
- the title and abstract;
- each analysis NeuroStore has coordinates for, named by its id (`<pmid>-<analysis id>`),
  with one line per feature: the contrast and its sides, the result kind, where the model
  was fit and where inference was done, thresholding, task, participants, condition,
  design and coordinate space.

Lines every analysis shares are printed once. The pilot shows you one, so you see what the
judges see.

**How judges read a record.** A record states less than an article. So a criterion the
record says nothing about, and that nothing in it contradicts, is `met`, with the reason
saying so. The judges get this rule
([reading-records.md](../../skills/neurostore/references/reading-records.md)) beside their
stage skill.

**Which studies get a record:** those with NeuroStore analyses and extracted features for
at least one of them. `neurostore/text_records.json` gives the others' reasons:
- `no_features`: NeuroStore has the coordinates but has not extracted features;
- `features_for_other_version`: the features describe a different version of the study;
- the coordinate reasons above.

**Studies without a record** fall through to the next full-text source:

```yaml
fulltext:
  sources:
    - type: neurostore
    - type: pmc               # optional: read the others' articles from PMC
```

- **With `neurostore` alone (the default),** they are reported as not retrieved, never
  excluded. `ledger.py status` counts them by reason.
- **With PMC or a local folder after it,** they are read from their articles, by the
  stage's rules for articles. Their coordinates still come from NeuroStore.

**What it gives.** Measured in autonima, which renders the same records, over nine
benchmark meta-analyses:
- the maps matched those from full text (mean r² 0.52 against 0.51);
- about 12% fewer of the experts' studies were selected, 41% of that loss from studies
  without features;
- 37% fewer judge calls were made.

## Reparsing a study from its article

If you flag NeuroStore's parse of a study as wrong (on the review page, or by telling the
agent), it can be reparsed from the article:

```yaml
extraction:
  neurostore:
    reparse: ["22401827"]
```

- **The article replaces the record** for that study: the next full-text source supplies
  it. That needs a PMC open-access paper or a local folder with it. `ledger.py init`
  refuses a `reparse` with no source after `neurostore`.
- **Judges extract its coordinates** from the article's tables.
- **Only that study re-opens:** its full-text, extraction and selection decisions. Adding
  it is an amendment, which you make.

`pilot.py parse-report` writes `results/parse_report.{json,md}`, which shows NeuroStore's
parse and the judges' side by side. It is for you to send to NeuroStore, if you choose.

## Snapshots

A comparison with another run must use exactly its inputs.
- **`search.neurostore.snapshot`** reuses an earlier search log; it must record the same
  query.
- **`extraction.neurostore.snapshot`** reads a frozen analyses file instead of the API:
  this package's `neurostore/analyses.json`, or autonima's `outputs/neurostore_analyses.json`.
- **The records source's `snapshot`** does the same for features.

All three are part of `review.yaml`, so the registered protocol records which snapshot a
review used.

The full detail is in the [neurostore skill](../../skills/neurostore/SKILL.md).

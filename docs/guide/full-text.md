# Full text

Judges read full articles whenever you pick a PubMed mode or "NeuroStore with full text." In the default NeuroStore records mode, articles are only fetched if you add an optional fallback for studies lacking a NeuroStore record (or when reparsing a flagged paper).

## Sources

Configure where full articles come from under `fulltext.sources` in `review.yaml`:

```yaml
fulltext:
  sources:
    - type: local                     # a folder of papers you already downloaded
      name: publisher_html
      path: /data/papers/mid          # absolute path, or relative to the review folder
      pattern: "**/*.html"
      id_from: filename               # filename | parent_dir | regex | sidecar
      id_kind: pmid                   # pmid | doi | pmcid
      format: auto                    # auto | html | jats | elsevier | text
    - type: pmc                       # PubMed Central open access (no API key needed)
```

**List your best source first.** Synthesizer tries sources in order and stops at the first one that returns a complete article (if none is complete, it keeps the longest partial text and marks it `incomplete`). Pre-downloaded publisher HTML often has cleaner coordinate tables than PubMed Central, so put local folders ahead of `pmc` when you have them.

**Expect gaps with PMC alone.** PubMed Central open access frequently covers less than half of a clinical or older literature—in one emotion regulation pilot, PMC yielded usable text for 148 of 298 candidates, leaving 45 of the 64 expert-included papers unavailable. Missing articles are reported separately in PRISMA as "not retrieved" rather than excluded, though they still can't contribute coordinates. Adding papers you have institutional access to makes a big difference in full-text modes.

## Local folders

Local folders only supply text for studies already found by Stage 1 (Search); extra files whose PMIDs aren't in `search/records.jsonl` are ignored. Use `id_from` and `id_kind` to tell Synthesizer how your files map to study identifiers:

| `id_from` | Where the identifier comes from | Example |
|---|---|---|
| `filename` | the filename without extension | `12345678.html` |
| `parent_dir` | the parent folder's name | `12345678/article.html` |
| `regex` | a named `(?P<id>...)` group matched against the path under `path` | `regex: "pmid_(?P<id>\\d+)"` |
| `sidecar` | a key inside a JSON file sitting beside the article | `sidecar: identifiers.json`, `sidecar_key: pmid` |

If your files are named by DOI or PMCID instead of PMID, set `id_kind: doi` or `id_kind: pmcid`; Synthesizer resolves them against your PubMed search records.

**Dry-run your mapping before gathering.** This checks local folders without downloading anything:

```bash
.venv/bin/python synthesizer/skills/fulltext-sources/scripts/gather_fulltext.py REVIEW --index-only
```

It prints how many files mapped per folder, how many match your search results, and sample unmapped filenames so you can tweak `pattern`, `id_from`, or `regex` before running retrieval.

**Supported formats:**
- **`auto`** detects PMC JATS XML, publisher HTML, Elsevier API XML, and plain text automatically.
- **`elsevier`** parses ScienceDirect API XML saved in `<pmid>/article.xml` format (from `elsevier_coordinate_extractor`). The `.venv` created by `install.sh` includes this parser by default unless you installed with `SYNTHESIZER_GROUPS="meta"`.

## What gathering does

Every retrieved article is normalized into a consistent folder layout under `docs/<pmid>/`:

- `text.md` — clean Markdown body text with the reference list stripped out so citations don't confuse judges;
- `tables/<id>.json` — each table's label, caption, footer, and a normalized cell grid with merged cells expanded;
- `meta.json` — which source supplied the article, its original path, and checksums.

Duplicate tables are flagged automatically to prevent double-weighting studies. Retrieval outcomes are logged in `fulltext/index.jsonl`:

| Outcome | What it means |
|---|---|
| `available` | A complete article was normalized from one of your sources. |
| `incomplete` | Only partial text was found (e.g., an abstract landing page, a paywall stub, or a PMC record with no open-access body). Judges still screen it and can mark it `incomplete`. |
| `unavailable` | No source had the paper. Each source's reason is saved, and PRISMA reports it under "not retrieved." |

PMC downloads are cached under `fulltext/raw/pmc/`, so re-running retrieval won't re-download files you already fetched.

## What the judges read

**Full-text screening:** Judges read the entire normalized article by default (`screening.fulltext.text: full`). If you need to stretch your subscription quota, you can switch to `text: trimmed`, which keeps the title, abstract, full Methods sections, the first paragraph of every Results subsection, and all tables—cutting article length roughly in half (and falling back to full text whenever no Methods heading is detected). Because trimming's effect on screening accuracy hasn't been formally benchmarked yet, treat it as an opt-in cost saver rather than the default. Preview how much it trims before turning it on with `trim.py REVIEW`, or inspect one paper with `trim.py REVIEW --pmid PMID`.

**Analysis selection:** Judges read a focused view by default (`selection.text: focused`), which includes the title, abstract, full Methods and Results, and table captions/headers/footers while omitting the Introduction and Discussion. Set `text: full` if you want them to see the whole article. (In combined mode, selection happens during full-text screening using the same view.)

**Coordinate extraction:** Judges receive all candidate tables along with the Methods and coordinate-space paragraphs. Every `(x, y, z)` focus they extract is mechanically verified against its source table row; unverified points are dropped at export (`extraction.drop_unverified: true` by default).

## When a table is parsed wrongly

Publisher HTML varies widely. If a coordinate table's parsed grid is garbled—shifted columns or collapsed cells—fix the source file or flag it, because coordinate verification checks extracted numbers directly against that grid. You can inspect how a single file normalizes with:

```bash
.venv/bin/python synthesizer/skills/fulltext-sources/scripts/docnorm.py FILE --pmid 12345678 --out /tmp/docs
```

See the [fulltext-sources skill](../../skills/fulltext-sources/SKILL.md) for the full technical spec.

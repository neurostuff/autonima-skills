# Full text

Judges read articles when you chose a PubMed mode, or NeuroStore with full text instead
of records. In the records mode, articles are only a fallback for studies NeuroStore has
no record of. This page covers where articles come from and what the judges see of them.

## Sources

```yaml
fulltext:
  sources:
    - type: local                     # a folder of papers you already have
      name: publisher_html
      path: /data/papers/mid          # absolute, or relative to the review folder
      pattern: "**/*.html"
      id_from: filename               # filename | parent_dir | regex | sidecar
      id_kind: pmid                   # pmid | doi | pmcid
      format: auto                    # auto | html | jats | elsevier | text
    - type: pmc                       # PubMed Central open access; no key needed
```

**Order matters.** Sources are tried in the order listed, and the first complete article
wins. If none is complete, the longest partial text is kept and marked incomplete. Publisher
HTML often has better tables than PMC; if you have it, list it first.

**PMC alone often covers a minority of candidates.** In one pilot, PMC gave usable text for
148 of 298 candidates, and 45 of the 64 studies the experts included had none. A study
with no text is reported as not retrieved, never excluded. But it cannot be included
either, so folders of papers you can download through your library are worth adding.

## Local folders

Local files only supply text for studies the search found. A file whose PMID is not among
the search records is never added to the review.

| `id_from` | Where the identifier comes from | Example |
|---|---|---|
| `filename` | the file's stem | `12345678.html` |
| `parent_dir` | the containing folder's name | `12345678/article.html` |
| `regex` | the named group `id` in `regex`, matched against the path below `path` | `regex: "pmid_(?P<id>\\d+)"` |
| `sidecar` | a key in a JSON file beside the article | `sidecar: identifiers.json`, `sidecar_key: pmid` |

With `id_kind: doi` or `pmcid`, identifiers are matched to PMIDs through the search records.

**Check the mapping before a long run.** It downloads nothing:

```bash
.venv/bin/python ns-compose-skills/skills/fulltext-sources/scripts/gather_fulltext.py REVIEW --index-only
```

It reports, per folder, the files mapped, how many of their PMIDs are in the search, and
examples of files it could not map.

**Formats.**
- **`auto`** recognizes PMC JATS XML, publisher HTML, Elsevier API XML and plain text.
- **`elsevier`** is the ScienceDirect API's XML, as `elsevier_coordinate_extractor` saves
  it (`<pmid>/article.xml`). The workspace environment includes its parser unless you
  installed with `NS_COMPOSE_SKILLS_GROUPS="meta"`.

## What gathering does

Every article is normalized into `docs/<pmid>/`:
- `text.md`: the body as markdown, with the reference list dropped;
- `tables/<id>.json`: one file per table, with its label, caption, footer and the cell
  grid with spans expanded;
- `meta.json`: the source, and the original file's path and checksum.

Duplicate tables are flagged. Each study's outcome is written to `fulltext/index.jsonl`:

| Outcome | Meaning |
|---|---|
| `available` | a complete article from some source |
| `incomplete` | only a short or partial text: an abstract page, a paywall notice, a PMC record without an open-access body. It is still screened, and the judge may answer `incomplete` |
| `unavailable` | no source had anything; each source's reason is recorded. Reported in PRISMA as not retrieved |

PMC downloads are cached in `fulltext/raw/pmc/`, so a re-run downloads nothing again.

## What the judges read

**At full-text screening,** judges read the whole normalized article
(`screening.fulltext.text: full`, the default).
- **The trimmed view** (`text: trimmed`) keeps the title, abstract, methods, the first
  paragraph of each results section, and every table. About half the text survives. When
  no methods heading is found, the judge reads the full text instead.
- **Its effect on accuracy has not been measured.** Treat it as a way to stretch your
  usage limits, not as the default.
- **To preview it,** run `trim.py REVIEW`, which reports how much each source would be cut.
  `trim.py REVIEW --pmid PMID` prints one document's trimmed view.

**At selection,** judges read a focused view by default (`selection.text: focused`): the
title, abstract, the full methods and results, and each table's caption, header and footer,
without the introduction and discussion. `text: full` gives them the whole article. In
combined mode, selection is part of full-text screening and reads the same view.

**At extraction,** judges read the study's tables, with what the text says about their
coordinate space. Every x, y, z they report must appear in its table row, or the point is
left out of the export (`extraction.drop_unverified: true`, the default).

## When a table is parsed wrongly

Publisher HTML varies. If a coordinate table's grid is clearly broken (columns shifted,
cells merged), fix the source file or report it: extraction is checked against the grid,
so a broken grid loses points. To normalize one file for a look:

```bash
.venv/bin/python ns-compose-skills/skills/fulltext-sources/scripts/docnorm.py FILE --pmid 12345678 --out /tmp/docs
```

The full detail is in the [fulltext-sources skill](../../skills/fulltext-sources/SKILL.md).

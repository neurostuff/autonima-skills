# Motor imagery (NeuroStore with full text and a local folder)

Two maps from healthy adults: imagined movement against rest or a non-motor control, and
imagined movement against performing it.

**Mode:** NeuroStore search and coordinates, with judges reading each article.
- **Search:** NeuroStore finds the candidates, so their coordinates are already extracted.
- **Full text:** judges read each article, because the criteria need what only the paper
  says: who the participants were, and whether action observation came with an instruction
  to imagine.
- **Where the articles come from:** a folder of papers you downloaded (`papers/`, tried
  first), then PubMed Central open access.

## Start it

```bash
mkdir motor_imagery && cp ns-compose-skills/examples/motor-imagery/review.yaml motor_imagery/
mkdir motor_imagery/papers
```

Put the HTML of any papers you have in `motor_imagery/papers/`, named by PMID
(`12345678.html`). Publisher HTML usually has better tables than PMC. Before the full run,
check the mapping:

```bash
.venv/bin/python ns-compose-skills/skills/fulltext-sources/scripts/gather_fulltext.py motor_imagery --index-only
```

> Use the cbma-review skill on ./motor_imagery. Go through the review.yaml with me, then pilot.

## What to expect

- **Retrieval** reports available, incomplete and unavailable counts by source. PMC alone
  often covers a minority of candidates.
- **A study without text** is reported as not retrieved, never excluded. Adding its paper
  to `papers/` and gathering again brings it in.
- **Judges read the whole article** (`text: full`). `text: trimmed` roughly halves what
  they read. Its effect on accuracy is unmeasured, so use it only to stretch your usage
  limits.

## Change it for your question

- **Folders:** add a `local` source per folder. The other `id_from` options (`parent_dir`,
  `regex`, `sidecar`) and `id_kind: doi` are in [Full text](../../docs/guide/full-text.md#local-folders).
- **Records instead of articles:** put `- type: neurostore` first under `fulltext.sources`.
  Your folder and PMC then serve only the studies without a record. See
  [emotion-regulation](../emotion-regulation/).

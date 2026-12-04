# Motor imagery (NeuroStore with full text and a local folder)

This template builds two maps from healthy adults: imagined movement compared against rest or a non-motor control, and imagined movement compared against actual motor execution.

**Mode:** NeuroStore search and coordinates, with judges reading full articles.

- **Search & coordinates:** NeuroStore finds the candidate studies and supplies their pre-extracted coordinates.
- **Full text:** Judges read full articles because eligibility depends on details a short record often misses—such as exact participant details and whether action-observation trials included an explicit instruction to imagine moving.
- **Sources:** Checks a local folder of downloaded papers (`papers/`) first, then falls back to PubMed Central open access.

## Start it

```bash
mkdir motor_imagery && cp synthesizer/examples/motor-imagery/review.yaml motor_imagery/
mkdir motor_imagery/papers
```

Drop any downloaded publisher HTML files into `motor_imagery/papers/`, named by PMID (for example, `12345678.html`). Publisher HTML usually preserves coordinate tables more cleanly than PMC. Before kicking off a full run, dry-run the file mapping:

```bash
.venv/bin/python synthesizer/skills/fulltext-sources/scripts/gather_fulltext.py motor_imagery --index-only
```

Then ask your agent:

> Use the cbma-review skill on ./motor_imagery. Go through the review.yaml with me, then pilot.

## What to expect

- Retrieval prints `available`, `incomplete`, and `unavailable` counts broken down by source; expect PMC open access alone to cover only part of the literature.
- Studies without usable text are tracked as not retrieved rather than excluded—if you later download a missing paper into `papers/` and re-run retrieval, Synthesizer pulls it right into the pending queue.
- Judges read the entire normalized paper (`text: full`) by default. Switching to `text: trimmed` cuts full-text screening tokens roughly in half, though its accuracy impact hasn't been formally measured yet.

## Adapting it for your question

- **Multiple or differently named folders:** Add one `local` entry per folder; see [Local folders](../../docs/guide/full-text.md#local-folders) for `parent_dir`, `regex`, `sidecar`, and `id_kind: doi`.
- **Prefer records with an article fallback:** Put `- type: neurostore` first under `fulltext.sources` so `papers/` and `pmc` are only used for studies lacking a NeuroStore record (see [emotion-regulation](../emotion-regulation/)).

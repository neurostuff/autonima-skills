# Results

When selection is done, the agent exports the review, fits the maps and writes the results
page. You can run each step yourself, from the workspace; the commands are below.

## Export

```bash
.venv/bin/python ns-compose-skills/skills/cbma-review/scripts/ledger.py export REVIEW
```

This writes `results/nimads/studyset.json` and `annotation.json`, in the NiMADS format
NiMARE and Neurosynth Compose read. What goes in:
- **studies:** those included at full text;
- **coordinates:** those verified against their table row, or NeuroStore's;
- **the annotation:** one true/false column per target. An analysis without a selection
  decision is left out, never exported as false.

The export report's `dropped` lists what the checks removed: unverified points, and
analyses left with none.

The export refuses while any study is pending. For a pilot, `--allow-pending` exports the
finished studies only; say so wherever you show those maps.

## Meta-analysis

```bash
.venv/bin/python ns-compose-skills/skills/cbma-nimare/scripts/run_meta.py REVIEW
```

- **One analysis per target,** with the estimator and corrector in `review.yaml` `meta:`.
  The default is MKDA density with FDR. `--estimator` and `--corrector` override them for
  one run.
- **Targets with fewer than 10 studies are skipped,** and the reason is recorded. CBMA is
  unstable below about 10 to 17 studies. `--min-studies` changes the threshold.
- **Points with no stated coordinate space are fitted as MNI.** Each `summary.json` counts
  them. `meta: unknown_space: exclude` (or `--unknown-space exclude` for one run) leaves
  their analyses out instead, as a sensitivity check.
- **Outputs** go to `results/meta/<target>/`: NiMARE's maps, and a `summary.json` with the
  study and analysis counts.

Before interpreting a map, check two things:
- **Mixed spaces:** NiMARE transforms Talairach to MNI.
- **Over-weighted studies:** whether one study supplies many of a target's analyses.

The review page's Targets tab shows both.

## The results page

```bash
.venv/bin/python ns-compose-skills/skills/cbma-nimare/scripts/report.py REVIEW
```

`results/report.html` is one self-contained page:
- **the flow of studies,** stage by stage, with what was excluded and what was unavailable.
  In a records review, it also says how many studies were judged from records, and why the
  others had none;
- **each target's map** in NiiVue over the MNI152 template, as Neurosynth Compose shows
  maps:
  - the FDR-corrected z map, thresholded at its lowest significant z;
  - the uncorrected map one click away;
  - a threshold slider, cluster outlines and a crosshair readout;
- **the significant clusters,** each linked to its peak, and the studies and analyses in
  each map;
- **the method:** the search, protocol version, judges, every criterion, and NiMARE's
  description of the analysis.

Everything is embedded except NiiVue itself, which loads from cdn.jsdelivr.net. The page
needs a connection the first time it opens, and a browser with WebGL 2. `--map uncorrected`
shows the uncorrected map first.

**In Claude,** the agent publishes it as a private artifact (`report.py --artifact` writes
the artifact form), so you get a link you can open anywhere and share when you choose.
Elsewhere, it opens the file in your browser.

## What to report

`ledger.py status` writes `results/prisma.json`, which holds:
- the counts for a PRISMA flow diagram;
- not-retrieved studies, counted apart from exclusions;
- every protocol version, with its reason and the number of judgments it made.

`results/criteria.json` holds every numbered criterion. Together with `review.yaml` and
`protocol/`, they are what a methods section needs.

State, wherever you use the maps:
- **the judges' model and harness:** in every decision, and on the results page;
- **any amendment,** and what it re-opened;
- **studies not retrieved,** and, in the records mode, how many had no NeuroStore record;
- **points fitted as MNI** for want of a stated space;
- **your audit:** for each group you checked, how many decisions you read and how many you
  agreed with ([Auditing a complete run](pilot.md#auditing-a-complete-run)).

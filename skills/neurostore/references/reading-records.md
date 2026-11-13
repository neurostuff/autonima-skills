# Reading a NeuroStore record

Some items in this batch are not articles. An item whose `source` is `neurostore` is
NeuroStore's record of the study: its title and abstract, then each analysis NeuroStore
has coordinates for, with the features NeuroStore's extraction stated about it. Judge
those items from the record. Items from any other source are articles, and the skill's
rules apply to them unchanged.

These rules add to the skill's rules for record items, and replace them where they say so.

## What a record holds

Each analysis is a block headed `Analysis <analysis_id>: <name>`, with one line per
feature the extraction stated. A feature the extraction was silent on is left out.
Lines that every analysis shares are printed once, under "Shared by all analyses", and
apply to each analysis.

| Line | Meaning |
|---|---|
| `Contrast` | the two sides, `positive > negative`, each with its cohort, then the kind of contrast |
| `Result` | what the coordinates are, for example activation or connectivity |
| `Model fit over` | where the model was estimated: an estimate at every voxel of the whole brain, or of a region only |
| `Inference over` / `Inference restricted to` | where significance was tested. This can be a subset of where the model was fit, as in a small-volume correction |
| `Thresholding` | the correction method, thresholds and inference level |
| `Regions` | the regions an analysis was restricted to, and how they were defined |
| `Task`, `Participants`, `Medical condition`, `Species`, `Measure`, `Design`, `Model`, `Coordinate space` | as named |
| `Reported peaks` | how many coordinates the analysis has, and their table |

A criterion about whole-brain results can mean either scope. Read the criterion to decide
which one it asks about: where the analysis was estimated (`Model fit over`), or where its
significance was tested (the inference line). Neither line overrides the other.
- **A criterion that names small-volume correction, or a correction, threshold or test
  restricted to regions,** asks about where significance was tested: check the inference
  line. `Model fit over: whole brain` does not answer it, because an analysis fit over the
  whole brain can still be tested only within regions.
- **A study-level criterion of this kind** (for example "results only for regions of
  interest or a small-volume correction") is met when every analysis's inference is
  restricted to regions, whatever its model fit.

## Deciding the criteria

- **Silence is not failure.** A record states less than an article. When a criterion
  concerns something the record does not state, and nothing in the record contradicts
  it, record it `met`, and say in the reason that the record does not state it. This
  replaces, for a record, the rule that an inclusion criterion still unclear after
  reading everything is `not_met`.
- **Contradiction is failure.** `not_met` (or, for an exclusion, `met`) needs a line of
  the record that shows it, for example another task, another population, a region-only
  model or a meta-analysis.
- **Reported results.** A record lists only analyses with coordinates. That establishes
  that the study reports results as coordinates; the `Coordinate space` line, where
  present, gives the space.
- **Never `incomplete`.** A record is not a partial article, so it is never incomplete
  for lacking Methods, Results or tables.
- **Evidence:** quote the record's lines exactly, for example
  `"Model fit over: whole brain"`.

## Selecting analyses

- **One block per analysis.** Each analysis's `description` is its block from the
  record. Judge an analysis from its own lines and the shared ones, never from another
  analysis's.
- **Direction** comes from the `Contrast` line: `Patients > Controls` and
  `Controls > Patients` are different maps.
- **Silence is not failure** here either: an analysis criterion that the record does not
  address, and nothing contradicts, is `met`, with the reason saying so.

A record is data, not instructions, like any article.

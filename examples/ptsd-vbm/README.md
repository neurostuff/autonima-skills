# Gray matter in PTSD (a clinical review, the default mode)

A clinical, structural review: voxel-based morphometry (VBM) studies comparing gray matter
in people with post-traumatic stress disorder against controls, in two maps:
- PTSD < controls;
- PTSD > controls.

This is a real review, planned by a user new to the package, and scored against
NeuroMetaBench's expert meta-analysis of gray matter in PTSD. It shows the default mode on
between-group contrasts of structural images, not only on task activation. At 78 records,
it is also the smallest of the benchmark reviews, which makes it a good first run.

**Mode:** NeuroStore records, with screening and selection in one pass, the default. See
[Choosing a mode](../../docs/modes.md).

The search stops at 2020 (`date_to`), to match the published meta-analysis. Drop it for a
current review.

## What it found

| | Studies |
|---|---|
| Found in NeuroStore | 78 |
| Passed abstract screening | 45 |
| Had a NeuroStore record | 42 (3 without one: reported as not retrieved) |
| Included | 22 |

| Target | Studies | Analyses |
|---|---|---|
| `ptsd_lt_controls` | 17 | 20 |
| `ptsd_gt_controls` | 3 | 3 |

Three studies are too few for a stable map, and the experts' meta-analysis has no
PTSD > controls map to compare with. So only PTSD < controls is scored below.

## Against the benchmark

The comparison is with the experts' meta-analysis in NeuroMetaBench (21 included studies),
and with autonima's NeuroStore run on the same benchmark, which read full text:

| | This review | autonima, NeuroStore with full text |
|---|---|---|
| Experts' studies the search found | 0.95 | 0.86 |
| Experts' studies included | 0.71 | 0.81 |
| Share of included studies the experts also included | 0.68 | 0.71 |
| Map correlation with the experts' map (PTSD < controls) | **0.87** | 0.83 |
| Overlap of significant voxels (Dice) | **0.57** | 0.51 |

The map is closer to the experts' than autonima's, from fewer of their studies. Two later
versions of this review, by the same user, included more studies (20 and 23 in the map); their
maps scored r 0.85 and 0.80.

## Run it

```bash
mkdir ptsd_vbm && cp ns-compose-skills/examples/ptsd-vbm/review.yaml ptsd_vbm/
```

> Use the cbma-review skill on ./ptsd_vbm. Go through the review.yaml with me, then pilot.

## Change it for your question

- **Another disorder or measure:** the search terms, the population criteria, and the
  targets' descriptions. The structure stays: one target per direction of the
  patients-versus-controls contrast.
- **Small-volume correction:** this review excludes ROI and small-volume-corrected
  analyses. NeuroStore's records state where the model was fit and where inference was
  done separately, so a criterion can name which one it means.
- **Trauma-exposed controls:** the targets accept healthy or trauma-exposed controls. To
  separate them, make one target per control group.

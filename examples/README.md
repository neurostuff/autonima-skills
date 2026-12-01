# Examples

Three complete reviews, one per route. Each folder has a `review.yaml` that passes
`ledger.py init`, and a README saying what the review does, how to start it, and what to
change for your own question.

| Example | Route | Judges read | Coordinates from |
|---|---|---|---|
| [wm-schizophrenia](wm-schizophrenia/) | NeuroStore, records, combined mode (**the default**) | NeuroStore's record of each study | NeuroStore |
| [motor-imagery](motor-imagery/) | NeuroStore, full text | each article: your folder of papers, then PMC | NeuroStore |
| [heat-pain](heat-pain/) | PubMed, full text | each article, from PMC | NeuroStore where it has the study; judges for the rest |

## Starting from an example

From your workspace (where you ran `install.sh`):

```bash
mkdir wm_scz && cp autonima-skills/examples/wm-schizophrenia/review.yaml wm_scz/
```

Then, in your agent:

> Use the cbma-review skill on ./wm_scz. I've put a starting review.yaml there: go through
> it with me before registering, then pilot.

The agent validates the file, walks you through its criteria and defaults, and changes
what you ask before registering it. Nothing is judged until you confirm.

Or describe your own review and let the agent plan it from scratch: the
[quick start](../docs/quickstart.md) does that.

# Examples

Four complete reviews. Each folder has a `review.yaml` that passes `ledger.py init`, and a
README saying what the review does, how to start it, and what to change for your own
question.

**Benchmarked reviews.** These two are real reviews, planned by users new to the package and
scored against NeuroMetaBench's expert meta-analyses:

| Example | Mode | Maps | Against the experts' map |
|---|---|---|---|
| [emotion-regulation](emotion-regulation/) | NeuroStore records (**the default**) | down-regulation, up-regulation, maintain | r 0.91, 0.66, 0.71 |
| [ptsd-vbm](ptsd-vbm/) | NeuroStore records (**the default**), clinical and structural | PTSD < controls, PTSD > controls | r 0.87 |

**The other modes.** These two show the remaining modes, on topics outside the benchmark:

| Example | Mode | Judges read | Coordinates from |
|---|---|---|---|
| [motor-imagery](motor-imagery/) | NeuroStore with full text | each article: your folder of papers, then PMC | NeuroStore |
| [heat-pain](heat-pain/) | PubMed with NeuroStore's coordinates | each article, from PMC | NeuroStore where it has the study; judges for the rest |

[Choosing a mode](../docs/modes.md) compares the four modes.

## Starting from an example

From your workspace (where you ran `install.sh`):

```bash
mkdir emotion_regulation && cp ns-compose-skills/examples/emotion-regulation/review.yaml emotion_regulation/
```

Then, in your agent:

> Use the cbma-review skill on ./emotion_regulation. I've put a starting review.yaml there: go
> through it with me before registering, then pilot.

The agent validates the file and walks you through its criteria and defaults. It changes
what you ask before registering it, and nothing is judged until you confirm.

Or describe your own review and let the agent plan it from scratch: the
[quick start](../docs/quickstart.md) does that.

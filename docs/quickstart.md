# Quick start

This page takes you from nothing to a first set of maps. You type a few sentences and
answer a few questions. The agent and its judges do the rest, and they show you their work
at two points: a pilot, and the results.

## What you need

- **A coding agent, logged in:**
  - [Claude Code](https://github.com/anthropics/claude-code) (check with `claude auth status`);
  - or [Codex](https://github.com/openai/codex) (`codex login status`);
  - or [Gemini CLI](https://github.com/google-gemini/gemini-cli) (run `gemini` once to sign in).

  The judges are sessions of the same CLI, so they run on that login and its plan: there
  is no API key to set up and nothing extra to pay for. They do count toward your plan's
  usage limits (see [When you hit a usage limit](#when-you-hit-a-usage-limit)).
- **Python 3.10 or later.** [uv](https://docs.astral.sh/uv/) is recommended; `install.sh`
  falls back to `python3 -m venv` without it.
- **Network access** to `neurostore.org`, and to `eutils.ncbi.nlm.nih.gov` for PubMed
  records.
- **A browser** on the same machine, for the review page and the results page.

## 1. Install

Pick a folder for your reviews (the *workspace*), and install the package into it:

```bash
mkdir -p ~/reviews && cd ~/reviews
git clone https://github.com/neurostuff/autonima-skills
autonima-skills/install.sh .
```

`install.sh` does the following:
- links the skills into `.claude/skills` and `.agents/skills`;
- copies the judge definitions into `.claude/agents`;
- builds a pinned Python environment in `.venv` (NiMARE 0.21.0 among others);
- stops the agent from editing the installed skills;
- records what it installed in `.autonima-skills.lock`.

Nothing goes into your system Python. Details are in
[Harnesses](reference/harnesses.md#installing).

## 2. Ask for a review

Start your agent in the workspace (`claude`, `codex` or `gemini`) and describe the review
in a sentence, with a folder name for it:

> Use the cbma-review skill to plan a meta-analysis of working memory in schizophrenia in ./wm_scz.

You don't need to know the pipeline. The agent asks what it needs, in up to three short
rounds. With the recommended answers, a review takes two.

**Round 1: where the studies come from, and the judges' model.**
- **NeuroStore (recommended):** NeuroStore indexes neuroimaging studies with their
  coordinates already extracted, so no judge has to read coordinate tables. It returns
  fewer records than PubMed, at somewhat lower recall.
- **PubMed:** the whole literature; judges read every candidate's full text.
- **The judges' model:** Sonnet by default in Claude Code. A judge reads one batch and
  answers in one response; a larger model mostly uses up your limits faster.

**Round 2: what the judges read, and the scope.**
- **NeuroStore's records (recommended):** for each study, NeuroStore's record of its
  analyses: the contrast, task, whole brain or region of interest, participants and
  design. A judge reads it, decides whether the study is eligible, and picks its analyses
  for each target, in one pass. No article is downloaded.
- **Each article's full text,** when your criteria need what only the paper says.
- **The targets:** the maps you want, for example "patients > controls" and
  "controls > patients". The agent gives examples of contrasts each would include and a
  near-miss it would not; correct those, it is the cheapest point to do so.

A third round, about where articles come from, is asked only if the judges read full
text. See [Full text](guide/full-text.md).

## 3. Check the draft

The agent writes `wm_scz/review.yaml` and shows its defaults as one short list you can
change in a single reply. The list covers:
- all publication years;
- NeuroStore's coordinates;
- what the judges read;
- full-text search off, with the record count it would give;
- MKDA density with FDR correction;
- a pilot.

It then searches and reports the count. Before anything is judged, it asks once whether
you know studies that belong. Give it five to ten PMIDs from your own reading, if you have
them. It checks that the search finds each one, proposes a query change for any it
misses, and judges them first in the pilot.

[examples/wm-schizophrenia/review.yaml](../examples/wm-schizophrenia/review.yaml) is
roughly what this review's file looks like.

## 4. Register the criteria

The agent shows the numbered criteria (abstract `I1`, `E1`, ...; full text; each target)
and, once you confirm, registers them as protocol v1. From the first judgment on, the
agent cannot change them; only you can, as described in step 6. This is what makes the
review a review: every decision is made under criteria fixed before it.

## 5. Pilot

The agent recommends a pilot, and runs it unless you decline. It judges a random sample
through every stage, about 40 abstracts and 8 full records, then opens the **review
page** in your browser:

- **Each decision with its evidence:** the abstract, or the record, with the judge's
  reasons beside each criterion.
- **Your verdicts:** mark *Agree* or *Disagree*, name the criterion that was misapplied,
  and note what it should say.
- **Wrong parses:** flag a study whose analyses look wrong, as when two contrasts are
  merged into one.
- **Finish review** closes the page and hands your findings to the agent.

The page runs on your machine only, and a verdict never changes a decision. More in
[Pilot and review page](guide/pilot.md).

## 6. Amend, if the pilot says so

The agent turns your disagreements into proposed criteria edits, one per criterion, and
shows which pilot decisions each would change. Because the pilot has judged items, an edit
is an **amendment**. You run it yourself, in a terminal, with a reason:

```bash
.venv/bin/python autonima-skills/skills/cbma-review/scripts/ledger.py amend wm_scz --reason "Count n-back load effects as working memory"
```

It shows the difference and how many decisions it re-opens, and asks you to type to
confirm. Only the pilot's affected decisions are judged again.

## 7. Run it

> Run the rest of the review end to end.

The agent runs each remaining stage without stopping, unless a stage reports a problem
it needs you for. In Claude Code, a stage-runner subagent runs each stage, so your
conversation stays short. You can leave it running; if the session is interrupted, ask
the agent to continue and it picks up from the ledger.

### When you hit a usage limit

Judges use your plan's usage, so a large review can reach a session or weekly limit.
When a provider refuses a call:
- the stage runner stops dispatching and reports `usage_limited` (exit code 5);
- nothing is lost: the refused items stay pending and their attempts are not counted.

When your limit resets, say "continue the review in ./wm_scz". To use less, keep Sonnet
as the judges' model, keep the records route, and pilot before the full run.

## 8. Results

At the end, the agent reports the PRISMA counts and shows the **results page**:
- each target's map in a NiiVue viewer, with its significant clusters;
- the studies and analyses behind each map;
- the method: search, protocol version, judges and every criterion.

In Claude it is published as a private artifact, which you can share when you choose.
Everything is also on disk under `wm_scz/results/`, including the NiMADS studyset and
NiMARE's maps. See [Results](guide/results.md).

The agent then offers the review page again, now for the complete run. It shows where
studies were lost, what each map was built from, and a random sample of each group of
decisions to audit.

## Next

- [How it works](how-it-works.md): what the stages, judges and ledger do.
- [Planning a review](guide/planning.md): writing criteria and targets that judges apply
  the way you mean.
- [Examples](../examples/): three complete reviews to start from.
- [Troubleshooting](reference/troubleshooting.md).

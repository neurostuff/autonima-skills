# Quick start

From an empty folder to brain maps: one command, one sentence, and a few questions. This
page follows a real review of emotion regulation, so what you see below is what the agent
showed its user.

**You need:** a coding agent you're logged in to (Claude Code, Codex or Gemini CLI), git, and
Python 3.10+ or [uv](https://docs.astral.sh/uv/). Judges run as sessions of your agent's CLI,
under your subscription, so there is no API key and nothing extra to pay for.

## 1. Install

One line. It creates `~/reviews`, fetches the package into it, builds a pinned Python
environment, installs the skills for all three agents, and prints the next step:

```bash
curl -fsSL https://raw.githubusercontent.com/neurostuff/ns-compose-skills/main/install.sh | bash -s -- ~/reviews
```

??? note "Rather read the script first?"
    Clone the package and run the same script from the clone:

    ```bash
    mkdir -p ~/reviews && cd ~/reviews
    git clone https://github.com/neurostuff/ns-compose-skills
    ns-compose-skills/install.sh .
    ```

    Nothing is installed into your system Python. What `install.sh` does is listed in
    [Harnesses](reference/harnesses.md#installing).

## 2. Ask for a review

Start your agent in the folder:

=== "Claude Code"

    ```bash
    cd ~/reviews && claude
    ```

=== "Codex"

    ```bash
    cd ~/reviews && codex
    ```

=== "Gemini CLI"

    ```bash
    cd ~/reviews && gemini
    ```

and say what you want, in a sentence:

```text
Use the cbma-review skill to plan a meta-analysis of emotion regulation in ./emotion_regulation
```

## 3. Answer the questions

The agent asks only what it needs, in two short rounds, each a few clicks. These are the
questions it asked in the emotion regulation review, with what its user chose:

| The agent asks | Recommended | The user chose |
|---|---|---|
| Where should the studies come from? | **NeuroStore**: its index already holds each study's coordinates | NeuroStore |
| Which model should the judges use? | **claude-sonnet-5-5** (with Codex or Gemini CLI, you name one) | claude-sonnet-5-5 |
| What should the judges read? | **NeuroStore's records**: each analysis's contrast, task, participants and design, instead of the article | NeuroStore's records |
| Which contrasts should the meta-analysis target? | options with examples, and a near-miss each leaves out | three: down-regulation, up-regulation, maintain |
| Should adjacent paradigms be in scope? | healthy adults only | pool clinical and healthy samples |

**Then add anything in your own words.** This user typed: *"only fMRI studies. exclude roi or
small volume correction at selection stage. exclude empathy or perspective-taking studies…
exclude between group contrasts. for both up and down regulation, reappraisal has to be the
strategy."* Each of those became a numbered criterion.

Records are the default. The other modes (full text, PubMed) are compared in
[Choosing a mode](modes.md).

## 4. Check the search, then register

The agent drafts `emotion_regulation/review.yaml`, shows its defaults as one list (all
years, MKDA density with FDR correction, a pilot), and runs the search. Then:

- **It checks the search with you.** Here: *"2,359 candidates… most of the excess likely
  comes from the bare up-regulat\* and down-regulat\* terms. Narrow the query?"* The user
  said yes. Nothing had been judged, so the change was free.
- **It asks whether you know studies that belong.** Paste a few PMIDs, or skip. It checks
  the search finds each one, and the pilot judges them first.
- **It shows the numbered criteria.** When you confirm, it registers them as the protocol.
  From then on, only you can change them.

## 5. Pilot, and check the judges

The agent judges a random sample, about 40 abstracts and 8 records, and opens the
**review page** in your browser. Every decision is shown with what the judge read and
the reason it gave. The borderline ones come first.

![A decision on the review page](assets/review-page-decision.png)

- Press **A** to agree, or **D** to disagree and name the criterion that was misapplied.
- Click **Finish review** when you've seen enough.

This user read 74 decisions and agreed with all of them, so the criteria stood. When you
disagree, the agent drafts the criteria edit, and you make it yourself with one command it
gives you ([Pilot and review page](guide/pilot.md)).

## 6. Run the rest

```text
Run the rest of the review end to end
```

The agent runs every stage and stops only if it needs you. Close the terminal whenever you
like: everything is saved in the review folder. To pick up again, say
*"continue the review in ./emotion_regulation"*.

!!! note "Usage limits"
    Judges count toward your plan's usage limits, like any session. When a limit is reached,
    the run stops cleanly and loses nothing. Continue once it resets. This review paused
    once.

## 7. Your maps

The agent shows the **results page**: each map in a brain viewer, its clusters, the studies
behind it, and every criterion. In Claude it is a private artifact you can share. Everything
is also in `emotion_regulation/results/`, including the NiMADS studyset and NiMARE's maps.

![The results page](assets/results-report.png)

This review found 1,847 records and included 153 studies. Its down-regulation map correlates
r = 0.91 with the map of an expert meta-analysis of the same question
([the details](../examples/emotion-regulation/)).

Then the agent offers the review page again, for the complete run. It shows where studies
were lost, on which criterion, and which maps rest on few studies.

![The review page's overview of a complete run](assets/review-page-overview.png)

## Next

- **[Choosing a mode](modes.md):** full text and PubMed, compared with records.
- **[Examples](../examples/):** this review and three more, to start from.
- **[Planning a review](guide/planning.md):** writing criteria and targets that judges read
  the way you mean.

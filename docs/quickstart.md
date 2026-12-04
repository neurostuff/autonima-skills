# Quick start

You can go from an empty folder to interactive brain maps with one install command, one sentence describing your topic, and a few planning questions. This walkthrough follows a real emotion regulation review so you can see exactly what the agent asks and produces at each step.

**What you'll need:** a coding agent you're signed into—either a desktop app (**Claude Desktop's Code tab**, **Codex desktop app**, **Antigravity**, or **Cursor**) or a terminal CLI (**Claude Code**, **Codex**, or **Gemini CLI**)—plus [uv](https://docs.astral.sh/uv/) or Python 3.10+. Because Synthesizer runs a full systematic review with isolated parallel judges, it requires a coding agent that can launch subagents or headless CLI sessions rather than a plain single-thread chat window.

Judges run under your existing agent subscription, so you don't need an LLM API key or separate billing.

## 1. Install

Pick whichever setup fits how you work:

=== "Plugin install (Desktop apps & CLIs)"

    Install Synthesizer once as a native plugin inside your agent, then open any folder for your reviews (for example `~/reviews`):

    - **Claude Desktop (Code tab) or Claude Code:**
      ```text
      "/plugin marketplace add neurostuff/synthesizer
      /plugin install synthesizer@synthesizer"
      ```
    - **Codex desktop app or Codex CLI:**
      ```bash
      codex plugin marketplace add https://github.com/neurostuff/synthesizer
      codex plugin add synthesizer@synthesizer
      ```
    - **Antigravity:**
      ```bash
      agy plugin install https://github.com/neurostuff/synthesizer
      # or, if agy isn't on PATH:
      git clone https://github.com/neurostuff/synthesizer ~/.gemini/config/plugins/synthesizer
      ```
    - **Cursor:** `/add-plugin neurostuff/synthesizer`

    The first time you run a review in a folder, the agent calls `bootstrap.py` to build a pinned local `.venv` (using `uv` if installed, or Python 3.10+) and write `.synthesizer.lock`. Nothing gets installed into your system Python.

=== "One-line workspace setup (macOS / Linux / WSL)"

    Creates `~/reviews`, clones Synthesizer into it, builds the pinned `.venv`, links skills for Claude, Codex, and Gemini CLI, and writes `.synthesizer.lock` upfront:

    ```bash
    curl -fsSL https://raw.githubusercontent.com/neurostuff/synthesizer/main/install.sh | bash -s -- ~/reviews
    ```

    ??? note "Want to inspect the script before running it?"
        Clone the repository first and run `install.sh` directly:

        ```bash
        mkdir -p ~/reviews && cd ~/reviews
        git clone https://github.com/neurostuff/synthesizer
        synthesizer/install.sh .
        ```

    See [Harnesses](reference/harnesses.md#installing) for everything `install.sh` sets up. On Windows, run `install.sh` inside WSL.

## 2. Open your folder and ask for a review

Open `~/reviews` in your desktop coding agent or launch your CLI from inside it:

=== "Desktop apps"

    - **Claude Desktop:** switch to the **Code** tab (not the plain Chat tab) and select your `~/reviews` folder.
    - **Codex desktop app:** open `~/reviews` as your project folder.
    - **Antigravity / Cursor:** open `~/reviews` as your workspace.

    !!! tip "Standalone CLI vs. built-in subagents in desktop apps"
        If you also have the `claude`, `codex`, or `gemini` CLI installed and signed in, Synthesizer uses it automatically for fast, low-token headless judge batches (even when macOS GUI apps strip `PATH`). If you've never installed the CLI, the agent will offer to either help you sign in or run immediately using your desktop app's built-in subagents.

=== "Claude Code (terminal)"

    ```bash
    cd ~/reviews && claude
    ```

=== "Codex (terminal)"

    ```bash
    cd ~/reviews && codex
    ```

=== "Gemini CLI (terminal)"

    ```bash
    cd ~/reviews && gemini
    ```

Then describe the meta-analysis you want to run and give it a subfolder name:

```text
Use the cbma-review skill to plan a meta-analysis of emotion regulation in ./emotion_regulation
```

## 3. Answer a few planning questions

The agent plans the review in two short rounds (three if you choose to read full articles), asking only what your previous answers left open. Here's the exact sequence from our emotion regulation example:

| What the agent asked | Default recommendation | What the user picked |
|---|---|---|
| Where should the studies come from? | **NeuroStore** (already indexes neuroimaging papers with extracted coordinates) | NeuroStore |
| Which model should the judges use? | **`claude-sonnet-5-5`** in Claude Code (in Codex or Gemini CLI, you pick a model) | `claude-sonnet-5-5` |
| What should the judges read? | **NeuroStore's records** (structured summaries of each analysis's contrast, task, participants, and design, rather than full articles) | NeuroStore's records |
| Which contrasts should the meta-analysis target? | Concrete options with examples and a near-miss for each | three targets: down-regulation, up-regulation, maintain |
| Should adjacent paradigms be in scope? | Healthy adults only | Pool clinical and healthy samples |

**Add any extra constraints in your own words.** In this review, the user replied: *"only fMRI studies. exclude roi or small volume correction at selection stage. exclude empathy or perspective-taking studies… exclude between group contrasts. for both up and down regulation, reappraisal has to be the strategy."* The agent turned each requirement into a numbered criterion.

Reading NeuroStore records is the fastest way to start because you don't have to download PDFs or publisher HTML. If your criteria require details only found in the full Methods text, or you want a full PubMed search, [Choosing a mode](modes.md) compares all four options.

## 4. Check the search and register the protocol

Next, the agent writes `emotion_regulation/review.yaml`, lists its default settings in one block so you can override anything at once (all publication years, MKDA density with FDR correction, and running a pilot first), and runs the search.

Before any paper gets judged, the agent does three sanity checks with you:

- **Review the hit count.** In the emotion regulation run, the first query returned 2,359 studies, and the agent flagged that bare `up-regulat*` and `down-regulat*` terms were pulling in irrelevant papers. Narrowing the query was free since no judgments had been made yet.
- **Check known studies.** The agent asks if you already know 5–10 papers (PMIDs) that belong in the review. If you paste them, it verifies the search actually finds them and prioritizes them in the pilot. You can also skip this step.
- **Confirm the numbered criteria.** Once you sign off, the agent registers the protocol (`protocol/v001.json`). After that point, the agent can't alter your criteria—any future change requires an explicit amendment from you.

## 5. Run a pilot and inspect the review page

Before committing to hundreds or thousands of papers, the agent runs a seeded random sample—roughly 40 abstracts and 8 full records (or articles)—and opens the local **review page** in your browser. Every judgment appears right next to the text the judge read, with borderline cases sorted to the top so you can spot ambiguous criteria fast.

![A decision on the review page](assets/review-page-decision.png)

- Press **A** to agree, or **D** to disagree and note which criterion was misapplied.
- Click **Finish review** once you've checked enough decisions.

In this example, the user inspected 74 pilot decisions and agreed with all of them, so no protocol edits were needed. When you do spot disagreements, the agent drafts the exact `review.yaml` changes and prints the one-line terminal command for you to amend the protocol ([Pilot and review page](guide/pilot.md)).

## 6. Run the rest of the review

Once the pilot looks good, tell the agent to run the remaining stages automatically:

```text
Run the rest of the review end to end
```

The agent works through screening, retrieval, analysis selection, export, and NiMARE fitting, pausing only if a stage audit flags a problem. You can close your terminal anytime because all progress is saved inside `emotion_regulation/`. Whenever you're ready to resume, start your agent again and say *"continue the review in ./emotion_regulation"*.

!!! note "Subscription usage limits"
    Because judges run under your agent CLI's login, they share your plan's usage limits. If you hit a limit mid-run, the runner stops cleanly without losing any work or wasting retry attempts—just resume once your quota resets. The emotion regulation run paused once and resumed smoothly.

## 7. Explore your brain maps

When the run finishes, the agent generates the standalone **results page** (`emotion_regulation/results/report.html`): a multi-map NiiVue brain viewer where you can overlay targets in distinct colors, expandable **Cluster report** and **Contributing studies** tables, a PRISMA-style **Study selection** funnel with stage exclusion breakdowns, a **Method & protocol** section, plus **Dark mode** and **Print** views. In Claude, the agent can publish it as a private, shareable artifact. The underlying NiMADS studyset and NiMARE NIfTI maps are also saved in `emotion_regulation/results/`.

![The results page](assets/results-report.png)

This emotion regulation run retrieved 1,847 NeuroStore records and included 153 studies; its down-regulation map correlated at r = 0.91 with an expert meta-analysis of the same question ([full breakdown](../examples/emotion-regulation/)).

After showing the maps, the agent offers to reopen the **review page** on the completed run. It now acts as a unified hub: **Convergence maps** sit right at the top above the interactive **Study selection** funnel, clicking any stage or exclusion criterion jumps straight into those studies, and **Export HTML** downloads the standalone report anytime.

![The review page's Report tab for a complete run](assets/review-page-overview.png)

## Where to go next

- **[Choosing a mode](modes.md):** compare NeuroStore records against full-text and PubMed workflows.
- **[Examples](../examples/):** explore this emotion regulation review and three other starter templates.
- **[Planning a review](guide/planning.md):** practical tips on writing criteria and targets that judges interpret reliably.

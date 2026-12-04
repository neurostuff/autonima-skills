# Running a review

## End to end

Once you're happy with the pilot, tell your agent to finish the rest of the review automatically:

> Run the rest of the review end to end.

It then walks through every remaining stage in order without pausing to ask between them: abstract screening, retrieval, full-text screening, coordinate extraction or import, analysis selection, NiMADS export, and NiMARE meta-analysis. It stops early only if a stage audit flags a problem for you or if a script hits an error. If you leave out "end to end", the agent reports counts after each stage and waits for your go-ahead before moving on.

## How a stage runs

Every judged stage (`abstract`, `fulltext`, `extraction`, and `selection`) is driven by `run_stage.py`. For each batch, the script:

1. launches a fresh, tool-free judge session (`claude -p`, `codex exec`, or `gemini -p`);
2. passes in the stage's skill instructions and complete batch inputs, collecting one JSON response;
3. sends that response to `ledger.py` for validation and recording;
4. retries any rejected or failed items, up to three attempts per item.

- **In Claude Code,** a dedicated `cbma-stage-runner` subagent handles each stage, audits a sample of outputs, and sends back a short summary report. Keeping the batch loop inside a subagent prevents long reviews from filling up your main chat context.
- **In Codex and Gemini CLI,** the main agent calls `run_stage.py --harness codex` or `--harness gemini` directly and runs the same audit checks.

Each invocation of `run_stage.py` runs within a 9-minute time budget so it fits comfortably inside an agent's shell command timeout. If work remains when the timer expires, it exits with code `3` and the agent simply invokes it again until it exits `0`. By default, up to 8 judge sessions run in parallel (`--parallel`).

Default batch sizes and reasoning efforts per stage:

| Stage | Batch size | Judge effort |
|---|---|---|
| `abstract` | 25 abstracts | low |
| `fulltext` | 2 studies (in combined mode, screening and selection happen in one pass) | medium |
| `extraction` | 1 study | low |
| `selection` | 1 study | medium |

## Usage limits

Because judges run through your coding CLI's normal login, they draw from the same subscription quota as your chat session. If your provider rejects a call due to a rolling usage, session, or rate limit:

- `run_stage.py` stops dispatching new batches and exits with code `5` (`usage_limited`);
- all completed decisions stay saved, and refused items remain pending without using up any of their retry attempts;
- once your quota resets, just open your agent and say *"continue the review in ./REVIEW"*.

A few habits help stretch a subscription across big reviews:

- stick with Sonnet (or your harness's mid-sized model) for the judges;
- use the default NeuroStore records mode so judges read concise study summaries and combine screening with selection;
- run a pilot before screening the full literature so a criteria tweak doesn't invalidate thousands of decisions;
- leave NeuroStore full-text search turned off unless the extra records are genuinely needed.

If your main chat session gets cut off by a usage limit while `run_stage.py` is already running in the background, the script will finish its current time budget cleanly on its own. If another runner tries to start on the same stage while the first is still active, it exits with code `4` (`stage_busy`) instead of duplicating work.

## Resuming

Everything about a review is stored on disk inside its folder. If your terminal closes, your laptop sleeps, or your chat context compacts, start your agent in the workspace and say:

> Continue the review in ./emotion_regulation.

The agent runs `ledger.py status` to see exactly where things stand and picks up from the next pending item. Existing valid decisions stay untouched unless their criteria or inputs changed.

## Checking progress

You can check a review's status anytime from your workspace terminal:

```bash
.venv/bin/python synthesizer/skills/cbma-review/scripts/ledger.py status emotion_regulation
```

This prints PRISMA-style counts per stage (including pending and unavailable studies), the active protocol version and any amendments, retrieval outcomes by source, and whether any installed package files drifted from `.synthesizer.lock`. It also updates `results/prisma.json`. Pass `--json` if you want machine-readable output.

## Who judged what

Every accepted decision stores its full provenance—harness, model, effort level, and transport—such as `claude-code/claude-sonnet-5-5/effort-medium/single-response-v3`. `run_stage.py` refuses any `--model` that doesn't match the `judges.model` locked in your protocol. Raw CLI logs, input hashes, and parsed outputs for every judge attempt are archived under `REVIEW/work/<stage>/judge_responses/`.

## When a stage reports a problem

Each stage runner finishes with either `OK` or `PROBLEM`. On `PROBLEM`, the agent pauses and asks you to decide one question at a time, spelling out how many studies or analyses each option touches and whether it requires a protocol amendment.

The most common reasons a stage pauses are:

- **Ambiguous criteria:** judges are interpreting a rule inconsistently, which calls for a criteria edit and protocol amendment.
- **Exhausted retries (`retry_exhausted`, exit code `6`):** one or more items failed three attempts. Because execution failures are never turned into exclusions, those items stay pending until you inspect them or explicitly allow more retries with `--max-attempts`.
- **Bad parses:** a paper's analyses or features look misparsed in NeuroStore or in a messy publisher table (see [Reparsing](neurostore.md#reparsing-a-study-from-its-article)).

See [Exit codes](../reference/troubleshooting.md#exit-codes) in Troubleshooting for the full list of `run_stage.py` return codes.

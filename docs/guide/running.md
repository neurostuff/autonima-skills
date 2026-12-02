# Running a review

## End to end

After the pilot, say:

> Run the rest of the review end to end.

The agent runs every remaining stage in order without asking between them:
- abstract screening;
- retrieval;
- full-text screening;
- coordinates and selection;
- export and the meta-analysis.

It stops only when a stage reports a problem it needs you for, or when a scripted stage
fails. Without "end to end", it reports after each stage and asks before the next.

## How a stage runs

Every judged stage (abstract, full text, extraction, selection) runs through
`run_stage.py`. For each batch it:
1. starts a fresh, tool-free judge session (`claude -p`, `codex exec` or `gemini -p`);
2. gives the judge the stage skill and the batch's complete inputs, and takes back one
   JSON response;
3. hands the response to the ledger, which validates it and records the accepted
   decisions;
4. retries what was rejected, up to three attempts per item.

- **In Claude Code,** a `cbma-stage-runner` subagent runs each stage, checks it, and
  returns a short report. Your conversation grows by one report per stage, so a long
  review does not fill the session.
- **In Codex and Gemini CLI,** the agent runs the script itself, with `--harness codex` or
  `--harness gemini`, and does the same checks.

Each call stops at a 9-minute time budget, so it fits one shell command. The agent calls
it again until the stage is done (exit code 3 means "work remains"). Up to 8 judges run
at once (`--parallel`).

Batch sizes are fixed per stage:

| Stage | Batch | Judge effort |
|---|---|---|
| abstract | 25 abstracts | low |
| full text | 2 studies (in combined mode, each study's screening and selection in one pass) | medium |
| extraction | 1 study | low |
| selection | 1 study | medium |

## Usage limits

Judges run under your CLI's login, so they share your plan's usage limits with the
session you are talking to. When a provider refuses a call for a usage, session or rate
limit:
- **dispatch stops,** and the runner reports `usage_limited` with exit code 5;
- **nothing is lost:** refused items stay pending, and the refusal does not count toward
  their attempts;
- **resume** after the limit resets: "continue the review in ./REVIEW".

To make a plan go further:
- **keep Sonnet** as the judges' model;
- **keep the records mode,** where judges read short records instead of articles, and
  screen each study and select its analyses in the same pass;
- **pilot first,** so a criteria fix does not re-open a full run;
- **avoid full-text search,** unless the extra records are worth it.

If the agent's own session is cut off by a limit while a stage script is still running,
the script finishes its time budget and stops. A second runner on the same stage exits
with code 4 (`stage_busy`) instead of joining it.

## Resuming

All state is on disk, in the review folder. After an interruption, a closed terminal, or
a compacted conversation, ask:

> Continue the review in ./emotion_regulation.

The agent runs `ledger.py status` and continues from what it reports. Re-running a stage
batches only what is pending: decisions already made stand, unless their criteria or input
changed.

## Checking progress

```bash
.venv/bin/python ns-compose-skills/skills/cbma-review/scripts/ledger.py status emotion_regulation
```

`status` reports:
- **counts:** PRISMA-style counts per stage, including pending and unavailable;
- **the protocol:** the version in force and its amendments;
- **retrieval:** how each study was retrieved, and why the others were not;
- **the package lock:** any installed file edited since `install.sh`.

It also writes `results/prisma.json`. Add `--json` for the full record.

## Who judged what

Every decision records the harness, model, effort and transport that made it, for example
`claude-code/claude-sonnet-5-5/effort-medium/single-response-v3`. The script refuses a
`--model` that differs from the registered `judges.model`. Every attempt keeps its input
hashes, the CLI's raw output and the parsed response, under
`REVIEW/work/<stage>/judge_responses/`.

## When a stage reports a problem

A stage runner ends its report with a verdict, OK or PROBLEM. On PROBLEM, the agent stops
and asks you, one decision per question. Each option says:
- how many studies and analyses it touches;
- whether it is an amendment.

Typical problems:
- **A criterion the judges read two ways.** The fix is a criteria edit, an amendment.
- **Items that failed three attempts** (exit code 6, `retry_exhausted`). These are an
  execution problem, never an exclusion. They stay pending, and `--max-attempts`
  explicitly allows more.
- **A parse that looks wrong.** See
  [Reparsing](neurostore.md#reparsing-a-study-from-its-article).

The exit codes, and what each one asks of you, are listed in
[Troubleshooting](../reference/troubleshooting.md#exit-codes).

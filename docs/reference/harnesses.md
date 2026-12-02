# Harnesses and judges

A *harness* is the coding agent you run the review in. It is also the CLI the judges run
as. The package works the same in all three; what differs is how a stage is handed off.

| | Claude Code | Codex | Gemini CLI |
|---|---|---|---|
| Judges run as | `claude -p` | `codex exec` | `gemini -p` |
| Login check | `claude auth status` | `codex login status` | `gemini` signs you in; `ledger.py check` looks for its credentials |
| Skills read from | `.claude/skills` | `.agents/skills` | `.agents/skills` |
| Stages run by | a `cbma-stage-runner` subagent per stage | the agent, calling `run_stage.py --harness codex` | the agent, calling `run_stage.py --harness gemini` |
| Judges' model | `claude-sonnet-5-5` by default | you name one | you name one |

**Judges use your login.** Each judge is an ordinary session of your CLI, under the account
you are logged in with. So the review is covered by your subscription, with no API key and
no separate billing. Its judges count toward your plan's usage limits, alongside the
session you are talking to. Gemini CLI can also use `GEMINI_API_KEY` or Vertex AI
credentials, if those are what you have set up.

## Installing

In one line, into a new or existing workspace:

```bash
curl -fsSL https://raw.githubusercontent.com/neurostuff/ns-compose-skills/main/install.sh | bash -s -- WORKSPACE
```

Run this way, the script clones the package into `WORKSPACE/ns-compose-skills` and runs the
clone's own `install.sh`. A clone already there is used as it is, never updated, so a
running review keeps its version. `NS_COMPOSE_SKILLS_REPO` and `NS_COMPOSE_SKILLS_REF` choose
another repository or branch. From a clone, the same script runs directly:

```bash
ns-compose-skills/install.sh WORKSPACE [--no-env]
```

Either way it does five things, then names the next step and the agents it found:
- **Skills:** links each skill into `WORKSPACE/.claude/skills` and `WORKSPACE/.agents/skills`.
  They are links, so updating the clone updates every workspace.
- **Agents:** copies the stage runner and the four judge definitions into
  `WORKSPACE/.claude/agents`.
- **Environment:** builds `WORKSPACE/.venv` from the package's `uv.lock` (or, without uv,
  `python3 -m venv` and `requirements.lock.txt`). It holds PyYAML, NiMARE 0.21.0 and the
  Elsevier XML parser.
  - `--no-env` skips it.
  - `NS_COMPOSE_SKILLS_GROUPS="meta"` leaves out the Elsevier parser.
- **Edit guard:** writes `WORKSPACE/.claude/settings.json` rules that deny edits to the
  installed skills and agents.
- **Lock:** writes `WORKSPACE/.ns-compose-skills.lock`, recording every installed file and
  the interpreter.

Reviews go in folders inside the workspace, one per review.

**Updating the package** (`git pull` in the clone) changes the installed skills for every
review in the workspace. `ledger.py status` then reports drift from the lock.
- **A changed judge skill** re-opens every decision of its stage, in reviews that are not
  finished.
- **A changed script** does not re-open decisions.
- **Finish running reviews first.** Then run `ledger.py lock WORKSPACE` to accept the new
  version.

## The judges' model

The model is chosen in planning and written to `review.yaml`:

```yaml
judges:
  harness: claude            # claude | codex | gemini
  model: claude-sonnet-5-5
```

It is registered with the protocol, and `run_stage.py` refuses another `--model`. A review
therefore never switches judges midway, across resumed sessions and compactions included.
Changing it is an amendment.

**Pick a mid-sized model.** A judge reads one batch and answers in one JSON response, so a
larger model mostly uses your limits faster. In the benchmark, Haiku judges, and the judges
of two Codex setups, matched autonima.

## Efforts and batch sizes

Each judge's reasoning effort is the `effort:` line of its definition: the workspace's
`.claude/agents/<judge>.md` if it has one, otherwise the package's `agents/`.

| Stage | Judge | Effort | Batch |
|---|---|---|---|
| abstract | `cbma-abstract-screener` | low | 25 abstracts |
| fulltext | `cbma-fulltext-screener` | medium | 2 studies |
| extraction | `cbma-extractor` | low | 1 study |
| selection | `cbma-selector` | medium | 1 study |

Efforts are part of the protocol, so changing one is an amendment.

Optional settings files in `WORKSPACE/.claude/agents/` are registered with the protocol as
well:
- `judge_thinking_budgets.json`: a fixed thinking budget per stage, for a given Claude
  model;
- `judge_input_views.json`: the extraction judges' input view;
- `judge_output_formats.json`: the selection judges' reply format, compact (the default) or
  one record per analysis × target pair.

You will rarely need any of them.

## What each decision records

Every decision names the harness, model, effort and transport that made it:

```
claude-code/claude-sonnet-5-5/effort-low/single-response-v3
```

Every attempt keeps the hashes of its inputs, the CLI's raw output and the parsed response,
under `REVIEW/work/<stage>/judge_responses/`. `run_stage.py` sums each stage's usage from
those records. Usage a CLI did not report is counted as unknown, never as zero.

## Without a judge CLI

If the harness has no CLI that can run headless, the orchestrator skill has a fallback. The
agent dispatches its own subagents per batch with `ledger.py batches` and
`ledger.py ingest`, recording its real identifiers with `--agent`. It is slower and harder
to audit; see the appendix of the [orchestrator skill](../../skills/cbma-review/SKILL.md).

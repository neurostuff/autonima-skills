# Troubleshooting

Most problems surface as a stage runner's report, an exit code, or a check that fails in
`ledger.py check`. The agent is told to stop and quote the error rather than work around
it. So when it says something "needs a fix in the package", it means that: please
[open an issue](https://github.com/neurostuff/ns-compose-skills/issues).

## Exit codes

`run_stage.py`'s exit codes:

| Code | Meaning | What to do |
|---|---|---|
| 0 | nothing the stage can batch is pending | go on to the next stage |
| 3 | work remains; the call stopped at its time budget | run the same command again (the agent does) |
| 4 | another live process holds the stage (`stage_busy`) | wait for it. Usually an earlier runner's script, still finishing its time budget. Don't start a second one |
| 5 | the provider refused a call (`usage_limited`): a usage, session or rate limit | wait for the limit to reset, then continue. Refused items keep their attempts |
| 6 | every remaining pending item failed `--max-attempts` times (`retry_exhausted`) | an execution problem, not an exclusion. Read the items' last responses in `work/<stage>/judge_responses/`; `--max-attempts` higher allows more |
| 1 | a ledger error, for example the protocol | read the `ledger_error`; see below |

## Judges and logins

**"the claude CLI is not logged in"** (or codex, or gemini) in `ledger.py check`. The judges
use the CLI's own login. In a terminal, run one of:
- `claude auth login`;
- `codex login`;
- `gemini`, to sign in.

The agent cannot log in for you.

**"is not on PATH".** The judge CLI must be callable by name from the shell the agent runs
in. `--cli` points `run_stage.py` at another command, including a wrapper script.

**Usage limits come sooner than expected.** Judges and your conversation draw on the same
plan. To use less:
- keep Sonnet (or your harness's mid-sized model) as the judges' model;
- keep the records mode;
- pilot before the full run;
- leave full-text search off.

## The protocol

**"the protocol is not registered" or "the live protocol differs from the latest version".**
Something registered changed: `review.yaml`, a stage skill, a judge's effort, or a judge
setting. The refusal names it.
- **Nothing judged yet:** the agent registers the change once you confirm it.
- **Anything judged:** it is an amendment. Run `ledger.py amend REVIEW --reason "..."`
  yourself, or revert the change.

**`amend` refuses to run.** It needs a terminal: it asks you to type a confirmation. Run it
in your own terminal, not through the agent.

**`status` reports drift from the lock.** An installed skill, script or judge setting
changed since `install.sh`. This is usually a `git pull` in the package. A changed stage
skill re-opens its stage's decisions. If the change was intended, run
`ledger.py lock WORKSPACE`; see [Updating the package](harnesses.md#installing).

**"unknown key" from `ledger.py init`.** A typo, or a key in the wrong place. Unknown keys
are errors so that nothing is silently ignored. The keys are in
[review.yaml](review-yaml.md).

## Search

**The NeuroStore search finds fewer studies than expected.**
- **Imaging terms:** drop fMRI, PET and MRI terms from the query. `ledger.py check` warns
  about them.
- **Known studies:** give five to ten of them and let `check_known.py` say why each missed
  study was missed, for example `not_in_neurostore` or `neurostore_no_coordinates`.
- **A study NeuroStore does not index** can only be found by a PubMed search.

**`pubmed_search.py` fails because the retrieved count differs from the reported one.** PubMed's count changed
during the search, or a fetch failed after its retries. Run it again. The script refuses
to continue with a partial result set.

## Records and full text

**Many studies are "without a NeuroStore record".** `ledger.py status` counts them by
reason. `no_features` means NeuroStore has their coordinates but has not extracted
features. To read those studies' articles instead, list `pmc` (and any local folders)
after the `neurostore` source. That is an amendment once anything is judged.

**PMC covers few candidates.** It often does. Add folders of papers you can get through
your library ([Full text](../guide/full-text.md#local-folders)). A study without text is
reported as not retrieved, never excluded.

**A local folder maps no files.** Run `gather_fulltext.py REVIEW --index-only` and adjust
`id_from`, `regex` or `id_kind` until the counts look right.

## Pages

**The review page did not open.** If the agent runs where no browser can be opened, it gives
you the link (`open_this`). With `--no-open`, the full link, token included, is printed.

**The review page says it has stopped.** It stops when you finish, or after three hours
without a request. Ask the agent to open it again; your verdicts are kept in
`REVIEW/pilot/`.

**The results page shows no map.**
- **The viewer:** it needs WebGL 2, and a connection the first time it opens, to load
  NiiVue from cdn.jsdelivr.net.
- **The target:** a target with fewer than 10 studies is skipped by `run_meta.py`, and its
  `summary.json` says so.

## Long runs

**A run stops when the terminal closes or the machine sleeps.** All state is on disk.
Re-open the agent in the workspace and say "continue the review in ./REVIEW".

**Something keeps killing long runs** (an out-of-memory manager, a session timeout). Run
the agent in a terminal of its own, outside an IDE or desktop app's process tree.

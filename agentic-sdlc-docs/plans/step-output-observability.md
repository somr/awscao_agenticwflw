# Plan: step output and progress log for observability

Status: **parked 2026-12-04, planned only.** Decisions D1-D9 are proposals, not agreed. Nothing is built.

## 1. Why

CAO 2.5.5 shows each step's output while a run is in progress. For every agent step of every workflow that output is
`Written.`, so the screen says that a step finished but not what it produced. When a run goes wrong, the only way to
find out what a step did is to open its evidence files.

The goal has two parts:

1. **On the CAO screen:** each agent ends its step with one informative line saying what it wrote, instead of
   `Written.`.
2. **In the run folder:** Python appends one checked record per step to a progress log: which agent, provider and
   model, how long it took, whether the answer passed its contract, and checked counts. This is the reliable record
   for diagnosis, because the agent's line is only the agent's own claim.

## 2. Facts checked in the code (2026-12-04, `main` `786ba3a`, CAO 2.5.5)

| Fact | Where | Consequence |
|---|---|---|
| A step's output in CAO is the agent's last chat message (`RunStepResponse.last_message`, the shim's `StepHandle.output`), read from its terminal | CAO `api/main.py` `RunStepResponse`, `cao_workflow/models.py` | Only the agent's reply can change what the step shows. The script cannot set it. |
| A script's stdout is read only when the run ends, for the `CAO_WORKFLOW_OUTPUT:` line (`emit_output`); the stdout/stderr tail goes to the run's warnings | CAO `services/script_runner.py` `_scan_sentinel`, `WORKFLOW_SCRIPT_LOG_CAP` | Python cannot add text to a step on screen during the run. Checked facts need another place: the progress log (D5). |
| `cao workflow events RUN_ID` follows a run's events live | CAO CLI | It shows step progress, but has no event a script can emit. |
| Every agent step of all five workflows goes through one `step()` call | `runtime._run_stabilized_step`, reached through `runtime._run_delivered_step` | One place to change the reply instruction, and one place to write the progress record. |
| The instruction asking for `Written.` is appended in one function | `runtime._answer_file_delivery_instructions` (`runtime.py:139`) | A wording change there reaches every step. |
| The `implementer` and `remediator` profiles also say "reply with a short one-line confirmation only" | `profiles/implementer.md:57`, `profiles/remediator.md:51` | Change them together with the runtime text, or the profile and the prompt disagree. |
| Our code never reads `handle.output`. A step is complete only when the answer file stays identical for several polls, and its JSON is read from the file | `runtime._wait_for_answer_file`, `_run_json_contract_step` | Changing the reply changes no behaviour. It must stay that way: the line is shown, never parsed (D3). |
| CAO can report a step finished while Claude Code is still working, so our runtime keeps waiting after `step()` returns | `_wait_for_answer_file` docstring | The line CAO stored may be from before the agent's real final reply. 2.5.5 changed this detection for Claude Code at or above 2.1.310, so it needs a live check (step 4). |
| Steps run in parallel threads in Source review, the follow-up and Delivery's standards batches | `runtime.run_parallel_steps` | Writes to the progress log need a lock. |
| Each workflow keeps its working files in its own runtime folder (`.agentic-sdlc/runtime/<workflow>/<run-id>/`, or Planning's and Delivery's evidence folders) | `planning.py`, `delivery.py`, `source_review.py`, `source_remediation.py`, `source_followup.py` | The log's location is set once per run by each workflow's `main`, in the same way as `configure_agent_settings` (D5). |
| Any change to a library module or prompt gives a new library id, so a reinstall and a new CAO plan approval for each workflow | `build_library.build_library`, CAO `plan_identifier` | Rolling out means reinstalling all five workflows, with Source review following its upgrade procedure. |
| Production runs Claude Code, Antigravity and Codex agents | per-profile `agent_settings` | The reply line must be extracted cleanly for all three, which needs one live check per provider. Codex has a small allowance. |

Agent steps, for the per-step summaries (D2):

| Workflow | Steps |
|---|---|
| Planning | Context Normalizer, Planning analyst, Plan author (Markdown), Plan reviewer |
| Delivery | Implementer (+ repair), PR reviewer, Standards reviewer batches, Remediator; hybrid: Code supervisor, Workers, Integration |
| Source review | Mapping, reviewers per role, Standards batches, Finding Validator |
| Source remediation | Remediator, Fix reviewer |
| Follow-up | Judges in batches, Standards batches, Regression checker |

## 3. Decisions (proposals, to confirm before building)

| # | Question | Proposal |
|---|---|---|
| D1 | What the agent's line says | One line, starting with `Written:`, then what the answer holds in counts and outcome, then what it could not do. For example `Written: 4 findings (1 HIGH, 3 MEDIUM) in 6 files; 1 coverage gap (generated code skipped).` Never the answer itself, never code, never secrets. |
| D2 | Same line for every step, or per step | A generic default in `_answer_file_delivery_instructions`, plus an optional `reply_summary` text that a call site passes to describe what to count. Examples: reviewers "findings by severity and files covered", judges "verdict counts", plan author "number of tasks and open questions", implementer "files changed and tests run". Steps without one get the default. |
| D3 | Trust | The line is the agent's own claim. Python never parses it or decides anything from it. The docs say it can disagree with the checked result, for example when Python rejects the answer or drops findings, and point to the progress log for the checked facts. |
| D4 | Length | At most about 200 characters on one line, asked for in the prompt. Not enforced, because Python never reads it. A long or multi-line reply has no effect on the run. |
| D5 | Progress log location and format | `progress.jsonl` in the run's runtime folder (beside `failure.json` where the workflow writes one), one JSON object per line, appended under a lock. Each workflow's `main` configures it once (`configure_progress(root)`). It is git-ignored with the rest of the runtime folder, and is evidence, not a record. |
| D6 | What each progress record holds | Generic, from `_run_stabilized_step` and `_run_json_contract_step`: `step_id`, `label`, `agent`, `provider`, `model`, `attempt` (repair number), `started`, `finished`, `seconds`, `outcome` (`VALID`, `CONTRACT_ERROR` with the message, `INCOMPLETE`, `REPLAYED`, `FAILED`), answer size and SHA-256. Workflow-specific counts come from an optional `summarize(value)` a call site passes, computed from the validated answer, for example finding counts by severity or verdict counts. |
| D7 | Run-level summary | Each workflow's `emit_output` gains `progress` (the log's path) and the step count, so `cao workflow result` points to it. Nothing else changes in the results folders. |
| D8 | Order of work | Progress log first. It is deterministic, testable without agents and needs no provider checks. Then the agent's line, verified per provider. Either can ship alone. |
| D9 | Docs | `architecture.md` gains a short "Observing a run" section (CAO step output = the agent's own line; `progress.jsonl` = checked facts; `cao workflow events`). Each workflow guide's "Results" or "When a run stops early" mentions `progress.jsonl`. The security note beside `_wait_for_answer_file` and in `workflows/planning.md` says that the reply is shown only and never parsed. |

## 4. Steps

1. **Progress log (D5-D7).** `configure_progress` and a locked `record_progress` in `runtime.py`. Write the
   generic record in `_run_stabilized_step` (timing, replay, incomplete) and the outcome in `_run_json_contract_step`
   (valid or contract error, per attempt). Configure it in each workflow's `main`, add `summarize` at the call sites
   with useful counts, and add the path to `emit_output`. Unit tests: records per outcome, parallel writes under the
   lock, summarize errors never fail the step (a failing summarize is recorded, not raised).
2. **Agent line (D1-D4).** New wording in `_answer_file_delivery_instructions` with the optional `reply_summary`.
   Pass it at the call sites listed above. Align the `implementer` and `remediator` profiles. Prompt-text tests.
3. **Docs (D9).**
4. **Live verification**, smallest first, with no agent cost where possible:
   - the follow-up's local fixture with Claude Code: the screen shows the new line for each step, and `progress.jsonl`
     matches the evidence; check whether the shown line is ever an earlier message (the early-completion fact above);
   - one minimal step each with Antigravity and Codex (smallest model, minimal prompt): the line is extracted cleanly;
   - one Source review run, to see parallel batches in the log.
5. **Reinstall** all five workflows from `main` (Source review by its upgrade procedure) and check them with "Check
   that CAO matches the repository" in `build-and-install.md`.

## 5. Out of scope

- Making Python's checked facts appear on CAO's step screen. CAO 2.5.5 has no way for a script to do it. Revisit if a
  later CAO adds script-emitted step notes or events.
- Changing how completion is detected. The reply stays irrelevant to completion.
- Keeping the progress log as a durable record in `agentic-sdlc-records/`. It stays a runtime working file.

## 6. Questions for you before building

1. Is the `Written: …` format in D1 right, or would you prefer a fixed `key=value` form that is easier to scan?
2. Should the progress log also go to the run's results folder for workflows that have one, so it survives clearing
   the runtime folder?
3. Can the Antigravity and Codex checks in step 4 use the smallest models, as for earlier provider tests?

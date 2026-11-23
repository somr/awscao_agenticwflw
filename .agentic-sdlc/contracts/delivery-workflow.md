# Workflow Contract — Deliver

## Purpose

Implement an approved Development Plan, verify the implementation, prepare a local pull request, reduce routine review noise through agentic review/remediation, and present a focused review package to the human reviewer for final approval.

## Required inputs

- Jira ticket identifier.
- Repository root.
- Base branch.
- Approved Development Plan.
- Digest of the approved Development Plan.
- Repository baseline commit SHA associated with the approval.
- Human approval evidence/reference matching `../templates/plan-approval-record.json`.

## Preconditions

- The plan status is `APPROVED`.
- The supplied plan digest matches the approved content.
- The repository baseline is compatible with the approved plan.
- Any material drift from the approved baseline is detected before implementation and escalated.

## Required activities

1. Decompose the approved plan into executable implementation work.
2. Implement independent tasks in parallel where safe.
3. Integrate all changes into a coherent candidate implementation.
4. Run developer verification: build, lint/static checks, unit/integration tests as applicable.
5. Write the local pull-request artifacts (title, body and diff). Pushing, opening a remote pull request and merging are outside this workflow.
6. Perform independent read-only PR review against requirements, plan, repository conventions and test evidence; when the project declares rules, standards reviewers check the added code against them in the same round, with a verdict per rule and changed file.
7. Adjudicate and classify findings under `../policies/pr-review.md`.
8. Automatically remediate only eligible Low/Medium findings.
9. Route High, ambiguous or policy-protected findings to a developer.
10. Re-run verification after every remediation batch.
11. Re-review the current PR HEAD after changes.
12. Stop autonomous remediation when convergence limits are reached and escalate remaining findings.
13. Produce the Human Review Brief using `../templates/human-review-brief.md`.
14. Wait for human PR review and final approval.
15. Human review comments are triaged by people under the same policy, preserving explicit requests for developer/human judgment; the workflow does not process them automatically.

## Hybrid implementation execution

The default implementation mode is `hybrid`; `single` retains the original
single-implementer execution path. In hybrid mode, a read-only code supervisor
proposes up to 16 ordered assignments using the repository specialist registry, each
naming the files or folders it will change (`owns`). Python validates worker/skill
selections, unique task IDs, prior dependencies and ownership, groups independent tasks
into waves (tasks with overlapping ownership never share one), and runs at most
`hybrid_max_parallel` workers of a wave at the same time, each in its own Git worktree.
After each wave Python commits every task and merges the commits in task order; a task
whose merge conflicts is rerun once on the merged result, and a failed worker stops the
run without merging its wave. Python then runs an integration pass. Each task and the
integration pass are separate commits.
The application write boundary is the project's configured source roots (`source_roots`
and `write_profiles` in the project's `agentic-sdlc-project.json`; default `app/`), and an invalid
configuration stops delivery before any agent runs. The write boundary, approval checks,
independent review and bounded remediation remain mandatory. Required skills add their configured
verification suites; missing tooling is a verification failure.

## Required outputs

- Local pull-request artifacts (title, body and diff).
- Current PR HEAD SHA.
- Verification/test evidence.
- Structured agent review findings, including project rule findings, suggestions and per-file rule verdicts when the project declares rules.
- Remediation history.
- Outstanding/escalated issues.
- Human Review Brief.
- Final human PR approval state.

## States

`READY -> IMPLEMENTED -> VERIFIED -> PR_CREATED -> AWAITING_HUMAN_REVIEW -> HUMAN_APPROVED`

Additional terminal/exception states:

`BLOCKED | REJECTED`

Independent review and remediation rounds run while the delivery manifest is `PR_CREATED`. A check that fails before any agent runs fails the run without a manifest state.

## Resuming a BLOCKED delivery

`BLOCKED` ends a run, not the delivery. Every `BLOCKED` delivery manifest records its
reason, a resume point (`implementation` or `verification`) and the delivery branch
head. A later run with `resume=true` continues from that point using only the
manifest and the commits on the delivery branch: it refuses unless the plan is
unchanged, every commit the workflow recorded is still in the branch and inside the
source roots, and the saved assignments pass the current registry. Commits a human
added since are listed for the independent reviewer and in the Human Review Brief,
and the review covers the whole diff. If the base branch has changed files the
delivery changed, the run blocks until a human merges it. Finished assignments are
not implemented again; verification, independent review and bounded remediation
always run again.

## Human gate

Only a human reviewer may provide the final PR approval.

Any material code modification after human approval invalidates that approval according to repository branch-protection/review policy and requires review of the resulting PR HEAD.

## QA boundary

This workflow ends at an approved PR and emits the handoff evidence required by the separate QA workflow. It does not perform the downstream agentic QA process.

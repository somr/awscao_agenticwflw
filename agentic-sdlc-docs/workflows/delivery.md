# Delivery workflow (`sdlc_deliver`)

Delivery implements a **human-approved** Development Plan on its own branch, verifies the result with trusted
commands, has an independent agent review the diff, fixes what is safe to fix automatically (at most three
rounds), and stops with a Human Review Brief. It never pushes and never creates a real pull request: the "PR" is
a set of local artifacts, and a human records the final decision.

## At a glance

| | |
|---|---|
| Registered name | `sdlc_deliver` |
| Agents | Code Supervisor (hybrid mode only), Implementer (also the workers and the integrator), PR Reviewer, Standards Reviewer (with [core or project rules](#project-rules)), Remediator |
| Done by Python | Plan checks, branch and commits, verification, review routing, the remediation loop, PR artifacts |
| Requires | A plan approved with `approve_plan.py` (see [Planning](planning.md)) |
| Human gate | Recording the decision on the delivered branch with `record_pr_approval.py` |
| Results | `agentic-sdlc-records/<ticket>/` and the Git branch `sdlc/<ticket>` |
| Write boundary | Implementer and remediator: the configured source roots. Supervisor and reviewers: no source, only the runtime answer area (`.agentic-sdlc/runtime/`). |

## How it works

Shapes and colours show who does each step: see [Reading the diagrams](../architecture.md#reading-the-diagrams).

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    A["Check the plan is approved,<br/>its hash and its baseline"] --> B["Create or resume<br/>branch sdlc/ticket"]
    B --> M{"Implementation mode"}
    M -- hybrid --> SUP(["Code Supervisor assigns tasks"])
    SUP --> WK(["Workers implement in waves;<br/>independent tasks at the same time"])
    WK --> INT(["Integration pass"])
    M -- single --> IMP(["One Implementer"])
    INT --> VER
    IMP --> VER["Verify with the<br/>project's commands"]
    VER --> OK{"Passed?"}
    OK -- "no, first time" --> REP(["One repair turn"])
    REP --> VER
    OK -- "no, after repair" --> BL[("BLOCKED")]
    OK -- yes --> PR["Write the PR artifacts<br/>(local only)"]
    PR --> REV(["Independent PR Reviewer,<br/>standards reviewers beside it"])
    REV --> F{"Auto-fixable findings<br/>and rounds left?"}
    F -- yes --> REM(["Remediator"])
    REM -- "changed nothing" --> ESC["Escalate those findings<br/>to the human"]
    ESC --> BRIEF
    REM -- changed code --> V2["Verify again"]
    V2 -- failed --> BL
    V2 -- passed --> REV
    F -- no --> BRIEF[("Human Review Brief")]
    BRIEF --> H[/"Gate: person decides<br/>record_pr_approval.py"\]
    BL -.-> HF[/"Person fixes by hand, commits,<br/>runs with resume=true"\]
    HF -.-> RES{"Resume point"}
    RES -- implementation --> WK
    RES -- verification --> VER
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class A,B,M,VER,OK,PR,F,ESC,V2,RES py
    class SUP,REV agent
    class WK,INT,IMP,REP,REM agentw
    class BL,BRIEF rec
    class H,HF human
```

1. **Check.** Python re-verifies that the plan is approved, that its hash matches, and that the approved baseline
   commit is still an ancestor of the base branch.
2. **Branch.** Work happens on `sdlc/<ticket>`, created from the current tip of the base branch. A run with
   `resume=true` continues a `BLOCKED` delivery on that branch instead; see
   [Resume a `BLOCKED` run](#resume-a-blocked-run).
3. **Implement.** In hybrid mode a read-only supervisor splits the plan into assignments for registered workers.
   Python groups the assignments that do not depend on each other into waves, runs the tasks of a wave at the same
   time in separate Git worktrees, commits each task and merges the commits in task order; an integration pass then
   reconciles the result. In single mode one implementer does everything. See
   [Specialists and skills](hybrid-delivery.md). Python makes every commit. Every agent that writes code is told which
   [core and project rules](#project-rules) apply to the files it changes.
4. **Verify.** Python runs the project's verification commands. One failure gets one repair turn; a second failure ends the run `BLOCKED`.
5. **PR artifacts.** Title, body and diff are written locally. Nothing is pushed.
6. **Review.** A separate read-only agent reviews the diff and classifies the findings. At the same time, standards
   reviewers check the added code against the [core and project rules](#project-rules), one call per batch of rules
   and files. Python applies the routing policy, so an agent's own classification is never trusted:
   high-impact and protected-category findings always go to a human, and only findings that meet the auto-fix
   conditions are remediated.
7. **Remediate.** The remediator fixes exactly the auto-fixable findings, Python verifies again, and the new head is
   reviewed afresh. This repeats at most three times. If the remediator changes no file under the source roots, no
   code change can resolve those findings (for example, the finding asks for verification evidence that only a
   command could produce). Python then marks them `DEVELOPER_REQUIRED`, adds the remediator's reasons to them, and
   goes straight to the brief. The verified head is unchanged, so it is not reviewed again.
8. **Brief.** Python renders the Human Review Brief from the manifest and the reviews.

## Before you run it

1. **Approve a plan.** Run [Planning](planning.md) until it reports `AWAITING_HUMAN_APPROVAL`, read
   `agentic-sdlc-records/<ticket>/development-plan.md`, then record your decision with `approve_plan.py`.
2. **Install the profiles, then the workflow**, in this order (the default mode needs `sdlc_code_supervisor`; project
   rules need `sdlc_standards_reviewer`):

   ```bash
   for profile in code-supervisor implementer pr-reviewer standards-reviewer remediator; do
     cao profile validate ".agentic-sdlc/cao/profiles/$profile.md"
     cao install ".agentic-sdlc/cao/profiles/$profile.md"
   done
   bash .agentic-sdlc/cao/workflows/install_deliver.sh "$PWD"
   ```

3. **Have the runtime pieces in the repository you run against:** a running `cao-server`, the write-scope hook
   (`.claude/settings.json` and `.claude/hooks/restrict-write-scope.py`), the common registry
   `.agentic-sdlc/cao/specialists.json`, and the project's `agentic-sdlc-project.json`. The hook runs with the `python3` on your `PATH` and uses only the standard library.
4. **Start from a clean tree.** The base branch must exist. In hybrid mode the source roots must have no uncommitted
   changes and the Git index must be empty.
5. **Configure it for your project** in `agentic-sdlc-project.json`: source roots, verification commands and,
   optionally, project rules or a core rule switched off (see [Configuration](#configuration)).

## Inputs

| Input | Required | Meaning |
|---|---|---|
| `ticket_id` | yes | The ticket whose approved plan is implemented. Records live under `agentic-sdlc-records/<ticket_id>/`. |
| `repository_root` | yes | The repository to change. CAO requires an existing directory and refuses system paths such as `/tmp`. |
| `base_branch` | no, default `main` | The delivery branch starts from the current tip of this branch, and the plan's approved baseline must still be its ancestor. |
| `implementation_mode` | no, default `hybrid` | `hybrid`: a supervisor assigns work to registered workers. `single`: one implementer does all the work and verification uses the project's `application` suite. |
| `hybrid_max_parallel` | no, default `4` | Hybrid mode only: at most this many workers of a wave run at the same time (1 to 4). `1` runs every task one after another in the main checkout. |
| `review_max_parallel` | no, default `4` | With [core or project rules](#project-rules): at most this many review calls (the PR reviewer and the standards batches) run at the same time (1 to 4). Recorded in the manifest. |
| `resume` | no, default `false` | `true` continues the `BLOCKED` delivery recorded in `delivery-manifest.json` at its resume point instead of starting again. The implementation mode then comes from the manifest. See [Resume a `BLOCKED` run](#resume-a-blocked-run). |
| `resume_redispatch` | no, default `false` | With `resume=true` at the `implementation` resume point: when the current registry rejects the saved tasks, the supervisor assigns only the remaining work instead of the run being refused. |

## Run

Use a fresh run ID every time. `--wait --json` prints the workflow's final output, which the default follow mode does not.

```bash
cao workflow run sdlc_deliver --wait --json --run-id deliver-PAY-DEMO-001-1 \
  --input ticket_id=PAY-DEMO-001 --input repository_root="$PWD" --input base_branch=main
```

If the branch `sdlc/<ticket_id>` does not exist it is created from the tip of the base branch. If it exists it is
checked out; without `resume=true` the plan is then implemented again on top of it, so move it aside first (see
[Start again](#after-a-blocked-run)). **The working tree is left on the delivery branch**, so return with
`git checkout <base_branch>` before doing other work.

## Results

Under `agentic-sdlc-records/<ticket_id>/`:

```text
├── delivery-manifest.json   state, mode, parallel width, the supervisor's tasks and each task's commit, source roots, verification results (with the end of each failed command's output), review rounds, remediation history, PR head SHA; when BLOCKED also reason, resume point and branch head
├── pr-title.txt, pr-body.md, pr-diff.patch      the local "pull request"
├── pr-review-r<N>.json      each independent review round; with rules also `standards` and `suggestions`
├── human-review-brief.md    what to read before deciding; with rules a "Review rules (core and project)" section
├── pr-approval-record.json  after the human decision
└── approval-history/        earlier decisions on superseded heads
```

Detailed evidence (agent answers, dispatch, the wave schedule, per-task patches, verification logs) stays under
`.agentic-sdlc/runtime/<ticket_id>/<run-id>/`, which Git ignores. The manifest state moves like this:

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
stateDiagram-v2
    [*] --> READY : checks pass
    READY --> IMPLEMENTED : agents implement, Python commits
    READY --> BLOCKED : an implementation step fails
    IMPLEMENTED --> VERIFIED : verification passes
    IMPLEMENTED --> BLOCKED : still failing after the repair turn
    VERIFIED --> PR_CREATED : Python writes the PR artifacts
    PR_CREATED --> AWAITING_HUMAN_REVIEW : agent review and remediation end
    PR_CREATED --> BLOCKED : a review or remediation step fails
    BLOCKED --> READY : person fixes, new run with resume=true
    AWAITING_HUMAN_REVIEW --> HUMAN_APPROVED : person, record_pr_approval.py
    AWAITING_HUMAN_REVIEW --> REJECTED : person, record_pr_approval.py
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    class AWAITING_HUMAN_REVIEW, HUMAN_APPROVED, REJECTED human
```

## When a run stops early

| Outcome | Meaning | What to do |
|---|---|---|
| `BLOCKED`, `hybrid_implementation_failed: ...` | An implementation step broke its contract. Tasks from earlier waves stay committed on the branch; nothing from the failed wave is merged. A task that ran alone leaves its partial edits in the working tree. | See [After a `BLOCKED` run](#after-a-blocked-run). |
| `BLOCKED`, `implementation_failed: ...` | Single mode: the implementation step broke its contract or changed nothing inside the source roots. | See [After a `BLOCKED` run](#after-a-blocked-run). |
| `BLOCKED`, `verification_failed_after_one_repair_attempt` | Verification still failed after one repair turn. | See [After a `BLOCKED` run](#after-a-blocked-run). |
| `BLOCKED`, `repair_changed_nothing` or `repair_failed: ...` | Verification failed and the repair turn changed nothing inside the source roots, or broke its contract. A fix outside the roots (for example a build file) is one cause. | See [After a `BLOCKED` run](#after-a-blocked-run). |
| `BLOCKED`, `verification_failed_after_remediation` | A remediation round broke verification. | See [After a `BLOCKED` run](#after-a-blocked-run). |
| `BLOCKED`, `base_drift_overlap: <paths>` | Only on a resume: the base branch gained commits that change files this delivery also changed. | Merge the base branch into `sdlc/<ticket>` by hand, then resume again. See [Resume a `BLOCKED` run](#resume-a-blocked-run). |
| `BLOCKED`, `review_failed: ...` | The reviewer or the remediator broke its contract. Remediation commits made before stay on the branch. | See [After a `BLOCKED` run](#after-a-blocked-run). |
| Run state `failed` | A check stopped the run before any agent: the plan is not approved or changed after review, the baseline is no longer an ancestor, the source-root configuration or the project rules are invalid, or the source roots are dirty. | `cao workflow result <run-id> --json` carries the traceback in its `warnings` field. |
| `AWAITING_HUMAN_REVIEW` with `has_developer_required_findings` | The review found items only a human may decide, such as high-impact or protected categories. | Read the brief. See [Human decisions](#human-decisions). |
| `AWAITING_HUMAN_REVIEW` with `escalated_findings` | The reviewer marked these findings auto-fixable, but the remediator changed nothing for them. The brief shows each one with the remediator's reason. | Read the brief; each escalated finding is a developer finding. See [Human decisions](#human-decisions). |
| `convergence_limit_reached` | Automatic remediation used all three rounds and auto-fixable findings remain. | Read the brief; treat the remaining findings as developer findings. See [Human decisions](#human-decisions). |

### After a `BLOCKED` run

No command moves a delivery out of `BLOCKED`, and `record_pr_approval.py` refuses it. You leave `BLOCKED` by fixing
the cause and then either resuming (step 3a, which keeps the finished work), starting again (3b) or changing the plan
(3c). Every `BLOCKED` manifest records `reason`, `resume_point` and the branch head, so resuming needs nothing else
from the failed run.

**1. Find the cause.** Read `reason` in `delivery-manifest.json` (also in the run output) and the evidence behind
it. The manifest keeps the end of each failed verification command's output, which survives when the runtime
evidence below is gone (for example after a container run):

```bash
cao workflow result <run-id> --json
ls .agentic-sdlc/runtime/<ticket>/<run-id>/implementation/agent-output/   # agents' answers
ls .agentic-sdlc/runtime/<ticket>/<run-id>/verification/                  # verification logs
```

**2. Fix it where it belongs.**

| `reason` | Usual cause | Fix |
|---|---|---|
| `hybrid_implementation_failed: ...` | An agent broke its contract, for example invalid output or a write outside the source roots, or a worktree's write boundary differed from the main checkout's (commit or discard local edits to `.claude/`, the registry or `agentic-sdlc-project.json`). A task that ran alone leaves its partial edits uncommitted in the working tree; a parallel task's edits stay only in `<task>.patch` in the evidence. | Discard the partial edits (see 3a), then resume: finished tasks are kept. If the same step fails again, check the plan and the registry. |
| `verification_failed_after_one_repair_attempt` | The code still fails the verification commands after one repair turn. | Code or build file wrong: fix it by hand on `sdlc/<ticket>`, commit, resume. Commands wrong (missing toolchain, bad command): fix `agentic-sdlc-project.json`, commit, resume. Plan wrong: plan again (3c). |
| `repair_changed_nothing`, `repair_failed: ...` | The failure needs a change the repair turn could not make, often in a build file outside the source roots. | Read the failed commands' `output_tail` in the manifest, fix by hand on `sdlc/<ticket>`, commit, resume. |
| `verification_failed_after_remediation` | A remediation round broke verification. | Read the review finding it was fixing; fix by hand and resume, or just resume. |
| `implementation_failed: ...`, `review_failed: ...` | An agent broke its contract. | Usually none: resume. |
| `base_drift_overlap: <paths>` | The base branch changed files this delivery changed. | Merge the base branch into `sdlc/<ticket>` (not rebase), commit the merge, resume. |

**3a. Resume.** From the repository root, on `sdlc/<ticket>` with every change committed:

```bash
# Only after hybrid_implementation_failed: drop a task's partial, uncommitted edits.
ROOTS=$(python3 -c 'import json,os; r=json.load(open("agentic-sdlc-project.json")).get("source_roots",["app"]); print(" ".join(x for x in r if os.path.exists(x)))')
git restore --staged --worktree -- $ROOTS && git clean -fd -- $ROOTS
cao workflow run sdlc_deliver --wait --json --run-id <new-run-id> \
  --input ticket_id=<ticket> --input repository_root="$PWD" --input base_branch=main --input resume=true
```

See [Resume a `BLOCKED` run](#resume-a-blocked-run) for what it checks and does.

**3b. Start again with the same approved plan.** This implements the whole plan from scratch:

```bash
git restore --staged --worktree -- $ROOTS           # only after hybrid_implementation_failed: drop partial edits
git clean -fd -- $ROOTS                             #   and the new files they created
git checkout main                                   # Delivery leaves you on sdlc/<ticket>
git branch -m sdlc/<ticket> archive/sdlc-<ticket>-<run-id>
cd agentic-sdlc-records/<ticket> && rm -f delivery-manifest.json human-review-brief.md pr-* && cd -
cao workflow run sdlc_deliver --wait --json --run-id <new-run-id> \
  --input ticket_id=<ticket> --input repository_root="$PWD" --input base_branch=main
```

- `ROOTS` (from 3a) holds your configured source roots; Git refuses a path that does not exist, so roots not created
  yet are skipped. Hybrid mode needs the roots clean and the Git index empty.
- Python removes its worktrees and `sdlc-work/<run-id>/*` branches even when a run fails. Only a killed workflow
  process leaves them behind; then run `git worktree prune` and delete those branches with `git branch -D`.
- Renaming the branch, rather than deleting it, keeps the failed attempt for comparison. Without `resume=true`, a run
  on an existing `sdlc/<ticket>` implements the plan again on top of what the branch holds.
- The new run overwrites most PR artifacts, but a stale `pr-review-r<N>.json` or `human-review-brief.md` from the
  failed run would survive if you did not remove them. The plan files (`development-plan.md`, `plan-review.json`,
  `execution-manifest.json`, `plan-approval-record.json`) stay.

**3c. Change the plan instead.** Planning refuses to overwrite an approved plan, so move the ticket's records aside
first. Committed records stay in Git history. A changed plan cannot be resumed.

```bash
git checkout main
git rm -r -q agentic-sdlc-records/<ticket>     # the committed plan records
rm -rf agentic-sdlc-records/<ticket>           # the failed run's untracked delivery records
git commit -m "Supersede the <ticket> plan"
```

Then run [Planning](planning.md#run), approve the new plan with `approve_plan.py`, commit the new records, and continue
with step 3b from the branch rename.

**4. Check the new outcome.** `AWAITING_HUMAN_REVIEW` continues in [Human decisions](#human-decisions); `BLOCKED`
again means back to step 1. A failure that keeps coming back needs a change to the plan or the registry, not another
attempt.

### Resume a `BLOCKED` run

A run with `resume=true` continues from the `BLOCKED` manifest and the commits on `sdlc/<ticket>`; it reads nothing
from the failed run's `.agentic-sdlc/runtime/`, so it also works when that folder was lost (for example in a
container that mounts only `.git`, `agentic-sdlc-records/` and the sources).

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    HS[/"Person starts a run<br/>with resume=true"\] --> M
    M[("Read the BLOCKED manifest<br/>(before anything is written)")] --> C{"Plan hash, branch,<br/>commits, roots, tasks OK?"}
    C -- no --> X["Refused: run failed,<br/>manifest unchanged"]
    C -- yes --> D{"Base branch changed<br/>the same files?"}
    D -- yes --> B[("BLOCKED base_drift_overlap")]
    D -- no --> P{"resume_point"}
    P -- implementation --> I(["Saved tasks: skip finished ones,<br/>run the rest, integrate"])
    P -- verification --> V["Verify"]
    I --> V
    V --> R["Repair, PR, review,<br/>remediation as usual"]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class C,X,D,P,V,R py
    class I agentw
    class M,B rec
    class HS human
```

**It refuses**, before writing anything, so the `BLOCKED` manifest stays for the next attempt, when:

- the manifest is missing, not `BLOCKED`, written before resume existed (`schema_version` other than `1.1`), for another
  ticket, or for a plan whose hash has changed since;
- `sdlc/<ticket>` does not exist, has uncommitted changes to tracked files, or no longer contains a commit the manifest
  records (the recorded branch head and every commit Delivery made). Add commits on top, a merge included; never rebase
  or reset;
- a commit Delivery made touches a path outside the current source roots;
- in hybrid mode, the saved supervisor tasks fail the current registry's rules (for example a worker was renamed),
  unless `resume_redispatch=true` lets the supervisor assign the remaining work at the `implementation` resume point.

**It continues** at the manifest's `resume_point`:

| `resume_point` | After | What runs |
|---|---|---|
| `implementation` | `hybrid_implementation_failed`, `implementation_failed` | Hybrid: the saved tasks without the supervisor; tasks whose commit is recorded are skipped and their results go to dependent tasks; the remaining waves and the integration pass run. A parallel wave that failed merged nothing, so all of its tasks run again. Without saved tasks (the supervisor failed) and in single mode, implementation starts again. |
| `verification` | every other reason | No implementation: verification (with one repair turn), PR artifacts, review and remediation, using the recorded implementation summary and commits. |

**Commits added by hand** after the recorded branch head are accepted anywhere, also outside the source roots (for
example a build file). Python lists each with its paths in the manifest (`hand_commits`), the PR body, the reviewer's
prompt and the brief's residual risks; the review covers the whole diff, so a hand change is reviewed like any other.

**Base branch drift.** Python records how many commits the base branch is ahead of `sdlc/<ticket>` and which files
both changed (`base_drift`). No shared files: the run continues and the PR body says the merged result was not
verified. Shared files: the run ends `BLOCKED` with `base_drift_overlap`; merge the base branch into `sdlc/<ticket>` by
hand and resume again.

**Budgets and records.** The repair turn and the three remediation rounds start again on each resume; `totals` in the
manifest counts runs, repair turns and remediation rounds across the whole chain. Review records continue the earlier
numbering (`pr-review-r<N>.json`). The new manifest names the run it continued in `resumed_from`, together with that
run's bundle identity (`bundle`: hashes of the installed workflow library's manifest, `null` when run from the
repository, and of the merged registry and project settings). A resume uses the current
[agent settings](../reference/agent-settings.md); when they differ from the earlier run's, the manifest records
`agent_settings_changed` and `previous_agent_settings`, and the review prompt, PR body and brief say so.

A plan that names files outside the configured source roots cannot be implemented. The agents are told to report
those tasks as deviations instead of writing them, and the hook denies the write anyway.

## Human decisions

When a run ends `AWAITING_HUMAN_REVIEW`, the automated part is finished and the delivery waits for you. The branch
`sdlc/<ticket>` is checked out and holds the reviewed code; the records under `agentic-sdlc-records/<ticket>/` are
not committed yet.

**1. Read the brief.** `agentic-sdlc-records/<ticket>/human-review-brief.md` lists the verification results, what
was remediated automatically, and every finding that needs you under "Human attention required". The run output
tells you which kind you have:

| Output field | Meaning |
|---|---|
| `has_developer_required_findings: false` | Nothing is left for a human to decide; review the change as you would any PR. |
| `has_developer_required_findings: true` | Findings only a human may decide, such as high-impact or protected categories. |
| `escalated_findings` | Findings the reviewer marked auto-fixable, but the remediator changed no source file for them, for example because they need a command to be run. Each shows the remediator's reason. |
| `convergence_limit_reached: true` | Three remediation rounds ran and auto-fixable findings remain. Read them as developer findings. |

**2. Review the change itself**, not only the brief:

```bash
git diff main...sdlc/<ticket>
git log --oneline main..sdlc/<ticket>
```

Run the verification commands again if you want your own evidence; they are listed in `delivery-manifest.json`
under `verification`.

**3. Decide each finding.** Accept it as it stands, plan a follow-up change, or reject the delivery. Do not commit a
fix to `sdlc/<ticket>` before recording the decision: the workflow cannot review a hand-made change, and
`record_pr_approval.py` refuses once the branch head has moved.

**4. Record the decision** on the reviewed head:

```bash
python3 .agentic-sdlc/scripts/record_pr_approval.py --repository-root "$PWD" --ticket-id <ticket> \
  --decision APPROVED --approved-by "<your name>" --reference "<PR link, or how each finding was settled>"
```

Use `--decision REJECTED` to reject. The script checks that the state is `AWAITING_HUMAN_REVIEW` and that the
branch is still at the reviewed head, writes `pr-approval-record.json`, and sets the state to `HUMAN_APPROVED` or
`REJECTED`. A decision on an exact head is immutable; an earlier decision on a different head is archived under
`approval-history/`.

**5. Finish outside the workflow.**

- **Approved:** keep the records with the code. Commit them on the base branch, then merge the delivery branch, or
  push it and open a real pull request:

  ```bash
  git checkout main
  git add agentic-sdlc-records/<ticket>
  git commit -m "Record the <ticket> delivery and its approval"
  git merge --no-ff sdlc/<ticket>
  ```

  Make the follow-up fixes you accepted in step 3 as new work.
- **Rejected:** commit the records on the base branch first if you want to keep the rejection, because the retry
  steps remove them. Then decide why, as for a `BLOCKED` run: a plan problem means planning again (step 3c of
  [After a `BLOCKED` run](#after-a-blocked-run)), a code problem means a new Delivery run on a fresh branch (step 3b).

## Configuration

Delivery reads two trusted files, the project's rule files when it has any, the core rules from the installed
workflow library, and four run inputs (`base_branch`,
`implementation_mode`, `hybrid_max_parallel` and `review_max_parallel`). The common registry belongs to `.agentic-sdlc/`, which every project can share unchanged.
The project file holds everything that differs between projects.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart LR
    MT[/"Maintainer edits<br/>both files"\] -.-> PF
    MT -.-> R
    PF[("agentic-sdlc-project.json<br/>roots, write profiles, verification, rules")] --> M["Effective configuration"]
    R[(".agentic-sdlc/cao/specialists.json<br/>workers and skills")] --> M
    M --> P["Delivery preflight<br/>validates before any agent"]
    M --> H["Write-scope hook<br/>checks every write"]
    M --> S(["Code Supervisor<br/>sees workers and available skills"])
    M --> V["Verification<br/>runs the suites"]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class M,P,H,V py
    class S agent
    class PF,R rec
    class MT human
```

| What | Where | Default |
|---|---|---|
| Where generated source is written, committed and diffed | `source_roots` in `agentic-sdlc-project.json` | `["app"]` |
| Which profiles may write there | `write_profiles` in `agentic-sdlc-project.json` | implementer and remediator, all roots |
| Commands that verify a change | `verification` in `agentic-sdlc-project.json` | none; required |
| Workers, skills and the suites they need | `workers`, `skills` in `.agentic-sdlc/cao/specialists.json` | one `developer` worker |
| Implementation mode | input `implementation_mode` | `hybrid` |
| Project rules the reviewers check | `review_knowledge` in `agentic-sdlc-project.json` | none |
| Core rules switched off | `core_rules` in `agentic-sdlc-project.json` | none (every core rule applies) |
| Provider and model of each agent profile | `agent_settings` in `agentic-sdlc-project.json` | `claude_code`, the provider's default model |
| Workers running at the same time | input `hybrid_max_parallel` | `4` |
| Review calls running at the same time | input `review_max_parallel` | `4` |
| Base branch | input `base_branch` | `main` |

Both files are read from the repository when a run starts, so edits take effect on the next run. Agents can edit
neither. An invalid file stops Delivery before any agent runs, and the hook grants nothing while it is invalid; it
never falls back to `app/`. A per-project key set in both files is invalid, so a stale value in the common registry
can never apply. Without a project file, Delivery and the hook read `source_roots`, `write_profiles` and
`verification` from the registry, and without either the defaults apply.

### Registry reference

The project file, `agentic-sdlc-project.json` at the repository root:

```json
{
  "version": 1,
  "source_roots": ["app"],
  "write_profiles": {"sdlc_implementer": null, "sdlc_remediator": null},
  "verification": {
    "application": [["python3", "-m", "compileall", "-q", "app"],
                    ["python3", "-m", "unittest", "discover", "-t", "app", "-s", "app/tests", "-v"]],
    "angularjs": [["npm", "--prefix", "app/ui", "run", "verify"]]
  }
}
```

The common registry, `.agentic-sdlc/cao/specialists.json`:

```json
{
  "version": 1,
  "workers": {
    "developer": {
      "profile": "sdlc_implementer",
      "description": "When the supervisor should choose this worker.",
      "skills": ["sdlc-angularjs-ui"],
      "verification": ["application"]
    }
  },
  "skills": {
    "sdlc-angularjs-ui": {
      "path": "skills/sdlc-angularjs-ui/SKILL.md",
      "description": "When the supervisor should require this skill.",
      "verification": ["angularjs"]
    }
  }
}
```

| Key | File | Required | Rules |
|---|---|---|---|
| `version` | both | yes | Must be `1`. The project file accepts no other keys than the five below. |
| `source_roots` | project | no, default `["app"]` | See [Source roots](#source-roots). |
| `write_profiles` | project | no, default implementer and remediator | Which agent profiles may write under the roots. |
| `review_knowledge` | project | no | The rule files the reviewers check and their batch limits. See [Project rules](../reference/project-rules.md#enabling-the-rules). |
| `core_rules` | project | no | Core rules switched off, each with a reason. See [Switching a core rule off](../reference/project-rules.md#switching-a-core-rule-off). |
| `agent_settings` | project | no | Provider and model per agent profile. See [Provider and model per agent profile](../reference/agent-settings.md). |
| `verification` | project | yes, not empty | Suite name to a non-empty list of commands. A command is a non-empty list of non-empty strings: the program and its arguments, with no shell. |
| `workers` | registry | yes, not empty | Each worker needs `profile` (an agent profile listed in `write_profiles`), `description` (the supervisor uses it to route work), `skills` (registered skill names; may be empty) and `verification` (a non-empty list of suite names the project defines). |
| `skills` | registry | no | Each skill needs `path` (a file below `.agentic-sdlc/cao`, normally `skills/<name>/SKILL.md`), `description`, and `verification` (a non-empty list of suite names that run whenever the skill is selected). |

A skill is available only when the project defines all of its suites. Otherwise the supervisor never sees it, it is
removed from every worker's skill list, and the run's `registry.json` evidence lists it under `unavailable_skills`. A
project that does not use AngularJS therefore defines no `angularjs` suite. A worker whose suites the project does not
define is an error.

Each verification pass runs every selected command once from the repository root, with a 300-second timeout,
removing duplicates across suites. A missing executable or a timeout is a failure. In hybrid mode the commands are
the union of the selected workers' and skills' suites; in single mode they are the `application` suite. Changes to
profiles or workflow code, unlike edits to these two files and the skills, need a reinstall.

### Source roots

Generated source is written, committed, verified and diffed under the **source roots**. To point the workflows at
a multi-module project, write its `agentic-sdlc-project.json`:

```json
{
  "version": 1,
  "source_roots": ["billing/src", "billing/test", "shared/lib"],
  "write_profiles": {"sdlc_implementer": null, "sdlc_remediator": null},
  "verification": {"application": [["mvn", "-q", "-pl", "billing", "verify"]]}
}
```

- **`source_roots`**: 1 to 16 relative directories. A root that does not exist yet is fine, because a worker may
  create a new module. Not allowed: absolute paths, `..`, `.`, trailing or doubled slashes, glob characters, `:`,
  and the SDLC's own folders and files (`.git`, `.claude`, `.agentic-sdlc`, `agentic-sdlc-records`,
  `agentic-sdlc-docs`, `agentic-sdlc-local-inputs`, `agentic-sdlc-pr-review-kb`, `agentic-sdlc-project.json`). A root that is a symlink leaving
  the repository, or pointing into one of those, is refused.
- **`write_profiles`**: `null` gives a profile every source root; a list limits it to those directories, each equal
  to or inside a source root, for example `"sdlc_java_persistence": ["billing/src"]`. The supervisor, the PR reviewer
  and the planning and source-review profiles can never be listed.
- **`verification`** is not derived from the roots. Point it at your project's own build and test commands.

The delivery manifest records the roots each run used. A plan that names files outside the roots cannot be
implemented, so check the plan's task list against the roots before delivering.

### Project rules

The [core rules](../reference/project-rules.md#core-rules) and, with `review_knowledge` in the project file, the
project's own coding standards take part in every review round. The rule files, their format, the settings, the
batching and how to switch a core rule off are described in
[Project rules for the reviewers](../reference/project-rules.md); this section covers what Delivery does with them.

- **Authors.** The implementer (both modes, also its repair turn), the code supervisor, every worker for the files
  it owns, the integration pass and the remediator get an index of the rules that can apply to what they write. The
  remediator also gets every rule its findings cite. The full texts are staged under
  `.agentic-sdlc/runtime/<ticket>/<run-id>/knowledge/authors/rules/`.
- **Review rounds.** Each round selects the rules whose patterns match a file the diff adds lines to and runs the
  standards batches beside the PR reviewer, at most `review_max_parallel` calls at a time. Finding ids are
  `STD-r<round>-b<batch>:<id>`. From the second round, a rule is reviewed again only when one of its files changed
  since the previous round; the others keep their verdicts, findings and suggestions, marked `carried_from_round`.
- **Routing.** Rule findings go through the same routing as the PR reviewer's. In addition, a `NICE-TO-HAVE` finding
  (unless rated `HIGH`) and a finding outside the lines the diff adds become **suggestions**: listed in the brief,
  never remediated, never blocking. A rule finding in a file the PR reviewer flags with a protected category in the
  same round becomes `DEVELOPER_REQUIRED`.
- **Records.** Each `pr-review-r<N>.json` has `standards` (applicable, skipped, reviewed and carried rules, the
  batches with their rules and files, `verdicts` per rule, `file_verdicts` per rule and file, `not_assessed` as
  "RULE in file", and the reviewers' coverage notes) and `suggestions`. The manifest records the project rule files
  with their SHA-256, `core` (the library id, the core rule files with their SHA-256 and the disabled core rules with
  their reasons), the settings and every round. The brief's "Review rules (core and project)" section gives the
  verdict counts, every rule and file that was not assessed, and the suggestions.
- **Not assessed.** A rule and file without a verdict after the repair turn does not stop the run: it is listed in
  the brief under "Not assessed (check these yourself)".

## Safety boundaries

- The write-scope hook confines every agent, and the roots come from the trusted project file; see
  [Agent answers and write scope](../reference/write-scope-hook.md). The supervisor and the reviewer can never write source.
- A parallel worker runs in its own worktree, and the hook resolves its roots there, so it cannot write the main
  checkout or another worker's copy. Python checks that each worktree's hook, settings, registry and project file equal the main
  checkout's before any worker starts.
- Verification commands are trusted configuration that Python runs without a shell. Treat a change to them as an
  executable-code change.
- The implementer never runs tests, builds or Git; Python does, so the evidence is not an agent's claim.
- The review is independent and read-only, and its routing is recomputed by Python.
- Project rules come from the checkout Delivery runs from, core rules from the installed library; no agent may write
  `agentic-sdlc-pr-review-kb/` or `.agentic-sdlc/`.
- Remediation is bounded to three rounds and always followed by verification and a fresh review.
- Approval is a human act, bound to the plan's SHA-256 and to the exact reviewed head commit.
- A resume trusts only the delivery manifest, which agents cannot write, and Git: every recorded commit must still be
  in the branch, and commits added since are listed and reviewed. It never reads the runtime folder agents can write.

## Tests

`tests/test_deliver.py`, `tests/test_review_knowledge.py`, `tests/test_hybrid.py`, `tests/test_worktrees.py`, `tests/test_source_config.py`, `tests/test_restrict_write_scope.py`,
`tests/test_record_pr_approval.py` and the end-to-end flows in `tests/test_workflow_integration.py` and
`tests/test_delivery_resume.py` (what each `BLOCKED` exit records, and every resume path). See
[build and install](../build-and-install.md#tests) for how to run them.

## See also

[Specialists and skills](hybrid-delivery.md) · [Planning](planning.md) · [Agent profiles](../reference/agent-profiles.md) ·
[Project rules](../reference/project-rules.md) ·
[Delivery contract](../../.agentic-sdlc/contracts/delivery-workflow.md) ·
[PR review policy](../../.agentic-sdlc/policies/pr-review.md)

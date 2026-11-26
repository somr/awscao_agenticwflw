# Agentic SDLC architecture on AWS Labs CAO

This guide describes the implemented learning prototype as of **2026-11-19**. Workflow code and runtime contracts live in [`.agentic-sdlc/`](../.agentic-sdlc/); this directory holds project documentation. Start with the [root README](../README.md) for installation and commands.

## Reading the diagrams

Every diagram in these guides uses the same shapes and colours, so you can tell at a glance who does each step: a
person, an AI agent, or deterministic Python.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart LR
    WF[["Workflow<br/>a whole CAO run"]] --> PY["Python step<br/>deterministic"]
    PY --> DEC{"Decision<br/>Python or person"}
    DEC --> AG(["Agent step<br/>LLM, read-only"])
    DEC --> AW(["Agent step<br/>writes source"])
    AW --> REC[("Record or artifact")]
    REC -.->|optional or later| HU[/"Person<br/>action or Gate:"\]
    HU -.-> EXT{{"External system<br/>GitHub, Jira, CAO"}}
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class WF wf
    class PY,DEC py
    class AG agent
    class AW agentw
    class REC rec
    class HU human
    class EXT ext
```

| Shape and colour | Who | Examples |
|---|---|---|
| Blue box with double sides | A workflow: one whole CAO run, always started by a person | `sdlc_deliver`, `source_review` |
| Grey box | A Python step inside a workflow: deterministic, no model involved | checks, Git, verification, routing, rendering |
| Diamond | A decision: grey when Python decides, orange when a person decides | routing gate, "what blocked it?" |
| Purple rounded box | An agent step: an LLM in a CAO terminal, running one profile. Read-only: it writes only its answer | planners, reviewers, supervisor, validator |
| Purple rounded box, thick border | An agent step that also writes source, inside the configured source roots | implementer, workers, integration, repair, remediator |
| Orange slanted box | A person's action. **Gate:** marks a mandatory human decision; nothing goes further without it | approving the plan, editing and publishing a draft |
| Green cylinder | A record or artifact that a step writes or reads | plan, reviews, brief, draft, queues |
| Teal hexagon | An external system or infrastructure | GitHub, Jira and Confluence, CAO |

A solid arrow happens automatically inside a run. A dashed arrow is optional or happens later, started by a person.
In sequence diagrams, coloured boxes group the participants the same way (grey Python, purple agents, teal
infrastructure, green files). In state diagrams, each transition says what causes it, and orange states wait for or
record a person's decision.

The labels name the person's role where it matters: *person* is whoever runs and decides at that step (the plan
approver or the PR reviewer), *developer* is the pull request's author, *operator* installs workflows and profiles,
and *maintainer* changes the project's configuration and registry.

## System overview

Python owns workflow order, validation, persistence, Git operations and verification. CAO runs the agent steps through the `claude_code` provider. Agents produce analysis, plans, code or findings; Python checks their outputs and chooses the next stage. Humans record approval separately.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    REQ{{"Jira ticket and Confluence pages<br/>or local fixture"}} --> PLAN[["Planning<br/>sdlc_dev_plan"]]
    PLAN -->|Passing review| DP[("Reviewed Development Plan")]
    PLAN -->|Needs clarification| CAND[("Non-approvable candidate")]
    CAND -.-> GUIDE[/"Person writes guidance<br/>and starts a new run"\]
    GUIDE -.-> PLAN
    DP --> PA[/"Gate: person approves the plan<br/>approve_plan.py"\]
    PA -->|APPROVED| DEL[["Delivery<br/>sdlc_deliver"]]
    DEL --> BRIEF[("Local branch, PR artifacts<br/>and Human Review Brief")]
    BRIEF --> DA[/"Gate: person records the delivery decision<br/>record_pr_approval.py"\]

    PR{{"GitHub PR<br/>or committed local fixture"}} --> SR[["Source review<br/>source_review"]]
    SR --> FB[("Findings, queues<br/>and editable draft")]
    FB -.-> PUB[/"Person edits the draft and publishes<br/>publish_source_review.py"\]
    PUB -.-> GH{{"GitHub PR conversation"}}
    FB -.-> SEL[/"Person starts remediation<br/>with selected eligible findings"\]
    SEL -.-> FIX[["Source remediation<br/>source_remediate"]]
    FIX --> FIXBRIEF[("Verified local fixes<br/>and Human Review Brief")]
    FIXBRIEF -.-> DONE[/"Person pushes and posts done replies<br/>publish_source_remediation.py"\]
    DONE -.-> GH
    DEV[/"Developer replies<br/>and pushes changes"\] -.-> GH
    GH -.->|Person starts a follow-up| FU[["Follow-up<br/>source_followup"]]
    FU --> FUD[("Verdict per comment, new findings<br/>and an editable draft")]
    FUD -.-> FPUB[/"Person edits the draft and publishes<br/>publish_source_followup.py"\]
    FPUB -.-> GH
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class PLAN,DEL,SR,FIX,FU wf
    class DP,CAND,BRIEF,FB,FIXBRIEF,FUD rec
    class GUIDE,PA,DA,PUB,SEL,DONE,DEV,FPUB human
    class REQ,PR,GH ext
```

Planning and Delivery share ticket-level records. Source review is independent: it needs no approved plan or delivery manifest. Its `AUTO_FIX` queue can be consumed by an explicitly invoked Source remediation run; Source review itself does not trigger edits. Delivery creates local PR artifacts and does not push, open a remote PR or merge. Source remediation also runs locally, with a separate optional push-and-notify command.

## Execution components

The maintained modules are under [`.agentic-sdlc/cao/sdlc_workflows/`](../.agentic-sdlc/cao/sdlc_workflows/):

| Component | Responsibility |
|---|---|
| `planning.py`, `delivery.py`, `source_review.py`, `source_remediation.py`, `source_followup.py` | Workflow inputs, domain contracts, routing and orchestration |
| `source_snapshot.py` | Pinned PR snapshots and the isolated agent workspace (Source review and the follow-up) |
| `review_threads.py`, `followup_draft.py` | The follow-up's allow-listed GitHub reads, thread selection and joining to findings; its editable draft |
| `hybrid.py` | Specialist registry, supervisor assignments, wave schedule, parallel workers, skill injection and verification-suite selection |
| `worktrees.py` | Per-task Git worktrees, trusted-file check, per-task commits and ordered cherry-picks |
| `resume.py` | Delivery resume: reads a `BLOCKED` manifest and checks the delivery branch, hand commits and base-branch drift |
| `runtime.py` | CAO steps, answer-file delivery, completion checks, bounded JSON repair and terminal cleanup |
| `verification.py`, `remediation.py` | Trusted verification runner and the remediator's output contract, shared by Delivery and Source remediation |
| `source_review_contracts.py`, `review_comments.py`, `source_remediation_support.py` | Source-review finding contracts and routing; comment identity, markers and placement beside the code (Source review and the follow-up); remediation helpers shared with the publishers |
| `review_knowledge.py`, `delivery_standards.py`, `core_rules/` | [Core and project rules](reference/project-rules.md): loading, the core rules and their opt-out, selection, batches and per-file verdicts; Delivery's standards review rounds |
| `artifacts.py`, `validation.py`, `errors.py` | Evidence files, digests, validation helpers and error types |
| `source_config.py` | Project-file loading and source-root and write-profile validation for Planning, Delivery and Source remediation; the hook carries a standalone copy checked by parity tests |
| `agent_settings.py` | The project's provider and model per agent profile, validated and resolved once per run; the runtime applies them to every agent call ([agent settings](reference/agent-settings.md)) |

The common agent-step protocol is shown below. Each workflow supplies its profile, prompt and output contract; it retains its own domain policy. In particular, Delivery and Source Review use different finding-routing rules.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
sequenceDiagram
    box rgb(229, 231, 235) Python workflow, deterministic
        participant W as Workflow module
        participant R as Shared runtime
    end
    box rgb(204, 251, 241) Infrastructure
        participant C as CAO server
    end
    box rgb(237, 233, 254) Agents, LLM
        participant A as Claude Code agent
    end
    box rgb(220, 252, 231) Files
        participant F as Runtime evidence files
    end
    rect rgb(255, 255, 255)
        W->>R: Profile, prompt, step ID and output contract
        R->>C: Start step with answer-file instructions
        C->>A: Launch configured profile
        A->>F: Write requested answer through write hook
        R->>C: Check terminal status
        R->>F: Wait for stable answer file
        R->>C: Clean up this step's terminal
        R->>R: Parse and validate structured output
        opt Completed answer violates JSON contract
            R->>C: One repair step with a new answer path
            Note over R,F: Same answer-delivery and cleanup protocol
        end
        R-->>W: Validated output or execution/contract error
        W->>F: Persist evidence and routing result
    end
```

The answer file is the response channel; terminal text is not treated as the final structured answer. An incomplete execution is distinguished from a completed but malformed JSON response. Agents do not launch other agents, run verification or manage Git; the Python workflow does that work.

## Implemented workflows

### Planning: requirements to a reviewed plan

The retrieval adapter copies local fixtures by default. The optional `jira_confluence_live` adapter fetches remote sources through Python; it has been tested against a fake HTTP server, not a real Atlassian tenant.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    JC{{"Jira and Confluence<br/>or local fixture"}} --> SRC["Retrieve ticket and Confluence sources"]
    SRC --> N(["Context Normalizer"])
    N --> V{"Context valid<br/>and ready?"}
    V -->|Yes| A(["Planning Analyst"])
    A --> P(["Plan Author"])
    P --> R(["Independent Plan Reviewer"])
    R --> G{"Review outcome"}
    G -->|PASS| PUB[("Reviewed plan<br/>AWAITING_HUMAN_APPROVAL")]
    G -->|Revise within budget| P
    G -->|Re-normalize within budget| N
    V -->|Not ready| C[("Candidate and blockers<br/>AWAITING_HUMAN_CLARIFICATION")]
    G -->|Human decision or exhausted budget| C
    H[/"Optional: person writes<br/>developer guidance"\] -.-> A
    H -.-> P
    H -.-> R
    PUB --> AP[/"Gate: person approves or rejects<br/>approve_plan.py"\]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class SRC,V,G py
    class N,A,P,R agent
    class PUB,C rec
    class H,AP human
    class JC ext
```

Only a `PASS` review publishes a plan for approval. Later reviews must account for earlier blocking findings. Developer guidance reaches the analyst, author and reviewer; it does not rewrite the normalized source requirements.

Non-converged candidates preserve the plan, context, analysis, reviews and digests available at the stop point. An eligible `resume_from` starts a **new run** from that evidence, with a fresh review budget. It checks the baseline, retrieved sources and candidate integrity; context-readiness stops require a cold run. See the [Planning guide](workflows/planning.md) for guidance authority and warm-start conditions.

### Delivery: approved plan to a reviewed branch

Delivery checks the plan approval and configured source roots, then creates `sdlc/<ticket>` or, with `resume=true`, continues a `BLOCKED` delivery on it. A new branch starts at the current base-branch tip; the approved baseline must be an ancestor of that tip. The default hybrid mode uses a supervisor and registered workers. `implementation_mode=single` uses one implementer.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    P[("Approved plan and registry")] --> CHECK["Preflight<br/>and branch selection"]
    CHECK --> MODE{"Implementation mode"}
    MODE -->|Hybrid: default| SUP(["Code Supervisor<br/>proposes assignments"])
    SUP --> GRAPH["Validate the task graph"]
    GRAPH --> WORK(["Workers in waves, independent tasks<br/>in parallel worktrees"])
    WORK --> MERGE["Commit each task and merge<br/>the commits in task order"]
    MERGE --> INT(["Implementer integrates<br/>the assignments"])
    MODE -->|Single| IMP(["One Implementer"])
    INT --> COMMIT["Commit and verify"]
    IMP --> COMMIT
    COMMIT -->|Pass| ART["Write local PR artifacts"]
    ART --> REVIEW(["Independent PR Reviewer and<br/>standards reviewers (core and project rules)"])
    COMMIT -->|First verification failure| REPAIR(["One implementation repair turn"])
    REPAIR --> COMMIT
    COMMIT -->|Verification still fails| BLOCK[("BLOCKED: reason and<br/>resume point recorded")]
    REVIEW --> ROUTE{"Route findings"}
    ROUTE -->|Eligible and rounds remain| REM(["Remediator: at most three rounds"])
    REM --> VERIFY["Commit and verify again"]
    VERIFY -->|Pass| REVIEW
    VERIFY -->|Fail| BLOCK
    ROUTE -->|No further automatic fixes| BRIEF[("Human Review Brief<br/>AWAITING_HUMAN_REVIEW")]
    BRIEF --> DEC[/"Gate: person records the decision<br/>record_pr_approval.py"\]
    BLOCK -.-> HFIX[/"Person fixes, commits and<br/>starts a new run with resume=true"\]
    HFIX -.-> CHECK
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class CHECK,MODE,GRAPH,MERGE,COMMIT,ART,ROUTE,VERIFY py
    class SUP,REVIEW agent
    class WORK,INT,IMP,REPAIR,REM agentw
    class P,BLOCK,BRIEF rec
    class DEC,HFIX human
```

The supervisor proposes 1–16 ordered assignments with their dependencies and the files each will change; Python validates worker names, skills, dependencies and ownership before dispatch. Python groups independent tasks into waves and runs up to `hybrid_max_parallel` (default 4) workers of a wave at the same time, each in a fresh session in its own Git worktree; a wave of one task runs in the main checkout. After each wave Python commits every task and cherry-picks the commits in task order; a conflicting task is rerun once in the main checkout. The integration pass checks the whole feature. The run itself still uses one delivery checkout (no per-run worktree).

[`specialists.json`](../.agentic-sdlc/cao/specialists.json), common to every project, connects workers to profiles and skills; the project's [`agentic-sdlc-project.json`](../agentic-sdlc-project.json) sets the source roots, write profiles and verification suites. Hybrid verification uses the deduplicated union of selected worker and skill commands; single mode uses the `application` suite. Python runs commands without a shell, with timeouts, and repeats verification after repair or remediation. The registry currently ships one general `developer` worker and AngularJS/Spark skills; those skill suites need their own project files and toolchains.

Standards reviewers check the added code against the [core rules and the project's own coding standards](reference/project-rules.md) beside the PR reviewer, and the agents that write code get the rules that apply to their files. Protected or high-impact findings go to human handling. Exhausting automatic remediation also leads to a brief with unresolved findings, and so does a remediation round that changes nothing: its findings are escalated to the human. An agent step that breaks its contract or a repair that changes nothing ends the run `BLOCKED`; only the checks before any agent runs end it `failed`. A `BLOCKED` manifest records the reason, the resume point, the branch head and the finished tasks, so a later run with `resume=true` continues from there using only that manifest and Git. See the [Delivery guide](workflows/delivery.md#resume-a-blocked-run) for resume and [hybrid delivery](workflows/hybrid-delivery.md) for extension procedures.

### Source review: an independent PR snapshot

Source Review pins commits in a private object store and exports base/head source as plain files into a run workspace. It does not check out the PR in the developer's working tree. Local fixture mode supplies a repository and commit SHAs instead of a GitHub URL.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    PR{{"GitHub PR or local commit pair"}} --> SNAP["Pin commits<br/>and export source snapshot"]
    SNAP --> MAP(["Context Mapper"])
    MAP --> COR(["Correctness Reviewer"])
    MAP --> SEC(["Security Reviewer"])
    MAP --> STD(["Standards Reviewers<br/>(core and project rules)"])
    COR --> VAL(["Finding Validator<br/>accepts, rejects or deduplicates"])
    SEC --> VAL
    STD --> VAL
    VAL --> GATE{"Routing gate"}
    GATE --> AUTHOR(["Feedback Author"])
    AUTHOR --> OUT["Place findings in the diff and render<br/>code-review.json, comments.md and review-draft.md"]
    OUT --> AUTO[("AUTO_FIX queue")]
    OUT --> HUMAN[("HUMAN_REQUIRED queue")]
    OUT -.-> PUB[/"Person edits the draft and publishes<br/>one COMMENT review"\]
    PUB -.-> GH{{"GitHub PR"}}
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class SNAP,GATE,OUT py
    class MAP,COR,SEC,STD,VAL,AUTHOR agent
    class AUTO,HUMAN rec
    class PUB human
    class PR,GH ext
```

The arrows show execution order. The correctness, security and standards reviewers run at the same time (at most `review_max_parallel`), have separate contexts and are instructed not to consult each other's findings; the validator considers their combined candidates. Standards reviewers run only when the project has [rules](reference/project-rules.md), and their findings on lines the PR does not change become suggestions. Source review reads code and test source but does not run tests, establish requirements compliance or approve the PR. GitHub mode checks the remote base/head again at completion and marks changed snapshots `STALE`. Publication is a separate command run by a person: it posts the edited `review-draft.md` as one non-blocking `COMMENT` review, with comments beside the code where the diff allows, and after a PR moves it places only findings whose lines are unchanged. See the [Source-review guide](workflows/source-review.md).

### Source remediation: bounded fixes for an existing review

`source_remediate` consumes Source review evidence and an optional selection, with no ticket or plan.
It reuses the remediator, runtime, source-root configuration and verification runner. A dedicated read-only
fix reviewer assesses each original finding and the full resulting PR diff. The workflow creates local commits
and a Human Review Brief. The separate publisher checks candidate evidence and current remote tips before
an optional fast-forward push and done replies. Thread resolution and final PR approval remain human actions.
See the [Source remediation guide](workflows/source-remediation.md).

### Follow-up on review comments

`source_followup` reads the threads a reviewer started on a PR and the developer's later changes. Read-only judges
decide per comment whether the changes address it; Python requires `ADDRESSED` and `PARTIALLY_ADDRESSED` to cite
lines that changed, so a reply alone never addresses a comment. In parallel, the standards reviewer and a regression
checker review every change since the last checked head, keeping only findings on changed lines. A person edits
the drafted replies and publishes them with a separate command; nothing is resolved, approved or fixed. See the
[follow-up guide](workflows/source-review-follow-up.md).

## Build and deployment boundary

Repository modules are the maintained source. The builder copies the whole module package, byte for byte, into a frozen library identified by the hash of its file manifest, and generates a small entry script per workflow with a literal `INPUTS` declaration, the library's path and its manifest. The installer validates the entry through CAO, writes the library once (read-only, never replaced) and then promotes the entry.

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart LR
    subgraph REPO["Repository: maintained source and assets"]
        CODE[("Workflow and shared Python modules")]
        PROFILES[("Agent profiles")]
        ASSETS[("Contracts, policies, schemas, templates<br/>registry and skills")]
    end
    OP[/"Operator runs the<br/>workflow installers"\] --> BUILD
    CODE --> BUILD["Deterministic builder"]
    BUILD --> INSTALL["Installer: validate and promote"]
    INSTALL --> LIB[("Frozen library<br/>sdlc-lib/&lt;id&gt;")]
    INSTALL --> ENTRY[("Installed entry script")]
    PROFILES --> PI[/"Operator installs profiles<br/>cao install"\]
    PI --> CP[("CAO profile registry")]
    ENTRY --> RUN{{"CAO run<br/>frozen script snapshot"}}
    LIB -->|Checked by hash, then imported| RUN
    CP --> RUN
    ASSETS -->|Read from repository_root| RUN
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class BUILD,INSTALL py
    class CODE,PROFILES,ASSETS,LIB,ENTRY,CP rec
    class OP,PI human
    class RUN ext
```

CAO snapshots the entry script, not its Python import tree, so local entry points must not be copied directly into the workflow installation directory. The entry refers to its library by absolute path and checks every file's hash before importing it, so a relocated or replayed script runs the same code, and a changed library stops the run. CAO 2.5.4 also refuses scripts over 131,072 characters, so the workflow code cannot live in the script itself. It does **not** freeze every external asset, and no workflow relies on CAO's own resume: Source Review refuses reuse of an existing run directory, and Planning warm starts and Delivery resumes are new runs that read durable records.

Python edits give a new library, so all five workflows are reinstalled together. Profile edits require profile reinstallation. Repository assets such as the registry, skills and contracts remain outside the library and are read by subsequent runs. Planning, Delivery and Source remediation profiles are installed separately before their workflows; Source Review's installer includes its six profiles and refuses to overwrite an existing installation, and the follow-up's installer replaces its own two profiles. See [build and install](build-and-install.md).

## Layout and evidence lifecycle

Tooling, project data and detailed execution evidence have separate locations:

| Path | Contents and lifecycle |
|---|---|
| `.agentic-sdlc/cao/` | Maintained modules, local entry points, builder, installers, profiles, registry and skills |
| `.agentic-sdlc/contracts/`, `policies/`, `schemas/`, `templates/` | Runtime contracts and supporting assets; templates also include the human approval and review-brief formats |
| `.agentic-sdlc/scripts/` | Human-decision recorders and the optional publishers for Source review, Source remediation and the follow-up |
| `.claude/settings.json`, `.claude/hooks/restrict-write-scope.py` | Repository write-hook wiring and enforcement |
| `agentic-sdlc-records/<ticket>/` | Durable plans, guidance, reviews, approval records and manifests, intended for Git; outside the embeddable tooling directory |
| `agentic-sdlc-records/<ticket>/candidates/<run-id>/` | Non-approvable planning snapshots and human-needed reports |
| `.agentic-sdlc/runtime/<ticket>/<run-id>/` | Planning/Delivery answers, raw output, dispatch and verification logs; Git-ignored |
| `agentic-sdlc-records/source-review/<repo>-pr<N>/<run-id>/` | Source-review report, audit comments, editable publication draft and optional publication receipt |
| `.agentic-sdlc/runtime/source-review/<run-id>/` | Source-review object store, workspace, agent answers and failure report; Git-ignored |
| `agentic-sdlc-records/source-review/<repo>-pr<N>/followup-<run-id>/` | Follow-up report, editable reply draft and optional publication receipt |
| `.agentic-sdlc/runtime/source-followup/<run-id>/` | Follow-up object store, snapshot, item files, agent answers and failure report; Git-ignored |
| `agentic-sdlc-records/source-remediation/<review>-<run-id>/` | Source-remediation manifest, authorization, fix reviews, verification and Human Review Brief |
| `.agentic-sdlc/runtime/source-remediation/<run-id>/` | Source-remediation logs and agent answers; Git-ignored |
| `agentic-sdlc-project.json` | Per-project settings: source roots, write profiles, verification, project rules, core rules switched off and agent settings |
| `agentic-sdlc-pr-review-kb/` | The project's rule files for the standards reviewers |
| `agentic-sdlc-local-inputs/` | Requirements fixtures and the source-review and follow-up fixture generators |
| `agentic-sdlc-docs/` | Guides, reference material and dated verification records |
| `app/`, `tests/` | Payment-service example and workflow test suites, respectively |

Planning publishes a reviewed plan, review and execution manifest; human approval adds `plan-approval-record.json`. Delivery adds its manifest, local PR artifacts, review rounds and Human Review Brief; the human decision adds `pr-approval-record.json`. Earlier decisions on superseded delivery heads are archived under `approval-history/`.

Source review writes its results to the records folder and keeps the working evidence behind them in its runtime folder, found by the same run ID; the publisher and Source remediation take the results folder. Legacy checkouts may still use `docs/`, `examples/`, `sdlc-records/` or `.agentic-sdlc/records/`; current code uses the paths above.

## Enforcement and human authority

The profiles request one answer file per step. **The current hooks enforce a broader runtime-directory boundary**, not exclusive ownership of that answer file:

| Actor | Current enforced agent-tool write scope |
|---|---|
| Planning agents, code supervisor, PR reviewer | Repository `.agentic-sdlc/runtime/**` |
| Implementer, remediator and registered source-writing workers | Runtime tree plus configured source roots, narrowed by `write_profiles` where configured |
| Source-review and follow-up agents | `.agentic-sdlc/runtime/**` inside the isolated workspace; exported source and other workspace files are protected |

The repository hook uses CAO terminal metadata and the trusted project file to grant source writes. Invalid source-root configuration denies source writes; the runtime answer area remains writable. The hook intercepts Claude write/edit tools and applies to CAO worker sessions. It does not sandbox Python orchestration or application code executed by verification. See the [profile reference](reference/agent-profiles.md) and [hook reference](reference/write-scope-hook.md), read alongside these current limits.

Humans use [`approve_plan.py`](../.agentic-sdlc/scripts/approve_plan.py) to record a decision bound to the reviewed plan digest, baseline and any guidance. [`record_pr_approval.py`](../.agentic-sdlc/scripts/record_pr_approval.py) binds the delivery decision to the exact reviewed local branch head. These scripts record supplied human decisions; they do not authenticate a remote GitHub review. Agents cannot approve plans or PRs through the workflow.

The [hardening plan](../hardening-plan.md) proposes exact answer-file authorization, stronger baseline-drift checks and consistent protection of pre-existing local changes. They are not implemented guarantees. At present:

- Baseline ancestry does not establish that intervening changes preserve the plan's assumptions.
- Clean-source and empty-index checks are enforced for hybrid mode, not consistently for single mode. Delivery requires exclusive use of its checkout; concurrency isolation is not enforced.
- Without `resume=true`, Delivery on an existing `sdlc/<ticket>` implements the plan again on top of it instead of refusing. A resume checks recorded commits and file overlap with the base branch, not the full drift gate the hardening plan proposes.
- Planning gives the configured source roots to its agents and the reviewer flags tasks outside them, but that is an instruction, not a check of the plan text; a human still confirms that approved tasks fit Delivery's write scope.
- Verification executes agent-editable application code and tests on the host without a dedicated sandbox.

The [future-versions assessment](../future-versions.md) records remaining gaps and deferred capabilities. Tests cover the workflow modules, the library and entry scripts, hooks, approval and integration paths; real CAO checks and their limits are documented separately in the [verification records](README.md#verification-records).

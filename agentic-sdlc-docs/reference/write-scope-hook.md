# Agent answers and write scope

All five workflows work the same way at the boundary between Python and the agents: an agent returns its
result by **writing a file**, and a repository hook decides which files any agent may write. This page is the
authoritative description of both. It is a security design, so keep it in step with the code it names.

## At a glance

| Concern | Mechanism |
|---|---|
| How an agent returns its result | It writes one answer file under `.agentic-sdlc/runtime/`; Python reads and validates it. |
| What confines the agents | A `PreToolUse` hook, `.claude/hooks/restrict-write-scope.py`, wired in `.claude/settings.json` on `Write`, `Edit` and `NotebookEdit`. |
| Who is writing | The hook asks CAO's own terminal metadata for the terminal's agent profile; nothing the agent says about itself is trusted. |
| What can be configured | The project's source roots and which profiles may write them, in `agentic-sdlc-project.json` at the repository root. |
| Failure behaviour | Closed: anything unknown or invalid grants no extra access. |

## How a step returns its answer

Reading text from a terminal screen is not a reliable completion signal: CAO can report a worker as
`COMPLETED` while Claude Code is still working, and the screen is a redrawn TUI, not a transcript. So every
step tells the agent to write its final answer to a specific file and the workflow waits for that file.

Shapes and colours show who does each step: see [Reading the diagrams](../architecture.md#reading-the-diagrams).

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
sequenceDiagram
    box rgb(229, 231, 235) Python workflow, deterministic
        participant W as Workflow
    end
    box rgb(204, 251, 241) Infrastructure
        participant C as CAO server
    end
    box rgb(237, 233, 254) Agents, LLM
        participant A as Agent terminal
    end
    box rgb(220, 252, 231) Files
        participant F as Answer file
    end
    rect rgb(255, 255, 255)
        W->>C: run step (terminal stays alive)
        C->>A: prompt with the answer-file path
        A->>F: write the final answer
        C-->>W: step reported COMPLETED
        W->>W: settle 5 s
        loop every 3 s, while there is activity, for up to 30 minutes
            W->>C: terminal status and streamed output
            W->>F: read content
        end
        Note over W: accept when the content is identical on 2 polls in a row
        W->>W: validate the answer
        W->>C: exit and delete the terminal
    end
```

- A terminal in `error` or `waiting_user_answer` is rejected at once: headless agents must never wait for a person.
- If the file never appears or never stabilizes, the step fails as **incomplete execution**. That is never sent
  for JSON repair, so a lifecycle problem is not mistaken for a formatting problem.
- If the content is stable but is not valid JSON or does not match the contract, the agent gets **one**
  repair turn and the result is validated again.
- Each step's evidence is kept under `.agentic-sdlc/runtime/<ticket>/<run-id>/`: the answer file, the accepted
  raw content and a stabilization log with the polls.
- CAO can report `COMPLETED` or `IDLE` while the agent is still working, so for a long step the remaining work
  happens during this wait. The wait keeps going while there is activity: the terminal's streamed output or the
  answer file changed, or CAO reports `processing`. It fails as incomplete after 5 minutes without activity, and
  any step fails after 30 minutes. The output is only a sign of activity: it never decides that a step is
  complete, and its content is never read as a result.

## Why a hook

Agents need `fs_write` to deliver answers. CAO maps `fs_write` to Claude Code's `Edit`, `Write` and
`NotebookEdit` tools as a whole category; it cannot scope the grant to one path. Claude Code's own
`permissions.allow` and `deny` path rules do not help either, because CAO launches these workers with
`--dangerously-skip-permissions`, which skips the permission layer entirely.

Hooks are a separate layer and are not skipped by that flag. That makes the hook the actual enforcement, and it
matters because the planning and review agents read **untrusted external content** (Jira and Confluence text, or
a pull request's source). A prompt-injection payload in that content could try to make an agent write or
overwrite an arbitrary file. The hook stops that no matter what the agent is tricked into attempting.

## What the hook decides

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    A(["Agent: Write, Edit or<br/>NotebookEdit call"]) --> B{"Started by CAO?<br/>CAO_TERMINAL_ID set"}
    B -- no --> Z1[/"Allow: a person's own session"\]
    B -- yes --> C["Resolve the real path"]
    C --> D{"Inside a protected folder?"}
    D -- yes --> X1["Deny"]
    D -- no --> E{"Inside .agentic-sdlc/runtime?"}
    E -- yes --> Z2["Allow: the answer channel"]
    E -- no --> F["Ask CAO for the terminal's agent profile"]
    F --> G{"Profile confirmed and<br/>registry config valid?"}
    G -- no --> X2["Deny: no extra access"]
    G -- yes --> H{"Inside a source root<br/>this profile may write?"}
    H -- yes --> Z3["Allow"]
    H -- no --> X3["Deny"]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class B,C,D,E,F,G,H,X1,X2,X3,Z2,Z3 py
    class A agent
    class Z1 human
```

Protected folders are never writable, for any profile: `.git`, `.claude`,
`.agentic-sdlc/cao`, `.agentic-sdlc/policies`, `.agentic-sdlc/contracts`, `.agentic-sdlc/templates`,
`.agentic-sdlc/schemas`, `agentic-sdlc-records`, the project rules folder `agentic-sdlc-pr-review-kb` and the project
file `agentic-sdlc-project.json`. A widened profile therefore cannot rewrite its own guardrails, the registry, the
rules the reviewers enforce ([project rules](project-rules.md)) or a published record.

## Who may write what

| Role | Writable |
|---|---|
| Planning agents, the code supervisor, the PR reviewer, the standards reviewer, the source fix reviewer | Anything under `.agentic-sdlc/runtime/`; they are told to write only their answer file, and exact per-step authorization is planned in the [hardening plan](../../hardening-plan.md) |
| Implementer, remediator, and any worker profile listed in `write_profiles` | The same runtime area, plus the configured source roots |
| Source-review and follow-up agents | Only the answer area of the run's isolated workspace, through a hook generated for that workspace (see [source review](../workflows/source-review.md)) |
| Nobody | The protected folders above |

## Configurable source roots

The directories that implementers may write are configuration, not code. They are per-project settings, so they
come from two keys in `agentic-sdlc-project.json` at the repository root, which keeps `.agentic-sdlc/` common to
every project. Without that file the hook reads the same keys from the common registry,
`.agentic-sdlc/cao/specialists.json`:

- `source_roots`: the directories (default `["app"]`);
- `write_profiles`: which profiles may write them, each with all roots or a subset (default: implementer and remediator, all roots).

The hook reads both files when it decides on widening and validates them every time. The rules:

- **Invalid means no access.** A file that is present but unreadable, malformed or invalid grants no extra access
  to any profile, and so does a per-project key set in both files. It never falls back to the defaults. Missing
  files or missing keys use the defaults.
- **Roots cannot escape.** A root must be a relative, normalized path with no `..`, glob characters or `:`
  (which git treats as pathspec syntax), and must not overlap the protected folders. A root whose real path
  leaves the repository, for example through a symlink, invalidates the whole configuration.
- **Read-only roles cannot be listed.** The supervisor, the reviewers (including `sdlc_standards_reviewer`), and the
  planning and source-review profiles can never appear in `write_profiles`.
- **New modules are fine.** A root may name a directory that does not exist yet.
- **Both files are protected.** The registry sits under `.agentic-sdlc/cao`, and `agentic-sdlc-project.json` is on
  the hook's deny list, so no agent can edit either. Neither can be a source root, and neither can the project rules
  folder `agentic-sdlc-pr-review-kb`.

Delivery validates the same rules before any agent starts, so a bad configuration stops the run instead of
surfacing as denied writes. See [Delivery](../workflows/delivery.md#configuration).

## Where it lives

| Part | File |
|---|---|
| The hook, including its standalone copy of the validator | `.claude/hooks/restrict-write-scope.py` |
| Hook wiring | `.claude/settings.json` |
| The validator used by Planning, Delivery and Source remediation (part of the installed workflow library) | `.agentic-sdlc/cao/sdlc_workflows/source_config.py` |
| Answer-file protocol and JSON repair | `.agentic-sdlc/cao/sdlc_workflows/runtime.py` |
| Trusted configuration | `agentic-sdlc-project.json` (per project) and `.agentic-sdlc/cao/specialists.json` (common) |

## Tests

- `tests/test_restrict_write_scope.py` runs the hook as a real subprocess, exactly as Claude Code fires it, and
  covers non-CAO sessions, in-scope and out-of-scope writes, path traversal, absolute paths, both `file_path` and
  `notebook_path` inputs, and the answer-path shapes the workflows build. It also holds the configuration matrix:
  multiple roots, narrowed profiles, missing and broken registries, and symlinked roots.
- `tests/test_source_config.py` runs one corpus of valid and invalid configurations through the workflow's validator
  and through the hook's copy, so the two cannot drift apart.

Run both whenever the hook, the answer-path layout or the validator changes.

## If you change any part of this

- Removing `fs_write` from a profile means changing how that step delivers its answer; do not fall back to
  reading terminal text.
- Narrowing or removing the hook reopens the write-scope gap described above. Keep an equivalent restriction.
- Do not rely on `permissions.allow` or `deny` rules as a substitute; they do not apply to these workers.
- Keep `validate_source_config` in the hook and in `source_config.py` identical in behaviour, and never let an
  invalid configuration fall back to the defaults.

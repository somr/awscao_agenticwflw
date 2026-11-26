# Project rules for the reviewers

A project can give Delivery, Source review and the follow-up on review comments its own coding standards: rules such
as "identifiers are full words". A dedicated standards reviewer checks the code a change adds against them, and the
agents that write code are told which rules apply to the files they change. The workflows also ship a small set of
[core rules](#core-rules) that apply to every project, with or without rules of its own.

This page describes the rule files, the settings, the core rules and how the workflows use them. The workflow guides describe
what each workflow does with the results: [Delivery](../workflows/delivery.md#project-rules),
[Source review](../workflows/source-review.md#project-rules) and the
[follow-up](../workflows/source-review-follow-up.md#configuration).

## At a glance

| | |
|---|---|
| Where the rules live | Project rules: Markdown files in `agentic-sdlc-pr-review-kb/` at the repository root. Core rules: in the installed workflow library |
| How they are enabled | Project rules: `review_knowledge` in the project's `agentic-sdlc-project.json` lists the files to use. Core rules: always, unless the project switches one off with a reason (`core_rules`) |
| Who checks them | `sdlc_standards_reviewer` (Delivery) and `sdlc_source_standards` (Source review, and the follow-up's change check), read-only; the follow-up's judges re-check comments that cite a rule |
| Who follows them | Delivery's implementer, code supervisor, workers, integration and remediator; Source remediation's remediator and fix reviewer |
| Trust | Read from the checkout the workflow runs from, never from the reviewed change; no agent may write the folder |
| Changing a rule | Project rule: edit the file; the next run uses it, no reinstall. Core rule: change the workflow source and reinstall |

## Writing a rule file

Each file holds one or more rules. A rule starts with a heading in exactly this form and has five sections, plus an optional `Excluded files` section:

```markdown
## NAMING-1 - [MANDATORY] Readability. Identifiers are full, self-explanatory names

### Applicable files

- `app/**/*.py`
- `app/**/*.js`

### Excluded files

- `app/generated/**`

### Rule description

What the code must do or avoid, with the exceptions.

### Why we have the rule

The reason, so a reviewer can judge borderline cases.

### Examples: bad

(code blocks)

### Examples: good

(code blocks)
```

- **Id:** capital letters and digits, a hyphen and a number (`NAMING-1`, `PY-12`). Ids are unique across all files.
  Ids starting with `CORE-` are reserved for the [core rules](#core-rules).
- **Level:** `MANDATORY` or `NICE-TO-HAVE`. A violation of a `NICE-TO-HAVE` rule is only a suggestion (see
  [Findings](#findings)).
- **Domain and title:** the domain ends at the first full stop; the title follows. Both appear in the short index the
  agents receive, so make the title say the rule.
- **Applicable files:** one `` - `glob` `` line per pattern, relative to the repository root. `**` matches any number
  of folders. A rule is used only for changed files that match one of its patterns.
- **Excluded files (optional):** patterns in the same form. A changed file that matches one is not covered by the
  rule, even when it matches an applicable pattern. Use it for generated, vendored or test code.
- **Sections:** the five required ones, each once, with these exact names, and `Excluded files` at most once. Other
  `###` headings are refused. Headings inside code
  blocks are ignored, and every code block must be closed.
- **Size:** a rule's text may not exceed `max_rule_kb`. The agents get only the index in their prompt and read a rule's
  full text when they need it, so the examples cost nothing unless a rule is in doubt.

Anything that does not follow this format stops the run before any agent starts, with the file and the rule named.
[`code-readability.md`](../../agentic-sdlc-pr-review-kb/code-readability.md) holds a complete rule to copy from, and
the [core rules file](../../.agentic-sdlc/cao/sdlc_workflows/core_rules/maintainability.md) has four more, with
`Excluded files`.

Tips:
- Say in the description which code the rule covers, for example "names that the change adds or renames". Reviewers
  check only the lines a change adds, but the rule text decides borderline cases.
- List the exceptions. A reviewer applies a rule literally; an exception that is not written down becomes a finding.
- Keep one concern per rule. A rule with one clear question gets a clear verdict.

## Enabling the rules

List the files in `review_knowledge` in `agentic-sdlc-project.json`. Only `files` is required; it is an explicit
list, so a draft file in the folder is never used by accident.

```json
{
  "version": 1,
  "source_roots": ["app"],
  "review_knowledge": {
    "files": ["agentic-sdlc-pr-review-kb/code-readability.md"],
    "batch_max_files": 5
  }
}
```

| Setting | Default | Allowed | Meaning |
|---|---|---|---|
| `files` | (required) | 1 to `max_files` paths | `.md` files inside `agentic-sdlc-pr-review-kb/` |
| `batch_max_rules` | 15 | 1-50 | Rules in one reviewer call |
| `batch_max_kb` | 32 | 4-128 | Rule text in one reviewer call |
| `batch_max_files` | 5 | 1-50 | Changed files in one reviewer call |
| `max_files` | 32 | 1-128 | Rule files |
| `max_rules` | 200 | 1-1000 | Rules in all files together |
| `max_rule_kb` | 8 | 1-32 | Size of one rule; may not exceed `batch_max_kb` |

An unknown key, a value out of range, a missing file or a path outside the folder stops the run before any agent
starts. The project file is described in [Source roots](../workflows/delivery.md#source-roots).

## Core rules

The workflows ship these rules and apply them in every project, also one without `review_knowledge`:

| Rule | Level | What it asks |
|---|---|---|
| `CORE-1` | MANDATORY | No change-history comments (dates, authors, version markers) in the code |
| `CORE-2` | MANDATORY | No commented-out code |
| `CORE-3` | NICE-TO-HAVE | A new class, function or method that handles only a technical concern (logging, formatting, retries, ...) and uses no domain types does not live in a business module |
| `CORE-4` | NICE-TO-HAVE | A new `TODO`, `FIXME`, `HACK` or `XXX` names a ticket or an owner |

- **Files covered.** Python, Java, Kotlin, Scala, JavaScript, TypeScript, C# and Go; `CORE-1`, `CORE-2` and `CORE-4`
  also C and C++, PHP, Ruby, Rust and Swift. Generated, vendored and minified code is excluded (`node_modules`,
  `vendor`, `third_party`, `generated`, `dist`, `*.min.js`), and `CORE-3` also excludes test code.
- **Where they live.** In the workflow source (`.agentic-sdlc/cao/sdlc_workflows/core_rules/`), frozen into the
  installed library. They are read from the installed library at run time, never from the reviewed repository, and
  a change to them needs a reinstall.
- **Same handling as project rules.** The same batches, verdicts, findings and suggestions. Core rules do not count
  against the project's `max_rules` or `max_files`; without `review_knowledge` the default batch settings apply.
- **Overlap.** A project rule that asks the same as a core rule is not detected: both report the same code. Amend or
  remove the project rule if that is a problem.
- **Naming.** The agents and the rendered comments call a `CORE-` rule a core rule, never a project rule
  (`Rule: CORE-1 (core, MANDATORY)`).

### Switching a core rule off

A project can switch off a core rule that does not fit its code, with a reason. Use `core_rules` in
`agentic-sdlc-project.json` (or the registry, never both):

```json
{
  "version": 1,
  "core_rules": {
    "disabled": [
      {"id": "CORE-3", "reason": "Helpers stay beside their only caller in this codebase"}
    ]
  }
}
```

Each entry needs exactly `id` and `reason`. An unknown or repeated id, an empty reason, a reason longer than 500
characters or any other key stops the run before any agent starts, so a typo cannot keep a rule on silently. The
records and the [rules table](../workflows/source-review.md#project-rules) show each disabled rule with its reason.
If the project has no rules of its own and switches off every core rule, the workflows run without a standards
review.

## How a review uses the rules

Shapes and colours show who does each step: see [Reading the diagrams](../architecture.md#reading-the-diagrams).

```mermaid
%%{init: {"theme": "base", "themeCSS": "p, span, div { color: #000000 !important; font-family: arial, helvetica, sans-serif !important; }", "themeVariables": {"fontFamily": "arial, helvetica, sans-serif", "fontSize": "16px", "primaryColor": "#f3f4f6", "primaryTextColor": "#000000", "primaryBorderColor": "#374151", "secondaryColor": "#ffffff", "tertiaryColor": "#ffffff", "textColor": "#000000", "lineColor": "#64748b", "edgeLabelBackground": "#ffffff", "labelBackground": "#ffffff", "clusterBkg": "#f8fafc", "clusterBorder": "#64748b", "titleColor": "#000000", "actorBkg": "#ffffff", "actorBorder": "#374151", "actorTextColor": "#000000", "actorLineColor": "#64748b", "signalColor": "#334155", "signalTextColor": "#000000", "labelBoxBkgColor": "#e2e8f0", "labelBoxBorderColor": "#64748b", "labelTextColor": "#000000", "loopTextColor": "#000000", "noteBkgColor": "#fef9c3", "noteTextColor": "#000000", "noteBorderColor": "#a16207", "transitionColor": "#64748b", "transitionLabelColor": "#000000", "stateLabelColor": "#000000", "stateBkg": "#f3f4f6", "labelColor": "#000000", "compositeBackground": "#f8fafc"}}}%%
flowchart TD
    F[("Core rules from the installed library<br/>and project rule files from the trusted checkout")] --> S["Select the rules whose patterns<br/>match a changed file and no excluded one"]
    S --> B["Batches: rules grouped by count and size,<br/>files split into chunks of at most batch_max_files"]
    B --> R(["Standards reviewers in parallel<br/>(one call per batch)"])
    R --> V{"A verdict for every<br/>rule and file?"}
    V -- "no, after one repair" --> G["Missing pairs become<br/>NOT_ASSESSED coverage gaps"]
    V -- yes --> L["Check each finding:<br/>rule, file and lines"]
    G --> L
    L --> O[("Findings, suggestions and<br/>per-file verdicts in the records")]
    classDef wf fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#000000
    classDef py fill:#f3f4f6,stroke:#374151,color:#000000
    classDef agent fill:#ede9fe,stroke:#6d28d9,color:#000000
    classDef agentw fill:#ede9fe,stroke:#6d28d9,stroke-width:4px,color:#000000
    classDef human fill:#ffedd5,stroke:#c2410c,stroke-width:2px,color:#000000
    classDef rec fill:#dcfce7,stroke:#15803d,color:#000000
    classDef ext fill:#ccfbf1,stroke:#0f766e,color:#000000
    class S,B,V,G,L py
    class R agent
    class F,O rec
```

1. **Selection.** The enabled core rules and the project rules are merged. Rules whose patterns match no changed
   file (or only excluded ones) are skipped and cost nothing; the records list them.
2. **Batches.** The applicable rules are grouped within `batch_max_rules` and `batch_max_kb`. Each group's changed
   files are split into even chunks of at most `batch_max_files`, and each batch is one group with one chunk, so every
   rule and file pair is reviewed exactly once. A reviewer sees only its batch's files and their part of the diff.
   Batches are deterministic: the same rules and changed files give the same batches.
3. **Review.** Each batch is one call to the standards reviewer, run beside the other reviewers, at most
   `review_max_parallel` at a time. The reviewer gets the short index of its rules and files and reads a rule's full
   text when it needs the exceptions or examples. It reports every occurrence of a violation, one finding per rule
   and location, and cites the rule (`standard_ref`).
4. **Verdict per rule and file.** For each rule in its batch the reviewer gives one verdict per file:
   `VIOLATED` (listing the findings for that rule in that file), `NOT_VIOLATED`, or `NOT_ASSESSED` with a reason.
   Python requires an entry for every pair. A missing one gets one repair turn; if it is still missing, it is
   recorded as `NOT_ASSESSED` with a coverage gap and the run continues. A rule's overall verdict is `VIOLATED` in any
   file, else `NOT_ASSESSED` in any file, else `NOT_VIOLATED`.
5. **Checks.** Python rejects a finding that cites a rule outside the batch, a file the rule does not cover, or lines
   that do not exist, and gives the reviewer its repair turn.

The verdicts prove that no rule and file was skipped silently. They do not prove that a `NOT_VIOLATED` verdict is
right: that is still the reviewer's judgment.

### Findings

A rule violation is a finding even without a failure scenario. The workflow's normal routing then applies, with
three additions:

- **Severity.** The reviewer rates a violation normally `LOW` or `MEDIUM` for a `MANDATORY` rule and `LOW` for a
  `NICE-TO-HAVE` rule, higher only when it also causes a concrete problem. The workflow keeps the reviewer's rating.
- **Suggestions.** A violation of a `NICE-TO-HAVE` rule, unless rated `HIGH`, and a finding on lines the change does
  not add are suggestions: reported, never fixed automatically, never blocking.
- **Sensitive code goes to a person.** A rule finding in a sensitive file (one with a protected boundary such as
  business rules or a public API) goes to a person even when the fix is a rename. Source review uses the mapper's
  protected boundaries for the file; Delivery uses the PR reviewer's findings with a protected category on the same
  file in the same round.

Each workflow guide describes where findings, suggestions and verdicts appear in its records.

## How authors use the rules

The agents that write code get an index of the rules that can apply to the files they will change, with the path to
each rule's full text, and are told to follow `MANDATORY` rules always and `NICE-TO-HAVE` rules where reasonable,
only in code they add or change. A remediator always also gets the rules its findings cite. Authors get the same
rules the reviewers check, so most violations are avoided before the review.

## Trust and audit

- Project rules come from the checkout the workflow runs from: Delivery's repository, or the `repository_root` of
  Source review and the follow-up. A pull request that edits a rule file does not change the rules used to review it.
- Core rules come from the installed workflow library. Agents cannot write them (`.agentic-sdlc/` is denied to every
  agent), and the library id is part of CAO's plan approval, so a changed core rule needs a reinstall and a new
  approval.
- `agentic-sdlc-pr-review-kb/` is denied to every agent by the [write-scope hook](write-scope-hook.md), and it may not
  be configured as a source root. The standards reviewers are read-only profiles.
- Each run copies the rules it uses into its working folder and records every file's path and SHA-256, the settings,
  the applicable and skipped rules, the batches and the verdicts. For the core rules it records `standards.core`: the
  library id, the core rule files with their SHA-256, and the disabled rules with their reasons.

## Cost

Each batch is one agent call. A change touching 12 files with 8 applicable rules makes 3 calls with the defaults
(files in chunks of 4, 4 and 4). Smaller `batch_max_files` means more, smaller calls and closer attention per file;
larger means fewer calls. Rules that match no changed file are free.

## See also

[Delivery](../workflows/delivery.md) · [Source review](../workflows/source-review.md) ·
[Source remediation](../workflows/source-remediation.md) · [Agent profiles](agent-profiles.md) ·
[Write-scope hook](write-scope-hook.md)

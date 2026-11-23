# CAO agent profiles

These Markdown files are the repository-owned CAO profiles used by the five workflows. Install the profiles before starting a live workflow; the workflow installers do not install Planning, Delivery or Source remediation profiles automatically (the Source review and follow-up installers install their own).

The profiles were last reinstalled and checked live on **2026-11-19**, and the provider list below was re-checked on **2026-11-23**, against the locally installed **CAO 2.5.4**. Provider identifiers and launch behavior are version-dependent; verify the installed server as well as the CLI when upgrading.

## Profile catalog

| Workflow | Profile (source file) | Responsibility and output |
|---|---|---|
| Planning | [`sdlc_context_normalizer`](../../.agentic-sdlc/cao/profiles/context-normalizer.md) | Normalize retrieved requirements while preserving provenance; return structured Planning Context. |
| Planning | [`sdlc_planning_analyst`](../../.agentic-sdlc/cao/profiles/planning-analyst.md) | Inspect repository impact, dependencies, ambiguities and evidence; write repository analysis. |
| Planning | [`sdlc_plan_author`](../../.agentic-sdlc/cao/profiles/plan-author.md) | Author/revise the Development Plan using context, analysis and developer guidance. |
| Planning | [`sdlc_plan_reviewer`](../../.agentic-sdlc/cao/profiles/plan-reviewer.md) | Independently review the plan, including previous findings; return structured findings. |
| Delivery | [`sdlc_code_supervisor`](../../.agentic-sdlc/cao/profiles/code-supervisor.md) | Propose ordered assignments to registered workers and select skills; return a task graph. |
| Delivery | [`sdlc_implementer`](../../.agentic-sdlc/cao/profiles/implementer.md) | Implement approved tasks and required tests; also perform hybrid integration and verification repair; return a completion summary. |
| Delivery | [`sdlc_pr_reviewer`](../../.agentic-sdlc/cao/profiles/pr-reviewer.md) | Review the candidate diff against requirements, plan and verification evidence; return findings for deterministic routing. |
| Delivery | [`sdlc_standards_reviewer`](../../.agentic-sdlc/cao/profiles/standards-reviewer.md) | Only with [project rules](project-rules.md): check the added code against one batch of rules and files; return findings citing the rules and a verdict per rule and file. Read-only. |
| Delivery | [`sdlc_remediator`](../../.agentic-sdlc/cao/profiles/remediator.md) | Fix only assigned, eligible review findings; return a remediation summary. |
| Source review | [`sdlc_source_mapper`](../../.agentic-sdlc/cao/profiles/source-mapper.md) | Map changed files, callers, coverage gaps and protected boundaries in a pinned PR snapshot. |
| Source review | [`sdlc_source_correctness`](../../.agentic-sdlc/cao/profiles/source-correctness.md) | Identify substantiated correctness regressions in production or test source. |
| Source review | [`sdlc_source_security`](../../.agentic-sdlc/cao/profiles/source-security.md) | Independently inspect security and reliability regressions. |
| Source review | [`sdlc_source_standards`](../../.agentic-sdlc/cao/profiles/source-standards.md) | Only with [project rules](project-rules.md): check the code the PR adds against one batch of rules and files; return findings citing the rules and a verdict per rule and file. |
| Source review | [`sdlc_source_validator`](../../.agentic-sdlc/cao/profiles/source-validator.md) | Accept, reject or deduplicate every candidate against source evidence; reassess fix eligibility. |
| Source review | [`sdlc_source_feedback`](../../.agentic-sdlc/cao/profiles/source-feedback.md) | Explain validated findings in plain language for the PR author, without changing severity or routing; Python renders canonical feedback. |
| Source remediation | [`sdlc_remediator`](../../.agentic-sdlc/cao/profiles/remediator.md) | Apply only authorized eligible findings within configured write roots; report attempted changes and deviations. |
| Source remediation | [`sdlc_source_fix_reviewer`](../../.agentic-sdlc/cao/profiles/source-fix-reviewer.md) | Independently reassess every selected finding and check the resulting PR diff for regressions; return source/test evidence at the candidate HEAD. |
| Follow-up on review comments | [`sdlc_source_followup_judge`](../../.agentic-sdlc/cao/profiles/source-followup-judge.md) | Decide per open review comment whether the changes since address it, citing the changed lines; draft a reply. |
| Follow-up on review comments | [`sdlc_source_followup_changes`](../../.agentic-sdlc/cao/profiles/source-followup-changes.md) | Check the changes since the last checked head for regressions, weakened tests and unrequested risky edits; return findings on changed lines. The follow-up also reuses `sdlc_source_standards`. |

## Profile conventions

Follow these when adding or editing a profile.

**Frontmatter**
- `name`: never rename an existing profile. The write-scope hook, the workflows, the installer and tests refer to these names.
- `description`: one sentence that starts with what the agent does and names its workflow (Planning, Delivery, Source review, Source remediation or the follow-up on review comments), never by number. CAO uses it only for `cao profile list` and search; the agent never sees it.
- `provider: claude_code`.
- `role: reviewer` on every profile, including those that write source. CAO uses `role` only to pick default tools when `allowedTools` is missing. Every profile sets `allowedTools`, so `role` has no effect today, and `reviewer` is the safest fallback (no shell) if the list were ever removed.
- `allowedTools: ["fs_read", "fs_list", "fs_write"]` on every profile. Do not add `@builtin`: it changes nothing for Claude Code, but on other providers such as OpenCode it grants shell access. Where an agent may write is decided by the hooks, not by this list.

**Body**
- One paragraph stating the agent's mission, then `## Inputs` (when the task hands over files), `## Responsibilities`, `## Boundaries` and `## Output`. Role-specific sections, such as developer guidance, previous reviews or finding semantics, go between them where they belong.
- A rule that several profiles share, such as strict JSON output, writing only the answer file, the widened source roots, or no commands, Git or pull requests, uses the same wording in every profile that needs it. Copy the wording from an existing profile rather than rephrasing it.
- Keep in the profile what is true for every task of that role. Task data and per-run contracts, such as JSON shapes and answer paths, belong in the workflow's prompt. Do not repeat in a profile what the workflow already sends with every task.

All profiles use the `claude_code` provider. The delivery supervisor proposes assignments to registered workers and selects required skills. Python validates and executes those assignments and owns stage ordering, retries and artifact persistence. Agents do not launch other agents directly. See [hybrid delivery and extension guide](../workflows/hybrid-delivery.md).

All 18 files set `role: reviewer` and the same `allowedTools` (`fs_read`, `fs_list`, `fs_write`); see [Profile conventions](#profile-conventions) for why. Do not infer permissions from the profile name. Python owns Git operations and verification; human approval is recorded separately. Delivery currently prepares local PR artifacts, while source review can inspect an existing GitHub PR.

The profiles instruct each agent to write one answer file. **Current hooks enforce a broader runtime directory boundary**, as shown below; exact per-step output authorization is proposed in [the hardening plan](../../hardening-plan.md).

| Profiles | Current enforced write scope |
|---|---|
| Planning, code supervisor, PR reviewer, standards reviewer | Repository `.agentic-sdlc/runtime/**` |
| Implementer, remediator | Runtime tree plus configured source roots (default `app/**`), narrowed by `write_profiles` where configured |
| Source-review and follow-up profiles | Only `.agentic-sdlc/runtime/**` inside the isolated run workspace; exported source and other workspace files are not writable |

## Install planning profiles

From the repository root:

```bash
for profile in context-normalizer planning-analyst plan-author plan-reviewer; do
  cao profile validate ".agentic-sdlc/cao/profiles/$profile.md"
  cao install ".agentic-sdlc/cao/profiles/$profile.md"
done
```

This validates and installs all four planning profiles, including the context normalizer required by `sdlc_dev_plan`. Confirm with `cao profile list | rg sdlc_`.

## Install delivery profiles

Validate and install the delivery profiles explicitly:

```bash
for profile in code-supervisor implementer pr-reviewer standards-reviewer remediator; do
  cao profile validate ".agentic-sdlc/cao/profiles/$profile.md"
  cao install ".agentic-sdlc/cao/profiles/$profile.md"
done
```

Install the delivery workflow separately, after the profiles (the default hybrid mode needs `sdlc_code_supervisor`, and [project rules](project-rules.md) need `sdlc_standards_reviewer`). After pulling changes to a profile, reinstall it before the workflow; `cao install` overwrites the installed copy:

```bash
bash .agentic-sdlc/cao/workflows/install_deliver.sh "$PWD"
```

## Source-review installation

Source review installs its six profiles, including the standards reviewer `sdlc_source_standards`, as part of its dedicated installer and refuses to overwrite an existing installation:

```bash
bash .agentic-sdlc/cao/workflows/install_source_review.sh "$PWD"
```

See the [source-review guide](../workflows/source-review.md) for its prerequisites, isolation model, inputs and upgrade procedure.

## Source-remediation installation

Source remediation reuses `sdlc_remediator` and adds `sdlc_source_fix_reviewer`
(`source-fix-reviewer.md`). The new profile independently verifies attempted fixes and regressions; its
`sdlc_source_` prefix is always read-only under the source-root validator and hook. Install the two profiles
explicitly before the workflow, coordinating upgrades of the shared remediator with active Delivery runs.
See [installation and usage](../workflows/source-remediation.md).

## Follow-up installation

`install_source_followup.sh` validates and installs `sdlc_source_followup_judge` and `sdlc_source_followup_changes`,
replacing earlier copies, and refuses to run until Source review's `sdlc_source_standards` is installed. See the
[follow-up guide](../workflows/source-review-follow-up.md).

## Write scope and validation warnings

The profiles grant `fs_write` so agents can save their final answers. For Planning, Delivery and Source remediation, that grant is constrained by the repository's trusted `PreToolUse` hook in `.claude/settings.json`; Source review and the follow-up generate their own guard in the isolated workspace. CAO's `--dangerously-skip-permissions` means Claude permission rules alone cannot provide this path restriction. The roots the implementer and remediator may write are configuration, not profile text: they come from `source_roots` and `write_profiles` in the project's `agentic-sdlc-project.json` (see [source roots](../workflows/delivery.md#source-roots)), so changing them does not require reinstalling a profile. Read [agent answers and write scope](write-scope-hook.md) alongside the actual hooks before changing profiles or runtime answer paths; the table above distinguishes intended answer-only behavior from current enforcement.

CAO's validator may warn that `fs_write` is outside its recognized vocabulary. The installed Claude Code mapping supports it, and the warning does not affect validation or installation in the tested CAO version. Do not silence the warning by granting broader tools.

To verify installed names:

```bash
cao profile list
cao profile show sdlc_context_normalizer
cao profile show sdlc_planning_analyst
cao profile show sdlc_plan_author
cao profile show sdlc_plan_reviewer
```

Do not launch these profiles with `--yolo`; that overrides their tool restrictions. They intentionally omit `@cao-mcp-server` because they are workers, not orchestrators.

## Change one profile from Claude to Codex, Gemini or another provider

**This project requires more than a profile edit.** CAO supports multiple providers, but the workflows pass an explicit provider to every `step(provider, agent, ...)` call, taken from the project's [agent settings](agent-settings.md), not from the installed profile; the profile-based inheritance described for CAO handoff/assign does not change these calls. The settings accept only `claude_code` today, because the existing path guards are Claude-specific.

The following is migration guidance. Per-profile routing exists and is live-validated for models on `claude_code`; equivalent non-Claude enforcement has not been implemented or live-validated here.

### 1. Select an identifier supported by the installed CAO

| Desired CLI | CAO provider ID | Notes |
|---|---|---|
| Claude Code | `claude_code` | `claude` is the executable name, not this provider ID. |
| OpenAI Codex | `codex` | Requires the Codex CLI and authentication on the CAO host. |
| Google-backed CLI / Gemini migration | `antigravity_cli` | The inspected CAO release uses Antigravity and launches `agy`; it has no `gemini` or `gemini_cli` provider enum. Installing the old `gemini` executable alone does not satisfy this adapter. |
| Other documented providers | `kiro_cli`, `kimi_cli`, `copilot_cli`, `opencode_cli`, `omp`, `hermes`, `cursor_cli` | Install/authenticate the corresponding CLI and check its adapter's permissions and model support. |
| Additional adapters in the inspected installation | `grok_cli`, `mcode` | Present in its enum/manager; recheck availability in the server version you actually deploy. |

Consult [CAO multi-provider support](https://awslabs.github.io/cli-agent-orchestrator/docs/features/multi-provider/) and the [provider enum](https://github.com/awslabs/cli-agent-orchestrator/blob/main/src/cli_agent_orchestrator/models/provider.py). The latter also contains `mock_cli`, a test adapter. To inspect the installed enum without launching an agent, run this using the Python environment that contains **the server's** CAO package:

```bash
python3 -c 'from cli_agent_orchestrator.models.provider import ProviderType; print("\n".join(p.value for p in ProviderType))'
```

The project's Python environment may not contain CAO when it was installed with `uv tool`. Provider IDs name CLI adapters; `model:` separately chooses a model accepted by that CLI. A Gemini model available through another supported adapter does not create a provider named `gemini`.

### 2. Preserve the profile contract and configure the target CLI

For example, change the frontmatter of `.agentic-sdlc/cao/profiles/pr-reviewer.md` to select Codex while retaining its name, description, role, explicit tools, Markdown instructions and answer schema:

```yaml
provider: codex
codexProfile: sdlc_pr_review
```

These are fields to merge into the existing frontmatter, not a complete replacement profile. `sdlc_pr_review` is a named **Codex configuration profile** provisioned on the CAO host; it is distinct from the CAO agent name `sdlc_pr_reviewer`. CAO passes it as `codex --profile sdlc_pr_review`. Check the installed Codex version's profile-file format against [official Codex configuration/security guidance](https://learn.chatgpt.com/docs/agent-approvals-security): older CAO examples use `[profiles.<name>]` tables, while current Codex documentation describes named profile files.

For the Google-backed adapter, use `provider: antigravity_cli`, remove Codex-specific settings, and provision `agy` as described in [CAO's Antigravity guide](https://github.com/awslabs/cli-agent-orchestrator/blob/main/docs/antigravity-cli.md). For another adapter, use its exact installed provider ID and supported settings. Remove or replace incompatible model names and provider-specific options such as `permissionMode` or `native_agent`; do not put credentials in profile files.

### 3. Establish equivalent enforcement before enabling the profile

Changing providers does not transfer `.claude/settings.json` hooks. The generated source-review hook is Claude-specific too. Verify that the replacement permits required answer delivery while denying source edits for reviewers and preventing changes to tooling, records and other forbidden paths. Implementers need their configured source roots as well. Cover command execution and tool-based writes, not just prompt instructions.

For **Codex**, the inspected CAO adapter defaults to `--yolo`, bypassing sandbox and approvals. Setting `codexProfile` avoids that default unless unrestricted tools (`"*"` or a yolo override) force it back on. `codexConfig` supplies inline configuration overrides but does not, by itself, select the non-yolo launch path. Its `allowedTools` restrictions are injected as instructions, not an equivalent native tool allowlist. See [CAO's Codex adapter guide](https://github.com/awslabs/cli-agent-orchestrator/blob/main/docs/codex-cli.md).

A read-only Codex sandbox cannot write this project's answer file; a repository-wide `workspace-write` sandbox permits more than a reviewer needs. Use an enforced narrow output policy or an isolated read-only source workspace with a controlled output mount, and adapt answer delivery where necessary. Headless policy must fail denied operations without waiting for interactive approval; the workflow rejects `waiting_user_answer`. Test the effective launch arguments and actual denied operations rather than assuming a named configuration preserves the boundary.

For **Antigravity**, the inspected adapter launches `agy --dangerously-skip-permissions` and uses prompt-based tool restrictions. Provide external isolation or another verified enforcement mechanism before running these profiles on the real repository. Apply the same adapter review to any other provider; `role: reviewer` alone is not containment.

### 4. Route that profile in the Python workflow

The routing exists: every agent call takes its provider and model from `agent_settings` in the project's
`agentic-sdlc-project.json` (see [Provider and model per agent profile](agent-settings.md)), resolved once per run
and recorded per step and in the run's manifest or report. What is missing for another provider is only its
admission: `ALLOWED_PROVIDERS` in `.agentic-sdlc/cao/sdlc_workflows/agent_settings.py` holds `claude_code` alone, and a
project file naming any other provider stops the run before the first agent. Add a provider there only together with
the enforcement from step 3 and its tests, then select it for one profile:

```json
"agent_settings": {"profiles": {"sdlc_pr_reviewer": {"provider": "codex", "model": "<a model the Codex CLI accepts>"}}}
```

Do not change the global `PROVIDER`: that is the default for every profile. Adding a provider field to a specialist
registry entry has no effect. If switching `sdlc_implementer`, remember that it is reused by hybrid workers,
integration and verification repair; all those uses change. A new profile name instead requires updating workflow
references, registry entries, write-profile authorization and `KNOWN_PROFILES`.

### 5. Validate, install and exercise the complete path

After implementing routing and enforcement, validate/install the changed profile from the repository root:

```bash
cao profile validate .agentic-sdlc/cao/profiles/pr-reviewer.md
cao install .agentic-sdlc/cao/profiles/pr-reviewer.md --provider codex
cao profile show sdlc_pr_reviewer
```

Keep the `--provider` argument and frontmatter aligned. CAO installation chooses the explicit flag before frontmatter; installation alone does not modify the workflow's explicit `step()` provider. See [CAO CLI installation options](https://awslabs.github.io/cli-agent-orchestrator/docs/reference/cli-commands/#cao-install).

Reinstall the workflows after code changes (such as a new allowed provider); all five run from one shared library, so a changed module needs all of them reinstalled. Changing `agent_settings` alone needs no reinstall. Use [the build/install guide](../build-and-install.md) and respect source review's no-overwrite upgrade procedure. Finish active runs before replacing shared definitions or hooks.

Run the tests, then run a disposable live fixture proving: the selected profile uses the new provider; other profiles retain theirs; the answer file and JSON contract work; forbidden writes/commands are denied; and repair, timeout, cleanup and replay behave correctly. A successful `cao launch --provider codex` only validates a direct launch, not this workflow path.

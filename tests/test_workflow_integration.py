"""Exercise full planning/delivery control flow with real Git and verification.

Only agent responses and CAO terminal transport are simulated. The installed library is these modules byte for
byte (test_workflow_packaging checks the build), so they are tested once.
"""
from __future__ import annotations
from contextlib import ExitStack
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.agentic-sdlc/cao'))
shim = types.ModuleType('cao_workflow')
shim.step = lambda *args, **kwargs: None
shim.get_inputs = lambda: {}
shim.emit_output = lambda value: None
sys.modules.setdefault('cao_workflow', shim)
review_knowledge = importlib.import_module('sdlc_workflows.review_knowledge')


def load(name):
    """The workflow module and the runtime module it calls agents through."""
    domain = importlib.import_module('sdlc_workflows.' + {'dev_plan': 'planning', 'deliver': 'delivery'}[name])
    return domain, importlib.import_module('sdlc_workflows.runtime')


def prior_findings_for(prompt, status='RESOLVED'):
    """Answer the reviewer's prior_findings request that the prompt makes (empty on a first review)."""
    match = re.search(r'exactly these refs: (.+?)\. Use status', prompt)
    refs = match.group(1).split(', ') if match else []
    return [{'ref': ref, 'status': status, 'note': 'checked against the plan'} for ref in refs]


def context():
    ref = [{'source_id': 'JIRA:T-1', 'location': 'AC-1'}]
    return {'schema_version': '1.0', 'ticket': {'id': 'T-1', 'summary': 'Return a value'},
            'sources': [{'source_id': 'JIRA:T-1', 'type': 'JIRA', 'title': 'Request', 'status': 'RETRIEVED', 'content_digest': None}],
            'problem_statement': {'text': 'Return the requested value', 'sources': ref},
            'scope': {'in': [{'text': 'value function', 'sources': ref}], 'out': [], 'uncertain': []},
            'acceptance_criteria': [{'id': 'AC-1', 'text': 'Return three', 'origin': 'EXPLICIT', 'sources': ref}],
            'functional_requirements': [], 'non_functional_requirements': [], 'constraints': [],
            'dependencies': [], 'open_questions': [], 'contradictions': [], 'retrieval_warnings': []}


class DeliveryHarness:
    """Real Git and verification; simulated agents and CAO transport. Shared with test_delivery_resume."""

    def make_repo(self, root):
        repo = root / 'repo'
        repo.mkdir()
        sdlc = repo / '.agentic-sdlc'
        for directory in ('contracts', 'policies', 'schemas', 'templates', 'cao'):
            shutil.copytree(ROOT / '.agentic-sdlc' / directory, sdlc / directory)
        # The fixture has no project rules unless a test adds them (the real file names rules this fixture lacks).
        project = json.loads((ROOT / 'agentic-sdlc-project.json').read_text())
        project.pop('review_knowledge', None)
        (repo / 'agentic-sdlc-project.json').write_text(json.dumps(project))
        (repo / 'app/tests').mkdir(parents=True)
        (repo / 'app/tests/__init__.py').write_text('')
        (repo / 'app/value.py').write_text('def value():\n    return 0\n')
        (repo / 'app/tests/test_value.py').write_text('import unittest\nfrom value import value\nclass ValueTest(unittest.TestCase):\n    def test_value(self):\n        self.assertGreaterEqual(value(), 2)\n')
        (repo / '.gitignore').write_text('__pycache__/\n.agentic-sdlc/runtime/\n')
        def git(*args):
            return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()
        git('init', '-q', '-b', 'main')
        git('config', 'user.email', 'fixture@example.invalid')
        git('config', 'user.name', 'Fixture')
        git('add', '.')
        git('commit', '-qm', 'Baseline')
        return repo, git

    def drive(self, domain, transport, inputs, responder, run_id, worktrees=False):
        """worktrees=True allows parallel workers, which run in worktrees outside the repository root."""
        calls, outputs = [], []
        def step(provider, agent, prompt, **kwargs):
            calls.append((agent, kwargs['step_id']))
            self.assertEqual(kwargs['recovery'], 'idempotent')
            self.assertFalse(kwargs['teardown'])
            if not worktrees:
                self.assertEqual(kwargs['working_directory'], inputs['repository_root'])
            answer = responder(agent, kwargs['step_id'], prompt)
            path = Path(re.findall(r'\n(/[^\n]+\.answer\.(?:json|md))\n', prompt)[-1])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(answer) if isinstance(answer, dict) else answer)
            return types.SimpleNamespace(terminal_id=kwargs['step_id'], replayed=False)
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ, {'CAO_WORKFLOW_RUN_ID': run_id}))
            if not getattr(self, 'core_rules', False):
                # The core rules apply in every project; tests about other behaviour run without them.
                empty = Path(stack.enter_context(tempfile.TemporaryDirectory()))
                stack.enter_context(patch.object(review_knowledge, 'CORE_RULES_DIR', empty))
            stack.enter_context(patch.object(domain, 'get_inputs', return_value=inputs))
            stack.enter_context(patch.object(domain, 'emit_output', side_effect=outputs.append))
            stack.enter_context(patch.object(transport, 'step', side_effect=step))
            stack.enter_context(patch.object(transport, '_wait', return_value=None))
            stack.enter_context(patch.object(transport, '_cao_terminal_status', return_value='completed'))
            cleanup = stack.enter_context(patch.object(transport, '_cleanup_step_terminal'))
            domain.main()
            if not worktrees:
                self.assertEqual(cleanup.call_count, len(calls))
        return calls, outputs[-1]

    def plan(self, root, prompts=None, configure=None):
        repo, git = self.make_repo(root)
        if configure is not None:
            self.edit_config(repo, configure)
            git('commit', '-qam', 'Configure')
        source = root / 'sources'
        source.mkdir()
        (source / 'jira.md').write_text('Return three from value().')
        (source / 'context.json').write_text(json.dumps({'schema_version': '1.0', 'ticket': {
            'id': 'T-1', 'source_id': 'JIRA:T-1', 'title': 'Request', 'file': 'jira.md', 'required': True}, 'confluence': []}))
        planning, transport = load('dev_plan')
        inputs = {'repository_root': str(repo), 'ticket_id': 'T-1', 'source_dir': str(source), 'baseline_sha': git('rev-parse', 'HEAD')}
        def respond(agent, step_id, prompt):
            if prompts is not None:
                prompts.append((agent, step_id, prompt))
            if agent == planning.CONTEXT_NORMALIZER:
                return '{invalid' if step_id == 'context-normalize-v1' else context()
            if agent == planning.PLANNING_ANALYST:
                return 'Affected file: app/value.py'
            if agent == planning.PLAN_AUTHOR:
                return '# Development Plan\nImplement value() returning three.\n'
            if step_id == 'plan-review-r1-c1':
                return {'review_status': 'CHANGES_REQUIRED', 'summary': 'Clarify verification', 'findings': [{
                    'id': 'P1', 'impact': 'LOW', 'category': 'TESTING', 'disposition': 'PLAN_CHANGE_REQUIRED',
                    'plan_section': 'Verification', 'description': 'Add verification detail', 'evidence': ['app/tests/test_value.py'],
                    'required_action': 'State expected result', 'confidence': 1.0}],
                    'prior_findings': prior_findings_for(prompt)}
            return {'review_status': 'PASS', 'summary': 'Ready for human review', 'findings': [],
                    'prior_findings': prior_findings_for(prompt)}
        calls, output = self.drive(planning, transport, inputs, respond, 'plan-integration')
        self.assertEqual(output['workflow_outcome'], 'AWAITING_HUMAN_APPROVAL')
        self.assertEqual(output['review_rounds'], 2)
        self.assertIn((planning.CONTEXT_NORMALIZER, 'context-normalize-v1-repair-1'), calls)
        records = repo / 'agentic-sdlc-records/T-1'
        review = json.loads((records / 'plan-review.json').read_text())
        self.assertEqual(review['reviewed_plan_sha256'], output['plan_sha256'])
        # This is synthetic approval in an isolated test repo, not a user approval.
        subprocess.run([sys.executable, str(ROOT / '.agentic-sdlc/scripts/approve_plan.py'),
                        '--repository-root', str(repo), '--ticket-id', 'T-1', '--decision', 'APPROVED',
                        '--approved-by', 'test-fixture', '--reference', 'synthetic integration test'],
                       check=True, capture_output=True)
        return repo, git, records

    def edit_config(self, repo, change):
        # Edit the combined settings, then write each key back to its file: per-project keys to
        # agentic-sdlc-project.json, the rest to the common registry.
        registry_path, project_path = repo / '.agentic-sdlc/cao/specialists.json', repo / 'agentic-sdlc-project.json'
        config = {**json.loads(registry_path.read_text()), **json.loads(project_path.read_text())}
        change(config)
        keys = importlib.import_module('sdlc_workflows.source_config').PROJECT_KEYS
        project_path.write_text(json.dumps({'version': 1, **{k: config[k] for k in keys if k in config}}))
        registry_path.write_text(json.dumps({k: v for k, v in config.items() if k not in keys}))


class LifecycleIntegrationTest(DeliveryHarness, unittest.TestCase):
    def test_plan_delivery_repair_remediation_and_human_handoff(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))
            delivery, transport = load('deliver')
            # Exercise skill-selected verification with an actual local command;
            # the integration fixture has no AngularJS application or npm setup.
            def configure(config):
                config['verification']['angularjs'] = [[sys.executable, '-c', 'import runpy; assert runpy.run_path("app/value.py")["value"]() >= 2']]
                # A second source root that nobody creates: every git pathspec (implement, repair,
                # remediation) must skip it instead of failing.
                config['source_roots'] = ['app', 'extra/module']
                config['agent_settings'] = {'profiles': {'sdlc_pr_reviewer': {'model': 'opus'}}}
            self.edit_config(repo, configure)
            human = {'id': 'H1', 'file': 'app/value.py', 'location': 'value', 'category': 'AUTHN_AUTHZ',
                'impact': 'HIGH', 'confidence': .99, 'failure_scenario': 'Synthetic protected concern',
                'consequence': 'Needs human review', 'remediation_direction': 'Human must assess',
                'automation_eligibility': 'AUTO_FIX', 'reason': 'Agent claim must be overridden',
                'localized_and_bounded': True, 'deterministically_verifiable': True}
            auto = {**human, 'id': 'A1', 'category': 'CORRECTNESS', 'impact': 'MEDIUM',
                    'failure_scenario': 'Value is two, expected three'}
            def respond(agent, step_id, prompt):
                if agent == 'sdlc_code_supervisor':
                    return {'tasks': [{'id': 'T1', 'worker': 'developer', 'plan_reference': 'T1',
                        'instructions': 'Implement value', 'depends_on': [], 'skills': ['sdlc-angularjs-ui'], 'owns': ['app']}]}
                if agent == delivery.IMPLEMENTER:
                    # Real compile/test subprocesses reject the first implementation.
                    text = 'def value():\n    return 2\n' if step_id == 'implement-v1-repair-1' else 'invalid python !!!\n'
                    (repo / 'app/value.py').write_text(text)
                    return {'tasks_completed': ['T1'], 'files_changed': ['app/value.py'], 'assumptions': [], 'deviations': []}
                if agent == delivery.REMEDIATOR:
                    self.assertIn('"id": "A1"', prompt)
                    self.assertNotIn('"id": "H1"', prompt)
                    (repo / 'app/value.py').write_text('def value():\n    return 3\n')
                    return {'findings_addressed': ['A1'], 'files_changed': ['app/value.py'], 'assumptions': [], 'deviations': []}
                return {'summary': 'Synthetic review', 'findings': [auto, human] if step_id == 'pr-review-r1' else [human]}
            calls, output = self.drive(delivery, transport, {'repository_root': str(repo), 'ticket_id': 'T-1'}, respond, 'delivery-integration')
            self.assertEqual(output['workflow_outcome'], 'AWAITING_HUMAN_REVIEW',
                str(output) + '\n' + '\n'.join(p.read_text() for p in (repo / '.agentic-sdlc/runtime/T-1/delivery-integration/verification').glob('*repair*.log')))
            self.assertTrue(output['has_developer_required_findings'])
            self.assertFalse(output['has_auto_fix_findings'])
            self.assertEqual(output['remediation_rounds'], 1)
            self.assertEqual(output['pr_head_sha'], git('rev-parse', 'HEAD'))
            self.assertEqual(git('branch', '--show-current'), 'sdlc/T-1')
            self.assertIn((delivery.IMPLEMENTER, 'implement-v1-repair-1'), calls)
            self.assertIn(('sdlc_code_supervisor', 'dispatch-v1'), calls)
            self.assertIn((delivery.IMPLEMENTER, 'worker-T1'), calls)
            self.assertIn((delivery.IMPLEMENTER, 'integrate-v1'), calls)
            self.assertTrue((records / 'human-review-brief.md').exists())
            self.assertIn(output['pr_head_sha'], (records / 'pr-body.md').read_text())
            self.assertIn('**Task commits (hybrid, in merge order):**\n- T1: `', (records / 'pr-body.md').read_text())
            review = json.loads((records / 'pr-review-r2.json').read_text())
            self.assertEqual(review['findings'][0]['automation_eligibility'], 'DEVELOPER_REQUIRED')
            delivery_manifest = json.loads((records / 'delivery-manifest.json').read_text())
            self.assertEqual(len(delivery_manifest['verification']['commands']), 3)
            self.assertEqual(delivery_manifest['source_roots'], ['app', 'extra/module'])
            self.assertFalse((repo / 'extra').exists())
            # The declared model is recorded per run, per step and in the brief; other profiles stay unset.
            settings = delivery_manifest['agent_settings']
            self.assertEqual(settings['profiles'], {'sdlc_pr_reviewer': {
                'provider': 'claude_code', 'provider_from': 'unset', 'model': 'opus', 'model_from': 'profile'}})
            self.assertRegex(settings['project_file_sha256'], '^[0-9a-f]{64}$')
            self.assertIn('`sdlc_pr_reviewer`: provider `claude_code` (unset), model `opus` (profile)',
                          (records / 'human-review-brief.md').read_text())
            evidence = {p.name: json.loads(p.read_text()) for p in
                        (repo / '.agentic-sdlc/runtime/T-1/delivery-integration').rglob('*.agent-settings.json')}
            self.assertEqual(evidence['pr-review-r1.agent-settings.json']['model'], 'opus')
            self.assertIsNone(evidence['dispatch-v1.agent-settings.json']['model'])

    def test_remediation_without_source_changes_escalates_to_human_review(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))
            delivery, transport = load('deliver')
            evidence = {'id': 'A1', 'file': 'app/value.py', 'location': 'T7', 'category': 'TESTING',
                'impact': 'LOW', 'confidence': .9, 'failure_scenario': 'Flakiness loop was never run',
                'consequence': 'Unverified', 'remediation_direction': 'Run the loop',
                'automation_eligibility': 'AUTO_FIX', 'reason': 'Evidence missing',
                'localized_and_bounded': True, 'deterministically_verifiable': True}
            def respond(agent, step_id, prompt):
                if agent == 'sdlc_code_supervisor':
                    return {'tasks': [{'id': 'T1', 'worker': 'developer', 'plan_reference': 'T1',
                        'instructions': 'Implement value', 'depends_on': [], 'skills': [], 'owns': ['app']}]}
                if agent == delivery.IMPLEMENTER:
                    (repo / 'app/value.py').write_text('def value():\n    return 2\n')
                    return {'tasks_completed': ['T1'], 'files_changed': ['app/value.py'], 'assumptions': [], 'deviations': []}
                if agent == delivery.REMEDIATOR:
                    return {'findings_addressed': [], 'files_changed': [], 'assumptions': [],
                            'deviations': ['A1 needs commands this role cannot run.']}
                return {'summary': 'Synthetic review', 'findings': [evidence]}
            calls, output = self.drive(delivery, transport, {'repository_root': str(repo), 'ticket_id': 'T-1'}, respond, 'delivery-escalation')
            self.assertEqual(output['workflow_outcome'], 'AWAITING_HUMAN_REVIEW')
            self.assertEqual(output['escalated_findings'], ['A1'])
            self.assertTrue(output['has_developer_required_findings'])
            self.assertFalse(output['has_auto_fix_findings'])
            self.assertFalse(output['convergence_limit_reached'])
            # One review, one remediation attempt, no second review: nothing changed to re-review.
            self.assertEqual([c for c in calls if c[0] in (delivery.REMEDIATOR, delivery.PR_REVIEWER)],
                             [(delivery.PR_REVIEWER, 'pr-review-r1'), (delivery.REMEDIATOR, 'remediate-r1')])
            self.assertEqual(output['pr_head_sha'], git('rev-parse', 'HEAD'))
            self.assertEqual(git('log', '--format=%s', '-1'), '[T-1] T1: implement hybrid task')
            manifest = json.loads((records / 'delivery-manifest.json').read_text())
            self.assertEqual(manifest['state'], 'AWAITING_HUMAN_REVIEW')
            self.assertEqual(manifest['escalated_findings'], ['A1'])
            self.assertIsNone(manifest['remediation_history'][0]['commit_sha'])
            brief = (records / 'human-review-brief.md').read_text()
            self.assertIn('### 1. A1', brief)
            self.assertIn('A1 needs commands this role cannot run.', brief)
            self.assertIn('Automatically remediated: 0', brief)
            self.assertNotIn('applied additional fixes', brief)
            # The reviewer's own record stays as the reviewer wrote it.
            review = json.loads((records / 'pr-review-r1.json').read_text())
            self.assertEqual(review['findings'][0]['automation_eligibility'], 'AUTO_FIX')

    def test_delivery_rejects_changed_plan_before_any_agent_runs(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))
            (records / 'development-plan.md').write_text('Modified after approval')
            delivery, transport = load('deliver')
            with patch.object(delivery, 'get_inputs', return_value={'repository_root': str(repo), 'ticket_id': 'T-1'}), patch.object(transport, 'step') as step:
                with self.assertRaisesRegex(delivery.WorkflowContractError, 'changed since'):
                    delivery.main()
                step.assert_not_called()
            self.assertEqual(git('branch', '--show-current'), 'main')

    def test_planning_gives_the_source_roots_to_analyst_author_and_reviewer(self):
        with tempfile.TemporaryDirectory() as temp:
            prompts = []
            repo, git, records = self.plan(Path(temp), prompts,
                                           lambda config: config.update(source_roots=['app', 'extra/module']))
            line = 'Source roots (Delivery may create or change files only under these; the configuration is trusted): app, extra/module'
            for agent, step_id, prompt in prompts:
                with self.subTest(step=step_id):
                    if 'normaliz' in step_id:
                        self.assertNotIn('Source roots', prompt)
                        self.assertIn('for the Planning workflow', prompt)
                    else:
                        self.assertIn(line, prompt)
            self.assertEqual({p[1].split('-')[0] for p in prompts}, {'context', 'planning', 'plan'})
            manifest = json.loads((records / 'execution-manifest.json').read_text())
            self.assertEqual(manifest['source_roots'], ['app', 'extra/module'])
            self.assertEqual(manifest['agent_settings']['profiles'], {})  # nothing declared: every profile as before
            self.assertEqual(manifest['agent_settings']['default_provider'], 'claude_code')

    def test_planning_rejects_an_invalid_source_root_config_before_any_agent_runs(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, git = self.make_repo(Path(temp))
            self.edit_config(repo, lambda config: config.update(source_roots=['.git']))
            source = Path(temp) / 'sources'
            source.mkdir()
            planning, transport = load('dev_plan')
            inputs = {'repository_root': str(repo), 'ticket_id': 'T-1', 'source_dir': str(source),
                      'baseline_sha': git('rev-parse', 'HEAD')}
            with patch.object(planning, 'get_inputs', return_value=inputs), patch.object(transport, 'step') as step:
                with self.assertRaisesRegex(planning.WorkflowContractError, 'source_roots'):
                    planning.main()
                step.assert_not_called()

    def test_delivery_rejects_an_invalid_source_root_config_before_any_agent_runs(self):
        for change in (lambda r: r.update(source_roots=['.git']),
                       lambda r: r.update(write_profiles={'sdlc_code_supervisor': None}),
                       lambda r: r.update(source_roots=['app'], write_profiles={'sdlc_implementer': ['elsewhere']})):
            with tempfile.TemporaryDirectory() as temp:
                repo, git, records = self.plan(Path(temp))
                self.edit_config(repo, change)
                delivery, transport = load('deliver')
                with patch.object(delivery, 'get_inputs', return_value={'repository_root': str(repo), 'ticket_id': 'T-1'}), patch.object(transport, 'step') as step:
                    with self.assertRaises(delivery.WorkflowContractError):
                        delivery.main()
                    step.assert_not_called()
                self.assertEqual(git('branch', '--show-current'), 'main')
                self.assertFalse((records / 'delivery-manifest.json').exists())

    def test_single_mode_verifies_with_the_registry_application_suite(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))
            suite = [[sys.executable, '-c', 'import runpy; assert runpy.run_path("app/value.py")["value"]() >= 2']]
            self.edit_config(repo, lambda r: r['verification'].update(application=suite))
            delivery, transport = load('deliver')

            def respond(agent, step_id, prompt):
                if agent == delivery.IMPLEMENTER:
                    (repo / 'app/value.py').write_text('def value():\n    return 2\n')
                    return {'tasks_completed': ['T1'], 'files_changed': ['app/value.py'], 'assumptions': [], 'deviations': []}
                return {'summary': 'Synthetic review', 'findings': []}
            calls, output = self.drive(delivery, transport, {'repository_root': str(repo), 'ticket_id': 'T-1',
                                                             'implementation_mode': 'single'}, respond, 'delivery-single')
            self.assertEqual(output['workflow_outcome'], 'AWAITING_HUMAN_REVIEW')
            manifest = json.loads((records / 'delivery-manifest.json').read_text())
            self.assertEqual(manifest['implementation_mode'], 'single')
            self.assertEqual([c['command'] for c in manifest['verification']['commands']], suite)
            self.assertNotIn('sdlc_code_supervisor', [agent for agent, _ in calls])

    def test_core_rules_apply_without_project_rules(self):
        self.core_rules = True
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))
            suite = [[sys.executable, '-c', 'import runpy; assert runpy.run_path("app/value.py")["value"]() >= 2']]
            self.edit_config(repo, lambda r: r['verification'].update(application=suite))
            delivery, transport = load('deliver')
            prompts = {}
            core = ['CORE-1', 'CORE-2', 'CORE-3', 'CORE-4']

            def respond(agent, step_id, prompt):
                prompts[step_id] = prompt
                if agent == delivery.IMPLEMENTER:
                    (repo / 'app/value.py').write_text('def value():\n    return 2\n')
                    return {'tasks_completed': ['T1'], 'files_changed': ['app/value.py'], 'assumptions': [], 'deviations': []}
                if step_id == 'standards-review-r1-b1':
                    return {'rules': [{'id': rule_id, 'files': [{'path': 'app/value.py', 'status': 'NOT_VIOLATED', 'finding_ids': []}]}
                                      for rule_id in core], 'findings': [], 'coverage_gaps': []}
                return {'summary': 'Synthetic review', 'findings': []}
            calls, output = self.drive(delivery, transport, {'repository_root': str(repo), 'ticket_id': 'T-1',
                                                             'implementation_mode': 'single'}, respond, 'delivery-core')
            self.assertEqual(output['workflow_outcome'], 'AWAITING_HUMAN_REVIEW')
            self.assertEqual(sorted(step for _, step in calls if 'review' in step), ['pr-review-r1', 'standards-review-r1-b1'])
            index = prompts['standards-review-r1-b1'].rsplit('```', 1)[1]
            for rule_id in core:
                self.assertIn(rule_id, index)
            implementer = next(prompt for step, prompt in prompts.items() if 'implement' in step)
            self.assertIn('CORE-1 [MANDATORY] Maintainability. No change-history comments in the code', implementer)
            self.assertIn('CORE-3 [NICE-TO-HAVE] Reusability.', implementer)
            review = json.loads((records / 'pr-review-r1.json').read_text())
            self.assertEqual(review['standards']['verdicts'], {rule_id: 'NOT_VIOLATED' for rule_id in core})
            standards = json.loads((records / 'delivery-manifest.json').read_text())['standards']
            self.assertEqual(standards['files'], [])
            self.assertEqual([f['path'] for f in standards['core']['files']], ['core:core_rules/maintainability.md'])
            self.assertEqual(standards['core']['disabled'], [])

    def test_project_rules_are_reviewed_beside_the_pr_reviewer_and_later_rounds_review_only_changed_files(self):
        rule = """## {id} - [{level}] Readability. Rule {id}

### Applicable files

- `{glob}`

### Rule description

Text.

### Why we have the rule

Text.

### Examples: bad

Text.

### Examples: good

Text.
"""
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))
            (repo / 'agentic-sdlc-pr-review-kb').mkdir()
            (repo / 'agentic-sdlc-pr-review-kb/rules.md').write_text('# Rules\n\n' + '\n'.join([
                rule.format(id='R-1', level='MANDATORY', glob='app/value.py'),
                rule.format(id='R-2', level='NICE-TO-HAVE', glob='app/other.py'),
                rule.format(id='R-3', level='MANDATORY', glob='app/ui/**/*.js')]))
            suite = [[sys.executable, '-c', 'import runpy; assert runpy.run_path("app/value.py")["value"]() >= 2']]
            def configure(config):
                config['verification'].update(application=suite)
                config['review_knowledge'] = {'files': ['agentic-sdlc-pr-review-kb/rules.md']}
            self.edit_config(repo, configure)
            delivery, transport = load('deliver')
            prompts = {}

            def finding(fid, ref, path, line, impact, eligibility):
                return {'id': fid, 'standard_ref': ref, 'file': path, 'line_start': line, 'line_end': line,
                        'location': f'line {line}', 'category': 'STYLE', 'impact': impact, 'confidence': 0.95,
                        'failure_scenario': 'abbreviated name', 'consequence': 'harder to read',
                        'related_acceptance_criterion': None, 'remediation_direction': 'use a full name',
                        'localized_and_bounded': True, 'deterministically_verifiable': True,
                        'automation_eligibility': eligibility, 'reason': 'a rename'}

            def respond(agent, step_id, prompt):
                prompts[step_id] = prompt
                if agent == delivery.IMPLEMENTER:
                    (repo / 'app/value.py').write_text('def value():\n    v = 2\n    return v\n')
                    (repo / 'app/other.py').write_text('def oth():\n    return 1\n')
                    return {'tasks_completed': ['T1'], 'files_changed': ['app/value.py', 'app/other.py'], 'assumptions': [], 'deviations': []}
                if agent == delivery.REMEDIATOR:
                    self.assertIn('STD-r1-b1:N1', prompt)
                    self.assertNotIn('N2', prompt)
                    (repo / 'app/value.py').write_text('def value():\n    result = 2\n    return result\n')
                    return {'findings_addressed': ['STD-r1-b1:N1'], 'files_changed': ['app/value.py'], 'assumptions': [], 'deviations': []}
                if step_id == 'standards-review-r1-b1':
                    return {'rules': [{'id': 'R-1', 'files': [{'path': 'app/value.py', 'status': 'VIOLATED', 'finding_ids': ['N1', 'N3']}]},
                                      {'id': 'R-2', 'files': [{'path': 'app/other.py', 'status': 'VIOLATED', 'finding_ids': ['N2']}]}],
                            'findings': [finding('N1', 'R-1', 'app/value.py', 2, 'LOW', 'AUTO_FIX'),
                                         finding('N2', 'R-2', 'app/other.py', 1, 'MEDIUM', 'AUTO_FIX'),
                                         finding('N3', 'R-1', 'app/value.py', 1, 'LOW', 'AUTO_FIX')],
                            'coverage_gaps': []}
                if step_id.startswith('standards-review-r2-b1'):
                    # No verdict for app/value.py, also after the repair turn: the last attempt records it as a gap.
                    return {'rules': [{'id': 'R-1', 'files': []}], 'findings': [], 'coverage_gaps': []}
                return {'summary': 'Synthetic review', 'findings': []}
            calls, output = self.drive(delivery, transport, {'repository_root': str(repo), 'ticket_id': 'T-1',
                                                             'implementation_mode': 'single'}, respond, 'delivery-rules')
            self.assertEqual(output['workflow_outcome'], 'AWAITING_HUMAN_REVIEW')
            self.assertEqual(sorted(step for _, step in calls if 'review' in step),
                             ['pr-review-r1', 'pr-review-r2', 'standards-review-r1-b1', 'standards-review-r2-b1',
                              'standards-review-r2-b1-repair-1'])
            self.assertIn('app/value.py has none', prompts['standards-review-r2-b1-repair-1'])
            index = prompts['standards-review-r1-b1'].rsplit('```', 1)[1]
            self.assertIn('R-1 [MANDATORY]', index)
            self.assertIn('R-2 [NICE-TO-HAVE]', index)
            self.assertNotIn('R-3', prompts['standards-review-r1-b1'])
            self.assertNotIn('R-2 [', prompts['standards-review-r2-b1'].rsplit('```', 1)[1])
            first = json.loads((records / 'pr-review-r1.json').read_text())
            n1 = next(f for f in first['findings'] if f['id'] == 'STD-r1-b1:N1')
            self.assertEqual((n1['impact'], n1['automation_eligibility']), ('LOW', 'AUTO_FIX'))
            self.assertEqual(sorted((s['standard_ref'], s['suggestion_reason'].split(':')[0]) for s in first['suggestions']),
                             [('R-1', 'Outside the lines this diff adds'), ('R-2', 'NICE-TO-HAVE rule R-2')])
            last = json.loads((records / 'pr-review-r2.json').read_text())
            self.assertEqual(last['standards']['reviewed'], ['R-1'])
            self.assertEqual(last['standards']['carried'], ['R-2'])
            self.assertEqual(last['standards']['verdicts'], {'R-1': 'NOT_ASSESSED', 'R-2': 'VIOLATED'})
            self.assertEqual(last['standards']['file_verdicts'], {'R-1': {'app/value.py': 'NOT_ASSESSED'},
                                                                  'R-2': {'app/other.py': 'VIOLATED'}})
            self.assertEqual(last['standards']['not_assessed'], ['R-1 in app/value.py'])
            self.assertEqual(first['standards']['batches'], [{'rules': ['R-1', 'R-2'], 'files': ['app/other.py', 'app/value.py']}])
            self.assertEqual([(s['standard_ref'], s['carried_from_round']) for s in last['suggestions']], [('R-2', 1)])
            self.assertFalse(last['has_auto_fix'])
            manifest = json.loads((records / 'delivery-manifest.json').read_text())
            self.assertEqual([r['round'] for r in manifest['standards']['rounds']], [1, 2])
            self.assertEqual(manifest['standards']['rounds'][0]['skipped'], ['R-3'])
            # Step 5: the authors get the rules that can apply to what they write.
            self.assertIn('- R-1 [MANDATORY]', prompts['implement-v1'])
            self.assertIn('- R-2 [NICE-TO-HAVE]', prompts['implement-v1'])
            self.assertIn('knowledge/authors/rules/<RULE-ID>.md', prompts['implement-v1'])
            self.assertIn('- R-1 [MANDATORY]', prompts['remediate-r1'])
            self.assertNotIn('- R-2 [', prompts['remediate-r1'])
            self.assertNotIn('- R-3 [', prompts['remediate-r1'])
            brief = (records / 'human-review-brief.md').read_text()
            self.assertIn('## Review rules (core and project)', brief)
            self.assertIn('Suggestions (optional, never fixed automatically): 1', brief)
            self.assertIn('- R-1 in app/value.py', brief)
            self.assertIn('Reviewer note: The reviewer gave rule R-1 no verdict for app/value.py: not assessed', brief)

    def test_single_mode_needs_an_application_suite(self):
        with tempfile.TemporaryDirectory() as temp:
            repo, git, records = self.plan(Path(temp))

            def rename(registry):
                registry['verification']['tests-only'] = registry['verification'].pop('application')
                registry['workers']['developer']['verification'] = ['tests-only']
            self.edit_config(repo, rename)
            delivery, transport = load('deliver')
            with patch.object(delivery, 'get_inputs', return_value={'repository_root': str(repo), 'ticket_id': 'T-1', 'implementation_mode': 'single'}), patch.object(transport, 'step') as step:
                with self.assertRaisesRegex(delivery.WorkflowContractError, "'application' verification suite"):
                    delivery.main()
                step.assert_not_called()


if __name__ == '__main__':
    unittest.main()

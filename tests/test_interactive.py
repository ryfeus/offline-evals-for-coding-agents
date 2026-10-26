"""Regression checks for dataset jobs and opt-in explanation judging; no model calls."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import run_interactive  # noqa: E402
import run_interactive_benchmark as runner  # noqa: E402


@pytest.mark.parametrize('model', runner.MODELS)
@pytest.mark.parametrize('task', [None, *runner.TASKS])
def test_request_keeps_dataset_and_optional_filter(model, task):
    request = runner.build_request(model, 'test', task)
    command = request['command']
    assert command[command.index('-p') + 1] == str(runner.BENCHMARK)
    assert command[command.index('-c') + 1].endswith(f'{runner.MODELS[model][0]}.yaml')
    assert request['tasks'] == ([task] if task else list(runner.TASKS))
    if task:
        assert command[command.index('-i') + 1] == task
    else:
        assert '-i' not in command
    assert request['user_model'] == 'us.anthropic.claude-sonnet-5-5'


def make_job(tmp_path, monkeypatch, tasks, *, source='benchmark', exception=None):
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    job = tmp_path / 'job'
    for index, task in enumerate(tasks):
        trial = job / f'{task}__{index}'
        trial.mkdir(parents=True)
        (trial / 'result.json').write_text(json.dumps({
            'task_name': task, 'source': source, 'exception_info': exception,
            'verifier_result': {'rewards': {'reward': 0 if index == 0 else 1}},
        }))
        (trial / 'dialogue.md').write_text(f'Dialogue for {task}')
    job.mkdir(exist_ok=True)
    return job


@pytest.mark.parametrize('skip_judge', [True, False])
def test_collect_full_dataset_by_recorded_task(tmp_path, monkeypatch, skip_judge):
    job = make_job(tmp_path, monkeypatch, list(reversed(runner.TASKS)))
    judged = []
    monkeypatch.setattr(runner, 'judge', judged.append)
    trials = runner.collect_trials(job, runner.TASKS, skip_judge=skip_judge)
    assert {trial['task'] for trial in trials} == set(runner.TASKS)
    assert all(trial['dialogue'] and trial['result'] for trial in trials)
    assert sum(trial['reward']['rewards']['reward'] for trial in trials) == 2
    assert [path.name for path in judged] == ([] if skip_judge else ['missing-refunds__0'])
    assert runner.job_succeeded({'trials': trials, 'tasks': runner.TASKS, 'exit_code': 0})


@pytest.mark.parametrize('tasks', [[], ['daily-breakdown'],
                                  ['daily-breakdown', 'daily-breakdown', 'missing-refunds'],
                                  [*runner.TASKS, 'missing-refunds']])
def test_missing_or_duplicate_tasks_fail_before_judging(tmp_path, monkeypatch, tasks):
    job = make_job(tmp_path, monkeypatch, tasks)
    monkeypatch.setattr(runner, 'judge', lambda _: pytest.fail('Must validate tasks first'))
    with pytest.raises(RuntimeError, match='Expected tasks'):
        runner.collect_trials(job, runner.TASKS)


def test_filtered_collection_and_wrong_dataset(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, ['partial-refund'], source='other')
    with pytest.raises(RuntimeError, match='Unexpected dataset'):
        runner.collect_trials(job, ['partial-refund'], skip_judge=True)


def test_infrastructure_failure_is_retained_and_not_judged(tmp_path, monkeypatch):
    job = make_job(tmp_path, monkeypatch, ['missing-refunds'], exception={'message': 'failure'})
    monkeypatch.setattr(runner, 'judge', lambda _: pytest.fail('Do not judge failed trial'))
    trials = runner.collect_trials(job, ['missing-refunds'])
    assert trials[0]['exception'] == {'message': 'failure'}
    assert not runner.job_succeeded({'trials': trials, 'tasks': ['missing-refunds'], 'exit_code': 0})
    assert not runner.job_succeeded({'error': 'Missing results'})


@pytest.mark.parametrize('agent,model', [('luna', 'luna-6'), ('codex', 'sol-6.1'),
                                        ('haiku', 'haiku-5.5'), ('claude-code', 'sonnet-5.5')])
@pytest.mark.parametrize('task', ['all', 'partial-refund'])
def test_convenience_runner_starts_one_job(tmp_path, monkeypatch, agent, model, task):
    commands = []
    monkeypatch.setattr(sys, 'argv', ['run_interactive.py', task, '--agent', agent, '--skip-judge'])
    monkeypatch.setattr(run_interactive.subprocess, 'run',
                        lambda command, **kwargs: commands.append(command))
    run_interactive.main()
    assert len(commands) == 1
    command = commands[0]
    assert model in command and '--skip-judge' in command
    assert ('--task' in command) == (task != 'all')
    if task != 'all':
        assert command[command.index('--task') + 1] == task


def test_luna_only_selects_one_coding_agent_with_sonnet_user_and_no_judge(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'ROOT', tmp_path)
    monkeypatch.setattr(runner, 'source_hash', lambda: 'checked')
    monkeypatch.setattr(runner.os, 'environ', dict(runner.os.environ))
    monkeypatch.setattr(runner, 'aws_credentials', lambda: {
        'AWS_ACCESS_KEY_ID': 'test-access-value',
        'AWS_SECRET_ACCESS_KEY': 'test-secret-value',
        'AWS_SESSION_TOKEN': 'test-session-value',
    })
    (tmp_path / 'runs').mkdir()
    (tmp_path / 'runs/gate.json').write_text(json.dumps({
        'status': 'passed', 'source_sha256': 'checked',
    }))
    (tmp_path / 'configs/interactive').mkdir(parents=True)
    (tmp_path / 'configs/interactive/luna.yaml').write_text('# test config')
    calls = []

    def check_output(command, **kwargs):
        calls.append(command)
        if '--print-config' in command:
            return json.dumps({
                'agents': [{'model_name': 'us.openai.gpt-6-luna'}],
                'user_agent': {'model_name': 'us.anthropic.claude-sonnet-5-5',
                               'user_persona_path': 'benchmark/persona.md'},
            })
        assert command[:3] == ['aws', 'bedrock', 'get-inference-profile']
        model = command[command.index('--inference-profile-identifier') + 1]
        assert model in {'us.openai.gpt-6-luna', 'us.anthropic.claude-sonnet-5-5'}
        return json.dumps({'id': model, 'status': 'ACTIVE'})

    def run(command, **kwargs):
        calls.append(command)
        assert '-i' not in command
        job = tmp_path / 'runs' / command[command.index('--job-name') + 1]
        for task in runner.TASKS:
            trial = job / f'{task}__test'
            trial.mkdir(parents=True)
            (trial / 'result.json').write_text(json.dumps({
                'task_name': task, 'source': 'benchmark', 'exception_info': None,
                'verifier_result': {'rewards': {'reward': 1}},
            }))
        return runner.subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(runner.subprocess, 'check_output', check_output)
    monkeypatch.setattr(runner.subprocess, 'run', run)
    monkeypatch.setattr(runner, 'judge', lambda _: pytest.fail('Luna-only run called Sonnet judge'))
    monkeypatch.setattr(sys, 'argv', ['run_interactive_benchmark.py', 'luna-6', 'luna-6',
                                     '--skip-judge'])
    runner.main()
    summary = json.loads(next((tmp_path / 'runs').glob('interactive-*.json')).read_text())
    assert len(summary['jobs']) == len(summary['planned_jobs']) == 1
    assert len(summary['jobs'][0]['trials']) == 3
    assert summary['skip_judge'] is True
    assert len(calls) == 4  # One print-config, two role availability checks, one Harbor job.


@pytest.mark.parametrize('model,config,harness,version', [
    ('us.openai.gpt-6-luna', 'luna', 'codex', '0.162.1'),
    ('us.openai.gpt-6.1-sol', 'codex', 'codex', '0.162.1'),
    ('us.anthropic.claude-haiku-5-5', 'haiku', 'claude-code', '2.1.296'),
    ('us.anthropic.claude-sonnet-5-5', 'claude-code', 'claude-code', '2.1.296'),
])
def test_checked_in_models_and_identical_sonnet_user(model, config, harness, version):
    folder = Path(__file__).resolve().parents[1] / 'configs/interactive'
    agent, user = (folder / f'{config}.yaml').read_text().split('user_agent:\n', 1)
    assert f'- name: {harness}\n' in agent
    assert f'  model_name: {model}\n' in agent
    assert f'    version: {version}\n' in agent
    assert user == (folder / 'haiku.yaml').read_text().split('user_agent:\n', 1)[1]
    for setting in ('  name: claude-code', '  model_name: us.anthropic.claude-sonnet-5-5',
                    '  user_persona_path: benchmark/persona.md', '    version: 2.1.296',
                    '    reasoning_effort: medium', "    max_budget_usd: '5'",
                    '    max_turns: 60', '  override_timeout_sec: 1200', '    kind: acp'):
        assert setting + '\n' in user

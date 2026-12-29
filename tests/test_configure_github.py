"""Contract tests for the script that sets up a repository on GitHub.

The script names workflow files, their events, and the required check, which a later
edit to a workflow could change without the script noticing. The rest runs the script
against a stub `gh`, which applies the script's own `--jq` filters to sample payloads.
"""

__all__ = ()

import json
import os
import re
import subprocess
import typing
from pathlib import Path
from textwrap import dedent

import yaml

_ROOT = Path(__file__).resolve().parents[1]
_SCRIPT = _ROOT / 'scripts/configure-github.sh'
_TEXT = _SCRIPT.read_text(encoding='utf-8')
_REPO = 'octo/project'


def _constant(name: str) -> str:
    """Return the value of one single-quoted constant in the script."""
    found = re.search(rf"^{name}='([^']*)'$", _TEXT, re.MULTILINE)
    assert found is not None
    return found[1]


_POLICIES = [line.split('|') for line in _constant('POLICIES').splitlines()]

_BLANK: dict[str, typing.Any] = {
    f'repos/{_REPO}': {
        'permissions': {'admin': True},
        'visibility': 'public',
        'default_branch': 'main',
        'allow_auto_merge': False,
        'allow_squash_merge': True,
    },
    f'repos/{_REPO}/actions/permissions/workflow': {
        'default_workflow_permissions': 'read',
        'can_approve_pull_request_reviews': False,
    },
    f'repos/{_REPO}/labels': [{'name': 'bug'}],
    f'repos/{_REPO}/rules/branches/main': [],
    f'repos/{_REPO}/rulesets': [],
    f'repos/{_REPO}/actions/policies': {'policies': []},
    f'repos/{_REPO}/actions/variables': {'variables': []},
    'after': {'allow_auto_merge': True, 'allow_squash_merge': True},
}
"""What GitHub answers for a new public repository, by endpoint or `after` a change."""

_READY: dict[str, typing.Any] = {
    **_BLANK,
    f'repos/{_REPO}': {**_BLANK[f'repos/{_REPO}'], 'allow_auto_merge': True},
    f'repos/{_REPO}/actions/permissions/workflow': {
        'can_approve_pull_request_reviews': True
    },
    f'repos/{_REPO}/labels': [{'name': _constant('KILL_SWITCH')}],
    f'repos/{_REPO}/rules/branches/main': [
        {'type': 'deletion'},
        {
            'type': 'pull_request',
            'parameters': {
                'required_approving_review_count': 1,
                'dismiss_stale_reviews_on_push': True,
            },
        },
        {
            'type': 'required_status_checks',
            'parameters': {
                'required_status_checks': [{'context': _constant('REQUIRED_CHECK')}]
            },
        },
    ],
    f'repos/{_REPO}/rulesets': [{'name': _constant('RULESET')}],
    f'repos/{_REPO}/actions/policies': {
        'policies': [
            {'id': number, 'name': name}
            for number, (name, _, _) in enumerate(_POLICIES, 1)
        ]
    },
    **{
        f'repos/{_REPO}/actions/policies/{number}': {
            'enforcement': 'active',
            'conditions': {'workflow_path': {'include': files.split(',')}},
            'rules': [
                {
                    'type': 'restrict_action_events',
                    'parameters': {'allowed_events': events.split(',')},
                }
            ],
        }
        for number, (_, events, files) in enumerate(_POLICIES, 1)
    },
}
"""What GitHub answers once everything is set up."""


class _Run(typing.NamedTuple):
    """One finished run of the script and the changes it asked GitHub for."""

    code: int
    output: str
    writes: list[tuple[str, typing.Any]]


def _run(tmp_path: Path, answers: dict[str, typing.Any], *options: str) -> _Run:
    """Run the script against a stub `gh` that answers reads and records writes."""
    stub = tmp_path / 'gh'
    stub.write_text(
        dedent('''\
            #!/usr/bin/env python3
            """Answer a read from ANSWERS; append a write to WRITES."""
            import json
            import os
            import subprocess
            import sys

            args = sys.argv[1:]
            endpoint = next(arg for arg in args if arg.startswith("repos/"))
            key = endpoint
            if {"-X", "-f", "--input"} & set(args):
                key = "after"
                fields = [arg for arg in args if "=" in arg]
                body = json.load(sys.stdin) if "--input" in args else fields
                with open(os.environ["WRITES"], "a", encoding="utf-8") as writes:
                    writes.write(json.dumps([endpoint, body]) + "\\n")
            if "--jq" in args:
                answer = json.loads(os.environ["ANSWERS"])[key]
                if answer is None:
                    raise SystemExit("gh: HTTP 403")
                query = args[args.index("--jq") + 1]
                subprocess.run(["jq", "-r", query], input=json.dumps(answer), text=True,
                               check=True)
            '''),
        encoding='utf-8',
    )
    stub.chmod(0o755)
    writes = tmp_path / 'writes'
    writes.write_text('', encoding='utf-8')
    result = subprocess.run(  # noqa: S603 -- the repository's own script
        [str(_SCRIPT), '--repo', _REPO, *options],
        env={
            **os.environ,
            'PATH': f'{tmp_path}{os.pathsep}{os.environ["PATH"]}',
            'ANSWERS': json.dumps(answers),
            'WRITES': str(writes),
        },
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    lines = writes.read_text(encoding='utf-8').splitlines()
    return _Run(
        result.returncode,
        result.stdout + result.stderr,
        [tuple(json.loads(line)) for line in lines],
    )


def test_the_policies_cover_every_workflow_github_blocks() -> None:
    """A policy blocks the events it omits, so each lists all its workflows' events."""
    blocked = {}
    for path in (_ROOT / '.github/workflows').glob('*.y*ml'):
        # YAML 1.1 reads the key `on` as true.
        events = yaml.safe_load(path.read_text(encoding='utf-8'))[True]
        if 'pull_request_target' in events:
            blocked[path.relative_to(_ROOT).as_posix()] = set(events)
    policies = [
        (set(events.split(',')), files.split(',')) for _, events, files in _POLICIES
    ]

    assert sorted(path for _, files in policies for path in files) == sorted(blocked)
    for events, files in policies:
        assert events == set().union(*(blocked[path] for path in files))


def test_the_ruleset_requires_the_check_ci_reports() -> None:
    """A required check that nothing reports blocks every pull request."""
    jobs = yaml.safe_load(
        (_ROOT / '.github/workflows/CI.yml').read_text(encoding='utf-8')
    )['jobs']

    assert jobs['run-ci']['name'] == _constant('REQUIRED_CHECK')


def test_a_new_repository_gets_everything(tmp_path: Path) -> None:
    """Each missing setting leads to one change."""
    run = _run(tmp_path, _BLANK, '--yes')
    bodies = dict(run.writes)
    rules = {
        rule['type']: rule['parameters']
        for rule in bodies[f'repos/{_REPO}/rulesets']['rules']
    }
    policies = [
        body for path, body in run.writes if path == f'repos/{_REPO}/actions/policies'
    ]

    assert run.code == 0, run.output
    assert len(run.writes) == 4 + len(_POLICIES)
    assert rules['pull_request']['required_approving_review_count'] == 1
    assert rules['pull_request']['dismiss_stale_reviews_on_push'] is True
    assert [policy['name'] for policy in policies] == [name for name, _, _ in _POLICIES]


def test_a_configured_repository_is_left_alone(tmp_path: Path) -> None:
    """A second run finds nothing to add."""
    run = _run(tmp_path, _READY, '--yes')

    assert (run.code, run.writes) == (0, []), run.output


def test_nothing_changes_without_consent(tmp_path: Path) -> None:
    """A dry run only lists, and a run that cannot ask refuses."""
    dry = _run(tmp_path, _BLANK, '--dry-run')
    unasked = _run(tmp_path, _BLANK)

    assert (dry.code, dry.writes) == (0, []), dry.output
    assert (unasked.code, unasked.writes) == (1, []), unasked.output
    assert 'Pass --yes' in unasked.output


def test_a_private_repository_gets_no_policy(tmp_path: Path) -> None:
    """GitHub blocks the event by default in public repositories only."""
    private = {**_BLANK[f'repos/{_REPO}'], 'visibility': 'private'}
    run = _run(tmp_path, {**_BLANK, f'repos/{_REPO}': private}, '--yes')

    assert run.code == 0, run.output
    assert f'repos/{_REPO}/actions/policies' not in dict(run.writes)


def test_an_existing_ruleset_or_policy_that_falls_short_is_reported(
    tmp_path: Path,
) -> None:
    """Either may hold rules the script knows nothing about, so it changes neither."""
    policy = f'repos/{_REPO}/actions/policies/1'
    short = {
        **_READY,
        f'repos/{_REPO}/rules/branches/main': [],
        policy: {**_READY[policy], 'enforcement': 'disabled'},
    }
    run = _run(tmp_path, short, '--yes')

    assert (run.code, run.writes) == (1, []), run.output
    assert f"the ruleset '{_constant('RULESET')}' must require" in run.output
    assert f"the Actions policy '{_POLICIES[0][0]}' must be active" in run.output


def test_unreadable_rules_add_no_ruleset(tmp_path: Path) -> None:
    """GitHub refuses rulesets on some plans, and the rest is still set up."""
    run = _run(
        tmp_path, {**_BLANK, f'repos/{_REPO}/rules/branches/main': None}, '--yes'
    )

    assert run.code == 1, run.output
    assert f'repos/{_REPO}/rulesets' not in dict(run.writes)
    assert f'repos/{_REPO}/labels' in dict(run.writes)


def test_a_setting_github_leaves_off_is_a_failure(tmp_path: Path) -> None:
    """GitHub can accept a change and not make it, which must not read as added."""
    kept = {'allow_auto_merge': False, 'allow_squash_merge': True}
    run = _run(tmp_path, {**_BLANK, 'after': kept}, '--yes')

    assert run.code == 1, run.output
    assert 'Failed: merging' in run.output
    assert 'Added: ruleset' in run.output

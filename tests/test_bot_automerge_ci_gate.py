"""Contract tests for the step that holds bot auto-merge unless CI is required.

Auto-merge waits only for the checks the base branch requires, so bot-automerge.yml
arms it only after this step confirms the base branch requires CI. Each test reads the
step from the workflow, or runs its shell body against a stub `gh` that answers with
sample API payloads put through the step's own `--jq` filters.
"""

__all__ = ()

import json
import os
import subprocess
from pathlib import Path
from textwrap import dedent

import pytest
import yaml

_WORKFLOW = Path(__file__).resolve().parents[1] / '.github/workflows/bot-automerge.yml'
_STEPS = yaml.safe_load(_WORKFLOW.read_text(encoding='utf-8'))['jobs']['bot-automerge'][
    'steps'
]
_GATE = next(step for step in _STEPS if step.get('id') == 'ci-required')

_RULES_CI = json.dumps(
    [
        {'type': 'pull_request', 'parameters': {'required_approving_review_count': 1}},
        {
            'type': 'required_status_checks',
            'parameters': {
                'required_status_checks': [{'context': 'Run CI (3.13)'}],
                'strict_required_status_checks_policy': True,
            },
        },
    ]
)
_RULES_NONE = json.dumps(
    [{'type': 'pull_request', 'parameters': {'required_approving_review_count': 1}}]
)
_BRANCH_LINT = json.dumps(
    {
        'name': 'main',
        'protected': True,
        'protection': {
            'enabled': True,
            'required_status_checks': {
                'enforcement_level': 'everyone',
                'contexts': ['lint'],
            },
        },
    }
)
_BRANCH_OPEN = json.dumps({'name': 'main', 'protected': False})


def _stub_gh(tmp_path: Path) -> Path:
    """Write a stub `gh` that answers the two reads the step makes.

    Each read prints what the real `gh` would: the step's `--jq` filter applied, with
    `jq -r`, to the payload in `FAKE_RULES` or `FAKE_BRANCH`. A payload of `fail`
    makes that read exit non-zero, as a refused request does.

    Returns:
        The directory holding the stub.
    """
    stub_dir = tmp_path / 'bin'
    stub_dir.mkdir()
    stub = stub_dir / 'gh'
    stub.write_text(
        dedent('''\
            #!/usr/bin/env python3
            """Answer only the reads the gate step makes; reject the rest."""
            import os
            import subprocess
            import sys

            args = sys.argv[1:]
            repo = os.environ["GH_REPO"]
            base = os.environ["BASE_REF"]
            if args[:4] == ["api", "--paginate", f"repos/{repo}/rules/branches/{base}",
                            "--jq"] and len(args) == 5:
                payload = os.environ["FAKE_RULES"]
            elif args[:3] == ["api", f"repos/{repo}/branches/{base}", "--jq"] and (
                len(args) == 4
            ):
                payload = os.environ["FAKE_BRANCH"]
            else:
                raise SystemExit(f"fake gh: unexpected call: {args}")
            if payload == "fail":
                raise SystemExit("HTTP 502")
            subprocess.run(["jq", "-r", args[-1]], input=payload, text=True, check=True)
            '''),
        encoding='utf-8',
    )
    stub.chmod(0o755)
    return stub_dir


def _run_gate(
    tmp_path: Path, *, rules: str, branch: str, expected: str = ''
) -> tuple[subprocess.CompletedProcess[str], str]:
    """Run the real step against the stub, with each payload as JSON or `fail`.

    Returns:
        The finished step, and what it wrote to `GITHUB_OUTPUT`.
    """
    output = tmp_path / 'output'
    output.write_text('', encoding='utf-8')
    result = subprocess.run(  # noqa: S603 -- the workflow's own step, run as written
        ['bash', '-c', _GATE['run']],  # noqa: S607 -- PATH
        env={
            **os.environ,
            'PATH': f'{_stub_gh(tmp_path)}{os.pathsep}{os.environ["PATH"]}',
            'GH_REPO': 'michen00/template',
            'BASE_REF': 'main',
            'EXPECTED': expected,
            'FAKE_RULES': rules,
            'FAKE_BRANCH': branch,
            'GITHUB_OUTPUT': str(output),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    return result, output.read_text(encoding='utf-8')


def test_arming_waits_for_the_gate_which_runs_only_for_an_eligible_update() -> None:
    """The arming step needs the gate's verdict, and the gate reads no PR text.

    Its inputs come through `env`, so the variable and the base branch's name never
    become part of the script.
    """
    arm = _STEPS[_STEPS.index(_GATE) + 1]

    assert _GATE['if'] == "steps.eligible.outputs.should_merge == 'true'"
    assert arm['name'] == 'Re-check the kill switch, then approve and arm'
    assert arm['if'] == "steps.ci-required.outputs.required == 'true'"
    assert _GATE['env'] == {
        'GH_TOKEN': '${{ github.token }}',
        'BASE_REF': '${{ github.event.pull_request.base.ref }}',
        'EXPECTED': '${{ vars.BOT_AUTOMERGE_REQUIRED_CHECKS }}',
    }


def test_a_check_a_ruleset_requires_lets_the_update_arm(tmp_path: Path) -> None:
    """With the variable unset, one required check is enough."""
    result, output = _run_gate(tmp_path, rules=_RULES_CI, branch=_BRANCH_OPEN)

    assert result.returncode == 0, result.stderr
    assert output == 'required=true\n'
    assert '::warning::' not in result.stdout


def test_a_check_branch_protection_requires_also_counts(tmp_path: Path) -> None:
    """A branch protected the classic way gates auto-merge as well as a ruleset does."""
    result, output = _run_gate(tmp_path, rules=_RULES_NONE, branch=_BRANCH_LINT)

    assert result.returncode == 0, result.stderr
    assert output == 'required=true\n'


def test_a_base_branch_that_requires_no_check_holds(tmp_path: Path) -> None:
    """With nothing required, auto-merge would merge before CI reports, so it holds."""
    result, output = _run_gate(tmp_path, rules=_RULES_NONE, branch=_BRANCH_OPEN)

    assert result.returncode == 0, result.stderr
    assert output == 'required=false\n'
    assert '::warning::main requires no status check' in result.stdout


def test_every_named_check_must_be_required(tmp_path: Path) -> None:
    """Each check the variable names is looked for among the required ones."""
    result, output = _run_gate(
        tmp_path, rules=_RULES_CI, branch=_BRANCH_LINT, expected='Run CI (3.13)\nlint'
    )

    assert result.returncode == 0, result.stderr
    assert output == 'required=true\n'


def test_a_named_check_that_is_not_required_holds(tmp_path: Path) -> None:
    """A required check other than the named one does not stand in for it."""
    result, output = _run_gate(
        tmp_path, rules=_RULES_NONE, branch=_BRANCH_LINT, expected='Run CI (3.13)\nlint'
    )

    assert result.returncode == 0, result.stderr
    assert output == 'required=false\n'
    assert '::warning::main does not require Run CI (3.13)' in result.stdout
    assert 'does not require lint' not in result.stdout


def test_the_named_checks_are_trimmed(tmp_path: Path) -> None:
    """Blank lines, surrounding spaces and a CR from a Windows edit are ignored."""
    result, output = _run_gate(
        tmp_path,
        rules=_RULES_CI,
        branch=_BRANCH_OPEN,
        expected='\r\n  Run CI (3.13) \r\n',
    )

    assert result.returncode == 0, result.stderr
    assert output == 'required=true\n'


@pytest.mark.parametrize(
    ('rules', 'branch'),
    [('fail', _BRANCH_OPEN), (_RULES_CI, 'fail')],
    ids=['rules', 'branch'],
)
def test_a_read_that_fails_fails_the_step_without_a_verdict(
    tmp_path: Path, rules: str, branch: str
) -> None:
    """A refused read leaves no `required` output, so nothing is armed."""
    result, output = _run_gate(tmp_path, rules=rules, branch=branch)

    assert result.returncode != 0
    assert not output

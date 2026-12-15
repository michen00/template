"""Contract tests for the steps that turn bot auto-merge off again.

bot-automerge.yml arms auto-merge on an eligible bot pull request. The step after the
arm turns auto-merge off again when the pull request is labeled `do not auto-merge`,
and the last step does so whenever a run does not vouch for the head. Each test reads
one of those steps from the workflow, or runs its shell body against a stub `gh`, and
pins one property that a later edit could remove without anything else going red.
"""

__all__ = ()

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
_ARM = next(step for step in _STEPS if step.get('id') == 'arm')
_RECHECK = next(
    step for step in _STEPS if step['name'] == 'Re-check the kill switch after arming'
)
_DISARM = _STEPS[-1]


def test_the_last_step_disarms_whenever_this_run_did_not_vouch_for_the_head() -> None:
    """The step runs on `always()`, and its condition names no event or eligibility.

    `always()` makes a run that failed or was canceled before its verdict disarm too.
    With no event named, a run for a label change or a reopen disarms as well, since
    such a run can cancel the run for a push. With no eligibility named, a held update
    that a person armed by hand stays armed. The token is the one arming uses.
    """
    condition = ' '.join(_DISARM['if'].split())

    assert _DISARM['name'] == 'Disarm auto-merge unless this run vouched for the head'
    assert condition == "always() && steps.provenance.outputs.trusted != 'true'"
    assert _DISARM['env']['GH_TOKEN'] == (
        '${{ steps.app-token.outputs.token || github.token }}'  # noqa: S105 -- no secret
    )


def _stub_gh(tmp_path: Path) -> Path:
    """Write a stub `gh` that answers the three calls the two steps make.

    The file `labels` holds the pull request's label names, one per line. The file
    `armed` holds its auto-merge state, which a disable that succeeds turns off.
    `label_failures`, `read_failures` and `disable_failures` count how many of those
    calls fail first, as a transient fault would. Each answered call is logged to
    `calls`.

    Returns:
        The directory holding the stub.
    """
    stub_dir = tmp_path / 'bin'
    stub_dir.mkdir()
    stub = stub_dir / 'gh'
    stub.write_text(
        dedent('''\
            #!/usr/bin/env python3
            """Answer only the calls the two steps make; reject the rest."""
            import os
            import sys
            from pathlib import Path

            state = Path(os.environ["FAKE_STATE"])
            args = sys.argv[1:]
            pr = os.environ["PR_NUMBER"]
            read_labels = ["pr", "view", pr, "--json", "labels",
                           "--jq", ".labels[].name"]
            view = ["pr", "view", pr, "--json", "autoMergeRequest",
                    "--jq", ".autoMergeRequest != null"]
            disable = ["pr", "merge", "--disable-auto", pr]


            def fails(budget_name):
                budget = state / budget_name
                left = int(budget.read_text(encoding="utf-8"))
                budget.write_text(str(max(left - 1, 0)), encoding="utf-8")
                return left > 0


            if args == read_labels:
                call = "labels"
            elif args == view:
                call = "view"
            elif args == disable:
                call = "disable"
            else:
                raise SystemExit(f"fake gh: unexpected call: {args}")
            with (state / "calls").open("a", encoding="utf-8") as log:
                log.write(call + "\\n")
            if call == "labels":
                if fails("label_failures"):
                    raise SystemExit("HTTP 502")
                print((state / "labels").read_text(encoding="utf-8"), end="")
            elif call == "view":
                if fails("read_failures"):
                    raise SystemExit("HTTP 502")
                print((state / "armed").read_text(encoding="utf-8"))
            else:
                if fails("disable_failures"):
                    raise SystemExit("HTTP 502")
                (state / "armed").write_text("false", encoding="utf-8")
            '''),
        encoding='utf-8',
    )
    stub.chmod(0o755)
    return stub_dir


def _run(
    step: dict[str, object], tmp_path: Path, state: dict[str, str]
) -> tuple[subprocess.CompletedProcess[str], list[str], str]:
    """Run a real step against the stub, with its wait between attempts collapsed.

    `state` seeds the stub's files, over defaults of no labels and no failures.

    Returns:
        The finished step, the calls it made in order, and the auto-merge state left.
    """
    defaults = {
        'labels': '',
        'label_failures': '0',
        'read_failures': '0',
        'disable_failures': '0',
    }
    for name, content in (defaults | state).items():
        (tmp_path / name).write_text(content, encoding='utf-8')
    (tmp_path / 'calls').write_text('', encoding='utf-8')
    result = subprocess.run(  # noqa: S603 -- the workflow's own step, run as written
        ['bash', '-c', f'sleep() {{ :; }}\n{step["run"]}'],  # noqa: S607 -- PATH
        env={
            **os.environ,
            'PATH': f'{_stub_gh(tmp_path)}{os.pathsep}{os.environ["PATH"]}',
            'FAKE_STATE': str(tmp_path),
            'GH_REPO': 'michen00/template',
            'PR_NUMBER': '7',
        },
        capture_output=True,
        text=True,
        check=False,
    )
    calls = (tmp_path / 'calls').read_text(encoding='utf-8').split()
    return result, calls, (tmp_path / 'armed').read_text(encoding='utf-8')


def _run_disarm(
    tmp_path: Path, *, armed: bool, read_failures: int = 0, disable_failures: int = 0
) -> tuple[subprocess.CompletedProcess[str], list[str], str]:
    """Run the last step against the stub.

    Returns:
        The finished step, the calls it made in order, and the auto-merge state left.
    """
    return _run(
        _DISARM,
        tmp_path,
        {
            'armed': str(armed).lower(),
            'read_failures': str(read_failures),
            'disable_failures': str(disable_failures),
        },
    )


def _run_recheck(
    tmp_path: Path,
    *,
    labels: tuple[str, ...] | None,
    read_failures: int = 0,
    disable_failures: int = 0,
) -> tuple[subprocess.CompletedProcess[str], list[str], str]:
    """Run the re-check against the stub, on a pull request the arm left armed.

    With `labels` None, the read of the labels fails.

    Returns:
        The finished step, the calls it made in order, and the auto-merge state left.
    """
    return _run(
        _RECHECK,
        tmp_path,
        {
            'armed': 'true',
            'labels': ''.join(f'{label}\n' for label in labels or ()),
            'label_failures': '1' if labels is None else '0',
            'read_failures': str(read_failures),
            'disable_failures': str(disable_failures),
        },
    )


def test_a_pull_request_that_is_not_armed_is_only_read(tmp_path: Path) -> None:
    """Nothing is disabled, and nothing is reported, when auto-merge is already off."""
    result, calls, _ = _run_disarm(tmp_path, armed=False)

    assert result.returncode == 0, result.stderr
    assert calls == ['view']
    assert '::warning::' not in result.stdout


def test_an_armed_pull_request_is_disarmed_and_read_back(tmp_path: Path) -> None:
    """The step succeeds only once a read after the disable finds auto-merge off."""
    result, calls, armed = _run_disarm(tmp_path, armed=True)

    assert result.returncode == 0, result.stderr
    assert calls == ['view', 'disable', 'view']
    assert armed == 'false'
    assert '::warning::auto-merge disarmed' in result.stdout


def test_a_read_that_fails_is_treated_as_armed(tmp_path: Path) -> None:
    """A transient fault on the read leads to a disable, not to an armed head.

    Read under `set -e`, a failed query would end the step before the disable, leaving
    the earlier arm on a head no run vouched for.
    """
    result, calls, armed = _run_disarm(tmp_path, armed=True, read_failures=1)

    assert result.returncode == 0, result.stderr
    assert calls == ['view', 'disable', 'view']
    assert armed == 'false'


def test_a_disable_that_fails_is_tried_again(tmp_path: Path) -> None:
    """One refused disable is followed by another, and a read that confirms it."""
    result, calls, armed = _run_disarm(tmp_path, armed=True, disable_failures=1)

    assert result.returncode == 0, result.stderr
    assert calls == ['view', 'disable', 'view', 'disable', 'view']
    assert armed == 'false'


def test_auto_merge_that_stays_armed_fails_the_step(tmp_path: Path) -> None:
    """After three refused disables the step fails rather than leave an arm silently."""
    result, calls, armed = _run_disarm(tmp_path, armed=True, disable_failures=99)

    assert result.returncode == 1
    assert calls.count('disable') == 3
    assert armed == 'true'
    assert '::error::could not confirm auto-merge is off' in result.stdout


def test_the_recheck_follows_the_arm_and_runs_whenever_the_arm_step_ran() -> None:
    """The re-check comes after the step that arms, and runs on `always()` once it ran.

    The `labeled` event's own run of this workflow cancels this one, so without
    `always()` a label applied mid-arm would skip the re-check. Keyed to the arm step's
    outcome rather than to its condition, the re-check stays in step with that
    condition when it changes.
    """
    condition = ' '.join(_RECHECK['if'].split())

    assert 'gh pr merge --auto' in _ARM['run']
    assert _STEPS.index(_ARM) < _STEPS.index(_RECHECK)
    assert condition == "always() && steps.arm.outcome != 'skipped'"


def test_an_unlabeled_pull_request_stays_armed(tmp_path: Path) -> None:
    """The labels are read live, and without the kill switch nothing else is called."""
    result, calls, armed = _run_recheck(tmp_path, labels=('dependencies',))

    assert result.returncode == 0, result.stderr
    assert calls == ['labels']
    assert armed == 'true'
    assert '::warning::' not in result.stdout


@pytest.mark.parametrize('label', ['do not auto-merge', 'Do Not Auto-Merge'])
def test_the_kill_switch_disarms_and_is_read_back(tmp_path: Path, label: str) -> None:
    """The label, in any case, turns auto-merge off, confirmed by a read after it.

    GitHub compares label names without regard to case, so the re-check does too.
    """
    result, calls, armed = _run_recheck(tmp_path, labels=('dependencies', label))

    assert result.returncode == 0, result.stderr
    assert calls == ['labels', 'view', 'disable', 'view']
    assert armed == 'false'
    assert '::warning::do not auto-merge is set' in result.stdout


def test_a_label_read_that_fails_disarms(tmp_path: Path) -> None:
    """A failed read of the labels is treated as the kill switch, not as its absence."""
    result, calls, armed = _run_recheck(tmp_path, labels=None)

    assert result.returncode == 0, result.stderr
    assert calls == ['labels', 'view', 'disable', 'view']
    assert armed == 'false'
    assert '::warning::could not read the labels' in result.stdout


@pytest.mark.parametrize(
    ('read_failures', 'disable_failures'),
    [(0, 99), (99, 0)],
    ids=['disable refused', 'state unreadable'],
)
def test_a_recheck_that_cannot_confirm_off_fails(
    tmp_path: Path, read_failures: int, disable_failures: int
) -> None:
    """With the kill switch on, the re-check fails unless a read finds auto-merge off.

    A refused disable leaves the arm in place; an unreadable state is treated as armed.
    """
    result, calls, _ = _run_recheck(
        tmp_path,
        labels=('do not auto-merge',),
        read_failures=read_failures,
        disable_failures=disable_failures,
    )

    assert result.returncode == 1
    assert calls.count('disable') == 3
    assert '::error::could not confirm auto-merge is off' in result.stdout

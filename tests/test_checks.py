"""The subject rules, the reword hint, and how the commit log is read."""

from __future__ import annotations

__all__ = ()

import os
import subprocess
import typing

import pytest

from checks._common import (
    SUBJECT_MAX_DEFAULT,
    Findings,
    check_subject,
    parse_max_length,
    subject_max_length,
)
from checks.check_commit_messages import _reword_hint, check_commits, main

if typing.TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a developer's shell or a CI runner from changing what the checks see."""
    for name in (
        'SUBJECT_MAX_LENGTH',
        'GITHUB_ACTIONS',
        'PR_WARNINGS_FILE',
    ):
        monkeypatch.delenv(name, raising=False)


def _title(length: int) -> str:
    """Return a valid Conventional Commit title exactly ``length`` characters long."""
    return 'feat: ' + 'a' * (length - len('feat: '))


def test_the_default_maximum_is_fifty() -> None:
    """With no argument and no variable, the maximum is git's 50."""
    assert subject_max_length() == SUBJECT_MAX_DEFAULT == 50


def test_the_environment_sets_the_maximum(monkeypatch: pytest.MonkeyPatch) -> None:
    """SUBJECT_MAX_LENGTH sets the maximum that check_subject applies."""
    monkeypatch.setenv('SUBJECT_MAX_LENGTH', '72')
    assert subject_max_length() == 72
    assert check_subject(_title(56)).ok


def test_an_argument_beats_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """An explicit maximum wins over SUBJECT_MAX_LENGTH."""
    monkeypatch.setenv('SUBJECT_MAX_LENGTH', '72')
    assert subject_max_length(60) == 60


@pytest.mark.parametrize('value', ('', ' ', '0', '-5', '7.5', 'seventy', '72 chars'))
def test_an_unusable_variable_falls_back_to_the_default(value: str) -> None:
    """A variable that is neither a positive whole number nor off falls back to 50."""
    assert subject_max_length(environ={'SUBJECT_MAX_LENGTH': value}) == 50


@pytest.mark.parametrize('setting', ('off', 'OFF', ' Off ', 'none', 'false'))
def test_off_leaves_the_length_unchecked(setting: str) -> None:
    """`off`, or `none` or `false` in any case, turns the length rule off."""
    assert parse_max_length(setting) is None
    assert subject_max_length(setting) is None
    assert subject_max_length(environ={'SUBJECT_MAX_LENGTH': setting}) is None


def test_an_unchecked_length_keeps_every_other_rule() -> None:
    """With the length off, a long subject passes and a trailing period still blocks."""
    assert check_subject(_title(200), max_length='off').ok
    assert check_subject('fix: guard the empty body.', max_length='off').errors == [
        'subject: must not end with a period'
    ]


@pytest.mark.parametrize('first_word', ('Guard', 'URL-encode'))
def test_a_capitalized_start_blocks(first_word: str) -> None:
    """A capital blocks, a capitalized verb included: it can be reworded."""
    found = check_subject(f'fix: {first_word} the empty body')
    assert not found.ok
    assert f"must start lowercase ('{first_word}')" in found.errors[0]


@pytest.mark.parametrize('setting', ('', 'sixty', '0', '-3', '3.5'))
def test_an_unusable_argument_is_an_error(setting: str) -> None:
    """An argument is the caller's own, so a bad one is raised rather than replaced."""
    with pytest.raises(ValueError, match='positive whole number or off'):
        subject_max_length(setting)


@pytest.mark.parametrize(('max_length', 'bound'), ((None, 50), (40, 40)))
def test_the_error_names_the_applied_bound(max_length: int | None, bound: int) -> None:
    """The length error reports the maximum that was actually applied."""
    found = check_subject(_title(51), label='title', max_length=max_length)
    assert found.errors == [
        f'title: 51 chars exceeds hard max {bound}; cut at least {51 - bound}'
    ]


def test_commit_subjects_take_the_same_maximum() -> None:
    """check_commits passes its maximum through to every subject it checks."""
    rows = (('0123456789abcdef', 'A Developer', _title(56)),)
    assert not check_commits(rows).ok
    assert check_commits(rows, max_length=72).ok
    assert check_commits(rows, max_length='off').ok


@pytest.mark.parametrize(
    ('rev_range', 'command'),
    (
        ('origin/main..HEAD', 'git rebase -i origin/main,'),
        ('..HEAD', 'git rebase -i HEAD,'),
        ('main...HEAD', 'an interactive rebase onto'),
        ('HEAD', 'an interactive rebase onto'),
    ),
)
def test_the_reword_hint_names_a_base_only_for_a_two_dot_range(
    rev_range: str, command: str
) -> None:
    """A symmetric range or a bare revision gets no base one rebase might not cover."""
    assert _reword_hint(rev_range).startswith(command)


# Each would point git at another repository or outrank the fixture's `-c user.*`.
_GIT_VARIABLES = (
    'GIT_ALTERNATE_OBJECT_DIRECTORIES',
    'GIT_AUTHOR_EMAIL',
    'GIT_AUTHOR_NAME',
    'GIT_COMMITTER_EMAIL',
    'GIT_COMMITTER_NAME',
    'GIT_COMMON_DIR',
    'GIT_DIR',
    'GIT_INDEX_FILE',
    'GIT_OBJECT_DIRECTORY',
    'GIT_PREFIX',
    'GIT_WORK_TREE',
)


@pytest.fixture
def commit_subject(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> Callable[..., None]:
    """Return a function that commits a subject in a throwaway repository.

    The working directory becomes a new repository with one commit, so ``HEAD~N..HEAD``
    holds the N commits the test makes.
    """
    for name in _GIT_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    monkeypatch.chdir(tmp_path)
    subprocess.run(['git', 'init', '--quiet'], check=True)

    def commit(subject: str, *options: str, author: str = 'A Human') -> None:
        """Make an empty commit with this subject, unsigned unless `options` sign it."""
        subprocess.run(
            [
                'git',
                '-c',
                'commit.gpgsign=false',
                '-c',
                f'user.name={author}',
                '-c',
                'user.email=someone@example.com',
                'commit',
                '--allow-empty',
                '--quiet',
                *options,
                '--message',
                subject,
            ],
            check=True,
        )

    commit('chore: start')
    return commit


@pytest.mark.parametrize('character', ('\x1f', '\x0c', '\r', '\x85', '\u2028'))
def test_the_commit_log_is_read_a_whole_field_at_a_time(
    character: str,
    capsys: pytest.CaptureFixture[str],
    commit_subject: Callable[..., None],
) -> None:
    """Git keeps these characters in a name or a subject, so the row parse must too.

    The error quotes the subject and counts both halves of it. The commit beside it
    draws no error.
    """
    subject = f'fix: {"a" * 25}{character}{"b" * 25}'  # 56 chars
    commit_subject(subject, author=f'A{character}Human')
    commit_subject('fix: guard the empty body')

    assert main(['HEAD~2..HEAD']) == 1
    errors = capsys.readouterr().err
    assert errors.count('error: ') == 1
    assert f'"{subject}": 56 chars exceeds hard max 50' in errors


def test_the_commit_log_leaves_out_signatures(
    commit_subject: Callable[..., None], tmp_path: Path
) -> None:
    """A ``log.showSignature`` setting adds nothing to the rows.

    With it set, `git log` prints each signature's verification above the formatted
    output.
    """
    key = tmp_path / 'signing-key'
    subprocess.run(
        ['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(key)], check=True
    )
    for setting, value in (
        ('gpg.format', 'ssh'),
        ('user.signingkey', f'{key}.pub'),
        ('log.showSignature', 'true'),
    ):
        subprocess.run(['git', 'config', setting, value], check=True)
    commit_subject('fix: guard the empty body', '--gpg-sign')

    assert main(['HEAD~1..HEAD']) == 0


@pytest.mark.usefixtures('commit_subject')
def test_a_range_git_cannot_read_is_an_error_of_its_own(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The log carries git's own message, and the exit code is not a bad subject's."""
    assert main(['missing..HEAD']) == 2
    assert capsys.readouterr().err.startswith('error: git log failed: fatal: ')


def test_an_annotation_escapes_what_would_end_its_message(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A finding quotes its input, which must not start a command of its own."""
    monkeypatch.setenv('GITHUB_ACTIONS', 'true')
    found = Findings(errors=['title: 50%0A\r::error::a\n::error::b'])

    assert found.emit('title OK') == 1
    assert capsys.readouterr().out == (
        '::error::title: 50%250A%0D::error::a%0A::error::b\n'
    )

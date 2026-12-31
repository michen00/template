"""Check that each commit subject on the branch follows the conventions.

Merge commits and bot- or tool-authored commits are skipped, because their subjects
are exempt from the human-authored title rules. Any human commit whose subject is not
valid Conventional Commit form (or exceeds the hard length limit, or ends in a period)
is an error and exits non-zero; mood preferences are warnings.

Usage:
    python -m checks.check_commit_messages            # origin/main..HEAD
    python -m checks.check_commit_messages main..HEAD
    python -m checks.check_commit_messages --max-length 72
    SUBJECT_MAX_LENGTH=off python -m checks.check_commit_messages
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import typing

from ._common import (
    Findings,
    check_subject,
    max_length_argument,
    subject_max_length,
)

if typing.TYPE_CHECKING:
    from collections.abc import Iterable, Sequence

_BOT_AUTHORS = frozenset({'dependabot', 'github-actions', 'pre-commit-ci'})


def _commit_rows(rev_range: str) -> list[tuple[str, str, str]]:
    """Return (sha, author, subject) for each non-merge commit in the range."""
    result = subprocess.run(
        [
            'git',
            'log',
            '-z',  # git allows no NUL in a commit, so NUL can end each field
            '--no-merges',
            '--no-show-signature',  # overrides log.showSignature
            '--format=%H%x00%an%x00%s',
            rev_range,
        ],
        capture_output=True,
        check=True,
    )
    # Text mode would turn a carriage return inside a field into a newline.
    fields = iter(result.stdout.decode('utf-8', errors='replace').split('\0'))
    return list(zip(fields, fields, fields, strict=False))


def _is_bot(author: str) -> bool:
    """Whether an author is an automation identity whose subjects are exempt."""
    return '[bot]' in author or author.lower() in _BOT_AUTHORS


def check_commits(
    rows: Iterable[tuple[str, str, str]], *, max_length: int | str | None = None
) -> Findings:
    """Validate the subject of every non-bot commit and combine the findings.

    Each row is (sha, author, subject). Bot- or tool-authored commits are skipped.
    ``max_length`` is passed through to check_subject, so a commit subject and a pull
    request title answer to the same maximum from the same sources.

    Returns:
        The merged findings of every checked commit, each labeled by its short SHA
        and subject, so the reader can find the commit without opening the log.
    """
    aggregate = Findings()
    merge_findings = aggregate.merge
    for sha, author, subject in rows:
        if _is_bot(author):
            continue
        label = f'{sha[:7]} "{subject}"'
        merge_findings(check_subject(subject, label=label, max_length=max_length))
    return aggregate


def _reword_hint(rev_range: str) -> str:
    """Return how to reword the failing commits, naming a rebase base only when sure.

    Only a two-dot range has a left side that one rebase is guaranteed to cover.
    """
    base, sep, _ = rev_range.partition('..')
    if sep and not rev_range.startswith('.', len(base) + 2):
        command = f'git rebase -i {base or "HEAD"}'
    else:
        command = 'an interactive rebase onto a base below every commit named above'
    return (
        f"{command}, change 'pick' to 'reword' on each commit named above, "
        'then git push --force-with-lease'
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Validate every human commit subject in the range and return an exit code."""
    parser = argparse.ArgumentParser(description='Check commit subjects on a branch.')
    parser.add_argument(
        'range',
        nargs='?',
        default='origin/main..HEAD',
        help='a git revision range (default: origin/main..HEAD)',
    )
    parser.add_argument(
        '--max-length',
        type=max_length_argument,
        default=None,
        help=(
            'the maximum length a subject may spend, or off to leave it unchecked; '
            'falls back to SUBJECT_MAX_LENGTH, and then to the default of 50'
        ),
    )
    args = parser.parse_args(argv)

    try:
        rows = _commit_rows(args.range)
    except subprocess.CalledProcessError as exc:
        reason = exc.stderr.decode('utf-8', errors='replace').strip()
        print(f'error: git log failed: {reason}', file=sys.stderr)
        return 2

    found = check_commits(rows, max_length=args.max_length)
    if found.ok:
        checked = sum(1 for _, author, _ in rows if not _is_bot(author))
        ok_message = f'{checked} commit subject(s) OK'
        if subject_max_length(args.max_length) is None:
            ok_message += ', length not checked'
    else:
        ok_message = ''
    status = found.emit(ok_message)
    if status:
        print(f'to fix: {_reword_hint(args.range)}')
    return status


if __name__ == '__main__':
    raise SystemExit(main())

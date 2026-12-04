"""A fake `gh` for the tests that run a workflow step's shell script."""

__all__ = ('fake_gh',)

from pathlib import Path
from textwrap import dedent


def fake_gh(tmp_path: Path) -> Path:
    """Write a fake `gh` and return its directory, to prepend to `PATH`.

    The subject under test is a shell script, so its stand-in has to be a real
    executable rather than an object. It answers from `FAKE_*` environment
    variables, which is what lets each test vary the responses without
    rewriting the stub, and it exits non-zero on a call it was not taught, so an
    unstubbed request fails loudly rather than looking like an empty result.

    The run counts are separated the way the real API separates them: an
    unfiltered listing includes the code-scanning runs created at the same
    commit, while the `event=pull_request` listing counts only the runs that
    carry the required checks. A step that forgot the event filter would
    therefore read a head with no required-check runs as healthy.

    Returns:
        The directory holding the stub.
    """
    stub_dir = tmp_path / 'bin'
    stub_dir.mkdir(exist_ok=True)
    stub = stub_dir / 'gh'
    stub.write_text(
        dedent("""\
            #!/usr/bin/env python3
            import os
            import sys

            args = sys.argv[1:]
            url = next((arg for arg in args if arg.startswith("repos/")), "")
            jq = args[args.index("--jq") + 1] if "--jq" in args else ""

            if url.endswith("/approve"):
                print("{}")
                raise SystemExit(0)
            if "/actions/runs?" in url:
                if "status=action_required" in url:
                    if jq == ".total_count":
                        print(os.environ["FAKE_GATED_COUNT"])
                    else:
                        sys.stdout.write(os.environ["FAKE_GATED_TSV"])
                elif "event=pull_request" in url:
                    print(os.environ["FAKE_PR_RUNS"])
                else:
                    print(os.environ["FAKE_ALL_RUNS"])
                raise SystemExit(0)
            raise SystemExit(f"fake gh: unexpected call: {args}")
            """),
        encoding='utf-8',
    )
    stub.chmod(0o755)
    return stub_dir

# Repository Instructions for GitHub Copilot

## Template Maintenance Guide (This Repo)

- **Mission:** Preserve a turnkey template that downstream projects can scaffold with `setup.sh`; every modification ships to every generated workspace.
- **Source of Truth:** All setup behavior lives in `setup.sh` and the allowlist in `manifest.txt`. When you add, rename, or remove files, update both so the script copies the right assets.
- **String Replacement Contract:** The setup flow renames `src/template` to `src/$PROJECTNAME`, replaces the literal `template` across text files (skips `.gitignore`), and then removes `setup.sh`, `manifest.txt`, and `.README.md`. Keep identifiers substitution-safe—avoid clever uses of the word `template` that would break after replacement.
- **Dual Setup Paths:** Option 1 mutates the current directory by deleting anything not listed in the manifest; option 2 creates a clean sibling directory. Exercise both paths whenever you touch the manifest or the destructive logic.
- **File Renames:** After copying, the script performs several renames: `.github/.copilot-instructions.md` → `.github/copilot-instructions.md`, `.github/.python.instructions.md` → `.github/instructions/python.instructions.md`, `.AGENTS.md` → `AGENTS.md`, `.CLAUDE.md` → `CLAUDE.md`, `.README.md` → `README.md`, and `.specify/memory/.constitution.md` → `.specify/memory/constitution.md`. Ensure these source files exist in this repo so the renames work correctly.
- **Directory Highlights:**
  - `src/template/` ships the package skeleton and CLI stub (`bin/example_script.py` → `example-script`).
  - `tests/test_.py` is a placeholder to prove pytest discovery; keep fixtures name-agnostic so the token replacement stays valid.
  - `.gitconfigs/` is copied verbatim; `make develop` configures the local git include path to use it.
- **Toolchain:** Python 3.13+, dependency resolution via `uv` (`uv.lock`, `uv_build` backend). Use the Makefile (`make develop`, `make check`, `make lint`, `make build`) or Nox (`nox -s precommit`, `nox -s test`) to exercise the same commands CI runs.
- **CI Expectations:** `.github/workflows/CI.yml` fans out into three parallel jobs — `precommit` (`nox -s precommit`), `analysis` (`nox -s analysis`, a matrix over ty, basedpyright and pylint), and `pytest` (`nox -s test`) — behind an aggregate job named `Run CI (3.13)`, which is the required status context and must not be renamed. Before running precommit, CI executes `.github/scripts/ci-ruff-args.sh` to modify `.pre-commit-config.yaml` with stricter ruff args and GitHub-optimized output formatting. `make check` mirrors CI's flow locally by running `make tidy` plus both pre-commit hook stages before tests; the main remaining difference is that local checks use the default ruff args from `.pre-commit-config.yaml`. `.github/workflows/.cache-buster` lets us reset both the uv and pre-commit GitHub caches via `make bust-ci-cache`—keep it in the manifest.
- **PR checks:** `.github/workflows/pr-mechanical-checks.yml` checks the pull request title with [michen00/pr-checks](https://github.com/michen00/pr-checks) and the branch's commit subjects with the stdlib-only modules in `checks/`. Run the commit check locally with `python -m checks.check_commit_messages`. Errors block, a capitalized subject start among them; heuristics such as mood only warn.
- **Releases:** see `RELEASING.md`. `make release-pr VERSION=X.Y.Z` opens the release PR, and `make release-tag VERSION=X.Y.Z` pushes the tag that fires `.github/workflows/release.yml`. A version bump must re-lock `uv.lock`, because CI runs `uv run --locked`.
- **Config Canon:** Root config files (`.ruff.toml`, `.pylintrc`, `pyrightconfig.json`, `ty.toml`, `.pre-commit-config.yaml`) define lint/type behavior for every generated repo. Update them in tandem with code so instructions stay coherent downstream.
- **Publishing Hooks:** `make push-test` and `make push-prod` call `uv publish`; they read the version from `pyproject.toml`. Confirm `VERSION` bumps and changelog alignment (`cliff.toml`) before shipping.
- **Developer Workflow:** `make develop WITH_HOOKS=true` installs dev deps, missing typing stubs, configures local git settings, and installs pre-commit hooks; set `WITH_HOOKS=false` to skip hook installation (git config changes still apply). `make enable-pre-commit` / `make disable-pre-commit` toggle commit hooks for contributors.
- **Review Checklist:** After updates, run `setup.sh` in both modes, inspect the generated repo, and execute `make check`. Verify token replacement still works, and that no new files fell outside the manifest.
- **Conventional Commits:** Follow `<type>(<scope>): <subject>` format.
  - **Types:** `feat`, `fix`, `docs`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`
  - **Imperative Mood:** Write subjects as commands (e.g., "add feature" not "added feature")
  - **Lowercase Start:** The first character after the colon must be a lowercase letter. The commit-msg hook rejects any other start, and the PR checks reject a capital one, an acronym included: write `update the API client`, not `API client updated`.
  - **Summary Length:** Keep the subject line under 51 characters (≤50)
  - **Body Line Length:** Wrap body text at 72 characters
  - **Scopes:** Usually match top-level directories (`src`, `tests`, `docs`, `ci`). Release tooling depends on this format.

Ping for clarifications or cases that deserve deeper treatment.

## Contribution Workflow

- Recommended loop before commit/PR:
  - `make check` (runs `make tidy`, both pre-commit stages, then `test`)
  - Keep changelog entries grounded in conventional commits; do not hand-maintain `## [Unreleased]` (regenerate with `git cliff --unreleased` or `scripts/update-unreleased.sh`).
  - `cliff.toml` supports generating release notes; manual edits should be limited to released sections for light curation, factual corrections, or formatting cleanup.

---

Note to GitHub Copilot: Please trust these instructions and only perform additional searches if the information provided is incomplete or found to be in error.

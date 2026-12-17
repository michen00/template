# Agent Instructions for this Repository

## 1. Repository Identity & Purpose

- This project uses standard Python tooling (`uv`, `ruff`, `ty`, `pytest`).

## 2. Development Workflow

### Environment Setup

- The project uses `uv` for dependency management. `uv` automatically creates and manages a virtual environment (`.venv`) in the project root.
- **Execution:** Prefer `uv run` over direct `python` calls (e.g., use `uv run python -m mymodule` instead of `python -m mymodule`) to ensure the correct environment is used.
- Python version: defined in `.python-version` and `pyproject.toml`.

### Git Configuration

- **Git LFS:** This project uses Git LFS. The `make develop` target handles `git lfs install --local --skip-repo` if `git-lfs` is available. `git lfs pull` is handled separately by `make sync-main`.
- **Blame Ignore:** This repo supports using a `.git-blame-ignore-revs` file to exclude style-only or other bulk changes from `git blame`. Populate it with commit hashes to be ignored, and configure it locally via `git config blame.ignoreRevsFile .git-blame-ignore-revs` (handled by `make develop`).

### Common Commands (Makefile)

The `Makefile` is the primary entry point for development tasks.

- **Install Dependencies:** `make develop` (installs dev deps and git hooks)
- **Run All Checks (CI):** `make check` (runs `make tidy`, both pre-commit stages, and tests)
- **Run Tests:** `make test` (runs pytest with coverage)
- **Linting:** `make lint` (ruff check --fix)
- **Formatting:** `make format` (ruff format), `make tidy` (best-effort lint autofix + format), or `make tidy-all` (pre-commit + tidy)
- **Clean:** `make clean` (removes artifacts and caches)
- **Git Hooks:** `make enable-pre-commit` / `make disable-pre-commit`. Enabling auto-removes a local `core.hooksPath` if it's set to the default `.git/hooks` (a harmless leftover); a non-default value blocks with a remediation message (`git config --local --unset-all core.hooksPath`, or run `make develop WITH_HOOKS=false` to skip hook installation).
- **Publishing:** `make push-test` / `make push-prod`

### Testing

- **Test-Driven Development (TDD):** Strongly encouraged. Write tests _before_ implementation to ensure requirements are met and code is robust.
- **Test Categories (Purpose):**
  - **Type 1: Executable Documentation:** Treat these tests like code snippets in tutorials. They should be **DAMP** (Descriptive And Meaningful Phrases) and well-commented. Place them "above the fold" in test files. These are meant for reading and understanding how to use the code.
  - **Type 2: Coverage & Reliability:** Focus on edge cases, path coverage, and confidence. These can be more **DRY** (Don't Repeat Yourself) but must remain readable. Ensure tests never fail opaquely.
- **Testing Paradigms (Scope):**
  - **Unit Tests:** Focus on individual components in isolation.
  - **Integration Tests:** Verify interactions between components or external systems.
  - **Smoke Tests:** Quick checks to ensure critical paths work.
  - **Functional/E2E Tests:** Validate full workflows from a user's perspective.
  - **Regression Tests:** Add specific tests when worthy bugs are found to prevent recurrence.
- **What to Test:**
  - **Public Interfaces:** Test user-facing code thoroughly.
  - **Private Implementation:** Avoid testing private methods or classes directly; test them through the public interface.
- **Pytest Best Practices:**
  - **Fixtures:** Use `pytest` fixtures for setup/teardown (prefer `yield` fixtures). Use `conftest.py` for shared fixtures.
  - **Parametrization:** Use `@pytest.mark.parametrize` for data-driven testing to cover multiple scenarios efficiently.
  - **Markers:** Use markers (e.g., `@pytest.mark.slow`, `@pytest.mark.integration`) to categorize tests.
  - **Style:** Prefer functional tests over class-based tests.
- Tests are located in `tests/`.
- Uses `pytest`.

## 3. Project Structure

- `src/<project_name>/`: Source code for the package.
- `tests/`: Test suite.
- `.github/`: GitHub Actions workflows.
- `.specify/memory/constitution.md`: Project constitution (authoritative reference for design principles and quality gates).
- `pyproject.toml`: Project configuration (build, deps, tools).
- `uv.lock`: Locked dependencies.

### Configuration Files

- **Linting & Formatting:**
  - `.codespellrc`: Spell checking configuration.
  - `.coveragerc`: Coverage configuration.
  - `.editorconfig`: Editor configuration.
  - `.gitlint`: Git linting configuration.
  - `.markdownlint.yml`: Markdown linting configuration.
  - `.pre-commit-config.yaml`: Pre-commit hook definitions.
  - `.pylintrc`: Configuration for `pylint`, limited to the checks no other tool makes.
  - `.ruff.toml`: Configuration for `ruff` (linting and formatting).
  - `.yamllint`: YAML linting configuration.
- **Type Checking:**
  - `ty.toml`: Configuration for `ty`.
  - `pyrightconfig.json`: Configuration for `basedpyright`, limited to the checks `ty` does not make.
- **Testing:**
  - `pytest.toml`: `pytest` configuration.
  - `.coveragerc`: Coverage configuration.
- **Editor & Environment:**
  - `.editorconfig`: Universal editor configuration.
  - `.vscode/settings.json`: VS Code workspace settings.
  - `.vscode/extensions.json`: Recommended VS Code extensions.
  - `.python-version`: Specifies the Python version.
- **Git:**
  - `.gitignore`: Files to ignore. Generated by `scripts/concat-gitignores.sh`; regenerate it rather than editing it by hand.
  - `scripts/gitignore-templates.txt`: The upstream templates the `.gitignore` is built from, one URL per line.
  - `scripts/custom.gitignore`: Project-specific ignore patterns, appended verbatim to the end of the generated `.gitignore`. New patterns go here.
  - `.gitattributes`: Git attribute settings.
  - `.git-blame-ignore-revs`: Revisions to ignore in blame.
- **Documentation & Release:**
  - `cliff.toml`: Configuration for `git cliff` (changelog generation).

## 4. Contribution Guidelines

### Commit Messages

Follow **Conventional Commits** format: `<type>(<scope>): <subject>`

- **Types:** `feat`, `fix`, `docs`, `style`, `test`, `build`, `ci`, `refactor`, `perf`, `chore`, `revert`
- **Imperative Mood:** Write subjects as commands (e.g., "add feature" not "added feature")
- **Lowercase Start:** The first character after the colon must be a lowercase letter. The commit-msg hook rejects any other start, and the PR checks reject a capital one, an acronym included: write `update the API client`, not `API client updated`.
- **Summary Length:** Keep the subject line under 51 characters (≤50)
- **Body Line Length:** Wrap body text at 72 characters
- **Atomic Commits:** One logical change per commit

**Example:**

```text
feat(core): add user authentication module

Implement JWT-based authentication with refresh token support.
This includes login, logout, and token refresh endpoints.
```

- **Changelog:** Managed via `git cliff`; use commits as the source of truth. Do not hand-maintain `## [Unreleased]` (regenerate with `git cliff --unreleased` or `scripts/update-unreleased.sh`). Reserve manual edits for released sections and limit them to light curation, factual corrections, or formatting cleanup.
- **Code Style:** Enforced by `ruff` and `ty`, with `basedpyright` and `pylint` for the checks those two do not make.
- **Verification:** Run `make check` to perform final checks (formatting, linting, type checking, pre-commit hooks, and tests) after making code changes.
- **Onboarding:** Most projects should include a `make demo` target near the top of the Makefile to provide a convenient quickstart.
- **Python Conventions:** Before writing or changing Python, read `.github/instructions/python.instructions.md`. It holds the type hints, docstrings, idioms, preferred libraries, and command-line conventions.
- **Documentation Syncing:** Ensure `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, `.github/instructions/CI.instructions.md`, `.github/instructions/python.instructions.md`, and `README.md` are kept updated and synced with code changes.

## 5. Specific Task Instructions

### Adding a Dependency

1. Add it to `pyproject.toml` (dependencies or dev-dependencies).
2. Run `uv lock` (or `make develop` which usually handles sync).

### Modifying CI

- Edit `.github/workflows/CI.yml`.

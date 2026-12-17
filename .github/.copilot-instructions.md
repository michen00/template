# Repository Instructions for GitHub Copilot

## 1) High‑Level Details

- **Language:** Python 3.13+
- **Dependency Management:** `uv` (manages `.venv` in project root).
- **Task Runner:** `Makefile` is the primary entry point for all development tasks.

## 2) Build and Validation Information

- **Run All Checks:** `make check` (runs `make tidy`, both pre-commit stages, and tests).
- **Testing:** `make test` (runs `pytest` with coverage).
- **Linting:** `make lint` (ruff check --fix).
- **Formatting:** `make format` (ruff format), `make tidy` (best-effort lint autofix + format), or `make tidy-all` (pre-commit + tidy).
- **Execution:** Always use `uv run <command>` to ensure execution within the virtual environment.

## 3) Project Layout and Architecture

- `src/`: Source code for the package.
- `tests/`: Unit and integration tests.
- `.specify/memory/constitution.md`: Project constitution (design principles, quality gates).
- `pyproject.toml`: Project configuration, dependencies, and tool settings.
- `uv.lock`: Exact dependency versions.
- `.github/`: CI/CD workflows and templates.

## 4) Conventional Commits and Contribution Workflow

### Commit Messages

Follow **Conventional Commits** format: `<type>(<scope>): <subject>`

- **Types:** `feat`, `fix`, `docs`, `style`, `test`, `build`, `ci`, `refactor`, `perf`, `chore`, `revert`
- **Imperative Mood:** Write subjects as commands (e.g., "add feature" not "added feature")
- **Lowercase Start:** The first character after the colon must be a lowercase letter. The commit-msg hook rejects any other start, and the PR checks reject a capital one, an acronym included: write `update the API client`, not `API client updated`.
- **Summary Length:** Keep the subject line under 51 characters (≤50)
- **Body Line Length:** Wrap body text at 72 characters
- **Atomic Commits:** One logical change per commit

- **Recommended Workflow:**
  1. **Setup:** `make develop`
  2. **Develop:** Write code and tests (TDD encouraged).
  3. **Verify:** Run `make check` before committing.
  4. **Changelog:** Managed via `git cliff` (based on conventional commits); use commits as the source of truth, do not hand-maintain `## [Unreleased]` (regenerate with `git cliff --unreleased` or `scripts/update-unreleased.sh`), and reserve manual edits for released sections limited to light curation, factual corrections, or formatting cleanup.

- **Documentation Sync:** Ensure `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, `.github/instructions/CI.instructions.md`, `.github/instructions/python.instructions.md`, and `README.md` are kept updated and synced with code changes.

---

Note to GitHub Copilot: Please trust these instructions and only perform additional searches if the information provided is incomplete or found to be in error.

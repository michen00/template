---
alwaysApply: false
---

# Claude Code Instructions for `template` Repository

## 1. Repository Identity & Purpose

**This is a TEMPLATE repository.**

- Its primary purpose is to be cloned and instantiated into new Python projects via `setup.sh`.
- **CRITICAL:** Any changes made here will propagate to all future projects created from this template.
- The core logic for instantiation is in `setup.sh` and `manifest.txt`.
- Think of this as a "meta-project" - you're not building an application, you're maintaining a template.

## 2. Core Rules & Constraints

### A. The "Template" Placeholder

- The string `template` is used as a placeholder for the project name throughout the codebase.
- **DO NOT** rename `src/template` unless you are specifically working on the `setup.sh` logic itself.
- When adding new source files, place them in `src/template/`.
- When adding new tests, place them in `tests/`.
- The `setup.sh` script will handle renaming during instantiation.

### B. The Manifest (`manifest.txt`)

- **CRITICAL:** `manifest.txt` is the source of truth for which files are copied to new projects.
- **Rule:** If you add a new file that should be part of generated projects, you **MUST** add it to `manifest.txt`.
- **Rule:** If you delete a file, remove it from `manifest.txt`.
- Files not in `manifest.txt` will not be copied to new projects (they stay template-only).
- The manifest uses one file path per line (no comments, no wildcards).

### C. Setup Script (`setup.sh`)

- This script handles the renaming and copying process when creating new projects.
- **Caution:** Be extremely careful when modifying this script. It performs destructive actions (renaming, deleting, moving files).
- Test any changes to `setup.sh` thoroughly in a disposable directory.
- The script attempts to generate a fresh `.gitignore` from GitHub templates during setup using `scripts/concat-gitignores.sh`. If this fails (no internet, GitHub down, etc.), it falls back to using the static `.gitignore` from the manifest.

### D. Hidden Files (`.AGENTS.md`, `.CLAUDE.md`, `.specify/memory/.constitution.md`, etc.)

- Hidden dotfiles (starting with `.`) are instructions for projects **derived from** this template.
- Non-hidden files (`AGENTS.md`, `CLAUDE.md`) are instructions for working **on the template itself**.
- `.specify/memory/.constitution.md` is the derived-project constitution; `setup.sh` renames it to `.specify/memory/constitution.md` during instantiation.
- When editing hidden instruction files, remember you're writing instructions for future projects, not this template.

## 3. Development Workflow

### Environment Setup

- The project uses `uv` for dependency management.
- Python version: defined in `.python-version` and `pyproject.toml`
- Virtual environment: `.venv` (automatically managed by `uv`).

### Common Commands (Makefile)

The `Makefile` is the primary entry point for development tasks:

- **Install Dependencies:** `make develop` (installs dev deps, git hooks, and configures git)
- **Run All Checks (CI):** `make check` (runs `make tidy`, both pre-commit stages, and tests)
- **Run Tests:** `make test` or `nox -s test`
- **Static Analysis:** `nox -s analysis` (runs ty, basedpyright and pylint through their pre-commit hooks; CI gives them their own job)
- **Linting:** `make lint` (ruff check --fix)
- **Release:** `make release-pr VERSION=X.Y.Z`, then `make release-tag VERSION=X.Y.Z` (see `RELEASING.md`)
- **Formatting:** `make format` (ruff format), `make tidy` (best-effort lint autofix + format), or `make tidy-all` (pre-commit + tidy)
- **Clean:** `make clean` (removes build artifacts and caches)

### Testing the Template

- Run `make check` to ensure the template passes all checks.
- Consider testing the instantiation process:

  ```bash
  # In the template directory (or a copy of it)
  bash setup.sh
  # Follow the interactive prompts to choose setup mode and project name
  cd your-project-name
  make check
  ```

## 4. Project Structure

```text
template/
├── src/template/           # Source code (placeholder package)
├── tests/                  # Test suite
├── .github/                # CI/CD workflows and instructions
│   ├── .copilot-instructions.md
│   ├── copilot-instructions.md
│   └── instructions/
│       └── CI.instructions.md
├── manifest.txt            # Allowlist of files for new projects
├── setup.sh                # Instantiation script
├── pyproject.toml          # Project configuration
├── uv.lock                 # Locked dependencies
├── Makefile                # Task runner
├── .specify/memory/
│   ├── constitution.md     # Constitution (this template)
│   └── .constitution.md    # Constitution (derived projects)
├── AGENTS.md               # Instructions for AI agents (this template)
├── .AGENTS.md              # Instructions for AI agents (derived projects)
├── CLAUDE.md               # Instructions for Claude (this template)
└── .CLAUDE.md              # Instructions for Claude (derived projects)
```

## 5. Contribution Guidelines

### Commit Messages

Follow **Conventional Commits** format: `<type>(<scope>): <subject>`

- **Types:** `feat`, `fix`, `docs`, `chore`, `style`, `test`, `build`, `ci`, `refactor`, `perf`, `revert`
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

### Code Style

- Enforced by `ruff` (linting and formatting) and `ty` (type checking), with `basedpyright` and `pylint` for the checks those two do not make.
- Run `make format` before committing.
- Run `make check` to verify all checks pass.

### Changelog

- Managed automatically via `git cliff` based on conventional commits.
- Use conventional commits as the source of truth for changelog entries.
- Do not hand-maintain `## [Unreleased]`; regenerate it with `git cliff --unreleased` or `scripts/update-unreleased.sh`.
- Limit manual edits to released changelog sections for light curation, factual corrections, or formatting cleanup.

### Documentation Consistency

When making significant changes to the template, keep template-scope guidance consistent across:

- `AGENTS.md`
- `CLAUDE.md`
- `.github/copilot-instructions.md`
- `.github/instructions/CI.instructions.md`
- `.specify/memory/constitution.md`
- `README.md`

When a change affects shared tooling or workflows (for example, CI, Makefile targets, or coding standards), review the derived-project instruction files (`.AGENTS.md`, `.CLAUDE.md`, `.github/.copilot-instructions.md`, `.specify/memory/.constitution.md`) and update them if needed. They are related but may intentionally differ from template-scope files.

## 6. Specific Task Instructions

### Adding a New File to the Template

1. Create the file in the appropriate location.
2. If the file should be copied to new projects, add its path to `manifest.txt`.
3. Test by running `setup.sh` in a temporary directory.

### Modifying `setup.sh`

1. Make changes carefully - this script performs destructive operations.
2. Test in a temporary directory before committing.
3. Consider edge cases (special characters in project names, missing dependencies, etc.).

### Updating the `.gitignore`

The template includes a script at `scripts/concat-gitignores.sh` that generates `.gitignore` files from GitHub's official templates.

- **During setup:** The script automatically tries to generate a fresh `.gitignore` from upstream templates. If it fails, the static `.gitignore` is used.
- **Manual update:** Run `bash scripts/concat-gitignores.sh` from the template root to regenerate `.gitignore` with the latest templates.

The generated file has three hand-maintained parts, and which one you edit matters:

- `scripts/gitignore-templates.txt` lists the upstream template URLs this repository wants.
- `scripts/concat-gitignores.sh` holds a tail of patterns that suit **any** repository, including the re-includes that repair what those upstream templates over-ignore (`!src/*/bin`). Keeping it free of repository-specific content is what lets the script be synced between repositories unchanged.
- `scripts/custom.gitignore` holds this repository's own patterns — tool and layout choices that other repositories would not want. It is appended verbatim after the tail above, so it wins wherever the two overlap. The file is optional: the script reports it and carries on when it is absent. Override the path with `--custom <file>`.

**Rule:** a new ignore pattern goes in `scripts/custom.gitignore` unless it would be correct in every repository. Regenerate `.gitignore` after editing any of them.

### Adding a Dependency

1. Add it to `pyproject.toml` (dependencies or optional-dependencies).
2. Run `uv lock` to update `uv.lock`.
3. Run `make develop` to sync the virtual environment.
4. Verify with `make check`.

### Modifying CI/CD

- Edit `.github/workflows/CI.yml` for workflow changes.
- Note: `.github/scripts/ci-ruff-args.sh` modifies ruff args for CI to provide better GitHub integration.
- The `.github/workflows/.cache-buster` file can be modified to invalidate caches.

### Updating Instructions for AI Assistants

- **For this template:** Edit `AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`
- **For derived projects:** Edit `.AGENTS.md`, `.CLAUDE.md`, `.github/.copilot-instructions.md`
- Keep each scope internally consistent with actual repository structure and workflows.
- When shared infrastructure changes, review the other scope and update only where behavior truly overlaps.

## 7. Working with Claude Code

### Preferred Workflow

1. Use tools (Read, Edit, Write, Glob, Grep) instead of bash commands for file operations.
2. Read files before editing them.
3. Use `make` commands instead of direct tool invocations (e.g., `make test` not `pytest`).
4. When making significant changes, use TodoWrite to track progress.
5. Run `make check` before considering a task complete.

### Git Operations

- When creating commits:
  1. Run `git status` and `git diff` to understand changes.
  2. Review `git log` to match commit message style.
  3. Stage relevant files with `git add`. Another session may share the tree, so read `git status` and stage explicit paths rather than `git add -A`.
  4. Create commit with conventional commit message.
  5. Do not force-push, do not rewrite a commit that is already on the remote, and do not push work you did not write.

### Key Reminders

- This is a template - changes affect all future projects.
- Always update `manifest.txt` when adding/removing files.
- Keep template-scope guidance (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`, `.github/instructions/CI.instructions.md`, `.specify/memory/constitution.md`, `README.md`) internally consistent.
- Review derived-project guidance (`.AGENTS.md`, `.CLAUDE.md`, `.github/.copilot-instructions.md`, `.specify/memory/.constitution.md`) when shared behavior changes; intentional divergence is allowed.
- Test changes by instantiating a new project with `setup.sh`.
- Hidden dotfiles are for derived projects, not this template.

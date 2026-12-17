# Project Constitution

## Core Principles

### I. Design Philosophy

Start simple. Reject speculative complexity.

- Complexity is acceptable; complication is not. Readability comes first.
- Elegant code is easy to change. Prefer modularity and reusability over monoliths and clever one-offs.
- Delay irreversible architectural decisions until enough information is available.
- Do not add features, abstractions, or configurability beyond what is currently required.
- Three similar lines of code are preferable to a premature abstraction.
- Error handling and validation SHOULD exist only at system boundaries (user input, external APIs), not for impossible internal states.
- If a simpler alternative exists, it MUST be chosen unless a concrete, documented justification is provided.

### II. Code Quality and Structure

- Use clear module boundaries; avoid god modules.
- Favor small, composable functions with explicit inputs and outputs.
- Prefer well-understood patterns over cleverness unless measurable benefits are demonstrated.
- Keep core logic side-effect-free where practical; I/O adapters (files, network, DB, APIs) are thin wrappers around the core.
- Make refactors safe through strong automated test coverage.

## Technology Stack & Constraints

- **Language**: defined in `.python-version` and `pyproject.toml`.
- **Package Manager**: `uv` for dependency management, virtual environments, and lock files.
- **Linting/Formatting**: `ruff`.
- **Type Checking**: `ty`, with its stricter rules raised to errors; `basedpyright` and `pylint` for the checks ty does not make.
- **Testing**: `pytest` with coverage reporting.
- **Pre-commit**: Hooks for code quality, security scanning, type checking, and commit message validation.
- **CI/CD**: GitHub Actions.
- **Changelog**: `git-cliff` auto-generates from conventional commits.

Adding or removing a dependency requires updating `pyproject.toml`, running `uv lock`, and verifying with `make check`.

## Python Standards

`.github/instructions/python.instructions.md` holds the conventions for Python code and its tests: type hints, docstrings, style, libraries, and command-line tools.

## Engineering Discipline

### Quality Gates

All code MUST pass `make check` before being committed. This command runs formatting, linting, type checking, and tests.

- Pre-commit hooks MUST remain active; contributors MUST NOT bypass them with `--no-verify`.
- CI reproduces these checks on every pull request.

### Conventional Commits

All commits MUST follow the Conventional Commits specification: `<type>(<scope>): <subject>`.

- Types: `feat`, `fix`, `docs`, `chore`, `style`, `test`, `build`, `ci`, `refactor`, `perf`, `revert`.
- Subject line MUST be imperative mood, lowercase start, and under 51 characters.
- Body lines MUST wrap at 72 characters.
- Each commit MUST represent one atomic logical change.
- `git-cliff` generates the changelog from these commits; commits are the source of truth. Do not hand-maintain `## [Unreleased]` (regenerate via `git cliff --unreleased` or `scripts/update-unreleased.sh`). Manual edits are limited to released sections for light curation, factual corrections, or formatting cleanup.

### Documentation Hygiene

Documentation decays with code. Any behavior-affecting change MUST update affected docstrings, READMEs, and related documentation in the same commit.

A documentation gap is a bug.

## Governance

This constitution is the authoritative reference for all development practices in this repository. It supersedes ad-hoc conventions, verbal agreements, and conflicting documentation.

- **Amendments**: A change to a convention MUST update the file that states it in the same pull request, with the rationale in the commit message. Git history records when and why each rule changed; this file carries no version number.
- **Compliance**: All pull requests and code reviews MUST verify adherence to these principles. Violations MUST be flagged and resolved before merge.

_When in doubt, choose the approach that is simplest to test._

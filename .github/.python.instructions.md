---
applyTo: '**/*.py'
---

# Python Conventions

This file holds the conventions for Python code and its tests. The project constitution, `.specify/memory/constitution.md`, holds the principles and quality gates for every change.

## Type Hints

- Use modern Python 3.12+ style: built-in generics (`list[str]`, `dict[str, int]`), union syntax (`X | Y`), and abstract types from `collections.abc`.
- All function and method signatures MUST be fully annotated.
- Accept the broadest reasonable input types and return the narrowest practical types.
- Annotate class attributes and significant variables.
- Use Pydantic's numeric convenience types, such as `NegativeInt` and `NonPositiveFloat`, where they enforce a constraint at the type level.
- Use `typing.Annotated` with `pydantic.Field` to define reusable constrained types. These patterns are examples, not included by default:

  ```python
  FinitePositiveFloat = Annotated[FiniteFloat, Field(gt=0.0)]
  Probability = Annotated[NonNegativeFloat, Field(le=1.0)]
  NonEmptyStr = Annotated[str, Field(min_length=1)]
  ```

## Docstrings (Google Style)

- Modules, classes, functions, and methods MUST include docstrings. Test modules are the exception; see below.
- Document constants and `Enum` members.
- Docstrings MUST begin immediately after opening quotes with a capital letter and end with a period.
- Module docstrings SHOULD be noun phrases summarizing what the module provides, as class docstrings are (`Frame loading and S3 caching.`). Ruff `D401` does not check them. A test module needs a docstring only when it adds information a reader needs, such as how to run the tests, an unusual setup, or an external dependency; `Tests for foo.bar.` adds nothing. `tests/**` is exempt from `D100`.
- Class docstrings SHOULD be noun phrases. Function and method docstrings SHOULD be imperative-mood verb phrases. Exception: any callable returning `bool` MAY use a "Whether ..." state-predicate docstring.
- `@property` docstrings for non-boolean return types SHOULD be noun phrases describing the computed value.
- Class names SHOULD be noun-like. Function and method names SHOULD be verb-like for dynamic actions. Exception: any callable returning `bool` MAY use stative-predicate names such as `is_ready`, `has_data`, or `can_retry`.
- `@property` names for non-boolean return types SHOULD be noun-like. Boolean properties MAY use bare adjectives such as `valid` or `empty`.
- **Test functions and methods invert the imperative-mood rule.** They MUST be named `test_*` (pytest's collection contract). Their docstrings MUST state a truth-apt proposition in the present-tense indicative -- the falsifiable claim the test body exists to refute -- not an imperative verb phrase. `Identical flat dicts score 1.0.`, `Unknown nested keys are rejected.` (passive), and `The schema rejects unknown nested keys.` (active) are all correct; `Reject unknown nested keys.` (imperative) and `Assert that identical flat dicts score 1.0.` (framing verb) are not. Active and passive voice are equally acceptable -- pick whichever reads as the clearest claim; a trailing `..., so <why it matters>` clause is OPTIONAL. This inversion covers test function and method docstrings only. Module docstrings follow the module rule above. `tests/**/test_*.py` is exempt from `D401` so declarative first lines pass lint; because per-file ignores are file-scoped, that exemption also lifts `D401` from non-test helper functions defined in those files. Dedicated helper modules (`conftest.py`, `_*.py`) keep imperative-mood enforcement.
- Docstrings MUST NOT duplicate parameter types from annotations.
- A one-line docstring MAY omit `Args:`, `Returns:`, and `Raises:` when the name and annotations say everything. A docstring with a body MUST include `Returns:` for a non-`None` return and `Raises:` for each intentionally raised exception; `Args:` stays optional when the signature is self-explanatory. Ruff `DOC201` and `DOC501` enforce this; `DOC201` accepts a summary that begins `Return ...` as documenting the return.
- Include an `Args:` section only when it adds material value, as for critical code, complex or opaque logic, a gotcha, or a non-obvious parameter, never just to list the arguments' names; when you include one, do not repeat what the signature makes clear, such as a type or a self-explanatory name.
- When the annotation hides what a return means, write a body with a `Returns:` section: what each element of a tuple is, the expected keys of a mapping, the shape, dtype and units of an array, and the meaning of any sentinel value.

## Style

- Be Pythonic. Prefer standard library solutions when they satisfy requirements.
- Raise specific exceptions and avoid silently swallowing errors in core logic.
- Use `concurrent.futures` for parallelism or `asyncio` for async I/O. Concurrency SHOULD be optional, controlled by a flag or an argument. Always include a serial implementation.
- Use `__slots__` for classes where memory optimization is beneficial or to prevent dynamic attribute creation.
- Use a `NamedTuple` or a dataclass, not a plain tuple, for a return value with more than three elements.
- Use `StrEnum` and `auto()` for string-based enumerations.
- Prefer `pathlib.Path` over `os.path` or string manipulation for file system paths.
- Use a `set` for membership checks where appropriate, but be mindful of the overhead of casting an iterable to a set.
- Avoid repeated dot-notation access in tight loops: cache a static method or attribute outside the loop, such as `append_to_my_list = my_list.append`.
- Define `__all__` as a tuple, not a list, and omit its parentheses if it fits on one line. Place it immediately below the module docstring, or below the `from __future__` imports.

## Libraries

- Use `typer` with `rich-argparse` for command-line interfaces.
- Prefer `polars` over `pandas` for data manipulation.
- Use structured logging with consistent, parseable output.
- Use `yapic-json` for high-performance JSON processing.
- Use `tqdm` or `rich.progress` for long-running tasks where performance allows.

## Command-Line Tools

- Give every command-line tool a helpful `--help` message.
- Use colors where helpful.
- Use a heredoc (a multi-line string) for a tool's docstring or usage text.

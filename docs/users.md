# User Notes

These are high-level notes for people trying `rules_pyrefly` in an existing
Bazel Python project.

## Getting Started

- Add `rules_pyrefly` alongside the existing Python rules, then pin a Pyrefly
  version explicitly. The recommended version is Pyrefly `1.5.1`.
- Define a separate `pyrefly_aspect` instead of replacing an existing
  `mypy_aspect` immediately. This makes it easy to compare results.
- If the existing mypy aspect loads generated type dependencies, put the
  Pyrefly aspect in its own `.bzl` file so Pyrefly runs stay isolated.
- Keep the same opt-out tags that the project already uses for type checking,
  such as `no-mypy` or `no-checks`, so generated or intentionally skipped
  targets stay skipped.
- Use `pyrefly_hint` through `aspect_hints` when selection must use `select()` or
  a target needs different preset or severity settings from the aspect defaults.
  It is newer than the 0.2.0 release.

## Running Checks

- For type-check-only runs, use `--output_groups=pyrefly`, not
  `--output_groups=+pyrefly`. The `+` form also builds normal target outputs,
  which can surface unrelated build failures.
- Start with one small `py_library` target before running `//...`.
- Once one target works, run with `--keep_going` over a wider target pattern to
  collect multiple Pyrefly findings in one pass.

## Reading Results

- Treat Pyrefly findings as code-review candidates first. Some diagnostics point
  to real bugs, while others reveal missing runtime checks or assumptions that
  were previously implicit.
- Prefer small code fixes for real findings over broad suppressions.
- If adding `rules_pyrefly` changes resolved dependency versions, review those
  Bazel warnings separately from Pyrefly's type diagnostics.

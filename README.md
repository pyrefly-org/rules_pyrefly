# rules_pyrefly

Bazel rules for running [Pyrefly](https://github.com/facebook/pyrefly) type
checking over `py_*` targets.

## Status

`rules_pyrefly` is an experimental integration for `pyrefly bazel-check`. It can
run Pyrefly through a registered Bzlmod toolchain or through a direct
`pyrefly_cli` executable override.

Pyrefly `1.5.1` is the recommended version. The checked-in release metadata
includes every stable Pyrefly release from `1.2.0` to `1.5.1`. Pyrefly `1.2.0`
is the first stable release that includes the experimental `bazel-check`
command.

For more detail, see the [design](docs/design.md), [integration
notes](docs/integration.md), and [user notes](docs/users.md).

## Usage

Add the ruleset and register a Pyrefly toolchain in `MODULE.bazel`:

```starlark
bazel_dep(name = "rules_pyrefly", version = "<version>")

pyrefly = use_extension("@rules_pyrefly//pyrefly:extensions.bzl", "pyrefly")
pyrefly.toolchain(version = "1.5.1")
use_repo(pyrefly, "pyrefly_toolchains")
register_toolchains("@pyrefly_toolchains//:all")
```

The selected Pyrefly version must either be present in the ruleset's checked-in
release metadata or be supplied with explicit release asset checksums. Use
`base_url` with checksums for forks, mirrors, or prereleases outside the default
Pyrefly GitHub release location.

Define an aspect in a project-local `.bzl` file, for example
`tools/aspects.bzl`. The file must be in a package, so `tools` needs a
`BUILD.bazel` file (an empty one is enough):

```starlark
load("@rules_pyrefly//pyrefly:pyrefly.bzl", "pyrefly")

pyrefly_aspect = pyrefly()
```

Register it in `.bazelrc`:

```starlark
build:pyrefly --aspects=//tools:aspects.bzl%pyrefly_aspect
build:pyrefly --output_groups=pyrefly
```

Then run:

```shell
bazel build --config=pyrefly //...
```

Use `--output_groups=+pyrefly` only when you also want Bazel to build the
targets' normal outputs. For type-check-only runs, `--output_groups=pyrefly`
keeps unrelated build failures out of the Pyrefly pass.

## Configuration

The default aspect infers the target Python version from the active
`rules_python` toolchain and the target platform from Bazel platform
constraints. Pass `python_version` or `system_platform` only when that inference
is not enough for a workspace.

The `pyrefly()` aspect factory accepts these options:

| Option | Default | Purpose |
| --- | --- | --- |
| `pyrefly_cli` | Registered toolchain | Executable override supplied as a `Label`. |
| `python_version` | Inferred | Target Python version, such as `"3.12"`. |
| `system_platform` | Inferred | Target `sys.platform` value, such as `"linux"`, `"darwin"`, or `"win32"`. |
| `preset` | Unset | Pyrefly preset passed to `bazel-check`. |
| `min_severity` | `"error"` | Minimum reported severity: `"ignore"`, `"info"`, `"warn"`, or `"error"`. |
| `error_severities` | `{}` | Per-error-kind severity overrides. |
| `suppression_tags` | `["no-pyrefly"]` | Target tags that disable checking. |
| `opt_in_tags` | `[]` | When nonempty, tags that enable checking when present on the target or its Pyrefly hint. |
| `color` | `"always"` | Diagnostic color mode: `"auto"`, `"always"`, or `"never"`. |

`error_severities` maps Pyrefly error-kind names to the same four severity
values accepted by `min_severity`. Suppression tags take precedence over opt-in
tags. For example:

```starlark
pyrefly_aspect = pyrefly(
    color = "auto",
    error_severities = {"bad-assignment": "error"},
    min_severity = "warn",
    suppression_tags = ["no-pyrefly", "no-checks"],
)
```

### Target-local configuration

Use `pyrefly_hint` in a target's `aspect_hints` to give the target local
configuration or supply opt-in tags. `pyrefly_hint` and `PyreflyHintInfo` are
newer than the 0.2.0 release, so this needs a later release.

```starlark
load(
    "@rules_pyrefly//pyrefly:pyrefly.bzl",
    "pyrefly_hint",
)

pyrefly_hint(
    name = "strict_pyrefly",
    error_severities = {"bad-assignment": "error"},
    min_severity = "warn",
    preset = "strict",
)

py_library(
    name = "library",
    srcs = ["library.py"],
    aspect_hints = [":strict_pyrefly"],
)
```

The aspect skips a target if its tags match `suppression_tags` or its hint sets
`suppress = True`. A shared hint can set a preset and use `select()` on
`suppress` to skip checks on specific platforms. When a check runs, the hint's
nonempty `preset` and `min_severity` replace the aspect defaults, and the hint's
`error_severities` entries take precedence over the aspect-level entries.

When an aspect has a nonempty `opt_in_tags` list, the target or its hint must
supply a tag from that list. For example, an aspect created with
`pyrefly(opt_in_tags = ["pyrefly"])` can check a target only in a given build
configuration:

```starlark
pyrefly_hint(
    name = "conditional_pyrefly",
    opt_in_tags = select({
        "//tools:enable_pyrefly": ["pyrefly"],
        "//conditions:default": [],
    }),
)

py_library(
    name = "library",
    srcs = ["library.py"],
    aspect_hints = [":conditional_pyrefly"],
)
```

You can also use `select()` on `aspect_hints` to choose which hint to attach.
Attach at most one hint providing `PyreflyHintInfo` to a target. Other aspect
hints are ignored. Advanced integrations may load `PyreflyHintInfo` directly
and return it from a custom lightweight hint rule.

Use `pyrefly_cli` when testing a local or otherwise preinstalled Pyrefly binary:

```starlark
pyrefly_aspect = pyrefly(
    pyrefly_cli = Label("@local_pyrefly//:pyrefly"),
)
```

The aspect follows the `rules_python` `python_import_all_repositories` setting
when it builds repository-root search-path facts for Pyrefly.

Generated `pyrefly bazel-check` input JSON files are available through the
debug-only `pyrefly_input` output group.

## Examples

The demo workspace consumes this repository through `local_path_override`:

```shell
cd examples/demo
bazel build --config=pyrefly //...
```

The demo includes `//:type_error`, a manual target with an intentional type
error:

```shell
bazel build --config=pyrefly //:type_error
```

To test a local Pyrefly binary instead of the release toolchain, create a Bazel
repository that exposes the binary as a public executable target named
`//:pyrefly`, then inject it as `@local_pyrefly`:

```shell
bazel build \
  --inject_repository=local_pyrefly=/path/to/local_pyrefly \
  --aspects=//:aspects_local.bzl%pyrefly_aspect \
  --output_groups=pyrefly \
  //...
```

## Development

Common checks:

```shell
bazel build //...
bazel run @buildifier_prebuilt//:buildifier -- -mode=check -r .
python tests/verify_demo.py
```

Toolchain resolution coverage downloads release assets and needs BCR and GitHub
release access:

```shell
python tests/verify_toolchain_resolution.py
python tests/verify_toolchain_resolution.py --output-group=pyrefly
```

The first command checks generated input JSON without executing the downloaded
Pyrefly binary. The second command exercises the real `bazel-check` action path.

## License

`rules_pyrefly` is Apache 2.0 licensed. See [LICENSE](LICENSE) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

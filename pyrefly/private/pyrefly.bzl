# Copyright (c) Meta Platforms, Inc. and affiliates.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Pyrefly aspect implementation."""

load("@bazel_skylib//rules:common_settings.bzl", "BuildSettingInfo")
load("@rules_python//python:py_info.bzl", "PyInfo")

_PYTHON_TOOLCHAIN_TYPE = Label("@rules_python//python:toolchain_type")
_PYREFLY_TOOLCHAIN_TYPE = Label("//pyrefly:toolchain_type")
_COLORS = ["auto", "always", "never"]
_MIN_SEVERITIES = ["ignore", "info", "warn", "error"]

def _validate_error_severities(error_severities):
    if error_severities == None:
        return {}
    if type(error_severities) != "dict":
        fail("error_severities must be a dict")
    for error_kind, severity in error_severities.items():
        if type(error_kind) != "string":
            fail("error_severities keys must be strings")
        if severity not in _MIN_SEVERITIES:
            fail(
                "error_severities[{}] must be one of {}".format(
                    repr(error_kind),
                    _MIN_SEVERITIES,
                ),
            )
    return error_severities

def _pyrefly_hint_info_init(
        *,
        error_severities = None,
        min_severity = None,
        opt_in_tags = None,
        preset = None,
        suppress = False):
    error_severities = _validate_error_severities(error_severities)

    if min_severity == "":
        min_severity = None
    elif min_severity != None and min_severity not in _MIN_SEVERITIES:
        fail("min_severity must be empty or one of {}".format(_MIN_SEVERITIES))

    if opt_in_tags == None:
        opt_in_tags = []
    if type(opt_in_tags) != "list" or any([type(tag) != "string" for tag in opt_in_tags]):
        fail("opt_in_tags must be a list of strings")

    if preset == "":
        preset = None
    elif preset != None and type(preset) != "string":
        fail("preset must be a string or None")

    if type(suppress) != "bool":
        fail("suppress must be a bool")

    return {
        "error_severities": error_severities,
        "min_severity": min_severity,
        "opt_in_tags": opt_in_tags,
        "preset": preset,
        "suppress": suppress,
    }

PyreflyHintInfo, _new_pyrefly_hint_info = provider(
    doc = "Target-local Pyrefly policy supplied through aspect_hints.",
    fields = {
        "error_severities": "Per-error-kind severity overrides.",
        "min_severity": "Minimum reported severity, or None to inherit.",
        "opt_in_tags": "Tags this hint supplies for matching an aspect's opt-in tags.",
        "preset": "Pyrefly preset, or None to inherit.",
        "suppress": "Whether to skip checking the target.",
    },
    init = _pyrefly_hint_info_init,
)

def _as_json_null_if_empty(value):
    return None if value == "" else value

def _dirname(path):
    index = path.rfind("/")
    if index < 0:
        return ""
    return path[:index]

def _has_any(tags, rule_tags):
    for tag in tags:
        if tag in rule_tags:
            return True
    return False

def _opt_in(opt_in_tags, rule_tags, hint):
    if not opt_in_tags or _has_any(opt_in_tags, rule_tags):
        return True
    return hint != None and _has_any(opt_in_tags, hint.opt_in_tags)

def _rule_tags(ctx):
    if hasattr(ctx.rule.attr, "tags"):
        return ctx.rule.attr.tags
    return []

def _is_source_file(src, extension):
    return "/_virtual_imports/" not in src.short_path and src.extension == extension

def _is_same_repository_file(src, target):
    if src.owner == None:
        return False
    return src.owner.workspace_root == target.label.workspace_root

def _filter_files(files, extension):
    result = []
    for src in files:
        if _is_source_file(src, extension):
            result.append(src)
    return result

def _filter_owned_files(files, extension, target):
    result = []
    for src in files:
        if _is_source_file(src, extension) and _is_same_repository_file(src, target):
            result.append(src)
    return result

def _short_paths(files):
    result = []
    for src in files:
        result.append(src.short_path)
    return sorted(result)

def _path_overlays(files):
    entries = {}
    for src in files:
        if src.path != src.short_path:
            key = src.short_path + "\0" + src.path
            entries[key] = {
                "path": src.path,
                "short_path": src.short_path,
            }

    keys = sorted(entries.keys())
    return [entries[key] for key in keys]

def _repository_root(src, workspace_name):
    short_path = src.short_path
    if short_path.startswith("../"):
        repository_path = short_path[3:]
        index = repository_path.find("/")
        if index < 0:
            return repository_path
        return repository_path[:index]
    return workspace_name

def _repository_roots(files, workspace_name, import_all_repositories):
    if not import_all_repositories:
        return [workspace_name]

    roots = {workspace_name: True}
    for src in files:
        roots[_repository_root(src, workspace_name)] = True
    return sorted(roots.keys())

def _direct_sources(target):
    return _filter_owned_files(target[PyInfo].direct_original_sources.to_list(), "py", target)

def _direct_stubs(target):
    py_info = target[PyInfo]
    if not hasattr(py_info, "direct_pyi_files"):
        return []
    return _filter_owned_files(py_info.direct_pyi_files.to_list(), "pyi", target)

def _transitive_sources(py_info):
    return _filter_files(py_info.transitive_original_sources.to_list(), "py")

def _transitive_stubs(py_info):
    if not hasattr(py_info, "transitive_pyi_files"):
        return []
    return _filter_files(py_info.transitive_pyi_files.to_list(), "pyi")

def _find_main_file(ctx, direct_sources):
    if not hasattr(ctx.rule.attr, "main"):
        return None

    main = ctx.rule.attr.main
    if not main:
        candidates = [ctx.rule.attr.name + ".py"]
    elif type(main) == "string":
        candidates = [main]
    elif type(main) == "Target" and DefaultInfo in main:
        candidates = [src.short_path for src in main[DefaultInfo].files.to_list()]
    else:
        candidates = []

    for candidate in candidates:
        for src in direct_sources:
            if src.short_path == candidate or src.short_path.endswith("/" + candidate):
                return src.short_path

    return None

def _target_info(target, ctx):
    return {
        "label": str(target.label),
        "name": target.label.name,
        "package": target.label.package,
        "rule_kind": ctx.rule.kind if hasattr(ctx.rule, "kind") else "",
        "workspace_name": ctx.workspace_name,
    }

def _python_import_all_repositories(ctx):
    if hasattr(ctx.fragments, "py") and hasattr(ctx.fragments, "bazel_py"):
        return ctx.fragments.bazel_py.python_import_all_repositories
    return ctx.attr._python_import_all_repositories_flag[BuildSettingInfo].value

def _search_path_info(target, ctx, direct_sources, transitive_files):
    main_file = _find_main_file(ctx, direct_sources)
    import_all_repositories = _python_import_all_repositories(ctx)
    return {
        "explicit_imports": target[PyInfo].imports.to_list(),
        "main_file": main_file,
        "main_file_directory": _dirname(main_file) if main_file else None,
        "python_import_all_repositories": import_all_repositories,
        "repository_roots": _repository_roots(
            transitive_files,
            ctx.workspace_name,
            import_all_repositories,
        ),
        "workspace_name": ctx.workspace_name,
    }

def _format_interpreter_version(version_info):
    if not version_info or version_info.major == None or version_info.minor == None:
        return None
    return "{}.{}".format(version_info.major, version_info.minor)

def _infer_python_version(ctx):
    if ctx.attr._python_version:
        return ctx.attr._python_version

    toolchain = ctx.toolchains[_PYTHON_TOOLCHAIN_TYPE]
    if toolchain and hasattr(toolchain, "py3_runtime"):
        version = _format_interpreter_version(toolchain.py3_runtime.interpreter_version_info)
        if version:
            return version

    fail(
        "Could not infer python_version from the rules_python toolchain. " +
        "Pass pyrefly(python_version = ...).",
    )

def _infer_system_platform(ctx):
    if ctx.attr._system_platform:
        return ctx.attr._system_platform

    constraints = [
        (ctx.attr._linux_constraint[platform_common.ConstraintValueInfo], "linux"),
        (ctx.attr._macos_constraint[platform_common.ConstraintValueInfo], "darwin"),
        (ctx.attr._windows_constraint[platform_common.ConstraintValueInfo], "win32"),
    ]
    for constraint, system_platform in constraints:
        if ctx.target_platform_has_constraint(constraint):
            return system_platform

    fail(
        "Could not infer system_platform from the target platform. " +
        "Pass pyrefly(system_platform = ...).",
    )

def _config_info(ctx, hint):
    error_severities = dict(ctx.attr._error_severities)
    if hint:
        error_severities.update(hint.error_severities)
    preset = hint.preset if hint and hint.preset != None else _as_json_null_if_empty(ctx.attr._preset)
    return {
        "error_severities": error_severities if error_severities else None,
        "preset": preset,
        "python_version": _infer_python_version(ctx),
        "system_platform": _infer_system_platform(ctx),
    }

def _bazel_check_input(target, ctx, hint):
    py_info = target[PyInfo]
    direct_sources = _direct_sources(target)
    direct_stubs = _direct_stubs(target)
    transitive_files = _transitive_sources(py_info) + _transitive_stubs(py_info)

    return {
        "check_roots": {
            "sources": _short_paths(direct_sources),
            "stubs": _short_paths(direct_stubs),
        },
        "config": _config_info(ctx, hint),
        "path_overlays": _path_overlays(transitive_files),
        "search_path": _search_path_info(target, ctx, direct_sources, transitive_files),
        "target": _target_info(target, ctx),
    }

def _bazel_check_inputs(target):
    py_info = target[PyInfo]
    return _transitive_sources(py_info) + _transitive_stubs(py_info)

def _resolve_pyrefly_executable(ctx):
    if hasattr(ctx.attr, "_pyrefly_cli") and ctx.attr._pyrefly_cli:
        return ctx.attr._pyrefly_cli[DefaultInfo].files_to_run

    toolchain = ctx.toolchains[_PYREFLY_TOOLCHAIN_TYPE]
    if toolchain and hasattr(toolchain, "pyrefly"):
        return toolchain.pyrefly

    fail(
        "Pyrefly executable is not configured. " +
        "Pass pyrefly(pyrefly_cli = Label(\"//path/to:pyrefly\")) or register a " +
        "pyrefly_toolchain for @rules_pyrefly//pyrefly:toolchain_type.",
    )

def _target_hint(target, ctx):
    if not hasattr(ctx.rule.attr, "aspect_hints"):
        return None

    hints = []
    hint_labels = []
    for hint_target in ctx.rule.attr.aspect_hints:
        if PyreflyHintInfo in hint_target:
            hints.append(hint_target[PyreflyHintInfo])
            hint_labels.append(str(hint_target.label))

    if len(hints) > 1:
        fail(
            "{} has multiple Pyrefly aspect hints: {}. Attach at most one hint.".format(
                target.label,
                ", ".join(hint_labels),
            ),
        )
    return hints[0] if hints else None

def _min_severity(ctx, hint):
    if hint and hint.min_severity != None:
        return hint.min_severity
    return ctx.attr._min_severity

def _pyrefly_impl(target, ctx):
    if target.label.workspace_root != "":
        return []

    hint = _target_hint(target, ctx)
    rule_tags = _rule_tags(ctx)
    if _has_any(ctx.attr._suppression_tags, rule_tags):
        return []

    if hint and hint.suppress:
        return []
    if not _opt_in(ctx.attr._opt_in_tags, rule_tags, hint):
        return []

    if not _direct_sources(target) and not _direct_stubs(target):
        return []

    input_json = ctx.actions.declare_file(ctx.rule.attr.name + ".pyrefly-input.json")
    ctx.actions.write(
        output = input_json,
        content = json.encode_indent(_bazel_check_input(target, ctx, hint)) + "\n",
    )

    diagnostics_json = ctx.actions.declare_file(ctx.rule.attr.name + ".pyrefly-diagnostics.json")
    args = ctx.actions.args()
    args.add("--color")
    args.add(ctx.attr._color)
    args.add("bazel-check")
    args.add("--output")
    args.add(diagnostics_json)
    args.add("--min-severity")
    args.add(_min_severity(ctx, hint))
    args.add(input_json)

    ctx.actions.run(
        executable = _resolve_pyrefly_executable(ctx),
        arguments = [args],
        inputs = depset([input_json] + _bazel_check_inputs(target)),
        outputs = [diagnostics_json],
        mnemonic = "PyreflyBazelCheck",
        progress_message = "Pyrefly checking %{label}",
    )

    return [OutputGroupInfo(
        pyrefly = depset([diagnostics_json]),
        pyrefly_input = depset([input_json]),
    )]

def _pyrefly_cli_attr(pyrefly_cli):
    return attr.label(
        allow_files = True,
        cfg = "exec",
        default = pyrefly_cli,
        executable = True,
    )

def _pyrefly_hint_impl(ctx):
    return [PyreflyHintInfo(
        error_severities = ctx.attr.error_severities,
        min_severity = ctx.attr.min_severity,
        opt_in_tags = ctx.attr.opt_in_tags,
        preset = ctx.attr.preset,
        suppress = ctx.attr.suppress,
    )]

pyrefly_hint = rule(
    implementation = _pyrefly_hint_impl,
    attrs = {
        "error_severities": attr.string_dict(
            doc = "Per-error-kind severity overrides merged over the aspect defaults.",
        ),
        "min_severity": attr.string(
            doc = "Minimum reported severity, or empty to inherit from the aspect.",
        ),
        "opt_in_tags": attr.string_list(
            doc = "Tags this hint supplies for matching an aspect's opt-in tags.",
        ),
        "preset": attr.string(
            doc = "Pyrefly preset, or empty to inherit from the aspect.",
        ),
        "suppress": attr.bool(
            default = False,
            doc = "Skip checking the target, regardless of its other Pyrefly settings.",
        ),
    },
    doc = "Define target-local Pyrefly policy for use in aspect_hints.",
    provides = [PyreflyHintInfo],
)

def pyrefly(
        pyrefly_cli = None,
        python_version = None,
        system_platform = None,
        preset = None,
        min_severity = "error",
        error_severities = None,
        suppression_tags = None,
        opt_in_tags = None,
        color = "always"):
    """Create a Pyrefly aspect.

    Args:
        pyrefly_cli: Optional executable override. Pass a Label, not a string.
        python_version: Optional modeled Python version.
        system_platform: Optional modeled sys.platform value.
        preset: Optional Pyrefly preset config.
        min_severity: Minimum diagnostic severity.
        error_severities: Optional per-error-kind severity overrides.
        suppression_tags: Optional tags that suppress checking.
        opt_in_tags: Optional tags to match on a target or its Pyrefly hint.
        color: When to use colored Pyrefly output: "auto", "always", or "never".

    Returns:
        An aspect that exposes diagnostics through the pyrefly output group.
    """
    suppression_tags = ["no-pyrefly"] if suppression_tags == None else suppression_tags
    opt_in_tags = [] if opt_in_tags == None else opt_in_tags
    error_severities = _validate_error_severities(error_severities)
    if color not in _COLORS:
        fail("color must be one of {}".format(_COLORS))
    if min_severity not in _MIN_SEVERITIES:
        fail("min_severity must be one of {}".format(_MIN_SEVERITIES))
    if pyrefly_cli != None and type(pyrefly_cli) != "Label":
        fail("pyrefly_cli must be a Label, for example Label(\"//tools:pyrefly\")")

    attrs = {
        "_color": attr.string(default = color),
        "_error_severities": attr.string_dict(default = error_severities),
        "_linux_constraint": attr.label(default = Label("@platforms//os:linux")),
        "_macos_constraint": attr.label(default = Label("@platforms//os:macos")),
        "_min_severity": attr.string(default = min_severity),
        "_opt_in_tags": attr.string_list(default = opt_in_tags),
        "_preset": attr.string(default = preset or ""),
        "_python_import_all_repositories_flag": attr.label(
            default = Label("@rules_python//python/config_settings:experimental_python_import_all_repositories"),
        ),
        "_python_version": attr.string(default = python_version or ""),
        "_suppression_tags": attr.string_list(default = suppression_tags),
        "_system_platform": attr.string(default = system_platform or ""),
        "_windows_constraint": attr.label(default = Label("@platforms//os:windows")),
    }
    if pyrefly_cli != None:
        attrs["_pyrefly_cli"] = _pyrefly_cli_attr(pyrefly_cli)

    toolchains = [
        config_common.toolchain_type(
            _PYTHON_TOOLCHAIN_TYPE,
            mandatory = False,
        ),
    ]
    if pyrefly_cli == None:
        toolchains.append(config_common.toolchain_type(
            _PYREFLY_TOOLCHAIN_TYPE,
            mandatory = False,
        ))

    return aspect(
        implementation = _pyrefly_impl,
        attr_aspects = ["deps"],
        attrs = attrs,
        doc = "Run Pyrefly over Python targets.",
        fragments = ["py", "bazel_py"],
        required_providers = [PyInfo],
        toolchains = toolchains,
    )

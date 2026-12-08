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

import json
from pathlib import Path


def fail(message: str) -> None:
    raise AssertionError(message)


def read_json(bazel_bin: Path, path: str) -> dict:
    file = bazel_bin / path
    if not file.exists():
        fail(f"expected {file} to exist")
    return json.loads(file.read_text())


def assert_absent(bazel_bin: Path, path: str) -> None:
    file = bazel_bin / path
    if file.exists():
        fail(f"expected {file} to be absent")


def assert_equal(actual, expected, message: str) -> None:
    if actual != expected:
        fail(f"{message}: expected {expected!r}, got {actual!r}")


def assert_in(actual, expected, message: str) -> None:
    if actual not in expected:
        fail(f"{message}: expected one of {expected!r}, got {actual!r}")


def assert_non_empty_string(actual, message: str) -> None:
    if not isinstance(actual, str) or not actual:
        fail(f"{message}: expected a non-empty string, got {actual!r}")


def assert_contains_suffix(values: list[str], suffix: str, message: str) -> None:
    if not any(value.endswith(suffix) for value in values):
        fail(f"{message}: expected one value ending in {suffix!r}, got {values!r}")


def assert_contains_substring(values: list[str], substring: str, message: str) -> None:
    if not any(substring in value for value in values):
        fail(f"{message}: expected one value containing {substring!r}, got {values!r}")


def assert_overlay_contains(data: dict, short_path: str) -> None:
    overlays = data["path_overlays"]
    for overlay in overlays:
        if overlay["short_path"] == short_path:
            if overlay["path"] == short_path:
                fail(f"overlay for {short_path!r} did not record a distinct action path")
            return
    fail(f"expected path_overlays to contain {short_path!r}, got {overlays!r}")


def check_common_shape(data: dict, name: str, expected_import_all: bool) -> None:
    assert_equal(data["target"]["name"], name, f"{name} target name")
    assert_non_empty_string(data["config"]["python_version"], f"{name} python version")
    assert_in(
        data["config"]["system_platform"],
        ["darwin", "linux", "win32"],
        f"{name} system platform",
    )
    assert_equal(
        data["search_path"]["python_import_all_repositories"],
        expected_import_all,
        f"{name} import-all flag",
    )


def assert_workspace_roots(data: dict, name: str) -> None:
    assert_equal(
        data["search_path"]["repository_roots"],
        [data["search_path"]["workspace_name"]],
        f"{name} repository roots",
    )


def check_default(bazel_bin: Path, expected_import_all: bool) -> None:
    custom_hint = read_json(bazel_bin, "custom_hint_checked.pyrefly-input.json")
    check_common_shape(custom_hint, "custom_hint_checked", expected_import_all)
    assert_workspace_roots(custom_hint, "custom_hint_checked")
    assert_equal(custom_hint["config"]["preset"], None, "custom hint preset")
    assert_equal(
        custom_hint["config"]["error_severities"],
        {"bad-assignment": "error", "bad-return": "warn"},
        "custom hint inherited error severities",
    )

    hello = read_json(bazel_bin, "hello.pyrefly-input.json")
    check_common_shape(hello, "hello", expected_import_all)
    assert_workspace_roots(hello, "hello")
    assert_equal(hello["check_roots"]["sources"], ["hello.py"], "hello sources")
    assert_equal(hello["check_roots"]["stubs"], [], "hello stubs")
    assert_equal(hello["path_overlays"], [], "hello overlays")

    with_stub = read_json(bazel_bin, "with_stub.pyrefly-input.json")
    check_common_shape(with_stub, "with_stub", expected_import_all)
    assert_workspace_roots(with_stub, "with_stub")
    assert_equal(with_stub["check_roots"]["sources"], ["with_stub.py"], "with_stub sources")
    assert_equal(with_stub["check_roots"]["stubs"], ["with_stub.pyi"], "with_stub stubs")

    with_imports = read_json(bazel_bin, "with_imports.pyrefly-input.json")
    check_common_shape(with_imports, "with_imports", expected_import_all)
    assert_workspace_roots(with_imports, "with_imports")
    assert_contains_suffix(
        with_imports["search_path"]["explicit_imports"],
        "custom_import_root",
        "with_imports explicit imports",
    )

    generated = read_json(bazel_bin, "generated_lib.pyrefly-input.json")
    check_common_shape(generated, "generated_lib", expected_import_all)
    assert_workspace_roots(generated, "generated_lib")
    assert_equal(generated["check_roots"]["sources"], ["generated.py"], "generated_lib sources")
    assert_overlay_contains(generated, "generated.py")

    uses_generated = read_json(bazel_bin, "uses_generated.pyrefly-input.json")
    check_common_shape(uses_generated, "uses_generated", expected_import_all)
    assert_workspace_roots(uses_generated, "uses_generated")
    assert_equal(
        uses_generated["check_roots"]["sources"],
        ["uses_generated.py"],
        "uses_generated sources",
    )
    assert_overlay_contains(uses_generated, "generated.py")

    demo_app = read_json(bazel_bin, "demo_app.pyrefly-input.json")
    check_common_shape(demo_app, "demo_app", expected_import_all)
    assert_workspace_roots(demo_app, "demo_app")
    assert_equal(demo_app["search_path"]["main_file"], "demo_app.py", "demo_app main")
    assert_equal(demo_app["search_path"]["main_file_directory"], "", "demo_app main dir")

    demo_test = read_json(bazel_bin, "demo_test.pyrefly-input.json")
    check_common_shape(demo_test, "demo_test", expected_import_all)
    assert_workspace_roots(demo_test, "demo_test")
    assert_equal(demo_test["search_path"]["main_file"], "demo_test.py", "demo_test main")
    assert_equal(demo_test["search_path"]["main_file_directory"], "", "demo_test main dir")

    hint_configured = read_json(bazel_bin, "hint_configured.pyrefly-input.json")
    check_common_shape(hint_configured, "hint_configured", expected_import_all)
    assert_workspace_roots(hint_configured, "hint_configured")
    assert_equal(hint_configured["config"]["preset"], "strict", "hint preset")
    assert_equal(
        hint_configured["config"]["error_severities"],
        {
            "bad-assignment": "error",
            "bad-return": "error",
            "missing-attribute": "info",
        },
        "hint error severities",
    )

    assert_absent(bazel_bin, "suppressed.pyrefly-input.json")
    # The enabled configuration can leave JSON for hint_suppressed in bazel-bin.
    # check_hint_selection uses cquery to verify that Bazel skips it by default.


def check_external_import_all(bazel_bin: Path, expected_import_all: bool) -> None:
    data = read_json(bazel_bin, "uses_rules_python_runfiles.pyrefly-input.json")
    check_common_shape(data, "uses_rules_python_runfiles", expected_import_all)
    roots = data["search_path"]["repository_roots"]
    assert_equal(roots, sorted(roots), "uses_rules_python_runfiles repository roots order")
    if expected_import_all:
        assert_contains_substring(
            roots,
            "rules_python",
            "uses_rules_python_runfiles repository roots",
        )
    else:
        assert_equal(
            roots,
            [data["search_path"]["workspace_name"]],
            "uses_rules_python_runfiles repository roots without import-all",
        )

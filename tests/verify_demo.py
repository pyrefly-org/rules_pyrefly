#!/usr/bin/env python3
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

import os
import subprocess
from pathlib import Path

import verify_demo_json


REPO_ROOT = Path(__file__).resolve().parents[1]
DEMO_ROOT = REPO_ROOT / "examples" / "demo"
BAZEL = os.environ.get("BAZEL", "bazel")
ASPECT = "--aspects=//:aspects_test.bzl%pyrefly_aspect"
OPT_IN_ASPECT = "--aspects=//:aspects_test.bzl%pyrefly_opt_in_aspect"
RULES_PYTHON_IMPORT_ALL_FLAG = (
    "--@rules_python//python/config_settings:"
    "experimental_python_import_all_repositories"
)

GREEN_TARGETS = [
    "//:custom_hint_checked",
    "//:demo_app",
    "//:demo_test",
    "//:generated_lib",
    "//:hello",
    "//:hint_configured",
    "//:hint_suppressed",
    "//:suppressed",
    "//:uses_generated",
    "//:with_imports",
    "//:with_stub",
]

EXPECTED_DEFAULT_INPUTS = [
    "custom_hint_checked.pyrefly-input.json",
    "demo_app.pyrefly-input.json",
    "demo_test.pyrefly-input.json",
    "generated_lib.pyrefly-input.json",
    "hello.pyrefly-input.json",
    "hint_configured.pyrefly-input.json",
    "uses_generated.pyrefly-input.json",
    "with_imports.pyrefly-input.json",
    "with_stub.pyrefly-input.json",
]

EXPECTED_DEFAULT_DIAGNOSTICS = [
    "custom_hint_checked.pyrefly-diagnostics.json",
    "demo_app.pyrefly-diagnostics.json",
    "demo_test.pyrefly-diagnostics.json",
    "generated_lib.pyrefly-diagnostics.json",
    "hello.pyrefly-diagnostics.json",
    "hint_configured.pyrefly-diagnostics.json",
    "uses_generated.pyrefly-diagnostics.json",
    "with_imports.pyrefly-diagnostics.json",
    "with_stub.pyrefly-diagnostics.json",
]


def run_bazel(
    *args: str,
    check: bool = True,
    capture_output: bool = False,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [BAZEL, *args],
        cwd=DEMO_ROOT,
        check=False,
        capture_output=capture_output,
        text=True,
    )
    if check and result.returncode != 0:
        details = ""
        if capture_output:
            details = f"\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        raise AssertionError(
            f"bazel {' '.join(args)} failed with exit code {result.returncode}{details}"
        )
    return result


def bazel_bin() -> Path:
    result = run_bazel("info", "bazel-bin", capture_output=True)
    return Path(result.stdout.strip())


def cquery_outputs(output_group: str, suffix: str) -> list[str]:
    query = f"set({' '.join(GREEN_TARGETS)})"
    result = run_bazel(
        "cquery",
        "--output=files",
        ASPECT,
        f"--output_groups=+{output_group}",
        query,
        capture_output=True,
    )
    outputs = []
    for line in result.stdout.splitlines():
        normalized = line.strip().replace("\\", "/")
        if normalized.endswith(suffix):
            outputs.append(normalized.rsplit("/", 1)[-1])
    return sorted(outputs)


def assert_outputs(actual: list[str], expected: list[str]) -> None:
    if actual != expected:
        raise AssertionError(f"expected outputs {expected!r}, got {actual!r}")


def cquery_target_outputs(
    target: str,
    aspect: str,
    *build_options: str,
) -> list[str]:
    result = run_bazel(
        "cquery",
        "--output=files",
        aspect,
        "--output_groups=+pyrefly_input",
        *build_options,
        target,
        capture_output=True,
    )
    return [line.strip().replace("\\", "/") for line in result.stdout.splitlines()]


def parse_bazel_major_version(output: str) -> int:
    for line in reversed(output.splitlines()):
        if line.startswith("bazel "):
            version = line.removeprefix("bazel ")
            try:
                return int(version.split(".", 1)[0])
            except ValueError:
                break
    raise AssertionError(f"could not parse Bazel version output {output!r}")


def bazel_major_version() -> int:
    result = run_bazel("--version", capture_output=True)
    return parse_bazel_major_version(result.stdout)


def import_all_repositories_flag(bazel_major: int, enabled: bool) -> str:
    value = str(enabled).lower()
    # Bazel 9 removed the native flag; rules_python provides the replacement.
    if bazel_major < 9:
        return f"--experimental_python_import_all_repositories={value}"
    return f"{RULES_PYTHON_IMPORT_ALL_FLAG}={value}"


def main() -> None:
    bazel_major = bazel_major_version()

    run_bazel(
        "build",
        ASPECT,
        "--output_groups=+pyrefly_input",
        *GREEN_TARGETS,
    )
    assert_outputs(
        cquery_outputs("pyrefly_input", ".pyrefly-input.json"),
        EXPECTED_DEFAULT_INPUTS,
    )
    verify_demo_json.check_default(bazel_bin(), expected_import_all=True)

    conditional_outputs = cquery_target_outputs(
        "//:conditionally_checked",
        OPT_IN_ASPECT,
    )
    if any(
        path.endswith("conditionally_checked.pyrefly-input.json")
        for path in conditional_outputs
    ):
        raise AssertionError(
            "expected the conditional hint target not to be checked by default"
        )

    conditional_outputs = cquery_target_outputs(
        "//:conditionally_checked",
        OPT_IN_ASPECT,
        "--define=pyrefly_hint=enabled",
    )
    if not any(
        path.endswith("conditionally_checked.pyrefly-input.json")
        for path in conditional_outputs
    ):
        raise AssertionError(
            "expected the selected aspect hint to opt the target in"
        )

    run_bazel(
        "build",
        import_all_repositories_flag(bazel_major, enabled=False),
        ASPECT,
        "--output_groups=+pyrefly_input",
        *GREEN_TARGETS,
    )
    verify_demo_json.check_default(bazel_bin(), expected_import_all=False)

    run_bazel(
        "build",
        import_all_repositories_flag(bazel_major, enabled=True),
        ASPECT,
        "--output_groups=+pyrefly_input",
        "//:uses_rules_python_runfiles",
    )
    verify_demo_json.check_external_import_all(
        bazel_bin(),
        expected_import_all=True,
    )

    run_bazel(
        "build",
        import_all_repositories_flag(bazel_major, enabled=False),
        ASPECT,
        "--output_groups=+pyrefly_input",
        "//:uses_rules_python_runfiles",
    )
    verify_demo_json.check_external_import_all(
        bazel_bin(),
        expected_import_all=False,
    )

    run_bazel(
        "build",
        ASPECT,
        "--output_groups=+pyrefly",
        *GREEN_TARGETS,
    )
    assert_outputs(
        cquery_outputs("pyrefly", ".pyrefly-diagnostics.json"),
        EXPECTED_DEFAULT_DIAGNOSTICS,
    )

    result = run_bazel(
        "build",
        ASPECT,
        "--output_groups=+pyrefly",
        "//:type_error",
        check=False,
        capture_output=True,
    )
    if result.returncode == 0:
        raise AssertionError("expected //:type_error Pyrefly check to fail")
    if "Incompatible assignment" not in result.stderr:
        raise AssertionError(
            "expected //:type_error stderr to contain Pyrefly diagnostic; "
            f"got:\n{result.stderr}"
        )


if __name__ == "__main__":
    main()

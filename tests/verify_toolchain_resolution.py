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

import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
BAZEL = os.environ.get("BAZEL", "bazel")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pyrefly-version",
        default=os.environ.get("PYREFLY_VERSION", "1.5.1"),
    )
    parser.add_argument(
        "--output-group",
        choices=("pyrefly", "pyrefly_input"),
        default=os.environ.get("PYREFLY_OUTPUT_GROUP", "pyrefly_input"),
    )
    return parser.parse_args()


def write_workspace(workspace: Path, pyrefly_version: str) -> None:
    repo_root = json.dumps(REPO_ROOT.as_posix())
    workspace.joinpath("MODULE.bazel").write_text(
        f'''module(
    name = "rules_pyrefly_toolchain_test",
    version = "0.0.0",
)

bazel_dep(name = "rules_pyrefly", version = "0.0.0")
bazel_dep(name = "rules_python", version = "1.7.0")

local_path_override(
    module_name = "rules_pyrefly",
    path = {repo_root},
)

pyrefly = use_extension("@rules_pyrefly//pyrefly:extensions.bzl", "pyrefly")
pyrefly.toolchain(version = {json.dumps(pyrefly_version)})
use_repo(pyrefly, "pyrefly_toolchains")
register_toolchains("@pyrefly_toolchains//:all")
''',
        encoding="utf-8",
    )
    workspace.joinpath("BUILD.bazel").write_text(
        '''load("@rules_python//python:py_library.bzl", "py_library")

py_library(
    name = "hello",
    srcs = ["hello.py"],
)
''',
        encoding="utf-8",
    )
    workspace.joinpath("aspects.bzl").write_text(
        '''load("@rules_pyrefly//pyrefly:pyrefly.bzl", "pyrefly")

pyrefly_aspect = pyrefly(
    python_version = "3.12",
)
''',
        encoding="utf-8",
    )
    workspace.joinpath("hello.py").write_text(
        '''def greeting(name: str) -> str:
    return f"hello, {name}"
''',
        encoding="utf-8",
    )


def main() -> None:
    args = parse_args()
    with tempfile.TemporaryDirectory(prefix="rules_pyrefly_toolchain.") as directory:
        workspace = Path(directory)
        write_workspace(workspace, args.pyrefly_version)
        try:
            subprocess.run(
                [
                    BAZEL,
                    "build",
                    "--aspects=//:aspects.bzl%pyrefly_aspect",
                    f"--output_groups=+{args.output_group}",
                    "//:hello",
                ],
                cwd=workspace,
                check=True,
            )
        finally:
            subprocess.run([BAZEL, "shutdown"], cwd=workspace, check=False)


if __name__ == "__main__":
    main()

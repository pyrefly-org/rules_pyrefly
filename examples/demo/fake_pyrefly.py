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
import sys
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--color", choices=("auto", "always", "never"))
    subparsers = parser.add_subparsers(dest="command", required=True)

    bazel_check = subparsers.add_parser("bazel-check")
    bazel_check.add_argument("--output", type=Path, required=True)
    bazel_check.add_argument("--min-severity", required=True)
    bazel_check.add_argument("input", type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    target_name = data["target"]["name"]
    expected_min_severity = (
        "warn" if target_name == "hint_configured" else "error"
    )
    if args.min_severity != expected_min_severity:
        raise ValueError(
            "expected --min-severity "
            f"{expected_min_severity}, got {args.min_severity!r}"
        )

    if target_name == "type_error":
        print(
            "type_error.py:1:14 Incompatible assignment [bad-assignment]",
            file=sys.stderr,
        )
        diagnostics = [
            {
                "path": "type_error.py",
                "message": "Incompatible assignment",
                "severity": "error",
            }
        ]
        return_code = 1
    else:
        diagnostics = []
        return_code = 0

    args.output.write_text(
        json.dumps({"diagnostics": diagnostics}) + "\n",
        encoding="utf-8",
    )
    return return_code


if __name__ == "__main__":
    sys.exit(main())

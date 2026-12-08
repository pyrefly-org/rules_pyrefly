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

"""Deterministic Pyrefly aspect configuration for integration tests."""

load("@rules_pyrefly//pyrefly:pyrefly.bzl", "pyrefly")

pyrefly_aspect = pyrefly(
    error_severities = {
        "bad-assignment": "error",
        "bad-return": "warn",
    },
    pyrefly_cli = Label("//:fake_pyrefly"),
)

pyrefly_opt_in_aspect = pyrefly(
    opt_in_tags = ["pyrefly"],
    pyrefly_cli = Label("//:fake_pyrefly"),
)

pyrefly_trial_aspect = pyrefly(
    opt_in_tags = ["pyrefly-trial"],
    pyrefly_cli = Label("//:fake_pyrefly"),
)

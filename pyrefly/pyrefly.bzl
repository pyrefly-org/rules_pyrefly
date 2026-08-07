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

"""Public API for the Pyrefly Bazel rules."""

load(
    "//pyrefly/private:pyrefly.bzl",
    _PyreflyHintInfo = "PyreflyHintInfo",
    _pyrefly = "pyrefly",
    _pyrefly_hint = "pyrefly_hint",
)

PyreflyHintInfo = _PyreflyHintInfo
pyrefly = _pyrefly
pyrefly_hint = _pyrefly_hint

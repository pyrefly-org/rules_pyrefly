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

from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "workflows" / "update_pyrefly_releases.py"
SPEC = importlib.util.spec_from_file_location("update_pyrefly_releases", SCRIPT)
assert SPEC is not None and SPEC.loader is not None
update = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(update)

ASSETS = ["pyrefly-a.tar.gz", "pyrefly-b.zip"]


def release(version: str, prerelease: bool = False, digests: bool = True) -> dict:
    return {
        "tag_name": version,
        "draft": False,
        "prerelease": prerelease,
        "assets": [
            {
                "name": asset,
                "digest": f"sha256:{index:064x}" if digests else None,
            }
            for index, asset in enumerate(ASSETS + ["pyrefly-wasm.tar.gz"])
        ],
    }


class UpdatePyreflyReleasesTest(unittest.TestCase):
    def test_checked_in_versions_round_trip(self) -> None:
        source = update.VERSIONS.read_text(encoding="utf-8")
        self.assertEqual(
            update.render_releases(source, update.parse_releases(source)), source
        )

    def test_reads_supported_assets_from_toolchain_repo(self) -> None:
        assets = update.supported_assets(
            update.TOOLCHAIN_REPO.read_text(encoding="utf-8")
        )
        self.assertIn("pyrefly-macos-arm64.tar.gz", assets)
        self.assertIn("pyrefly-windows-x86_64.zip", assets)

    def test_adds_only_newer_stable_releases(self) -> None:
        added = update.new_releases(
            [
                release("1.6.0"),
                release("1.6.0-dev.1", prerelease=True),
                release("1.5.10"),
                release("1.5.1"),
                release("1.4.0"),
            ],
            ["1.4.0", "1.5.1"],
            ASSETS,
        )
        self.assertEqual(sorted(added), ["1.5.10", "1.6.0"])
        self.assertEqual(
            added["1.6.0"],
            {"pyrefly-a.tar.gz": f"{0:064x}", "pyrefly-b.zip": f"{1:064x}"},
        )

    def test_fails_when_digests_are_missing(self) -> None:
        with self.assertRaisesRegex(ValueError, "no SHA-256 digest"):
            update.new_releases([release("2.0.0", digests=False)], ["1.0.0"], ASSETS)

    def test_adds_changelog_entries_under_unreleased(self) -> None:
        source = (
            "# Changelog\n\n## [Unreleased]\n\n### Added\n\n- Existing.\n\n"
            "## [0.1.0] - 2026-08-01\n\n### Added\n\n- Old.\n"
        )
        self.assertEqual(
            update.add_changelog_entries(source, ["1.5.2"]),
            "# Changelog\n\n## [Unreleased]\n\n### Added\n\n"
            "- Checked-in release metadata for Pyrefly 1.5.2.\n- Existing.\n\n"
            "## [0.1.0] - 2026-08-01\n\n### Added\n\n- Old.\n",
        )

    def test_creates_added_section_when_unreleased_has_none(self) -> None:
        source = "## [Unreleased]\n\n## [0.1.0] - 2026-08-01\n\n### Added\n\n- Old.\n"
        self.assertEqual(
            update.add_changelog_entries(source, ["1.5.2"]),
            "## [Unreleased]\n\n### Added\n\n"
            "- Checked-in release metadata for Pyrefly 1.5.2.\n\n"
            "## [0.1.0] - 2026-08-01\n\n### Added\n\n- Old.\n",
        )


if __name__ == "__main__":
    unittest.main()

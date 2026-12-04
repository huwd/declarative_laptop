"""Tests for package-diff.py.

Run with: python3 -I -m unittest discover -s ci -p 'test_*.py'
"""

import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "package_diff", Path(__file__).with_name("package-diff.py")
)
package_diff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(package_diff)


class SplitName(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(package_diff.split_name("mdcat-2.20.2"), ("mdcat", "2.20.2"))

    def test_dash_before_letter_stays_in_name(self):
        self.assertEqual(
            package_diff.split_name("python3.14-pyarrow-22.0.0"),
            ("python3.14-pyarrow", "22.0.0"),
        )

    def test_output_suffix_dropped(self):
        self.assertEqual(package_diff.split_name("ffmpeg-9.0.2-bin"), ("ffmpeg", "9.0.2"))

    def test_other_suffix_kept(self):
        self.assertEqual(package_diff.split_name("foo-1.2-rc1"), ("foo", "1.2-rc1"))

    def test_unstable_version(self):
        self.assertEqual(
            package_diff.split_name("auto-patchelf-0-unstable-2024-08-14"),
            ("auto-patchelf", "0-unstable-2024-08-14"),
        )

    def test_no_version(self):
        self.assertEqual(package_diff.split_name("etc"), ("etc", None))


class Versions(unittest.TestCase):
    def test_wrapper_variants_collapse(self):
        self.assertEqual(
            package_diff.versions(["discord-1.0.171", "discord-1.0.171-bwrap", "bind-9.20.31-host"]),
            {"discord": {"1.0.171"}, "bind": {"9.20.31-host"}},
        )

    def test_distinct_versions_kept(self):
        self.assertEqual(
            package_diff.versions(["electron-43.8.12", "electron-45.4.1", "dbus-1", "dbus-1.16.4"]),
            {"electron": {"43.8.12", "45.4.1"}, "dbus": {"1", "1.16.4"}},
        )


class Report(unittest.TestCase):
    def test_changes(self):
        old = ["ffmpeg-9.0.2", "ffmpeg-9.0.2-bin", "rsync-3.5.0", "etc"]
        new = ["ffmpeg-9.1", "ffmpeg-9.1-bin", "mdcat-2.20.2", "etc"]
        self.assertEqual(
            package_diff.report(old, new),
            "Store paths: 4 → 4\n"
            "\n"
            "Version changes (1):\n"
            "  ffmpeg: 9.0.2 → 9.1\n"
            "\n"
            "Added (1):\n"
            "  mdcat: 2.20.2\n"
            "\n"
            "Removed (1):\n"
            "  rsync: 3.5.0\n",
        )

    def test_no_changes(self):
        names = ["ffmpeg-9.0.2", "etc"]
        self.assertEqual(
            package_diff.report(names, names),
            "Store paths: 2 → 2\n\nNo package version changes.\n",
        )


if __name__ == "__main__":
    unittest.main()

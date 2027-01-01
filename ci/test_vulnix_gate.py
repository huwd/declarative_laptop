"""Tests for vulnix-gate.py.

Run with: python3 -I -m unittest discover -s ci -p 'test_*.py'
"""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "vulnix_gate", Path(__file__).with_name("vulnix-gate.py")
)
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)


def item(pname, version, affected=(), whitelisted=(), cvss=None):
    """A package as vulnix's --json output gives it."""
    return {
        "pname": pname,
        "version": version,
        "affected_by": list(affected),
        "whitelisted": list(whitelisted),
        "cvssv3_basescore": cvss or {},
        "description": {},
    }


KEV = {"CVE-2099-0001": {"cveID": "CVE-2099-0001", "dateAdded": "2099-01-01"}}


class PackagesJson(unittest.TestCase):
    def test_strips_outputs_and_skips_unversioned(self):
        got = gate.packages_json(["ffmpeg-9.1-bin", "ffmpeg-9.1-lib", "etc-hosts", "zlib-1.3.1"])
        self.assertEqual(sorted(got), ["ffmpeg-9.1", "zlib-1.3.1"])
        self.assertEqual(got["zlib-1.3.1"], {"name": "zlib-1.3.1", "patches": []})


class Decide(unittest.TestCase):
    def test_finding_on_main_does_not_block(self):
        pr = [item("unbound", "1.26.3", ["CVE-1"])]
        main = [item("unbound", "1.26.2", ["CVE-1"])]
        result = gate.decide(pr, "pr", main)
        self.assertEqual(result["blocking"], 0)
        self.assertEqual([r["cve"] for r in result["existing"]], ["CVE-1"])

    def test_new_cve_blocks(self):
        pr = [item("unbound", "1.26.3", ["CVE-1", "CVE-2"])]
        main = [item("unbound", "1.26.2", ["CVE-1"])]
        result = gate.decide(pr, "pr", main)
        self.assertEqual([r["cve"] for r in result["new"]], ["CVE-2"])
        self.assertEqual(result["blocking"], 1)

    def test_same_cve_in_another_package_is_new(self):
        pr = [item("libfoo", "1", ["CVE-1"])]
        main = [item("libbar", "1", ["CVE-1"])]
        self.assertEqual(gate.decide(pr, "pr", main)["blocking"], 1)

    def test_triaged_finding_never_blocks(self):
        pr = [item("cups", "2.4.21", whitelisted=["CVE-9"])]
        result = gate.decide(pr, "pr", [])
        self.assertEqual(result["blocking"], 0)
        self.assertEqual(result["triaged"], 1)

    def test_kev_blocks_even_when_main_has_it(self):
        pr = [item("glibc", "2.44", ["CVE-2099-0001"])]
        main = [item("glibc", "2.44", ["CVE-2099-0001"])]
        result = gate.decide(pr, "pr", main, KEV)
        self.assertEqual(result["blocking"], 1)
        self.assertEqual(len(result["kev"]), 1)
        self.assertEqual(result["new"], [])

    def test_triaged_kev_does_not_block(self):
        pr = [item("glibc", "2.44", whitelisted=["CVE-2099-0001"])]
        self.assertEqual(gate.decide(pr, "pr", [], KEV)["blocking"], 0)

    def test_no_baseline_blocks_every_untriaged_finding(self):
        pr = [item("unbound", "1.26.3", ["CVE-1"])]
        self.assertEqual(gate.decide(pr, "pr", None)["blocking"], 1)

    def test_main_mode_blocks_only_kev(self):
        scan = [item("unbound", "1.26.3", ["CVE-1"]), item("glibc", "2.44", ["CVE-2099-0001"])]
        result = gate.decide(scan, "main", None, KEV)
        self.assertEqual(result["blocking"], 1)
        self.assertEqual([r["cve"] for r in result["existing"]], ["CVE-1"])


class Report(unittest.TestCase):
    def test_keeps_the_heading_the_comment_step_looks_for(self):
        result = gate.decide([], "pr", [])
        text = gate.report(result, "framework-13", "pr", True, "2027.01.01")
        self.assertTrue(text.startswith("## 🔒 vulnix CVE scan (framework-13)\n"))
        self.assertIn("**Passes", text)

    def test_warns_without_baseline_or_kev(self):
        result = gate.decide([item("a", "1", ["CVE-1"])], "pr", None)
        text = gate.report(result, "h", "pr", False, None)
        self.assertIn("No package list for `main`", text)
        self.assertIn("KEV catalogue couldn't be downloaded", text)
        self.assertIn("**Fails: 1 new finding with no triage statement.**", text)


class Main(unittest.TestCase):
    def test_exit_status_and_report_file(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "pr.json").write_text(json.dumps([item("a", "2", ["CVE-1", "CVE-2"])]))
            (d / "main.json").write_text(json.dumps([item("a", "1", ["CVE-1"])]))
            args = ["gate", "--scan", str(d / "pr.json"), "--mode", "pr", "--host", "h",
                    "--main", str(d / "main.json"), "--kev", str(d / "missing.json"),
                    "--report", str(d / "report.md")]
            self.assertEqual(gate.main(args), 1)
            self.assertIn("CVE-2", (d / "report.md").read_text())
            (d / "main.json").write_text(json.dumps([item("a", "1", ["CVE-1", "CVE-2"])]))
            self.assertEqual(gate.main(args), 0)


class Nightly(unittest.TestCase):
    ACCEPTED = [
        {
            "id": "https://example/ns/triage#ffmpeg-9.1-filters",
            "products": ["pkg:nix/ffmpeg@9.1"],
            "cves": ["CVE-1"],
            "until": "2027-01-17",
            "mitigation": "don't run filtergraphs on untrusted media.",
        },
        {"id": "x#zlib", "products": ["pkg:nix/zlib"], "cves": ["CVE-5"], "mitigation": ""},
    ]

    def test_groups_by_package_with_statements(self):
        scan = [
            item("ffmpeg", "9.1", ["CVE-1"], cvss={"CVE-1": 7.0}),
            item("ffmpeg", "9.1-headless", ["CVE-1", "CVE-2"]),
            item("cups", "2.4.21", whitelisted=["CVE-9"]),
        ]
        got = gate.nightly(scan, self.ACCEPTED, "h", KEV, "v", today="2027-01-18")
        self.assertEqual(sorted(got["packages"]), ["ffmpeg"])
        ffmpeg = got["packages"]["ffmpeg"]
        self.assertEqual(ffmpeg["versions"], ["9.1", "9.1-headless"])
        self.assertEqual(sorted(ffmpeg["cves"]), ["CVE-1", "CVE-2"])
        self.assertEqual(ffmpeg["statements"][0]["id"], "ffmpeg-9.1-filters")
        self.assertTrue(ffmpeg["statements"][0]["expired"])
        self.assertEqual(got["triaged"], {"cups": ["CVE-9"]})

    def test_marks_kev(self):
        got = gate.nightly([item("glibc", "2.44", ["CVE-2099-0001"])], [], "h", KEV, "v")
        self.assertEqual(got["packages"]["glibc"]["cves"]["CVE-2099-0001"]["kev"], "2099-01-01")


if __name__ == "__main__":
    unittest.main()

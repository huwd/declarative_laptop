"""Tests for compile.py's handling of CVE aliases.

packages/vuln-triage.nix runs these before compiling, with:
python -I -m unittest discover -s <dir> -p 'test_*.py'
"""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import compile  # noqa: E402

SHAPES = Path(os.environ.get("TRIAGE_SHAPES", Path(__file__).parents[2] / "triage" / "shapes.ttl"))

PREFIXES = """
@prefix xsd:    <http://www.w3.org/2001/XMLSchema#> .
@prefix rdfs:   <http://www.w3.org/2000/01/rdf-schema#> .
@prefix vex:    <https://openvex.dev/ns/v0.2.0#> .
@prefix nvd:    <https://nvd.nist.gov/vuln/detail/> .
@prefix triage: <https://huwd.github.io/declarative_laptop/ns/triage#> .
@prefix skos:   <http://www.w3.org/2004/02/skos/core#> .
"""

NOT_AFFECTED = """
triage:example-not-loaded
    a triage:Statement ;
    vex:product <pkg:pypi/example@1.0> ;
    vex:vulnerability nvd:CVE-2026-1 , nvd:CVE-2026-2 ;
    vex:status "not_affected" ;
    vex:justification "vulnerable_code_not_in_execute_path" ;
    vex:statusNotes "The example module is installed but nothing imports it." .
"""

ACCEPTED = """
triage:example-accepted
    a triage:Statement ;
    vex:product <pkg:pypi/example@1.0> ;
    vex:vulnerability nvd:CVE-2026-3 ;
    vex:status "affected" ;
    triage:until "2027-01-01"^^xsd:date ;
    vex:statusNotes "A real bug in the example module, with no fix released yet." ;
    vex:actionStatement "Don't open untrusted files with it." .
"""

ALIASES = """
nvd:CVE-2026-1 skos:exactMatch <https://github.com/advisories/GHSA-2222-3333-4444> .
nvd:CVE-2026-3 skos:exactMatch <https://github.com/advisories/GHSA-5555-6666-7777> .
"""


def load(turtle):
    with tempfile.NamedTemporaryFile("w", suffix=".ttl", delete=False) as f:
        f.write(PREFIXES + turtle)
    try:
        with redirect_stderr(io.StringIO()):
            return compile.load(f.name, SHAPES)
    finally:
        os.unlink(f.name)


def compiled(turtle):
    graph = load(turtle)
    found = list(compile.statements(graph))
    alias_map = compile.aliases(graph)
    vex = json.loads(compile.openvex(found, "1970-01-01T00:00:00Z", alias_map))
    risks = json.loads(compile.accepted(found, alias_map))
    return vex, risks


class Aliases(unittest.TestCase):
    def test_openvex_lists_a_cves_alias(self):
        vex, _ = compiled(NOT_AFFECTED + ALIASES)
        by_name = {s["vulnerability"]["name"]: s["vulnerability"] for s in vex["statements"]}
        self.assertEqual(by_name["CVE-2026-1"]["aliases"], ["GHSA-2222-3333-4444"])
        self.assertNotIn("aliases", by_name["CVE-2026-2"])

    def test_accepted_counts_aliases_as_the_risks_ids(self):
        _, risks = compiled(ACCEPTED + ALIASES)
        self.assertEqual(risks[0]["cves"], ["CVE-2026-3", "GHSA-5555-6666-7777"])

    def test_without_aliases_output_is_unchanged(self):
        vex, risks = compiled(NOT_AFFECTED + ACCEPTED)
        self.assertTrue(all("aliases" not in s["vulnerability"] for s in vex["statements"]))
        self.assertEqual(risks[0]["cves"], ["CVE-2026-3"])

    def test_alias_must_start_from_a_cve(self):
        bad = "<https://github.com/advisories/GHSA-2222-3333-4444> skos:exactMatch <https://github.com/advisories/GHSA-5555-6666-7777> .\n"
        with self.assertRaises(SystemExit):
            load(NOT_AFFECTED + bad)

    def test_alias_must_be_a_github_advisory(self):
        bad = "nvd:CVE-2026-1 skos:exactMatch <https://example.com/advisory/1> .\n"
        with self.assertRaises(SystemExit):
            load(NOT_AFFECTED + bad)


if __name__ == "__main__":
    unittest.main()

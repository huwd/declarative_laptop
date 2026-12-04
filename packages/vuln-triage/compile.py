"""Compile the vulnerability triage graph into each scanner's own format.

Usage: compile.py <vulnerabilities.ttl> <shapes.ttl> <output-dir> <timestamp>

The triage lives in one RDF graph, written in Turtle (ADR 0024). This
script validates it against the SHACL shapes, then writes:

  vulnix.toml     the whitelist vulnix reads (`vulnix --whitelist`)
  openvex.json    an OpenVEX document of the permanent statements, for any
                  VEX-aware scanner such as grype (`grype --vex`)
  accepted.json   the accepted risks (status "affected"), so a scanner's
                  report can label those findings with their expiry

A CVE can also have aliases: the GitHub advisory for the same bug, given as
`nvd:CVE-… skos:exactMatch <https://github.com/advisories/GHSA-…>`. grype
reports a PyPI package's findings by GHSA ID and matches a VEX statement
only by the ID it reports, so the OpenVEX document lists each alias, and
accepted.json counts it as one of the risk's IDs.

<timestamp> is the OpenVEX document's timestamp, in seconds since the
epoch; the flake passes the commit's time, so the build stays reproducible.

Validation failures are printed and exit non-zero, so `nix build
.#vuln-triage` fails on a statement that breaks the triage rules.
"""

import json
import re
import sys
from collections import OrderedDict
from datetime import datetime, timezone
from pathlib import Path

from pyshacl import validate
from rdflib import RDF, RDFS, Graph, Namespace
from rdflib.namespace import SKOS

VEX = Namespace("https://openvex.dev/ns/v0.2.0#")
TRIAGE = Namespace("https://huwd.github.io/declarative_laptop/ns/triage#")
NVD = "https://nvd.nist.gov/vuln/detail/"
PURL = re.compile(r"^pkg:(?P<type>nix|pypi)/(?P<name>[^@]+)(?:@(?P<version>.+))?$")
GHSA = "https://github.com/advisories/"
ISSUE = re.compile(r"^https://github\.com/huwd/declarative_laptop/(issues|pull)/\d+$")


def text(literal):
    """Join a multi-line literal into one paragraph.

    Statements keep one sentence per source line, as the style guide asks
    of prose, so whitespace inside a literal carries no meaning.
    """
    return " ".join(str(literal).split())


def sort_key(term):
    return str(term)


def load(data_path, shapes_path):
    data = Graph().parse(data_path, format="turtle")
    shapes = Graph().parse(shapes_path, format="turtle")
    conforms, _, report = validate(data, shacl_graph=shapes, advanced=True)
    if not conforms:
        sys.stderr.write(report)
        sys.exit(1)
    return data


def vulnerability_id(iri):
    """The ID at the end of an NVD or GitHub advisory URL, or None."""
    for prefix in (NVD, GHSA):
        if str(iri).startswith(prefix):
            return str(iri)[len(prefix):]
    return None


def aliases(graph):
    """Each CVE's GitHub advisory IDs, from its skos:exactMatch links."""
    found = {}
    for cve, advisory in graph.subject_objects(SKOS.exactMatch):
        found.setdefault(vulnerability_id(cve), set()).add(vulnerability_id(advisory))
    return {cve: sorted(ids) for cve, ids in found.items()}


def statements(graph):
    """Yield each statement as a plain dict, in a stable order."""
    for subject in sorted(graph.subjects(RDF.type, TRIAGE.Statement), key=sort_key):
        products = []
        for product in sorted(graph.objects(subject, VEX.product), key=sort_key):
            match = PURL.match(str(product))
            if not match:
                sys.exit(f"{subject}: product {product} is not a pkg:nix or pkg:pypi purl")
            products.append(match.groupdict())
        cves = []
        for cve in graph.objects(subject, VEX.vulnerability):
            found = vulnerability_id(cve)
            if found is None:
                sys.exit(f"{subject}: vulnerability {cve} is not an NVD or GitHub advisory URL")
            cves.append(found)
        until = graph.value(subject, TRIAGE.until)
        action = graph.value(subject, VEX.actionStatement)
        links = sorted(str(link) for link in graph.objects(subject, RDFS.seeAlso))
        yield {
            "id": str(subject),
            "products": products,
            "cves": sorted(cves),
            "status": str(graph.value(subject, VEX.status)),
            "justification": str(graph.value(subject, VEX.justification) or ""),
            "notes": text(graph.value(subject, VEX.statusNotes)),
            "action": text(action) if action is not None else None,
            "until": str(until) if until is not None else None,
            "issue": next((link for link in links if ISSUE.match(link)), None),
        }


def vulnix_key(product):
    """vulnix keys entries by derivation name: pname-version, or pname alone."""
    if product["version"] is None:
        return product["name"]
    return f'{product["name"]}-{product["version"]}'


def toml_string(value):
    # A JSON string is a valid TOML basic string for this content.
    return json.dumps(value, ensure_ascii=False)


def vulnix_toml(graph_statements):
    """Group statements by vulnix key.

    vulnix allows one `until` per key, so a key whose statements mix
    permanent and accepted-risk CVEs takes the earliest `until`: the
    permanent ones reappear with the others, which is the safe direction.
    """
    entries = OrderedDict()
    for statement in graph_statements:
        # vulnix reads only Nix packages and CVE IDs.
        cves = [c for c in statement["cves"] if c.startswith("CVE-")]
        for product in statement["products"]:
            if product["type"] != "nix" or not cves:
                continue
            entry = entries.setdefault(
                vulnix_key(product), {"cve": [], "until": None, "issue": None, "comment": []}
            )
            entry["cve"].extend(c for c in cves if c not in entry["cve"])
            if statement["until"] and (entry["until"] is None or statement["until"] < entry["until"]):
                entry["until"] = statement["until"]
            entry["issue"] = entry["issue"] or statement["issue"]
            entry["comment"].append(statement["notes"])
            if statement["action"]:
                entry["comment"].append("Mitigation: " + statement["action"])

    lines = [
        "# Generated by `nix build .#vuln-triage` from triage/vulnerabilities.ttl.",
        "# Do not edit: change the Turtle source instead (ADR 0024).",
    ]
    for key in sorted(entries):
        entry = entries[key]
        lines.append("")
        lines.append(f"[{toml_string(key)}]")
        lines.append("cve = [ " + ", ".join(toml_string(c) for c in sorted(entry["cve"])) + " ]")
        if entry["until"]:
            lines.append(f'until = {toml_string(entry["until"])}')
        if entry["issue"]:
            lines.append(f'issue_url = {toml_string(entry["issue"])}')
        if len(entry["comment"]) == 1:
            lines.append(f'comment = {toml_string(entry["comment"][0])}')
        else:
            lines.append("comment = [")
            lines.extend(f"  {toml_string(c)}," for c in entry["comment"])
            lines.append("]")
    return "\n".join(lines) + "\n"


def vulnerability_url(vulnerability):
    return (GHSA if vulnerability.startswith("GHSA-") else NVD) + vulnerability


def purl(product):
    if product["version"] is None:
        return f'pkg:{product["type"]}/{product["name"]}'
    return f'pkg:{product["type"]}/{product["name"]}@{product["version"]}'


def openvex(graph_statements, timestamp, alias_map=None):
    """The permanent statements, one OpenVEX statement for each CVE.

    Only not_affected and fixed statements go in: the shapes make those
    permanent, so this document needs no expiry. Accepted risks stay out,
    so a VEX-aware scanner keeps reporting them; accepted.json labels them.
    A purl without a version matches every version of the package in grype.
    A CVE's aliases go in its statement, so grype matches the GHSA IDs too.
    """
    alias_map = alias_map or {}
    vex_statements = []
    for statement in graph_statements:
        if statement["status"] not in ("not_affected", "fixed"):
            continue
        for cve in statement["cves"]:
            entry = {
                "@id": f'{statement["id"]}/{cve}',
                "vulnerability": {"@id": vulnerability_url(cve), "name": cve},
                "products": [{"@id": purl(p)} for p in statement["products"]],
                "status": statement["status"],
            }
            if alias_map.get(cve):
                entry["vulnerability"]["aliases"] = alias_map[cve]
            if statement["status"] == "not_affected":
                entry["justification"] = statement["justification"]
            entry["status_notes"] = statement["notes"]
            vex_statements.append(entry)
    document = {
        "@context": "https://openvex.dev/ns/v0.2.0",
        "@id": "https://github.com/huwd/declarative_laptop/blob/main/triage/vulnerabilities.ttl",
        "author": "https://huwdiprose.co.uk/profile#me",
        "tooling": "packages/vuln-triage/compile.py",
        "timestamp": timestamp,
        "version": 1,
        "statements": vex_statements,
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def accepted(graph_statements, alias_map=None):
    """The accepted risks. "cves" lists every ID a scanner may report for
    them, aliases included, so a GHSA finding is labelled like its CVE."""
    alias_map = alias_map or {}
    risks = [
        {
            "id": s["id"],
            "products": [purl(p) for p in s["products"]],
            "cves": sorted({*s["cves"], *(a for c in s["cves"] for a in alias_map.get(c, []))}),
            "until": s["until"],
            "mitigation": s["action"],
            "notes": s["notes"],
        }
        for s in graph_statements
        if s["status"] == "affected"
    ]
    return json.dumps(risks, indent=2, ensure_ascii=False) + "\n"


def main():
    data_path, shapes_path, out, epoch = sys.argv[1:5]
    graph = load(data_path, shapes_path)
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    found = list(statements(graph))
    alias_map = aliases(graph)
    timestamp = datetime.fromtimestamp(int(epoch), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    (out_dir / "vulnix.toml").write_text(vulnix_toml(found))
    (out_dir / "openvex.json").write_text(openvex(found, timestamp, alias_map))
    (out_dir / "accepted.json").write_text(accepted(found, alias_map))


if __name__ == "__main__":
    main()

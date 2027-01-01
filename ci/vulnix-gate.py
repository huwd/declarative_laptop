"""Decide the vulnix gate and prepare the nightly issues (ADR 0034).

Usage:
  vulnix-gate.py packages-json <package-list>
  vulnix-gate.py gate --scan <scan.json> --mode pr|main --host <host>
                      [--main <main.json>] [--kev <kev.json>]
                      [--baseline-note <text>] --report <report.md>
  vulnix-gate.py nightly --scan <scan.json> --accepted <accepted.json>
                         --host <host> [--kev <kev.json>]

packages-json turns main's saved package list (one store path name per
line, as build.yml saves it) into the packages.json that
`vulnix --from-file` reads, so main can be scanned without its closure.
Names are split as ci/package-diff.py splits them, so output suffixes such
as -lib don't hide a package. The list holds no patches, so the scan of it
can report CVEs that the closure's patches fix: a generous baseline.

gate reads a scan of the closure, run with the triage whitelist and
--show-whitelisted, so each package's "affected_by" holds its findings with
no triage statement and "whitelisted" the ones with one. In pr mode it also
reads a scan of main's package list, run without a whitelist. It then
writes the pull request comment and exits 1 when the gate fails:

  pr mode, with main's scan: a finding with no triage statement whose
    package name and CVE main doesn't have, or one in CISA's KEV catalogue
  pr mode, without main's scan: any finding with no triage statement, the
    rule from ADR 0006, because there's nothing to compare with
  main mode (pushes to main and manual runs): a finding in KEV; the
    nightly scan's issues track the rest

nightly reads the same kind of closure scan and the accepted risks compiled
from the triage, and prints JSON for ci/vulnix-issues.js: each package with
findings that have no triage statement, with CVSS scores, KEV status and
the package's accepted-risk statements, including expired ones, whose
mitigation says what to avoid until a fix lands.

A missing or unreadable KEV file means the catalogue couldn't be
downloaded: the report says so and nothing is flagged as known-exploited.
"""

import argparse
import datetime
import importlib.util
import json
import sys
from pathlib import Path

ISSUES_URL = (
    "https://github.com/huwd/declarative_laptop/issues"
    "?q=is%3Aissue+is%3Aopen+label%3Avulnerability"
)
NVD = "https://nvd.nist.gov/vuln/detail/"
# GitHub rejects comments over 65,536 characters.
COMMENT_LIMIT = 60000


def load_package_diff():
    spec = importlib.util.spec_from_file_location(
        "package_diff", Path(__file__).with_name("package-diff.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def packages_json(lines):
    """Build vulnix's packages.json from store path names."""
    split_name = load_package_diff().split_name
    packages = {}
    for line in lines:
        name, version = split_name(line.strip())
        if version:
            full = f"{name}-{version}"
            packages[full] = {"name": full, "patches": []}
    return packages


def load_kev(path):
    """Return (catalogue version, {CVE: entry}), or (None, None) if absent."""
    if not path:
        return None, None
    try:
        data = json.loads(Path(path).read_text())
        entries = {v["cveID"]: v for v in data["vulnerabilities"]}
        return data.get("catalogVersion", "unknown"), entries
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


def findings(scan, key="affected_by"):
    """Return one row per (package, CVE) in a vulnix JSON scan."""
    rows = []
    for item in scan:
        for cve in item.get(key, []):
            rows.append(
                {
                    "pname": item["pname"],
                    "version": item["version"],
                    "cve": cve,
                    "cvss": item.get("cvssv3_basescore", {}).get(cve),
                }
            )
    return rows


def decide(scan, mode, main_scan=None, kev=None):
    """Sort the untriaged findings into new, KEV and already-on-main ones.

    Returns a dict of lists of rows, plus "blocking" and "triaged" counts.
    A row in KEV goes only in "kev", even when it's also new.
    """
    untriaged = findings(scan)
    triaged = len(findings(scan, "whitelisted"))
    kev = kev or {}
    baseline = None
    if main_scan is not None:
        baseline = {(r["pname"], r["cve"]) for r in findings(main_scan)}

    result = {"new": [], "kev": [], "existing": [], "triaged": triaged}
    for row in untriaged:
        if row["cve"] in kev:
            result["kev"].append(row)
        elif mode == "main":
            result["existing"].append(row)
        elif baseline is None or (row["pname"], row["cve"]) not in baseline:
            result["new"].append(row)
        else:
            result["existing"].append(row)
    result["blocking"] = len(result["new"]) + len(result["kev"])
    return result


def count(n, what):
    return f"{n} {what}" + ("" if n == 1 else "s")


def sort_rows(rows):
    return sorted(rows, key=lambda r: (r["pname"], -(r["cvss"] or 0), r["cve"]))


def table(rows, with_kev=False):
    lines = ["| Package | Version | CVE | CVSS |"]
    if with_kev:
        lines = ["| Package | Version | CVE | CVSS | In KEV since |"]
    lines.append("| --- " * (len(lines[0].split("|")) - 2) + "|")
    for r in sort_rows(rows):
        cells = [
            f"`{r['pname']}`",
            r["version"],
            f"[{r['cve']}]({NVD}{r['cve']})",
            str(r["cvss"] or ""),
        ]
        if with_kev:
            cells.append(r.get("kev", {}).get("dateAdded", ""))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def report(result, host, mode, has_baseline, kev_version, baseline_note=None):
    """Render the pull request comment as Markdown."""
    out = [f"## 🔒 vulnix CVE scan ({host})", ""]
    if mode == "pr" and has_baseline:
        out.append(
            "Findings with no triage statement fail this check only when they're "
            "new, compared with `main` by package name and CVE, or in CISA's KEV "
            "catalogue ([ADR 0034](https://github.com/huwd/declarative_laptop/blob/"
            "main/docs/decisions/0034-gate-pull-requests-on-new-vulnerabilities.md))."
        )
        if baseline_note:
            out.append(baseline_note)
    elif mode == "pr":
        out.append(
            "> [!WARNING]\n> No package list for `main` could be restored, so there's "
            "nothing to compare with. Every finding with no triage statement fails "
            "this check, as before ADR 0034."
        )
    else:
        out.append(
            "Only findings in CISA's KEV catalogue fail this check on `main`. "
            f"The nightly scan tracks the rest in [issues]({ISSUES_URL})."
        )
    if kev_version:
        out.append(f"KEV catalogue {kev_version}.")
    else:
        out.append(
            "> [!WARNING]\n> The CISA KEV catalogue couldn't be downloaded, so no "
            "finding was checked against it."
        )
    out.append("")

    if result["blocking"]:
        parts = []
        if result["new"]:
            parts.append(count(len(result["new"]), "new finding"))
        if result["kev"]:
            parts.append(count(len(result["kev"]), "known-exploited finding"))
        out.append(f"**Fails: {' and '.join(parts)} with no triage statement.**")
    else:
        out.append("**Passes: no new or known-exploited findings without a triage statement.**")
    out.append("")

    if result["new"]:
        title = "Not on `main`" if has_baseline else "Findings with no triage statement"
        out += [f"### {title} (fails)", "", table(result["new"]), ""]
    if result["kev"]:
        out += [
            "### In CISA's KEV catalogue (fails)",
            "",
            "These are being exploited in the wild. Triage them whether or not "
            "`main` has them too, and mention KEV in the assessment.",
            "",
            table(result["kev"], with_kev=True),
            "",
        ]
    if result["existing"]:
        where = "Already on `main`" if mode == "pr" else "Tracked by the nightly scan"
        out += [
            f"<details><summary>{where}: {count(len(result['existing']), 'finding')} "
            "with no triage statement, which don't fail this check</summary>",
            "",
            f"The nightly scan keeps an [issue for each package]({ISSUES_URL}).",
            "",
            table(result["existing"]),
            "",
            "</details>",
            "",
        ]
    covered = "is" if result["triaged"] == 1 else "are"
    out.append(f"{count(result['triaged'], 'finding')} {covered} covered by triage statements.")

    text = "\n".join(out)
    if len(text) > COMMENT_LIMIT:
        text = (
            text[: text.rfind("\n", 0, COMMENT_LIMIT)]
            + "\n\n…(truncated: the job log has the whole report)"
        )
    return text


def nightly(scan, accepted, host, kev=None, kev_version=None, today=None):
    """Prepare the per-package data for the nightly issues."""
    today = today or datetime.date.today().isoformat()
    kev = kev or {}
    packages = {}
    for item in scan:
        pname = item["pname"]
        pkg = packages.setdefault(
            pname, {"versions": [], "cves": {}, "triaged": [], "statements": []}
        )
        if item["version"] not in pkg["versions"]:
            pkg["versions"].append(item["version"])
        pkg["triaged"] = sorted(set(pkg["triaged"]) | set(item.get("whitelisted", [])))
        for cve in item.get("affected_by", []):
            entry = kev.get(cve)
            pkg["cves"][cve] = {
                "cvss": item.get("cvssv3_basescore", {}).get(cve),
                "kev": entry.get("dateAdded") if entry else None,
                "description": item.get("description", {}).get(cve, ""),
            }
    for pname, pkg in packages.items():
        for statement in accepted:
            names = {p.removeprefix("pkg:nix/").split("@")[0] for p in statement["products"]}
            if pname in names:
                pkg["statements"].append(
                    {
                        "id": statement["id"].rsplit("#", 1)[-1],
                        "until": statement.get("until"),
                        "expired": bool(statement.get("until")) and statement["until"] < today,
                        "mitigation": statement.get("mitigation", ""),
                        "cves": statement.get("cves", []),
                    }
                )
    return {
        "host": host,
        "kev_catalogue": kev_version,
        # Every package the scan saw, so the issues script can tell a fixed
        # package (gone) from a triaged one (its CVEs now whitelisted).
        "triaged": {p: v["triaged"] for p, v in packages.items() if v["triaged"]},
        "packages": {p: v for p, v in packages.items() if v["cves"]},
    }


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("packages-json")
    p.add_argument("package_list")

    g = sub.add_parser("gate")
    g.add_argument("--scan", required=True)
    g.add_argument("--mode", choices=["pr", "main"], required=True)
    g.add_argument("--host", required=True)
    g.add_argument("--main")
    g.add_argument("--kev")
    g.add_argument("--baseline-note")
    g.add_argument("--report", required=True)

    n = sub.add_parser("nightly")
    n.add_argument("--scan", required=True)
    n.add_argument("--accepted", required=True)
    n.add_argument("--host", required=True)
    n.add_argument("--kev")

    args = parser.parse_args(argv)

    if args.command == "packages-json":
        lines = Path(args.package_list).read_text().splitlines()
        print(json.dumps(packages_json(lines)))
        return 0

    scan = json.loads(Path(args.scan).read_text())
    kev_version, kev = load_kev(args.kev)

    if args.command == "nightly":
        accepted = json.loads(Path(args.accepted).read_text())
        print(json.dumps(nightly(scan, accepted, args.host, kev, kev_version), indent=1))
        return 0

    main_scan = json.loads(Path(args.main).read_text()) if args.main else None
    result = decide(scan, args.mode, main_scan, kev)
    for row in result["kev"]:
        row["kev"] = kev[row["cve"]]
    text = report(
        result, args.host, args.mode, main_scan is not None, kev_version, args.baseline_note
    )
    Path(args.report).write_text(text + "\n")
    print(text)
    return 1 if result["blocking"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

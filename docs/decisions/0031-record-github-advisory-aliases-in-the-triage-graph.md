# 0031. Record GitHub advisory aliases in the triage graph

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2026-12-04
- **Recorded:** 2026-12-04
- **Discussion:** [#187](https://github.com/huwd/declarative_laptop/pull/187#issuecomment-7427278755)

## Summary

grype reports a Python package's findings by their GitHub advisory (GHSA) IDs, and applies a VEX statement only when its vulnerability name is the ID grype reported.
The triage names each bug by its CVE, so a statement about a Python package had no effect on grype.
The graph now links a CVE to its GitHub advisory with `skos:exactMatch`, and the compiler lists each one as an alias in the OpenVEX document and in `accepted.json`.

## Context

[0027](0027-add-evidence-to-the-grype-scan.md) taught grype to match Python packages against GitHub's advisories for PyPI, and let the triage name a GitHub advisory, but only one with no CVE.
The first Python statement, for 33 `nltk` advisories on 2026-12-04, named the 32 with CVEs by their CVE, as [the triage guide](../vulnerability-triage.md) said.

Tested with grype 0.122.1 against an SBOM of `nltk` 3.10.3 alone, the compiled VEX removed none of the 33 findings.
The same statements named by GHSA ID removed all of them, and so did the CVE names with each GHSA as an OpenVEX `aliases` entry.

## Options considered

### Link each CVE to its advisory in the graph (chosen)

One triple for each pair, `nvd:CVE-… skos:exactMatch <https://github.com/advisories/GHSA-…>`, records that the two IDs name the same bug.
That's a fact about the vulnerabilities rather than about this machine, so it sits beside the statements rather than inside them, and other statements about the same CVE reuse it.
The compiler adds the aliases to each OpenVEX statement, and to the IDs in `accepted.json`, which the scan comment and the fix-status report match findings against.
A SHACL shape checks each link runs from an NVD URL to a GitHub advisory URL.

### Name the GitHub advisory instead of the CVE

This needs no compiler change, but the triage would lose the CVE IDs that NVD, vulnix and the KEV catalogue use, apart from in the notes.

## Decision

A statement still names each bug by its CVE where it has one.
When grype reports that CVE by a GitHub advisory ID, the graph links the two with `skos:exactMatch`, and the compiler passes the link on as an alias.

## Consequences

- A statement about a Python package removes grype's findings, and an accepted risk in one shows in the accepted-risk table of the scan comment.
- Each GitHub advisory needs its own triple, which grype's report and `gh api /advisories/GHSA-…` supply.
- vulnix reads only Nix packages and CVE IDs, so its whitelist is unchanged.
- `packages/vuln-triage/test_compile.py` checks the aliases, and runs whenever the triage compiles.

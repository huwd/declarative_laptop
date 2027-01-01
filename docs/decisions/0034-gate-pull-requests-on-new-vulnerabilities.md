# 0034. Gate pull requests on the vulnerabilities they add, and track the rest in an issue per package

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2027-01-01
- **Recorded:** 2027-01-01
- **Discussion:** [#207](https://github.com/huwd/declarative_laptop/issues/207), [#204](https://github.com/huwd/declarative_laptop/issues/204), [#205](https://github.com/huwd/declarative_laptop/pull/205), [#208](https://github.com/huwd/declarative_laptop/pull/208)

## Summary

The vulnix gate from [0006](0006-enforce-vulnix-in-ci.md) fails a pull request whenever the whole system has a finding with no triage statement.
Whether the system is clean changes every day without any commit, because NVD adds records and triage dates expire, so the next pull request fails whatever it changes.
The gate now fails a pull request only for the vulnerabilities it adds: a CVE that the closure built by the pull request has and `main` doesn't, compared by package name and CVE.
A CVE in CISA's Known Exploited Vulnerabilities (KEV) catalogue still fails every pull request until it's triaged.
Everything else goes to the nightly scan from [0015](0015-scan-main-for-new-vulnerabilities-on-a-schedule.md), which keeps one issue open per vulnerable package, says what to avoid until it's fixed, and tracks the fix in Nixpkgs.

## Context

On 2027-01-01, `main` itself failed vulnix ([#204](https://github.com/huwd/declarative_laptop/issues/204)).
Three ffmpeg 9.0.2 acceptances had expired on 2026-12-22, and NVD had published new records for unbound, a version already in use.
Every pull request failed, including Dependabot's routine update [#205](https://github.com/huwd/declarative_laptop/pull/205), which changed neither package.
That update was replaced by [#208](https://github.com/huwd/declarative_laptop/pull/208), which had to carry the whole triage round before it could merge, as [#201](https://github.com/huwd/declarative_laptop/pull/201) had done two weeks earlier.

The friction was meant to make sure findings got triaged.
In practice it blocked unrelated updates, including ones that fixed CVEs, and it pushed triage into whichever pull request came next.
[0015](0015-scan-main-for-new-vulnerabilities-on-a-schedule.md) considered a baseline gate and deferred it: “Revisit the baseline option if this keeps blocking unrelated updates.”
It named the cost as a stored baseline per host and a rule for what counts as new.

Two facts make the baseline cheap:

- `main`'s builds already save their package list, one store path name per line, for the package diff in pull request comments ([#165](https://github.com/huwd/declarative_laptop/issues/165)). A pull request restores it without fetching `main`'s closure.
- vulnix can scan a list of package names and versions (`--from-file` with a `packages.json`) instead of a closure. Checked on 2027-01-01 against the framework-13 closure, with output suffixes such as `-lib` stripped as `ci/package-diff.py` does: the list found all 94 CVEs the closure scan found, plus 4 in `wget` that the closure scan skips because Nixpkgs carries patches named after them.

## Options considered

### Compare against `main`'s package list, scanned in the same job (chosen)

In the same job, with the same NVD cache, vulnix scans the closure built by the pull request and `main`'s saved package list, both without the triage whitelist.
A finding counts as new when its package name and CVE are in the results for the pull request and not in `main`'s.
The gate fails when a new finding has no triage statement, or when any finding without one is in KEV.

Scanning both sides with the same data means NVD's daily changes cancel each other: a record published this morning appears on both sides, so it isn't new.
Comparing without the whitelist means an expired `until` date, or a removed statement, doesn't make a finding new either: those are the nightly scan's job.
The key is the package name, not its version, so a bump that carries an existing CVE forward isn't a regression.

### Compare by package, version and CVE

This keeps 0006's rule that a version change forces a fresh assessment at pull request time.
It lost because most Nixpkgs updates move versions: the update in #208 would still have blocked on glibc, cups and ffmpeg, whose statements only needed moving to the new version.
With the name as the key, the nightly scan asks for that reassessment instead, in the package's issue.

### Build and scan `main`'s closure

This is the most faithful baseline, because it reads each package's patches the way the scan of the pull request does.
It lost on cost: most of the closure is built from this flake and isn't in any binary cache, which is why [#165](https://github.com/huwd/declarative_laptop/issues/165) stopped fetching it.

### Compare with the result of `main`'s last scan

`main` could save its findings, and a pull request could compare against them.
It lost because the two scans would use NVD data from different days, so anything published in between would look new and block the pull request, as today.

### Keep the gate, and triage faster

This is the current approach, with [#210](https://github.com/huwd/declarative_laptop/issues/210) and the nightly issue as reminders.
It keeps the strongest guarantee, but any missed date or new record blocks every pull request again.

### Report in GitHub code scanning

Uploading findings as SARIF would give GitHub's alert view and its “no new alerts” check.
It's left for later, after this lands: findings have no source location to anchor to, and dismissals would live in GitHub rather than in the triage graph ([0024](0024-keep-vulnerability-triage-in-one-rdf-graph.md)).

## Decision

### Pull requests

The build job scans the closure built by the pull request as today, and also scans `main`'s package list from the restored cache, both with `.#vulnix` and the same NVD cache.
The closure scan uses the whitelist only to mark which findings have a triage statement (`--show-whitelisted`), and the scan of `main`'s list uses none.
It then fails when either is true:

- a finding whose package name and CVE are not in `main`'s results has no triage statement
- a finding has no triage statement and its CVE is in CISA's KEV catalogue, whether or not `main` has it too

The vulnix comment on the pull request lists the new findings first, then the KEV findings, then the findings `main` already has, under a note that they don't block this pull request and link to their issues.
When no package list for `main` can be restored, there's no baseline, so the job falls back to 0006's rule and says so in the comment.
Builds of `main` and manual runs have no baseline either, so they fail only on a KEV finding, and the nightly scan reports the rest.
When the list comes from an older commit of `main` than the base of the pull request, the comment says which, as the package diff already does.

### The nightly scan

The nightly scan of `main` keeps one issue open per package with findings that have no triage statement, in place of one issue per host.

- **Opened** when a package has a finding with no triage statement, including when an `until` date passes.
- **Contents:** the CVEs with their CVSS scores and KEV status; any existing or expired statement for the package; that statement's `vex:actionStatement` as guidance on what to avoid until the fix lands; and the Nixpkgs issues and pull requests that mention the CVEs, with whether each fix has reached `nixos-unstable`.
- **Updated** each night while it's open, when the findings or the Nixpkgs links change.
- **Escalated** as it ages: a `vulnerability: overdue` label after 7 days open, and a comment each further week saying how long it has been open. It never blocks pull requests.
- **Closed** when none of the package's findings on `main` lacks a triage statement, with a comment saying whether a new version fixed them or a triage statement now covers them.

The workflow already has `issues: write` and `contents: read` ([0008](0008-ci-without-write-access.md)).
Nixpkgs is read through the public search and compare endpoints of GitHub's API, and a fix counts as reached `nixos-unstable` when the head commit of the pull request, or its merge commit, is an ancestor of that branch.

### The `pre-push` hook

The hook still runs `just scan`, but reports its findings as a warning instead of refusing the push.
A push can't be judged against `main` locally, because the package list lives in the Actions cache, and CI applies the gate anyway.

## Consequences

- A pull request fails only for vulnerabilities it brings in, or for a known-exploited one. A routine update like #205 would have merged, and its findings would have waited in their packages' issues.
- Triage moves out of update pull requests and into the issue for each package, so a triage round no longer has to ride on the update that happened to find it.
- Nothing forces triage except KEV. A finding can sit in an open, labelled issue for as long as it's left, so the issues need reading.
- An expired acceptance no longer blocks pull requests. It reopens the package's issue instead, and [#210](https://github.com/huwd/declarative_laptop/issues/210) can close once this is in place.
- The name-based key can miss a regression in one case: a CVE that `main` has patched, whose patch a pull request drops without changing the package's name. `main`'s list has no patches, so it still reports the CVE, and the gate sees nothing new. The nightly scan reports it after merge.
- Statements keyed to a version still stop matching when the version moves. The nightly scan then reopens the package's issue, where the statement moves or is rewritten, as the glibc and cups statements were in #208.
- The gate depends on the package-list cache. If entries are evicted, the fallback brings back 0006's behaviour until `main` builds again.
- When implemented, this record's status becomes Accepted, it supersedes 0006's gate, and it extends 0015. The implementation also updates `docs/vulnerability-scans.md` and `docs/vulnerability-triage.md`.

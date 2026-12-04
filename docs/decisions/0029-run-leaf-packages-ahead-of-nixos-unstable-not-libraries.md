# 0029. Run leaf packages ahead of nixos-unstable when there's a reason, and not libraries

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2026-12-04
- **Recorded:** 2026-12-04
- **Discussion:** [#166](https://github.com/huwd/declarative_laptop/issues/166), [#163](https://github.com/huwd/declarative_laptop/pull/163), [#164](https://github.com/huwd/declarative_laptop/issues/164), [#168](https://github.com/huwd/declarative_laptop/issues/168), [#169](https://github.com/huwd/declarative_laptop/issues/169)

## Summary

The system tracks `nixos-unstable` ([0002](0002-track-nixos-unstable.md)), which can trail a fix in Nixpkgs by weeks.
A package that nothing else depends on, a leaf such as `docker-sbx`, can be overridden to a newer version when there's a reason, because only that package rebuilds.
A library such as `ffmpeg` isn't overridden as a rule, because changing it rebuilds everything that links it, on the laptop and in CI.
When a library vulnerability does justify acting early, the fix is backported as a single patch, or the library is replaced only for the exposed app.
Otherwise the risk is accepted in the triage graph until the fix reaches `nixos-unstable`.

## Context

A fix in Nixpkgs reaches the system only once it's in `nixos-unstable`.
Changes to widely used packages go to the `staging` branch first, then through `staging-next` to `master`, and `nixos-unstable` follows `master` once Hydra's channel tests pass.
On 2026-12-04, ffmpeg 9.1 ([NixOS/nixpkgs#590840](https://github.com/NixOS/nixpkgs/pull/590840)) had been in `staging` for over a week, and was expected in `nixos-unstable` around 22 December.
47 new ffmpeg CVEs were accepted in the triage graph ([0024](0024-keep-vulnerability-triage-in-one-rdf-graph.md)) until that date.

The same day, [#163](https://github.com/huwd/declarative_laptop/pull/163) overrode `docker-sbx` to 0.55.0, the version on Nixpkgs `master`, with `overrideAttrs`, and [#164](https://github.com/huwd/declarative_laptop/issues/164) tracks removing the override.
The new version differed from the old one only in its version and source hash.
A `lib.warnIf` makes evaluation print a warning once Nixpkgs ships 0.55.0 or later, because an override left in place after that pins the system to an older version than Nixpkgs offers.

The cost of an override depends on where the package sits in the closure:

| Kind | Example | What an override rebuilds |
| --- | --- | --- |
| Leaf: nothing in the system depends on it | `docker-sbx`, `mdcat` | that package alone, usually a download and repack |
| Library: other packages link it | `ffmpeg`, `cups`, `sqlite` | every package that depends on it, such as Firefox, GStreamer and `mpv`, none of which cache.nixos.org then has |

## Options considered

### Override leaves freely, and libraries only narrowly (chosen)

Leaves are overridden when there's a reason, such as a vulnerability, a needed feature or a bug fix.
Libraries keep the Nixpkgs version, except when a vulnerability in one justifies the cost, and then the change is kept as small as possible.

This keeps nearly the whole system on builds from cache.nixos.org.
Accepting library vulnerabilities means living with the mitigations recorded in the triage graph, such as not opening media from unknown sources, for weeks at a time.

### Override libraries with an overlay

An overlay replaces the library everywhere, so every dependant gets the fix.
Every dependant also stops matching cache.nixos.org, so the laptop and CI compile them, on every Nixpkgs update until the override is removed.
For `ffmpeg` that includes Firefox and GStreamer, which take hours to build.

### Take single packages from a second Nixpkgs input on `master`

A second flake input, locked to a commit on `master`, supplies chosen packages unchanged, such as `inputs.nixpkgs-master.legacyPackages.x86_64-linux.docker-sbx`.
It uses the derivation the Nixpkgs maintainers wrote, so it stays correct when a new version needs new dependencies or build changes, which `overrideAttrs` doesn't.
Free packages from it are often on cache.nixos.org, though Hydra trails the tip of `master`.
If `just update` moves both inputs together, a package from `master` can't fall behind `nixos-unstable`.

It doesn't help with libraries, which was the case that prompted this decision: library updates reach `staging` before `master`, so ffmpeg 9.1 wasn't on `master` either.
A package from it brings its own closure, built against a different glibc and other core libraries, which adds downloads, disk use and a second set of versions for vulnix and grype to report.
`master` hasn't passed the channel tests that `nixos-unstable` has.
It also adds an input for Dependabot to update, and each update moves every package taken from it.

It isn't used for now.
It's worth reconsidering if a leaf override ever needs more than a new version and hash.

### Never run ahead

Waiting for `nixos-unstable` needs no overrides and no checks for stale ones.
It leaves a leaf package with a known vulnerability or a needed fix waiting for a channel it doesn't need, when updating it costs one small rebuild.

## Decision

A leaf package is overridden to a newer version when there's a specific reason: a vulnerability, a needed feature or a bug fix.
The override uses `overrideAttrs`, has a tracking issue, and checks the Nixpkgs version so it reports when Nixpkgs catches up.

A library isn't overridden across the system.
A vulnerability in a library justifies acting before `nixos-unstable` when it's in CISA's Known Exploited Vulnerabilities (KEV) catalogue, when it's memory corruption in code the system actually uses, or when the fix is weeks from `nixos-unstable`.
In that case the change is the smallest that works, in this order of preference:

1. backport the single fix with `fetchpatch` in `overrideAttrs`, rather than taking the whole new version
2. replace the library only for the exposed app, such as `mpv.override { ffmpeg = ...; }`, leaving the rest of the system on cached builds

Otherwise the vulnerability is accepted in the triage graph as `affected`, with an `until` date estimated from where the fix is in the `staging`, `staging-next`, `master` and `nixos-unstable` cycle, as the ffmpeg 9.1 statements estimated 2026-12-22.

## Consequences

- A leaf package with a vulnerability or a needed fix can be updated as soon as the fix is in Nixpkgs, at the cost of an override to maintain and then remove.
- Library vulnerabilities are usually accepted for the weeks a fix takes to reach `nixos-unstable`, and the mitigations recorded in the triage graph carry the risk meanwhile.
- An override that outlives its reason pins the system to an older version than Nixpkgs ships.
  On 2026-12-04 the only guard is the `lib.warnIf` on the `docker-sbx` override, which is easy to miss.
  [#168](https://github.com/huwd/declarative_laptop/issues/168) proposes a shared check that fails `just check` while any override is redundant.
- A backported patch or an app-only replacement compiles that one package locally and in CI, so a slow package such as Firefox is a poor candidate.
- The second Nixpkgs input stays an option if `overrideAttrs` stops being enough for a leaf package.

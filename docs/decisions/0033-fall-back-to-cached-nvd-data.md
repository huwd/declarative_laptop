# 0033. Fall back to cached NVD data when a feed can't be downloaded

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2027-01-01
- **Recorded:** 2027-01-01
- **Discussion:** [#207](https://github.com/huwd/declarative_laptop/issues/207), [#208](https://github.com/huwd/declarative_laptop/pull/208), [nix-community/vulnix#200](https://github.com/nix-community/vulnix/issues/200)

## Summary

vulnix stopped working on 2027-01-01, because NVD had no feed for 2027 yet and vulnix fails on any feed it can't download.
The repository now builds its own vulnix with a small patch.
A missing feed for the current year counts as empty, because it means there are no records for that year yet.
For any other failed download, the scan uses cached data up to 3 days old, and says so in its output.
Without a recent enough cache it still fails, so the scan never passes on data that is missing or old.

## Context

vulnix 1.12.5 downloads NVD's yearly feeds for the current year and the five before it, plus a feed of recent changes, from the mirror set up in [#46](https://github.com/huwd/declarative_laptop/pull/46).
It caches what it has read, then fetches only the recent changes while the cache is under 7 days old.
Any download error other than “not modified” stops the scan with a Python error.

On 2027-01-01, NVD had no `nvdcve-2.0-2027.json.gz`, and the mirror's own refresh failed on the same file.
The effects were:

- `just scan` failed on any machine without a recent cache, and so did the `pre-push` hook, which blocked pushes until it was skipped with `--no-verify`
- CI kept working only because its restored cache needed the recent-changes feed alone; once that cache was a week old, CI would fail too

The data that was missing was a year with no records in it, so nothing the scan needed was lost.
This is the kind of outside dependency [#207](https://github.com/huwd/declarative_laptop/issues/207) describes: the scan's result depends on data that changes with no commit.

## Options considered

### Patch vulnix, and fall back to its cache within a limit (chosen)

A patch of about 50 lines in `update()`, with tests in vulnix's own suite.
It tells an empty new year apart from a real fault, and it keeps the cache usable, which vulnix already allows: a failed update leaves the cached data as it was.
The cost is a patched tool to maintain until upstream handles this.

### Serve a local mirror with an empty feed for the missing year

A wrapper could copy the mirror and add an empty 2027 file.
It fixes only the new year, not a mirror that is down, and it means running a server or rewriting URLs in every scan.

### Skip the scan when the download fails

The `pre-push` hook and CI could report the scan as skipped.
It lost because a skipped scan passes with no data at all, which is the failure the gate exists to prevent.

### Wait for NVD

NVD publishes the new year's feed once it has records for it.
It would have worked within days, but the same failure comes back with every outage and every new year.

## Decision

The flake builds `packages.vulnix` from nixpkgs' vulnix with `packages/vulnix/nvd-fallback.patch`.
CI, the nightly scan, `just scan` and the `pre-push` hook all run `.#vulnix`.

- A 404 for the current year's feed counts as an empty feed.
- Any other failed download uses the cached data if it's no older than `VULNIX_MAX_STALE_DAYS` days, 3 by default, and logs the date of that data. The date of the last update stays as it was, so the next run tries every feed that was due again.
- With no cache, or an older one, the scan fails with a message that says which feeds failed.

Evaluation fails when nixpkgs moves vulnix on from 1.12.5, so the patch is checked against each new release.

## Consequences

- A new year, or a short outage of the mirror, no longer blocks pushes or pull requests.
- A scan can pass on data up to 3 days old. Its output says so, and it shows in the pull request comment, so a reviewer can see how current it is. The nightly scan catches anything published in that gap.
- The patch also makes vulnix's test server answer a missing file with 404, as a real mirror does, instead of 500.
- vulnix reads only the last six yearly feeds. NVD groups those feeds by the year in the CVE ID, so a cache built from nothing in 2027 has no `CVE-2021-*` records, except the ones in the recent-changes feed. This is vulnix's design, not the patch's, and it's worth raising upstream with the fix.
- The fix belongs upstream, and is proposed in [nix-community/vulnix#200](https://github.com/nix-community/vulnix/issues/200). Once a release includes it, `packages/vulnix.nix` and the patch go, and the call sites return to `nixpkgs#vulnix`.

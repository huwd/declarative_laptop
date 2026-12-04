# 0028. Share CI builds of slow unfree packages through a public Cachix cache

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2026-12-04
- **Recorded:** 2026-12-04
- **Discussion:** [#171](https://github.com/huwd/declarative_laptop/issues/171), [#172](https://github.com/huwd/declarative_laptop/pull/172), [#54](https://github.com/huwd/declarative_laptop/issues/54)

## Summary

`open-webui` is unfree, so cache.nixos.org never has it, and CI spent about 5 minutes building it on every pull request that changed nixpkgs, and again on `main` after the merge.
The GitHub Actions cache couldn't share that build, because GitHub scopes the cache entries a pull request writes to that pull request.
CI now reads from a public Cachix cache, `declarative-laptop`, and every run with the token pushes the packages listed in `CACHED_PACKAGES` to it, so each `open-webui` build happens once per nixpkgs revision.
The laptops don't use the cache: they still build their own systems, so the cache can affect the results CI reports but not what runs on a laptop.

## Context

The framework-13 build job took 10–15 minutes.
Measured on the build of #163 on 2026-12-04, about 5 of those minutes went on building `open-webui` 0.13.4 from source; the rest went on downloads from cache.nixos.org and the vulnix and grype scans, which a binary cache can't shorten.

Commit 7550466 cached `open-webui` as one Actions cache entry, written only by `main`, so that “a PR can't poison what main or other PRs import”.
The entry is keyed by the package's output paths, which change with every nixpkgs bump, so the pull request that brings the bump always missed.
On 2026-12-04, #163 built it three times and #167, stacked on it, twice more.
[#172](https://github.com/huwd/declarative_laptop/pull/172) lets a pull request reuse its own build on later runs, but GitHub doesn't let the entries one pull request writes reach another pull request, or `main`.

Of the 2,370 paths in the closure, 243 (4.1 GiB) are not on cache.nixos.org.
Most are unfree vendor binaries (VS Code, Chrome, Discord, Spotify, claude-code) that CI only repacks.
`open-webui` is also unfree in nixpkgs, under the Open WebUI License.
That licence permits redistribution in binary form, provided the copyright notice is reproduced and the “Open WebUI” branding isn't altered.
The nixpkgs build is unmodified, and its output includes the licence at `lib/python3.14/site-packages/open_webui-0.13.4.dist-info/licenses/LICENSE`.

## Options considered

### Public Cachix cache, pushed from every run with the token (chosen)

Every CI run reads the cache, and `main`, pull requests from this repository and Dependabot's pull requests push the `CACHED_PACKAGES` outputs.
The first run on a new nixpkgs revision builds `open-webui`; every later run on any branch downloads it.
The free plan holds 5 GB, against under 1 GiB per revision.

Anyone who can push a branch to this repository, or who controls a Dependabot run, can put a path into the cache that `main`'s CI later uses.
That is a wider trust boundary than 7550466's.
CI isn't the deployment path ([0005](0005-build-full-closure-on-every-pr.md)), so a poisoned path would mislead the build and scans in CI but would not reach a laptop.

### Push from `main` only

This keeps 7550466's trust boundary exactly.
It gains almost nothing over the Actions cache: the bump pull request and `main` would still each build `open-webui`.

### Private Cachix cache

A paid private cache could also hold the unfree vendor binaries without any licence question.
Those take seconds to repack, so the extra speed is about 2 minutes, and the cost is a subscription.

### Actions cache only ([#172](https://github.com/huwd/declarative_laptop/pull/172))

No new service, token or trust.
It only helps later runs of the same pull request.

## Decision

CI reads from the public Cachix cache `declarative-laptop`, whose signing key Cachix manages.
Every CI run that has the `CACHIX_AUTH_TOKEN` secret pushes the outputs of the packages in `CACHED_PACKAGES`, and nothing else: `cachix-action` runs with `skipPush`, and a separate step pushes that explicit list.
The token is a per-cache write token, stored as an Actions secret and as a Dependabot secret.
Pull requests from forks get no secrets, so they only read.

A package goes in `CACHED_PACKAGES` only if its licence allows binary redistribution.

The laptops don't list the cache as a substituter.

## Consequences

- A nixpkgs bump builds `open-webui` once in CI, not once per pull request plus once on `main`.
- Everyone with push access to the repository, and Dependabot, can write to a cache that `main`'s CI reads.
  Before making this cache a substituter on a laptop, revisit this record: the laptop would then trust anything those writers push, and the signing key that Cachix holds.
- Adding a package to `CACHED_PACKAGES` now needs a licence check as well as a speed reason.
- The cache depends on the Cachix free plan staying available for public projects.
  If it goes away, CI falls back to building, which is slower but still correct.
- The Actions cache entry from 7550466 is now mostly redundant, but it's kept as a fallback when Cachix is unavailable.

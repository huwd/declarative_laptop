# aheadOf: run a package ahead of nixos-unstable, and fail evaluation once
# nixpkgs catches up, so a stale override can't pin an older version
# See docs/decisions/0029 and docs/changing-the-configuration.md.

{ lib }:
pkg: version: issue: override:
if lib.versionAtLeast pkg.version version then
  throw "nixpkgs now ships ${pkg.pname} ${pkg.version}, so the hard-coded override to ${version} is no longer needed: remove it (${issue})"
else
  override

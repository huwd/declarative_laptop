# vulnix with a fallback for NVD feeds that can't be downloaded (ADR 0033).
# A missing feed for the current year counts as empty; any other failure
# uses the cached data if it's no older than VULNIX_MAX_STALE_DAYS (3).
# Evaluation fails when nixpkgs moves vulnix on, so the patch is re-checked
# against the new release, and dropped once upstream handles this:
# https://github.com/nix-community/vulnix/issues/200
{ pkgs }:
let
  patchedFor = "1.12.5";
in
if pkgs.vulnix.version != patchedFor then
  throw "nixpkgs now ships vulnix ${pkgs.vulnix.version}, but packages/vulnix/nvd-fallback.patch was written for ${patchedFor}: check whether it still applies and is still needed (ADR 0033)"
else
  pkgs.vulnix.overridePythonAttrs (old: {
    patches = (old.patches or [ ]) ++ [ ./vulnix/nvd-fallback.patch ];
  })

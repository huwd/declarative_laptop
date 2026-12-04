# 0030. Reuse a passing build when only commit metadata changes

- **Status:** Accepted
- **Decided by:** @huwd
- **Decided:** 2026-12-04
- **Recorded:** 2026-12-04
- **Discussion:** [#179](https://github.com/huwd/declarative_laptop/issues/179)

## Summary

`git sign-off` ([0022](0022-sign-off-agent-commits-with-git-sign-off.md)) signs an agent's commits by rewriting them, which changes every commit hash but no file.
CI then built and scanned the same system again, about 13 minutes for the Framework, to reach the result it had just reported.
The build for a pull request now skips a host that already passed on the same tree, the same day.
Any change to a file, a newer `main`, a new day or a manual re-run builds again, and `main` always builds.

## Context

Agent pull requests go through CI twice: once as unsigned drafts, then again after `git sign-off` rewrites their commits.
Nix builds the same closure from the same files, so the second build can only differ from the first through outside data: the vulnerability databases vulnix and grype download, and triage `until` dates that pass.
On 2026-12-04, `just ci-times` showed framework-13 build jobs of 11 to 16 minutes.

Git records the files in a commit as a tree, with its own hash, separate from the message, author and signature of the commit.
For a pull request, CI checks out the commit that merges it into `main`, so that tree covers both the pull request and the `main` it would merge into.

## Options considered

### Skip a host whose tree passed earlier the same day (chosen)

A passing build saves a marker in the Actions cache, keyed by host, tree hash and UTC date.
“Detect affected hosts” drops a host whose marker exists, and “Build result” already counts a skipped build as a pass.

GitHub scopes the cache entries a pull request writes to that pull request, so a run can only reuse a result from the same pull request.
Someone who could plant a marker there could also change the workflow in the same pull request.

### Run the build only on pull requests marked ready

Agent pull requests start as drafts and `git sign-off` marks them ready, so this would build once, after signing.
It also removes the build result from the moment the maintainer decides whether to sign, which is when it's most useful.

### Keep building every time

Each signed pull request costs one more full build, with no new information unless the outside data changed in between.

## Decision

On pull requests, CI skips a host when the same pull request passed a build of the same merge-commit tree on the same UTC date.
The marker is saved only after every step of the host's build job passes, including the vulnix gate.
A re-run (run attempt 2 or later) and every push to `main` build in full.

## Consequences

- Signing off an agent's pull request no longer repeats its build and scans, when `main` hasn't moved since the last run.
- A vulnerability published, or a triage acceptance that expires, between the two runs on the same day isn't caught by the second run.
  The build on `main` after the merge and the nightly scan ([0015](0015-scan-main-for-new-vulnerabilities-on-a-schedule.md)) still catch it.
- The vulnix, grype and package diff comments on the pull request come from the earlier run of the same tree.
- “Re-run all jobs” is the way to force a full build of an unchanged pull request.

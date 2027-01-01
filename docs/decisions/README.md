# Decision records

Significant decisions about this repository, one per file, with the context and the options that lost.
[0000](0000-record-decisions.md) explains why they exist and why they take this form.

## When to write one

Write a record when a decision:

- is costly or awkward to reverse, such as the filesystem layout or the CI model
- chooses between real alternatives, and the losing options are worth remembering
- would leave a future reader asking “why is it like this?”

Routine changes don't need one.
When unsure, ask whether the reasoning would otherwise only live in a closed issue or a PR description.

## How to write one

1. Copy [`template.md`](template.md) to `NNNN-short-slug.md`, using the next free number.
2. Fill in every section.
   Write a short, plain-language summary explaining the problem, the choice and why it matters.
3. List the options that lost and why.
   This is often the most useful part.
4. Link the discussion.
   Issues with an agreed “Decisions” section are this repository's proposals, so the record links to them rather than repeating the debate.
5. Add the record to the index below, then check it with `just docs-lint` and `just docs-prose`.

### Voice

Name the people who made the decision in the “Decided by” line, by GitHub handle, such as @huwd.
In records, avoid first-person pronouns (“I” and “we”).
Use concrete subjects and verbs, such as “Home Manager manages user settings” or “CI builds each affected host”.
Anyone can propose a record, and it should read the same whoever wrote it.

After writing the summary, check whether a reader could explain the choice and why it won.
Use the remaining sections to explain the circumstances, compare alternatives and describe the consequences, without repeating the summary in each section.

### Dates

**Decided** gives the date of the decision; **Recorded** gives the date of writing.
Many records here document past decisions.
Give both dates so readers can distinguish the decision date from the recording date.

### Status

| Status | Meaning |
| ------ | ------- |
| Proposed | Written, not yet agreed |
| Accepted | In effect |
| Deprecated | No longer applies, and nothing replaced it |
| Superseded by NNNN | Replaced by a later record |

Don't rewrite an accepted record when a decision changes.
Write a new record, set the old one's status to “Superseded by” with a link, and keep the rest unchanged.
Editorial improvements can include clearer wording, typo corrections and link fixes, provided they preserve the decision and its reasoning.

## Index

| Number | Decision | Status |
| ------ | -------- | ------ |
| [0000](0000-record-decisions.md) | Record decisions in lightweight decision records | Accepted |
| [0001](0001-why-this-project.md) | Build the laptops declaratively with NixOS, in public, as a way to learn | Accepted |
| [0002](0002-track-nixos-unstable.md) | Track nixos-unstable, and update pinned inputs through flake.lock | Accepted |
| [0003](0003-home-manager-as-nixos-module.md) | Apply Home Manager settings with the NixOS configuration | Accepted |
| [0004](0004-luks-btrfs-systemd-boot.md) | Encrypt system and user data with LUKS2, use btrfs, and boot with systemd-boot | Accepted |
| [0005](0005-build-full-closure-on-every-pr.md) | Build each affected host's full system closure on every pull request | Accepted |
| [0006](0006-enforce-vulnix-in-ci.md) | Fail CI on vulnerability findings unless a justified exception applies | Superseded by [0034](0034-gate-pull-requests-on-new-vulnerabilities.md) |
| [0007](0007-dependabot-for-flake-inputs.md) | Use Dependabot for flake input updates, not a scheduled workflow | Accepted |
| [0008](0008-ci-without-write-access.md) | Keep repository-content write access out of CI and pin its tools | Accepted |
| [0009](0009-signed-commits-and-merge-commits.md) | Approve local signing through Bitwarden and preserve signed commits when merging | Accepted |
| [0010](0010-zellij-as-primary-multiplexer.md) | Use zellij as the primary terminal multiplexer | Accepted |
| [0011](0011-vulkan-for-local-inference.md) | Run local inference on the Vulkan backend rather than ROCm | Superseded by [0032](0032-drop-the-local-ai-stack.md) |
| [0012](0012-zola-documentation-site.md) | Publish the documentation as a Zola site on GitHub Pages | Accepted |
| [0013](0013-derive-age-key-from-ssh-agent.md) | Derive the age key for dev secrets from an SSH-agent signature | Accepted |
| [0014](0014-betterleaks-as-secret-scanner.md) | Install Betterleaks as the laptop's secret scanner | Accepted |
| [0015](0015-scan-main-for-new-vulnerabilities-on-a-schedule.md) | Scan main for new vulnerabilities on a schedule, and check locally before pushing | Accepted |
| [0016](0016-ai-attribution-trailers.md) | Attribute AI help with Assisted-by and Generated-by trailers, a human sign-off and a Co-Authored-By trailer | Accepted |
| [0017](0017-enable-immurok-without-pam.md) | Use the immurok key through an external flake, and enable it on the Framework without any PAM rule first | Accepted |
| [0018](0018-fingerprint-unlocks-the-lock-screen-not-login.md) | Let a fingerprint unlock the lock screen, and keep the password for login | Accepted |
| [0019](0019-add-advisory-grype-scan.md) | Add an advisory grype scan alongside vulnix, to cover packages vulnix cannot match | Accepted |
| [0020](0020-shorten-dependabot-cooldown-to-two-days.md) | Shorten the Dependabot cooldown from seven days to two | Accepted |
| [0021](0021-build-and-scan-only-the-framework-in-ci.md) | Build and scan only the Framework in CI, and check the Dell on demand | Accepted |
| [0022](0022-sign-off-agent-commits-with-git-sign-off.md) | Sign off and sign an agent's commits with one `git sign-off` command | Accepted |
| [0023](0023-check-for-dependabot-updates-daily.md) | Check for Dependabot updates daily, not weekly | Accepted |
| [0024](0024-keep-vulnerability-triage-in-one-rdf-graph.md) | Keep vulnerability triage in one RDF graph, and compile each scanner's format from it | Accepted |
| [0025](0025-keep-accepted-risks-visible-in-the-grype-scan.md) | Keep accepted risks visible in the grype scan, and compile its OpenVEX from the triage graph | Accepted |
| [0026](0026-split-the-grype-comment-into-pinned-and-upstream.md) | Split the grype comment into Pinned and Upstream sections, and classify each finding by where a fix exists | Accepted |
| [0027](0027-add-evidence-to-the-grype-scan.md) | Give grype the package identities it needs, and add evidence that settles findings with no fix information | Accepted |
| [0028](0028-share-ci-builds-of-slow-unfree-packages-through-cachix.md) | Share CI builds of slow unfree packages through a public Cachix cache | Accepted |
| [0029](0029-run-leaf-packages-ahead-of-nixos-unstable-not-libraries.md) | Run leaf packages ahead of nixos-unstable when there's a reason, and not libraries | Accepted |
| [0030](0030-reuse-a-passing-build-when-only-commit-metadata-changes.md) | Reuse a passing build when only commit metadata changes | Accepted |
| [0031](0031-record-github-advisory-aliases-in-the-triage-graph.md) | Record GitHub advisory aliases in the triage graph | Accepted |
| [0032](0032-drop-the-local-ai-stack.md) | Drop the local AI stack until it's needed again | Accepted |
| [0033](0033-fall-back-to-cached-nvd-data.md) | Fall back to cached NVD data when a feed can't be downloaded | Accepted |
| [0034](0034-gate-pull-requests-on-new-vulnerabilities.md) | Gate pull requests on the vulnerabilities they add, and track the rest in an issue per package | Accepted |

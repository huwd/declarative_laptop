# declarative-laptop

A reproducible NixOS configuration for x86_64 laptops, managed as a Nix flake.
Shared behaviour lives in reusable modules; each machine gets its own host directory with hardware-specific config.

## Supported machines

| Host | Hardware |
|------|----------|
| `framework-13` | Framework Laptop 13 (AMD Ryzen AI 300 / Strix Point) |
| `dell-xps-13-9343` | Dell XPS 13 9343 (Intel Broadwell) |

## Repository structure

```text
hosts/          per-machine configuration and hardware-configuration.nix
modules/        shared NixOS modules (desktop, apps, gaming, development, security, services)
home/           Home Manager user configuration
terminal/       terminal environment (shell, prompt, editor, multiplexer)
packages/       packages built by this flake (the Vale prose linter)
scripts/        helper scripts used by the checks
docs/           guides, reference and decision records
```

## Personalising this config

Fork this repository to adapt it for your own machines.
Replace the username `huw` with your own before use:

```bash
# find every reference
grep -r "huw" hosts/ home/ flake.nix

# rename the Home Manager directory
mv home/huw home/<username>
```

Update `flake.nix` to point at the renamed directory:

```nix
users.huw = import ./home/huw;
# becomes
users.<username> = import ./home/<username>;
```

Set hostnames (`framework-13`, `dell-xps-13-9343`) in each host's `hosts/<host>/configuration.nix`.

## Installation

See [docs/install.md](docs/install.md) for a full walkthrough: building a bootable USB, full-disk encryption setup, and running the installer.
Then follow [docs/setup.md](docs/setup.md) for the checks to run after the first boot.

## Day-to-day usage

Rebuild and switch to the current config on the running machine:

```bash
sudo nixos-rebuild switch --flake .#<host>
```

Or use the justfile shortcuts (host defaults to this machine's hostname; override with `just HOST=<host> build`):

```text
just check       check Nix formatting and lint, evaluate, and lint Markdown
just build       build the system closure without applying
just scan        build, then scan the closure for known vulnerabilities (vulnix)
just scan-grype  build, then run the advisory grype scan that CI runs
just hooks       run `just check` (and warn from `just scan` for Nix changes) before every push
just apply       nixos-rebuild switch
just diff        compare built closure against running system
just update      update all flake inputs
just fix         auto-format and lint-fix .nix files
just docs-prose  check Markdown spelling and style (local only)
just ci-times    show how long the slow steps of recent CI builds took
```

## Updating inputs

```bash
nix flake update
just build        # verify it evaluates and builds cleanly
just diff         # review what changed
just apply        # apply if happy
```

## Adding a new machine

1. Create `hosts/<name>/configuration.nix` — copy an existing host and adjust hostname, kernel, and CPU microcode
2. Create `hosts/<name>/hardware-configuration.nix` — use the placeholder from an existing host, then replace it with the output of `nixos-generate-config` on install day
3. Add a `nixosConfigurations.<name>` entry in `flake.nix`
4. Add the host to the `changes` job in `.github/workflows/build.yml`, which decides the hosts to build

See [docs/install.md](docs/install.md) for how to generate `hardware-configuration.nix` on the target machine.

## CI

Every pull request that can affect the Framework builds its closure and runs a CVE scan with vulnix.
The scan fails a pull request only for the CVEs it adds compared with `main`, or for one in CISA's Known Exploited Vulnerabilities catalogue ([0034](docs/decisions/0034-gate-pull-requests-on-new-vulnerabilities.md)).
CI covers only the Framework, the laptop in daily use ([0021](docs/decisions/0021-build-and-scan-only-the-framework-in-ci.md)); the Dell is built and scanned on demand, as [docs/operations.md](docs/operations.md#bring-the-dell-up-to-date-before-using-it) describes.
An advisory grype scan runs alongside it, to cover packages vulnix cannot match, such as the kernel and Chrome ([0019](docs/decisions/0019-add-advisory-grype-scan.md)).
Its findings appear in a comment but never fail the build.
A nightly scan of `main` keeps an issue open for each package with CVEs that have no triage statement, with what to avoid until it's fixed and how far the fix in Nixpkgs has got.
Each build of `main` caches the package names and versions in its closure.
The build for a pull request compares its own closure with that list, using `ci/package-diff.py`, and posts the version changes, additions and removals in a comment.
A pull request whose files are unchanged since a passing build that day, as after `git sign-off`, reuses that result instead of building again ([0030](docs/decisions/0030-reuse-a-passing-build-when-only-commit-metadata-changes.md)).

## Guides

- [docs/install.md](docs/install.md): install a host from a USB drive
- [docs/setup.md](docs/setup.md): first-boot checklist
- [docs/changing-the-configuration.md](docs/changing-the-configuration.md): add a package, configure a program, find where a setting lives, and run a package ahead of `nixos-unstable`
- [docs/operations.md](docs/operations.md): roll back, list generations, manage dev secrets, sign off an agent's commits, check an earlier configuration for vulnerabilities, and bring the Dell up to date
- [docs/vulnerability-scans.md](docs/vulnerability-scans.md): read the vulnix and grype comments on a pull request
- [docs/vulnerability-triage.md](docs/vulnerability-triage.md): record a triage decision about a CVE

## Working with AI agents

[CLAUDE.md](CLAUDE.md) sets out how agents should work here: teach first, and follow the repository's workflow.
Commits made with an agent's help carry attribution trailers, as [0016](docs/decisions/0016-ai-attribution-trailers.md) describes.

## Writing docs

Markdown follows [docs/style-guide.md](docs/style-guide.md): GOV.UK style, British English.
Record significant decisions in [docs/decisions/](docs/decisions/README.md).
Check with `just docs-lint` (also in CI) and `just docs-prose`.

The documentation site is built from these files with [Zola](https://www.getzola.org/).
`just docs-serve` previews it locally, and `just docs-site` builds it and fails on any broken internal link.
`scripts/build-site-content.py` maps the Markdown into the site, so a new page needs an entry in its `PAGES` list.

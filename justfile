default: check

# Defaults to this machine; hostnames match nixosConfigurations names
HOST := `hostname`

# NVD retired the bulk feeds vulnix relies on, so scans use a community mirror
# (https://github.com/nix-community/vulnix/issues/171).
# Keep in sync with the vulnix steps in .github/workflows/.
NVD_MIRROR := "https://vig-os.github.io/nvd-mirror/"

# ── Local checks (mirrors CI tiers 1 + 2) ───────────────────────────────────

check: format-check lint evaluate docs-lint
    @echo "All checks passed"

format-check:
    nix run --inputs-from . nixpkgs#nixfmt -- --check $(find . -name '*.nix' -not -path './.direnv/*')

lint:
    nix run --inputs-from . nixpkgs#statix -- check .
    nix run --inputs-from . nixpkgs#deadnix -- --fail .

# Evaluates the packages, dev shells and CI hosts, not the Dell (ADR 0021)
evaluate:
    ci/evaluate.sh

# Markdown structure lint (config: .markdownlint-cli2.jsonc)
docs-lint:
    nix run --inputs-from . nixpkgs#markdownlint-cli2

# Advisory prose/spelling check (British English) — local only, not in CI or `check`
docs-prose *FILES:
    nix run .#vale -- {{ if FILES == "" { "$(git ls-files '*.md')" } else { FILES } }}

# Build the documentation site into ./result (fails on broken internal links)
docs-site:
    nix build .#docs-site

# Preview the documentation site at http://127.0.0.1:1111
# Re-run to pick up changes to the Markdown sources
docs-serve:
    #!/usr/bin/env bash
    set -euo pipefail
    dir=$(mktemp -d)
    trap 'rm -rf "$dir"' EXIT
    cp -r site/. "$dir"/
    chmod -R u+w "$dir"
    nix run --inputs-from . nixpkgs#python3 -- scripts/build-site-content.py . "$dir/content"
    nix run --inputs-from . nixpkgs#zola -- --root "$dir" serve

# Run `just check` (and `just scan` when Nix files change) before every push
hooks:
    git config core.hooksPath .githooks

# ── Auto-fix ────────────────────────────────────────────────────────────────

fix:
    nix run --inputs-from . nixpkgs#nixfmt -- $(find . -name '*.nix' -not -path './.direnv/*')
    nix run --inputs-from . nixpkgs#statix -- fix .
    nix run --inputs-from . nixpkgs#deadnix -- --edit .

# ── Build (mirrors CI tier 3) ───────────────────────────────────────────────

build:
    nix build .#nixosConfigurations.{{HOST}}.config.system.build.toplevel

# Validate the vulnerability triage and compile it (ADR 0024); prints the output directory
triage:
    nix build .#vuln-triage --no-link --print-out-paths

scan: build
    nix run --inputs-from . nixpkgs#vulnix -- --mirror {{NVD_MIRROR}} --closure ./result --whitelist "$(nix build .#vuln-triage --no-link --print-out-paths)/vulnix.toml"

# Advisory grype scan, the same as CI's (ADR 0019); reports go to ./grype-report
scan-grype: build
    nix shell --inputs-from . nixpkgs#sbomnix nixpkgs#grype nixpkgs#jq nixpkgs#python3 -c ci/grype-scan.sh ./result grype-report {{HOST}}

# ── System management ───────────────────────────────────────────────────────

apply:
    sudo nixos-rebuild switch --flake .#{{HOST}}

# ── Dependency updates (mirrors CI tier 5) ──────────────────────────────────

update:
    nix flake update
    @echo "Run 'just build' then 'just diff' to review changes before applying"

diff: build
    nix run --inputs-from . nixpkgs#nvd -- diff /run/current-system result

# ── CI ──────────────────────────────────────────────────────────────────────

# How long the slow steps of recent CI builds took (scripts/ci-times.py).
# Pass a run count and, optionally, a branch: just ci-times 40 main
ci-times limit="20" branch="":
    nix run --inputs-from . nixpkgs#python3 -- -I scripts/ci-times.py --limit {{limit}} {{ if branch != "" { "--branch " + branch } else { "" } }}

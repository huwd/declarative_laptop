{ pkgs, ... }:
let
  # docker-sbx 0.55.0 is on nixpkgs master (NixOS/nixpkgs#596595) but not yet
  # in nixos-unstable. Only the version and hash differ from 0.54.0.
  # Remove this once nixpkgs ships 0.55.0 or later — the warning below says
  # when. Tracked in https://github.com/huwd/declarative_laptop/issues/164
  docker-sbx =
    pkgs.lib.warnIf (pkgs.lib.versionAtLeast pkgs.docker-sbx.version "0.55.0")
      "nixpkgs now ships docker-sbx ${pkgs.docker-sbx.version}: remove the override in modules/development/default.nix (issue #164)"
      (
        pkgs.docker-sbx.overrideAttrs (_: rec {
          version = "0.55.0";
          src = pkgs.fetchurl {
            url = "https://github.com/docker/sbx-releases/releases/download/v${version}/DockerSandboxes-linux-amd64.tar.gz";
            hash = "sha256-grpQDg2hwTm87wd/FqMYQOBLGaDinjLeULD8jlX87AQ=";
          };
        })
      );
in
{
  # ── Generic Linux binary compat ──────────────────────────────────────────────
  # NixOS has no standard dynamic loader path, so prebuilt binaries from npm
  # global installs (e.g. Claude Code) fail with "cannot start dynamically
  # linked executable". nix-ld provides that loader stub.
  # https://nix.dev/permalink/stub-ld
  programs.nix-ld.enable = true;

  # NixOS also has no /usr/bin or /bin FHS tree, so tools that hard-code a
  # binary's path there (rather than searching $PATH) can't find it even
  # when it's installed and on PATH — e.g. `claude plugin eval` requires
  # bubblewrap at a fixed path since it runs unattended with no one to
  # approve a PATH-based lookup. That fixed-path check exists precisely to
  # avoid trusting $PATH (an untrusted plugin under eval could poison it
  # with a no-op "bwrap"), so fix this with a static, immutable symlink
  # rather than a system-wide $PATH-resolving overlay (e.g. envfs), which
  # would reintroduce exactly that PATH-trust hole for every /usr/bin/*
  # lookup on the system, not just this one.
  systemd.tmpfiles.rules = [
    "L+ /usr/bin/bwrap - - - - ${pkgs.bubblewrap}/bin/bwrap"
  ];

  # ── Container runtimes ───────────────────────────────────────────────────────

  virtualisation.docker = {
    enable = true;
    enableOnBoot = false;
  };

  virtualisation.podman = {
    enable = true;
    dockerCompat = false;
    defaultNetwork.settings.dns_enabled = true;
  };

  # ── Language runtimes ────────────────────────────────────────────────────────
  #
  # System-wide defaults track the newest stable release of each language.
  # Projects that need an older version pin it in their own devenv.nix,
  # activated automatically on cd by direnv (`.envrc`: `use devenv`).

  environment.systemPackages = with pkgs; [
    # Version control
    git
    gh
    # `git sign-off`: sign off and sign an agent's commits — see docs/decisions/0022
    (import ../../packages/git-sign-off.nix { inherit pkgs; })

    # Task runner — see justfile (check, fix, build, apply)
    just

    # Sandboxing — Claude Code (interactive Bash tool and `claude plugin eval`)
    # requires this on Linux; declared explicitly rather than relying on it
    # showing up transitively (e.g. via fwupd)
    bubblewrap

    # Containers
    docker-compose
    docker-sbx # overridden to 0.55.0 above, until nixpkgs catches up
    lazydocker # Docker TUI

    # Per-project dev environments (languages, versions, services)
    devenv

    # Rust — rustup manages stable/nightly/targets itself; pin per project
    # with rust-toolchain.toml. Do not also install pkgs.rustc — they conflict
    rustup

    # Node — newest release line (nodejs_latest follows it as nixpkgs updates)
    nodejs_latest

    # Python — python3 is nixpkgs' default, currently the newest stable (3.14)
    python3
    uv # fast package/project manager; replaces pip/venv

    # Ruby — nixpkgs' plain `ruby` lags a major version, so name the newest
    ruby_4_0

    # Editor fallback
    vscode

    # Terminal help
    tldr
  ];

  # devenv's binary cache, so its tooling downloads prebuilt instead of
  # compiling. Configured system-wide rather than making huw a trusted-user
  # (trusted users can import arbitrary store paths — effectively root).
  nix.settings = {
    extra-substituters = [ "https://devenv.cachix.org" ];
    extra-trusted-public-keys = [
      "devenv.cachix.org-1:w1cLUi8dv3hnoSPGAuibQv+f9TZLr6cv/Hm9XgU50cw="
    ];
  };

  # NixOS defaults EDITOR to nano in /etc/set-environment, which every shell
  # re-reads; Home Manager's EDITOR=nvim is only sourced once per login, so
  # nano wins in nested shells. Set it here to override the default.
  environment.variables.EDITOR = "nvim";

  # docker group membership is declared in hosts/framework-13/configuration.nix
}

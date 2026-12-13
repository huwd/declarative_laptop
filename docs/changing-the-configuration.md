# Changing the configuration

How to make routine changes to the laptops: add or remove a package, configure a program, find the file that owns a setting, and run a package ahead of `nixos-unstable`.
[Operating the system](operations.md) covers recovery and maintenance, such as rolling back.

## Make a change and apply it

Every change follows the same loop, on a branch, because `main` only accepts changes through a pull request:

```bash
git switch -c feat/<short-name>
# edit the .nix files
just check    # formatting, lint, evaluation and Markdown
just build    # build the system without switching to it
just diff     # list the packages that would change
just apply    # switch to it (asks for sudo)
```

A flake only sees files that git tracks.
After creating a new `.nix` file, run `git add` on it before `just check`, or evaluation reports that the file doesn't exist.
A new file also needs an entry in the `imports` list of the module above it, such as `terminal/default.nix` for a file in `terminal/`.

Commit, push and open a pull request.
CI builds the Framework's system and scans it for vulnerabilities, as the [README](../README.md#ci) describes.

## Add or remove a package

### Choose the list

A package goes in one of two kinds of list.
NixOS lists install it for every user and are part of the system; Home Manager lists install it for `huw` only.

| List | Files | Use it for |
| --- | --- | --- |
| `environment.systemPackages` (NixOS) | `modules/apps.nix`, `modules/development/default.nix`, `modules/security.nix`, `modules/desktop/gnome.nix` | desktop apps, development tools, and anything the system relies on |
| `home.packages` (Home Manager) | `terminal/tools.nix`, `terminal/editor.nix`, `home/huw/desktop.nix` | personal command-line tools and per-user desktop extras |

Within a kind, pick the file whose topic fits: a terminal tool such as `mdcat` goes in `terminal/tools.nix`, a desktop app in `modules/apps.nix`, and a container or language tool in `modules/development/default.nix`.

Both laptops import the same files, except `modules/gaming.nix`, `modules/immurok.nix` and `modules/local-llm.nix`, which only the Framework imports.

### Find the package's name

The name in a list is the package's attribute in Nixpkgs, which isn't always the program's name.
Search the Nixpkgs revision this flake is locked to:

```bash
nix search --inputs-from . nixpkgs mdcat
```

The search takes a minute the first time.
[search.nixos.org](https://search.nixos.org/packages?channel=unstable) searches the `unstable` channel in a browser, which can be a few days ahead of `flake.lock`.

### Edit the list

Add the attribute on its own line, with a short comment saying what it's for:

```nix
home.packages = with pkgs; [
  mdcat # renders Markdown in the terminal
];
```

To remove a package, delete its line.
It stays in older generations, so a rollback still has it, until those generations are garbage-collected.

Unfree packages, such as VS Code, need no extra setting, because both hosts set `allowUnfree = true`.

## Try a package without installing it

`nix shell` opens a shell with the package on `PATH`, and `nix run` runs its main program once.
Neither changes the configuration, and the package disappears from use when the shell exits.

```bash
nix shell --inputs-from . nixpkgs#mdcat
nix run --inputs-from . nixpkgs#mdcat -- README.md
```

`--inputs-from .` uses the Nixpkgs revision in `flake.lock`, so the version matches what an install would give.

## Configure a program as well as installing it

Many programs have a module that installs them and writes their configuration.
Use the module, `programs.<name>`, instead of adding the bare package to a list, when you want to change a program's settings.

`terminal/tools.nix` configures `bat` this way:

```nix
programs.bat = {
  enable = true;
  config = {
    theme = "TwoDark";
    pager = "less -FR";
  };
};
```

`enable = true` installs `bat`, and Home Manager writes the rest to `~/.config/bat/config`.
Don't also list `bat` in `home.packages`.

To find what a module offers:

- Home Manager modules: the [Home Manager options](https://nix-community.github.io/home-manager/options.xhtml), or `man home-configuration.nix`
- NixOS modules: [search.nixos.org options](https://search.nixos.org/options?channel=unstable), or `man configuration.nix`

Prefer a Home Manager module for a program only `huw` uses, and a NixOS module for a service or anything that needs root, such as Steam in `modules/gaming.nix`.

## Find where a setting lives

| Kind of setting | Where |
| --- | --- |
| Hardware, kernel, boot and host name | `hosts/<host>/configuration.nix` and `hardware-configuration.nix` |
| GNOME, its extensions and the removed default apps | `modules/desktop/gnome.nix` |
| Key remapping | `modules/desktop/keyboard.nix` |
| Desktop apps | `modules/apps.nix` |
| Firefox and its extensions | `home/huw/browser.nix` |
| Dark mode and other per-user desktop settings | `home/huw/desktop.nix` |
| Containers, language runtimes and development tools | `modules/development/default.nix` |
| Firewall, Bitwarden and dev secrets | `modules/security.nix` |
| Bluetooth, audio and other system services | `modules/services.nix` |
| Shell, aliases and functions | `terminal/shell.nix` |
| Command-line tools | `terminal/tools.nix` |
| Editor, terminal emulator, prompt and multiplexer | `terminal/editor.nix`, `terminal/emulator.nix`, `terminal/prompt.nix`, `terminal/zellij.nix` |
| Git | `terminal/git.nix` |
| A language version for one project | that project's own `devenv.nix`, not this repository |

To find any setting by name, search the repository:

```bash
git grep -n 'programs.fzf'
```

## Run a package ahead of nixos-unstable

The system takes packages from `nixos-unstable`, which can trail a fix in Nixpkgs by weeks.
[0029](decisions/0029-run-leaf-packages-ahead-of-nixos-unstable-not-libraries.md) sets out when to override a package to a newer version.
In short: override a leaf package, one that nothing else depends on, when there's a reason, but not a library such as `ffmpeg`.

### Override a leaf package

1. Open an issue for the override, saying why it's needed and when to remove it.
2. Find the source URL for the new version in the package's Nixpkgs definition, and get its hash:

   ```bash
   nix store prefetch-file https://example.org/foo-1.2.3.tar.gz
   ```

   It prints the hash as `sha256-...`.
3. Define the override in a `let` block at the top of the module that installs the package, wrapped in `aheadOf` from `lib/ahead-of.nix`.
   This is the override `modules/development/default.nix` used for `docker-sbx` until Nixpkgs shipped 0.55.0:

   ```nix
   { pkgs, ... }:
   let
     aheadOf = import ../../lib/ahead-of.nix { inherit (pkgs) lib; };

     docker-sbx = aheadOf pkgs.docker-sbx "0.55.0" "issue #164" (
       pkgs.docker-sbx.overrideAttrs (_: rec {
         version = "0.55.0";
         src = pkgs.fetchurl {
           url = "https://github.com/docker/sbx-releases/releases/download/v${version}/DockerSandboxes-linux-amd64.tar.gz";
           hash = "sha256-grpQDg2hwTm87wd/FqMYQOBLGaDinjLeULD8jlX87AQ=";
         };
       })
     );
   in
   ```

   `aheadOf` takes the Nixpkgs package, the version you're running ahead to, the issue that tracks the override, and the override itself.
   It returns the override while Nixpkgs is older than that version.
   The `let` binding takes precedence over the package of the same name in `with pkgs;`, so the list entry stays `docker-sbx`.
4. Run `just build` and check the program reports the new version.

`overrideAttrs` changes only what you set.
If the new version also needs new dependencies, patches or build flags, compare its definition on Nixpkgs `master` and copy those changes too.

### Remove the override

When Nixpkgs ships the version or a later one, `aheadOf` fails evaluation with a message naming the package and the issue.
That stops `just check`, CI and `just apply`, so the first sign is usually CI failing on the pull request that updates Nixpkgs.
In that pull request, delete the override and the `aheadOf` call, and close the issue.
If that leaves the `let` block empty, delete the `let` and `in` too, because `statix` flags an empty `let in`.
An override left in place pins the package to an older version than Nixpkgs ships.

### When a library has a vulnerability

Don't override the library across the system.
[0029](decisions/0029-run-leaf-packages-ahead-of-nixos-unstable-not-libraries.md#decision) lists when a library vulnerability justifies acting early, and the smaller changes to make instead: a single backported patch, or a replacement only for the exposed app.
Otherwise, accept the risk in the triage graph until the fix reaches `nixos-unstable`, as [Vulnerability triage](vulnerability-triage.md) describes.

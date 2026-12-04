"""Compare the package versions in two NixOS closures (issue #165).

Usage: package-diff.py <old-list> <new-list>

Each list holds one store path name per line, without the /nix/store/<hash>-
prefix, as written by:

  nix-store -qR <closure> | sed 's|^/nix/store/[^-]*-||' | sort

Working from these lists, rather than from the closures, means the baseline
from main never has to be fetched: most of a NixOS closure is built from this
flake and is in no binary cache, so a pull request's runner can't fetch it.

Prints a report of version changes, added packages and removed packages.
Names are split into package and version the way Nix does: the version starts
at the first dash that isn't followed by a letter. Output suffixes such as
-bin and -dev are dropped, so ffmpeg-9.0.2 and ffmpeg-9.0.2-bin count as one.
Paths without a version, such as generated configuration files, are ignored.
The lists hold no hashes, so a package rebuilt without a version change, as
after a dependency update, doesn't show.
"""

import re
import sys
from collections import defaultdict
from pathlib import Path

# Common derivation output names, dropped from the end of a version.
OUTPUTS = {
    "bin", "data", "debug", "dev", "devdoc", "doc", "info", "lib", "man",
    "modules", "out", "py", "python", "share", "static", "terminfo",
}
VERSION_START = re.compile(r"-(?![A-Za-z])")


def split_name(name):
    """Split a store path name into (package, version), or (name, None)."""
    match = VERSION_START.search(name)
    if not match:
        return name, None
    package, version = name[: match.start()], name[match.end():]
    head, _, last = version.rpartition("-")
    if head and last in OUTPUTS:
        version = head
    return package, version


def versions(names):
    """Map each package to the set of versions in a list of names.

    A version that extends another of the same package's versions with a
    dash, such as discord's 1.0.171-bwrap beside 1.0.171, is a wrapper or
    variant of it and is left out.
    """
    found = defaultdict(set)
    for name in names:
        package, version = split_name(name)
        if version is not None:
            found[package].add(version)
    return {
        package: {v for v in vs if not any(v.startswith(u + "-") for u in vs)}
        for package, vs in found.items()
    }


def report(old_names, new_names):
    """Return the report comparing two lists of store path names, as text."""
    old, new = versions(old_names), versions(new_names)
    changed, added, removed = [], [], []
    for package in sorted(old.keys() | new.keys()):
        before, after = old.get(package, set()), new.get(package, set())
        if before == after:
            continue
        if not before:
            added.append(f"{package}: {', '.join(sorted(after))}")
        elif not after:
            removed.append(f"{package}: {', '.join(sorted(before))}")
        else:
            changed.append(
                f"{package}: {', '.join(sorted(before))} → {', '.join(sorted(after))}"
            )

    old_set, new_set = set(old_names), set(new_names)
    lines = [f"Store paths: {len(old_set)} → {len(new_set)}"]
    for title, entries in (
        ("Version changes", changed),
        ("Added", added),
        ("Removed", removed),
    ):
        if entries:
            lines += ["", f"{title} ({len(entries)}):"]
            lines += [f"  {entry}" for entry in entries]
    if not (changed or added or removed):
        lines += ["", "No package version changes."]
    return "\n".join(lines) + "\n"


def read_names(path):
    return [line.strip() for line in Path(path).read_text().splitlines() if line.strip()]


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__.split("\n\n")[1])
    sys.stdout.write(report(read_names(argv[1]), read_names(argv[2])))


if __name__ == "__main__":
    main(sys.argv)

#!/usr/bin/env python3
"""Write beast-manifest.json for one build (docs/build/build.md rule 7).

Records what actually went into the build: the source commit and builder
image ID from the environment contract, the colcon packages built, the
dpkg versions installed from apt-packages.txt, and any fetched vendor
source checkouts under src/vendor/ with the patches applied to them.
Fails loudly rather than recording a guess.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# \Z (not $): $ also matches just before a trailing newline, which would
# let an ID copied with a trailing newline slip through as valid.
COMMIT_RE = re.compile(r"\A[0-9a-f]{40}\Z")
IMAGE_RE = re.compile(r"\Asha256:[0-9a-f]{64}\Z")


def die(message):
    print(f"manifest.py: error: {message}", file=sys.stderr)
    raise SystemExit(1)


def apt_package_names(apt_packages):
    names = []
    for line in apt_packages.read_text(encoding="utf-8").splitlines():
        name = line.split("#", 1)[0].strip()
        if name:
            names.append(name)
    if not names:
        die(f"{apt_packages} lists no packages")
    return names


def dpkg_version(name):
    result = subprocess.run(
        ["dpkg-query", "-W", "-f=${Version}", name],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0 or not result.stdout.strip():
        die(f"apt package {name!r} is not installed in the builder image")
    return result.stdout.strip()


def vendor_sources(robot_root):
    """Fetched vendor checkouts and their patches.

    Vendor source is fetched, never committed (build rule 4), so it lives
    in src/vendor/<repo> as a git checkout. A patches/<repo>/ directory
    with no matching checkout would silently never apply, so that fails.
    """
    patches_root = robot_root / "patches"
    patched = set()
    if patches_root.is_dir():
        patched = {p.name for p in patches_root.iterdir() if p.is_dir()}

    vendor_root = robot_root / "src" / "vendor"
    sources = []
    seen = set()
    if vendor_root.is_dir():
        for checkout in sorted(vendor_root.iterdir(), key=lambda p: p.name):
            if not checkout.is_dir():
                die(f"{checkout} is not a directory; vendor source under "
                    "src/vendor/ must be a fetched git checkout")
            try:
                result = subprocess.run(
                    ["git", "-C", str(checkout), "rev-parse", "HEAD",
                     "--show-toplevel"],
                    capture_output=True, text=True, check=False,
                )
            except OSError as error:
                die(f"{checkout} cannot be checked with git: {error}")
            # Parse by shape, not position: rev-parse output order for
            # combined flags is not a contract to rely on.
            stripped = [line.strip() for line in result.stdout.splitlines() if line.strip()]
            commits = [line for line in stripped if COMMIT_RE.match(line)]
            others = [line for line in stripped if not COMMIT_RE.match(line)]
            commit = commits[0] if commits else ""
            toplevel = others[0] if others else ""
            if result.returncode != 0 or not COMMIT_RE.match(commit):
                die(f"{checkout} is not a git checkout at a commit; vendor "
                    "source is fetched (build rule 4), not committed")
            # A plain subdirectory of some enclosing checkout (e.g. the
            # robot tree itself) also resolves a commit above; only a
            # checkout whose own top level is this directory counts.
            if os.path.normcase(str(Path(toplevel).resolve())) != os.path.normcase(
                str(checkout.resolve())
            ):
                die(f"{checkout} is not the root of a git checkout "
                    f"(git top level is {toplevel!r}); vendor source is "
                    "fetched (build rule 4), not committed or nested")
            patches = []
            patch_dir = patches_root / checkout.name
            if patch_dir.is_dir():
                patches = [
                    f"patches/{checkout.name}/{p.name}"
                    for p in sorted(patch_dir.glob("*.patch"))
                    if p.is_file()
                ]
            sources.append({
                "name": checkout.name,
                "commit": commit,
                "patches": patches,
            })
            seen.add(checkout.name)

    unapplied = sorted(patched - seen)
    if unapplied:
        die(f"patches exist for source(s) {', '.join(unapplied)} but no "
            "matching checkout under src/vendor/; the patches would not apply")
    return sources


def built_packages(packages_file):
    names = [
        line.strip()
        for line in packages_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return names


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True,
                        help="full source commit sha (BEAST_COMMIT)")
    parser.add_argument("--image", required=True,
                        help="builder image ID (BEAST_IMAGE_ID, sha256:...)")
    parser.add_argument("--packages-file", required=True,
                        help="file with one built colcon package name per line")
    parser.add_argument("--apt-packages", required=True,
                        help="robot/apt-packages.txt listing the apt names")
    parser.add_argument("--robot-root", default=".",
                        help="extracted robot tree (default: cwd)")
    parser.add_argument("--output", required=True,
                        help="path to write beast-manifest.json")
    args = parser.parse_args()

    if not COMMIT_RE.match(args.commit):
        die(f"--commit {args.commit!r} is not a full 40-hex commit sha")
    if not IMAGE_RE.match(args.image):
        die(f"--image {args.image!r} is not a sha256: image ID")

    robot_root = Path(args.robot_root)
    manifest = {
        "commit": args.commit,
        "image": args.image,
        "packages": built_packages(Path(args.packages_file)),
        "apt": {
            name: dpkg_version(name)
            for name in apt_package_names(Path(args.apt_packages))
        },
        "sources": vendor_sources(robot_root),
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"manifest.py: wrote {output}", file=sys.stderr)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Validate a build tar and switch /opt/beast-robot/current between releases.

Runs on the robot (deploy.sh streams this file there), Python 3 standard
library only. It touches nothing outside the release root it is given:
releases are unpacked into a staging directory under <root>/releases/,
renamed into place complete, and only then is the `current` symlink
replaced by rename. A release directory is never overwritten.

    activate.py validate --archive install.tar [--expected-commit SHA]
                         [--expected-image sha256:...] [--allow-empty]
    activate.py install  --archive install.tar --root /opt/beast-robot
                         [--expected-commit SHA] [--expected-image sha256:...]
    activate.py rollback --release REF --root /opt/beast-robot
    activate.py list     --root /opt/beast-robot

REF is a release id, or a commit (full or unique prefix) naming one.
install and rollback print the release id they switched to.
"""

import argparse
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path

COMMIT_RE = re.compile(r"\A[0-9a-f]{40}\Z")
IMAGE_RE = re.compile(r"\Asha256:[0-9a-f]{64}\Z")
PACKAGE_RE = re.compile(r"\A[A-Za-z0-9][A-Za-z0-9_.\-]*\Z")
RELEASE_RE = re.compile(r"\A[0-9a-f]{40}-[0-9a-f]{12}\Z")
MANIFEST_NAME = "beast-manifest.json"


class ActivateError(Exception):
    pass


def fail(message):
    raise ActivateError(message)


def release_id(manifest):
    return f"{manifest['commit']}-{manifest['image'].split(':', 1)[1][:12]}"


def validate_manifest(data, expected_commit=None, expected_image=None,
                      allow_empty=False):
    if not isinstance(data, dict):
        fail("beast-manifest.json is not a JSON object")
    for key in ("commit", "image", "packages"):
        if key not in data:
            fail(f"beast-manifest.json is missing {key!r}")
    commit, image, packages = data["commit"], data["image"], data["packages"]
    if not isinstance(commit, str) or not COMMIT_RE.match(commit):
        fail("manifest commit is not a full 40-hex git sha")
    if expected_commit is not None and commit != expected_commit:
        fail(f"manifest commit {commit} does not match expected {expected_commit}")
    if not isinstance(image, str) or not IMAGE_RE.match(image):
        fail("manifest image is not a sha256 image id")
    if expected_image is not None and image != expected_image:
        fail(f"manifest image {image} does not match expected {expected_image}")
    if not isinstance(packages, list) or not all(
            isinstance(p, str) and PACKAGE_RE.match(p) for p in packages):
        fail("manifest packages is not a list of package names")
    if len(set(packages)) != len(packages):
        fail("manifest packages contains duplicates")
    if not packages and not allow_empty:
        fail("manifest packages is empty: a build harness is never activated")
    return data


def normalized_name(member):
    name = member.name
    if name.startswith(("/", "\\")) or re.match(r"\A[A-Za-z]:", name):
        fail(f"tar member has an absolute path: {name!r}")
    parts = []
    for part in name.replace("\\", "/").split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            fail(f"tar member escapes its directory: {name!r}")
        parts.append(part)
    return "/".join(parts)


def load_tar_manifest(archive, expected_commit, expected_image, allow_empty):
    try:
        tar = tarfile.open(archive, "r:")
    except (tarfile.TarError, OSError) as exc:
        fail(f"cannot read tar {archive}: {exc}")
    with tar:
        manifest = None
        for member in tar.getmembers():
            rel = normalized_name(member)
            if not (member.isfile() or member.isdir()
                    or member.issym() or member.islnk()):
                fail(f"tar member is not a file, directory or link: {member.name!r}")
            if rel == MANIFEST_NAME:
                if manifest is not None:
                    fail("tar contains beast-manifest.json more than once")
                if not member.isfile():
                    fail("beast-manifest.json is not a regular file")
                handle = tar.extractfile(member)
                if handle is None:
                    fail("cannot read beast-manifest.json from tar")
                try:
                    manifest = json.loads(handle.read().decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    fail(f"beast-manifest.json is not valid JSON: {exc}")
        if manifest is None:
            fail("tar has no beast-manifest.json at its root")
    return validate_manifest(manifest, expected_commit, expected_image, allow_empty)


def check_link_target(member, rel):
    """Return member's link target as a path inside the destination."""
    linkname = member.linkname
    if not linkname:
        fail(f"tar link has an empty target: {member.name!r}")
    target = linkname.replace("\\", "/")
    if target.startswith("/") or re.match(r"\A[A-Za-z]:", target):
        fail(f"tar link has an absolute path: {member.name!r}")
    # Hard-link targets are archive-root-relative; symlink targets are
    # relative to the directory containing the link.
    parts = [] if member.islnk() else rel.split("/")[:-1]
    for part in target.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if not parts:
                fail(f"tar link escapes its directory: {member.name!r}")
            parts.pop()
        else:
            parts.append(part)
    return "/".join(parts)


def extract_tar(archive, dest):
    dest = Path(dest)
    try:
        with tarfile.open(archive, "r:") as tar:
            members = tar.getmembers()
            # Prevalidate every member before extracting any: the data
            # filter alone strips absolute names and overwrites
            # duplicates, and extraction through a symlink member (or one
            # already in dest) must never happen.
            seen, implicit_dirs, nondirs, files = set(), set(), set(), set()
            for member in members:
                rel = normalized_name(member)
                if not rel:
                    if member.isdir():
                        continue
                    fail(f"tar member has an empty path: {member.name!r}")
                if not (member.isfile() or member.isdir()
                        or member.issym() or member.islnk()):
                    fail(f"tar member is not a file, directory or link: {member.name!r}")
                parts = rel.split("/")
                for i in range(1, len(parts)):
                    if "/".join(parts[:i]) in nondirs \
                            or dest.joinpath(*parts[:i]).is_symlink():
                        fail(f"tar member escapes its directory: {member.name!r}")
                if rel in seen:
                    fail(f"tar member appears twice: {member.name!r}")
                if rel in implicit_dirs and not member.isdir():
                    fail(f"tar member conflicts with an earlier member: {member.name!r}")
                if member.issym() or member.islnk():
                    target = check_link_target(member, rel)
                    if member.islnk() and target not in files:
                        fail(f"tar hard link target is missing: {member.name!r}")
                seen.add(rel)
                if not member.isdir():
                    nondirs.add(rel)
                    if member.isfile() or member.islnk():
                        files.add(rel)
                implicit_dirs.update("/".join(parts[:i])
                                     for i in range(1, len(parts)))
            tar.extractall(dest, members=members, filter="data")
    except tarfile.TarError as exc:
        fail(f"cannot extract tar {archive}: {exc}")


def release_root(root_arg):
    root = Path(root_arg)
    if not root.is_absolute():
        fail(f"release root must be an absolute path: {root_arg!r}")
    if root.is_symlink():
        fail(f"release root is a symlink, refusing: {root}")
    return root


def switch_current(root, rid):
    current = root / "current"
    if current.exists() and not current.is_symlink():
        fail(f"{current} exists and is not a symlink; refusing to replace it")
    tmpdir = Path(tempfile.mkdtemp(prefix=".current-", dir=root))
    try:
        tmp = tmpdir / "current"
        os.symlink(f"releases/{rid}", tmp)
        os.replace(tmp, current)
    finally:
        tmp.unlink(missing_ok=True)
        tmpdir.rmdir()


def stored_manifest(release_dir):
    path = Path(release_dir) / MANIFEST_NAME
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"cannot read {path}: {exc}")
    return validate_manifest(data)


def do_install(args):
    root = release_root(args.root)
    manifest = load_tar_manifest(args.archive, args.expected_commit,
                                  args.expected_image, allow_empty=False)
    rid = release_id(manifest)
    releases = root / "releases"
    releases.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".staging-{rid}-", dir=releases))
    try:
        extract_tar(args.archive, staging)
        staged = stored_manifest(staging)
        if staged != manifest:
            fail("extracted manifest differs from the validated tar manifest")
        final = releases / rid
        if final.exists() or final.is_symlink():
            if final.is_symlink() or not final.is_dir():
                fail(f"release path exists and is not a directory: {final}")
            if stored_manifest(final) != manifest:
                fail(f"release {rid} already exists with different contents; "
                     "refusing to overwrite it")
            shutil.rmtree(staging)
        else:
            os.rename(staging, final)
    except BaseException:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        raise
    switch_current(root, rid)
    print(rid)


def resolve_release(releases, ref):
    if not ref or "/" in ref or "\\" in ref or ref in (".", ".."):
        fail(f"invalid release reference: {ref!r}")
    if not releases.is_dir():
        fail(f"no releases directory at {releases}")
    exact = releases / ref
    if exact.is_dir() and not exact.is_symlink():
        return exact
    if exact.exists() or exact.is_symlink():
        fail(f"release {ref!r} exists but is not a release directory")
    matches = sorted(
        p for p in releases.iterdir()
        if p.is_dir() and not p.is_symlink() and p.name.startswith(ref))
    if not matches:
        fail(f"no release matches {ref!r}")
    if len(matches) > 1:
        names = ", ".join(p.name for p in matches)
        fail(f"release reference {ref!r} is ambiguous: {names}")
    return matches[0]


def do_rollback(args):
    root = release_root(args.root)
    release_dir = resolve_release(root / "releases", args.release)
    manifest = stored_manifest(release_dir)  # an empty/invalid harness is never activated
    if release_dir.name != release_id(manifest):
        fail(f"release directory {release_dir} does not match its manifest")
    switch_current(root, release_dir.name)
    print(release_dir.name)


def do_list(args):
    root = release_root(args.root)
    releases = root / "releases"
    if not releases.is_dir():
        return
    current = root / "current"
    live = os.readlink(current) if current.is_symlink() else None
    for path in sorted(p for p in releases.iterdir()
                       if p.is_dir() and not p.is_symlink()):
        marker = " current" if live == f"releases/{path.name}" else ""
        print(f"{path.name}{marker}")


def do_validate(args):
    manifest = load_tar_manifest(args.archive, args.expected_commit,
                                  args.expected_image, args.allow_empty)
    print(json.dumps(manifest, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="activate.py")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("validate")
    p.add_argument("--archive", required=True)
    p.add_argument("--expected-commit")
    p.add_argument("--expected-image")
    p.add_argument("--allow-empty", action="store_true")
    p.set_defaults(func=do_validate)

    p = sub.add_parser("install")
    p.add_argument("--archive", required=True)
    p.add_argument("--root", required=True)
    p.add_argument("--expected-commit")
    p.add_argument("--expected-image")
    p.set_defaults(func=do_install)

    p = sub.add_parser("rollback")
    p.add_argument("--release", required=True)
    p.add_argument("--root", required=True)
    p.set_defaults(func=do_rollback)

    p = sub.add_parser("list")
    p.add_argument("--root", required=True)
    p.set_defaults(func=do_list)

    args = parser.parse_args(argv)
    try:
        args.func(args)
    except ActivateError as exc:
        print(f"activate.py: error: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"activate.py: error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

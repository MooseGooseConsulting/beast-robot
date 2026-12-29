"""Offline tests for robot/deploy/deploy.sh and activate.py.

activate.py tests run against temporary release roots. deploy.sh tests run
in a temporary git repo with fake `docker` and `ssh` on PATH: the fake ssh
executes "remote" commands locally (builder host and robot host are both
faked), so no robot, builder, Docker daemon or network is ever touched.

Platforms: activate.py runs on the Linux robot, so cases that replace an
existing directory symlink via os.replace() are POSIX-only there -- Windows
raises WinError 5 for that replace, so those cases are skipped on Windows
(and run in full on Linux). The portable client build checks in
DeployTest (build-only, refusal before any deploy, remote bad image, and a
first install-tar / remote deploy) run on Windows Git Bash too, using POSIX
(MSYS) temp paths for every path handed to Bash. Run the full suite on
Linux (stock macOS Bash 3.2 cannot run the remote-builder cases) with:
python3 robot/deploy/tests/test_deploy.py -v
"""

import io
import json
import os
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

DEPLOY_DIR = Path(__file__).resolve().parents[1]
ACTIVATE = DEPLOY_DIR / "activate.py"
DEPLOY = DEPLOY_DIR / "deploy.sh"
WAKE = DEPLOY_DIR / "wake.sh"

COMMIT_A = "a" * 40
COMMIT_B = "b" * 40
IMAGE_A = "sha256:" + "1" * 64
IMAGE_B = "sha256:" + "2" * 64
LOCAL_IMAGE = "sha256:" + "c" * 64
REMOTE_IMAGE = "sha256:" + "d" * 64

IS_WINDOWS = os.name == "nt"
BASH = shutil.which("bash")
# activate.py runs on the Linux robot. Replacing an existing directory
# symlink with os.replace() works there and on macOS; on Windows it raises
# WinError 5, whatever the test does around it. Cases needing a *second*
# successful switch (or a rollback over an existing `current`) are therefore
# POSIX-only and are skipped on Windows only -- they run in full on
# Linux. Everything that never replaces `current` stays portable.
POSIX_SYMLINK_REPLACE_SKIP = (
    "requires POSIX os.replace() over an existing directory symlink "
    "(Windows raises WinError 5); activate.py targets the Linux robot, "
    "this case runs on Linux")
requires_posix_symlink_replace = unittest.skipIf(
    IS_WINDOWS, POSIX_SYMLINK_REPLACE_SKIP)

_posix_cache = {}


def win_to_posix(path):
    """Path as Git Bash (MSYS) sees it on Windows; unchanged elsewhere.

    deploy.sh only accepts a POSIX release root (^/[A-Za-z0-9._/-]+$), and
    every path handed to Bash must be POSIX: a Windows path's backslashes
    are escapes/glob characters to Bash, and a drive path fails that check.
    `cygpath -u` also maps %TEMP% to /tmp, so a username containing a space
    cannot break the release-root check. Falls back to a manual /c/...
    conversion when cygpath is unavailable. Results are cached.
    """
    text = str(path)
    if not IS_WINDOWS:
        return text
    if text in _posix_cache:
        return _posix_cache[text]
    converted = None
    if BASH:
        try:
            # BASH_ENV is sourced before the command runs; an inherited
            # one could print to stdout and corrupt the converted path.
            env = clean_env()
            env.pop("BASH_ENV", None)
            proc = subprocess.run(
                [BASH, "-c", 'cygpath -u -- "$1"', "cygpath", text],
                capture_output=True, text=True, timeout=30, env=env)
            if proc.returncode == 0 and proc.stdout.strip():
                converted = proc.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            converted = None
    if converted is None:
        fwd = text.replace("\\", "/")
        if len(fwd) >= 2 and fwd[1] == ":" and fwd[0].isalpha():
            converted = "/" + fwd[0].lower() + fwd[2:]
        else:
            converted = fwd
    _posix_cache[text] = converted
    return converted


def clean_env():
    """os.environ without leaked Git state.

    A test run from a git hook (e.g. pre-push) inherits GIT_DIR,
    GIT_WORK_TREE, GIT_INDEX_FILE, GIT_OBJECT_DIRECTORY and friends from
    the outer repo; left in place they redirect every git command in here
    (and in deploy.sh) at that repo instead of the temporary test repo.
    """
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def lf_bytes(body):
    """Script text as LF bytes, whatever this checkout's line endings are.

    A CRLF shebang (#!/usr/bin/env bash\\r) does not run under Git Bash and
    a CRLF build.sh breaks bash tokenisation, so fake tools and the stub
    build must never inherit CRLF from a Windows checkout or write_text().
    """
    if isinstance(body, str):
        body = body.encode("utf-8")
    return body.replace(b"\r\n", b"\n").replace(b"\r", b"\n")


def write_script(path, body):
    path.write_bytes(lf_bytes(body))
    try:
        path.chmod(0o755)
    except OSError:
        pass  # Windows: MSYS treats a shebang file as executable anyway.


def release_id(commit, image):
    return f"{commit}-{image.split(':', 1)[1][:12]}"


def manifest_for(commit, image, packages):
    return {"commit": commit, "image": image, "packages": packages}


def add_bytes(tf, name, data, mode=0o644):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = mode
    tf.addfile(info, io.BytesIO(data))


def write_tar(path, manifest, files=None, extra=()):
    """Write an uncompressed install tar.

    manifest: dict, bytes (raw), or None to omit beast-manifest.json.
    extra: iterable of (name, type, linkname, data-or-None).
    """
    if files is None:
        files = {"pkg/payload.txt": b"payload\n"}
    with tarfile.open(path, "w") as tf:
        if manifest is not None:
            raw = manifest if isinstance(manifest, bytes) \
                else json.dumps(manifest).encode()
            add_bytes(tf, "beast-manifest.json", raw)
        for name, data in files.items():
            add_bytes(tf, name, data)
        for name, typ, linkname, data in extra:
            info = tarfile.TarInfo(name)
            info.type = typ
            info.linkname = linkname
            if data is not None:
                info.size = len(data)
                tf.addfile(info, io.BytesIO(data))
            else:
                tf.addfile(info)


def read_tar_manifest(path):
    # The stub build tars "." so member names carry a "./" prefix under
    # some tars (MSYS/bsdtar on Windows) and none under others (GNU tar);
    # accept either, but require exactly that one manifest member.
    with tarfile.open(path, "r:") as tf:
        members = [m for m in tf.getmembers()
                   if m.name.removeprefix("./") == "beast-manifest.json"]
        if len(members) != 1:
            raise KeyError("beast-manifest.json")
        return json.loads(tf.extractfile(members[0]).read().decode())


class ActivateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="beast-activate-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.root = self.tmp / "robot-root"

    def run_act(self, *args):
        # Native paths are correct here: activate.py is launched directly by
        # this interpreter (no Bash in between), on every platform.
        return subprocess.run(
            [sys.executable, str(ACTIVATE), *args],
            capture_output=True, text=True, timeout=60, env=clean_env())

    def install(self, tar, *extra):
        return self.run_act("install", "--archive", str(tar),
                            "--root", str(self.root), *extra)

    def tar(self, name, commit, image, packages=("pkg_one",), **kw):
        path = self.tmp / name
        write_tar(path, manifest_for(commit, image, list(packages)), **kw)
        return path

    def current_target(self):
        current = self.root / "current"
        return os.readlink(current) if current.is_symlink() else None

    def make_symlink(self, link, target):
        try:
            link.symlink_to(target, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"cannot create a symlink here: {exc}")

    def test_first_install_switches_current(self):
        # Portable: creating `current` where none exists needs no symlink
        # replacement, so this runs on Windows too.
        tar_a = self.tar("a.tar", COMMIT_A, IMAGE_A)
        proc = self.install(tar_a)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid_a = release_id(COMMIT_A, IMAGE_A)
        self.assertEqual(proc.stdout.strip(), rid_a)
        self.assertEqual(self.current_target(), f"releases/{rid_a}")

    @requires_posix_symlink_replace
    def test_install_switches_current_and_keeps_previous_release(self):
        tar_a = self.tar("a.tar", COMMIT_A, IMAGE_A)
        tar_b = self.tar("b.tar", COMMIT_B, IMAGE_B,
                         files={"pkg/payload.txt": b"second\n"})
        proc = self.install(tar_a)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid_a = release_id(COMMIT_A, IMAGE_A)
        self.assertEqual(proc.stdout.strip(), rid_a)
        self.assertEqual(self.current_target(), f"releases/{rid_a}")

        proc = self.install(tar_b)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid_b = release_id(COMMIT_B, IMAGE_B)
        self.assertEqual(self.current_target(), f"releases/{rid_b}")
        # The previous release is complete and untouched, and no staging
        # directories are left behind.
        payload = (self.root / "releases" / rid_a / "pkg" / "payload.txt")
        self.assertEqual(payload.read_bytes(), b"payload\n")
        leftovers = [p.name for p in (self.root / "releases").iterdir()
                     if p.name.startswith(".staging")]
        self.assertEqual(leftovers, [])

    def test_reinstall_with_altered_payload_is_refused(self):
        first = self.tar("first.tar", COMMIT_A, IMAGE_A)
        forged = self.tar("forged.tar", COMMIT_A, IMAGE_A,
                          files={"pkg/payload.txt": b"forged\n"})
        self.assertEqual(self.install(first).returncode, 0)
        rid = release_id(COMMIT_A, IMAGE_A)
        # Same manifest, different payload: never overwritten, no switch.
        proc = self.install(forged)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("different payload", proc.stderr)
        payload = self.root / "releases" / rid / "pkg" / "payload.txt"
        self.assertEqual(payload.read_bytes(), b"payload\n")
        self.assertEqual(self.current_target(), f"releases/{rid}")

    @requires_posix_symlink_replace
    def test_identical_reinstall_is_allowed_but_tampered_release_is_not(self):
        tar_a = self.tar("a.tar", COMMIT_A, IMAGE_A)
        self.assertEqual(self.install(tar_a).returncode, 0)
        rid = release_id(COMMIT_A, IMAGE_A)
        proc = self.install(tar_a)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), rid)
        self.assertEqual(self.current_target(), f"releases/{rid}")
        # A release tampered with on disk no longer matches the tar.
        payload = self.root / "releases" / rid / "pkg" / "payload.txt"
        payload.write_bytes(b"tampered\n")
        proc = self.install(tar_a)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("different payload", proc.stderr)
        self.assertEqual(payload.read_bytes(), b"tampered\n")

    def test_empty_harness_is_never_activated(self):
        tar = self.tar("empty.tar", COMMIT_A, IMAGE_A, packages=())
        proc = self.install(tar)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("empty", proc.stderr)
        self.assertIsNone(self.current_target())
        self.assertFalse(
            (self.root / "releases" / release_id(COMMIT_A, IMAGE_A)).exists())

    def test_expected_commit_mismatch_leaves_current_alone(self):
        tar_a = self.tar("a.tar", COMMIT_A, IMAGE_A)
        tar_b = self.tar("b.tar", COMMIT_B, IMAGE_B)
        self.assertEqual(self.install(tar_a).returncode, 0)
        proc = self.install(tar_b, "--expected-commit", COMMIT_A)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("does not match", proc.stderr)
        self.assertEqual(self.current_target(),
                         f"releases/{release_id(COMMIT_A, IMAGE_A)}")

    def test_validate_rejects_bad_manifests(self):
        cases = {
            "missing manifest": (None, {}),
            "not json": (b"this is not json", {}),
            "commit not a sha": (
                manifest_for("abc123", IMAGE_A, ["pkg_one"]), {}),
            "image not a digest": (
                manifest_for(COMMIT_A, "beast-robot:latest", ["pkg_one"]), {}),
            "packages not names": (
                manifest_for(COMMIT_A, IMAGE_A, ["../evil"]), {}),
            "duplicate packages": (
                manifest_for(COMMIT_A, IMAGE_A, ["pkg", "pkg"]), {}),
            "missing packages key": (
                {"commit": COMMIT_A, "image": IMAGE_A}, {}),
        }
        for label, (manifest, kw) in cases.items():
            with self.subTest(label=label):
                path = self.tmp / "bad.tar"
                write_tar(path, manifest, **kw)
                proc = self.run_act("validate", "--archive", str(path))
                self.assertNotEqual(proc.returncode, 0, label)

    def test_validate_allow_empty_and_expected_image(self):
        empty = self.tar("empty.tar", COMMIT_A, IMAGE_A, packages=())
        proc = self.run_act("validate", "--archive", str(empty),
                            "--allow-empty")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        proc = self.run_act("validate", "--archive", str(empty),
                            "--allow-empty", "--expected-image", IMAGE_B)
        self.assertNotEqual(proc.returncode, 0)

    def test_unsafe_tar_members_are_rejected(self):
        cases = {
            "parent escape": [("../evil.txt", tarfile.REGTYPE, "",
                               b"evil\n")],
            "absolute path": [("/evil.txt", tarfile.REGTYPE, "", b"evil\n")],
            "escaping symlink": [("link", tarfile.SYMTYPE, "../outside",
                                 None)],
            "backslash path": [("pkg\\evil.txt", tarfile.REGTYPE, "",
                                b"evil\n")],
            "backslash link target": [("link", tarfile.SYMTYPE,
                                       "pkg\\payload.txt", None)],
        }
        for label, extra in cases.items():
            with self.subTest(label=label):
                path = self.tmp / "unsafe.tar"
                write_tar(path, manifest_for(COMMIT_A, IMAGE_A, ["pkg_one"]),
                          extra=extra)
                proc = self.install(path)
                self.assertNotEqual(proc.returncode, 0, label)
                self.assertIsNone(self.current_target())
                # The whole tree: '../evil.txt' from a staging directory
                # would land in <root>/releases/, not in self.tmp itself.
                self.assertEqual(list(self.tmp.rglob("*evil.txt")), [])

    def test_chained_symlink_escape_and_loop_are_rejected(self):
        cases = {
            # x/y resolves to the destination root, so the '..' after it
            # in z's target escapes even though 'x/y/../outside' is
            # lexically inside.
            "chained escape": (
                [("x/y", tarfile.SYMTYPE, "..", None),
                 ("z", tarfile.SYMTYPE, "x/y/../outside", None)],
                "escapes"),
            "symlink loop": (
                [("a", tarfile.SYMTYPE, "b", None),
                 ("b", tarfile.SYMTYPE, "a", None)],
                "symlink chain"),
        }
        for label, (extra, message) in cases.items():
            with self.subTest(label=label):
                path = self.tmp / "chain.tar"
                write_tar(path, manifest_for(COMMIT_A, IMAGE_A, ["pkg_one"]),
                          extra=extra)
                proc = self.install(path)
                self.assertNotEqual(proc.returncode, 0, label)
                self.assertIn(message, proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)
                self.assertIsNone(self.current_target())

    @unittest.skipIf(IS_WINDOWS, "extracting tar symlinks needs POSIX")
    def test_symlink_chain_inside_release_is_allowed(self):
        path = self.tar(
            "chain.tar", COMMIT_A, IMAGE_A,
            files={"real/file.txt": b"payload\n"},
            extra=[("a", tarfile.SYMTYPE, "real", None),
                   ("b", tarfile.SYMTYPE, "a/file.txt", None)])
        proc = self.install(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid = release_id(COMMIT_A, IMAGE_A)
        linked = self.root / "releases" / rid / "b"
        self.assertEqual(linked.read_bytes(), b"payload\n")
    @unittest.skipIf(IS_WINDOWS, "extracting tar symlinks needs POSIX")
    def test_symlink_chain_of_40_is_allowed_and_41_is_rejected(self):
        def chain_tar(name, commit, image, count):
            extra = [
                (f"s{i}", tarfile.SYMTYPE,
                 f"s{i + 1}" if i + 1 < count else "real/file.txt", None)
                for i in range(count)]
            return self.tar(name, commit, image,
                            files={"real/file.txt": b"payload\n"},
                            extra=extra)

        proc = self.install(chain_tar("chain40.tar", COMMIT_A, IMAGE_A, 40))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid_a = release_id(COMMIT_A, IMAGE_A)
        linked = self.root / "releases" / rid_a / "s0"
        self.assertEqual(linked.read_bytes(), b"payload\n")

        proc = self.install(chain_tar("chain41.tar", COMMIT_B, IMAGE_B, 41))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("symlink chain", proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual(self.current_target(), f"releases/{rid_a}")

    @unittest.skipIf(IS_WINDOWS, "extracting tar links needs POSIX")
    def test_hard_link_through_40_symlinks_is_allowed(self):
        # The hard link itself is not a symlink, so only the 40 directory
        # symlinks in its target count toward the limit.
        extra = [
            (f"d{i}", tarfile.SYMTYPE,
             f"d{i + 1}" if i + 1 < 40 else "real", None)
            for i in range(40)]
        extra.append(("linked.txt", tarfile.LNKTYPE, "d0/file.txt", None))
        path = self.tar("hardlink.tar", COMMIT_A, IMAGE_A,
                        files={"real/file.txt": b"payload\n"}, extra=extra)
        proc = self.install(path)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid = release_id(COMMIT_A, IMAGE_A)
        linked = self.root / "releases" / rid / "linked.txt"
        self.assertFalse(linked.is_symlink())
        self.assertEqual(linked.read_bytes(), b"payload\n")


    def test_install_refuses_symlinked_releases_dir(self):
        outside = self.tmp / "outside"
        outside.mkdir()
        self.root.mkdir(parents=True)
        self.make_symlink(self.root / "releases", outside)
        proc = self.install(self.tar("a.tar", COMMIT_A, IMAGE_A))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("symlink", proc.stderr)
        self.assertEqual(list(outside.iterdir()), [])
        self.assertIsNone(self.current_target())

    def test_rollback_refuses_symlinked_releases_dir(self):
        rid = release_id(COMMIT_A, IMAGE_A)
        outside = self.tmp / "outside-releases"
        release = outside / rid
        release.mkdir(parents=True)
        (release / "beast-manifest.json").write_text(
            json.dumps(manifest_for(COMMIT_A, IMAGE_A, ["pkg_one"])))
        self.root.mkdir(parents=True)
        self.make_symlink(self.root / "releases", outside)
        proc = self.run_act("rollback", "--release", rid,
                            "--root", str(self.root))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("symlink", proc.stderr)
        self.assertIsNone(self.current_target())

    def test_rollback_empty_ref_is_refused(self):
        proc = self.run_act("rollback", "--release", "",
                            "--root", str(self.root))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("invalid release reference", proc.stderr)
        self.assertIsNone(self.current_target())

    def test_malformed_tar_is_a_clean_error_not_a_traceback(self):
        good = self.tar("good.tar", COMMIT_A, IMAGE_A)
        with tarfile.open(good, "r:") as tf:
            members = tf.getmembers()
        self.assertGreater(len(members), 1)
        raw = bytearray(good.read_bytes())
        # Corrupt a real second member's header so its checksum fails.
        raw[members[1].offset] = ord("X")
        corrupt = self.tmp / "corrupt.tar"
        corrupt.write_bytes(raw)
        garbage = self.tmp / "garbage.tar"
        garbage.write_bytes(b"not a tar archive" * 4)
        for path in (corrupt, garbage):
            for args in (("validate", "--archive", str(path)),
                         ("install", "--archive", str(path),
                          "--root", str(self.root))):
                with self.subTest(archive=path.name, command=args[0]):
                    proc = self.run_act(*args)
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertIn("cannot read tar", proc.stderr)
                    self.assertNotIn("Traceback", proc.stderr)
        self.assertIsNone(self.current_target())

    def test_truncated_tar_member_is_a_clean_error_not_a_traceback(self):
        good = self.tar("good.tar", COMMIT_A, IMAGE_A)
        with tarfile.open(good, "r:") as tf:
            second = tf.getmembers()[1]
        truncated = self.tmp / "truncated.tar"
        truncated.write_bytes(
            good.read_bytes()[:second.offset_data + second.size // 2])
        for args in (("validate", "--archive", str(truncated)),
                     ("install", "--archive", str(truncated),
                      "--root", str(self.root))):
            with self.subTest(command=args[0]):
                proc = self.run_act(*args)
                self.assertNotEqual(proc.returncode, 0)
                self.assertIn("cannot read tar", proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)
        self.assertIsNone(self.current_target())

    @unittest.skipIf(IS_WINDOWS, "permission bits need POSIX")
    def test_reinstall_refuses_executable_mode_change(self):
        def exec_tar(name, mode):
            path = self.tmp / name
            with tarfile.open(path, "w") as tf:
                add_bytes(tf, "beast-manifest.json", json.dumps(
                    manifest_for(COMMIT_A, IMAGE_A, ["pkg_one"])).encode())
                add_bytes(tf, "pkg/run.sh", b"#!/bin/sh\n", mode=mode)
            return path

        self.assertEqual(self.install(exec_tar("exec.tar", 0o755))
                         .returncode, 0)
        proc = self.install(exec_tar("plain.tar", 0o644))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("different payload", proc.stderr)
        rid = release_id(COMMIT_A, IMAGE_A)
        self.assertEqual(self.current_target(), f"releases/{rid}")

    @unittest.skipIf(IS_WINDOWS, "permission bits need POSIX")
    def test_reinstall_refuses_tampered_package_directory_mode(self):
        tar_a = self.tar("a.tar", COMMIT_A, IMAGE_A)
        self.assertEqual(self.install(tar_a).returncode, 0)
        rid = release_id(COMMIT_A, IMAGE_A)
        package = self.root / "releases" / rid / "pkg"
        # Toggle the group-execute bit of the installed directory's actual
        # effective mode (data extraction normalizes tar directory modes),
        # then reinstalling the identical tar must refuse.
        package.chmod((package.stat().st_mode & 0o7777) ^ 0o010)
        proc = self.install(tar_a)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("different payload", proc.stderr)
        self.assertEqual(self.current_target(), f"releases/{rid}")

    @unittest.skipIf(IS_WINDOWS, "permission bits need POSIX")
    def test_reinstall_refuses_tampered_release_directory_mode(self):
        tar_a = self.tar("a.tar", COMMIT_A, IMAGE_A)
        self.assertEqual(self.install(tar_a).returncode, 0)
        rid = release_id(COMMIT_A, IMAGE_A)
        release = self.root / "releases" / rid
        # The release directory itself is created 0o700 via staging;
        # loosening it on disk must make the release unequal to the tar.
        release.chmod(0o755)
        proc = self.install(tar_a)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("different payload", proc.stderr)
        self.assertEqual(self.current_target(), f"releases/{rid}")


    @requires_posix_symlink_replace
    def test_rollback_by_id_and_by_commit_prefix(self):
        self.assertEqual(self.install(self.tar("a.tar", COMMIT_A, IMAGE_A))
                         .returncode, 0)
        self.assertEqual(self.install(self.tar("b.tar", COMMIT_B, IMAGE_B))
                         .returncode, 0)
        rid_a = release_id(COMMIT_A, IMAGE_A)
        proc = self.run_act("rollback", "--release", rid_a,
                            "--root", str(self.root))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), rid_a)
        self.assertEqual(self.current_target(), f"releases/{rid_a}")

        # Roll back forward again by unique commit prefix.
        proc = self.run_act("rollback", "--release", COMMIT_B[:12],
                            "--root", str(self.root))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(self.current_target(),
                         f"releases/{release_id(COMMIT_B, IMAGE_B)}")

    @requires_posix_symlink_replace
    def test_rollback_unknown_or_ambiguous_ref_is_refused(self):
        self.assertEqual(self.install(self.tar("a.tar", COMMIT_A, IMAGE_A))
                         .returncode, 0)
        self.assertEqual(self.install(self.tar("a2.tar", COMMIT_A, IMAGE_B))
                         .returncode, 0)
        live = self.current_target()
        for ref in ("e" * 40, COMMIT_A[:12]):  # unknown, ambiguous prefix
            proc = self.run_act("rollback", "--release", ref,
                                "--root", str(self.root))
            self.assertNotEqual(proc.returncode, 0, ref)
            self.assertEqual(self.current_target(), live)

    def test_rollback_rejects_empty_harness_release_dir(self):
        rid = release_id(COMMIT_A, IMAGE_A)
        release = self.root / "releases" / rid
        release.mkdir(parents=True)
        (release / "beast-manifest.json").write_text(
            json.dumps(manifest_for(COMMIT_A, IMAGE_A, [])))
        proc = self.run_act("rollback", "--release", rid,
                            "--root", str(self.root))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("empty", proc.stderr)
        self.assertIsNone(self.current_target())

    def test_current_that_is_not_a_symlink_is_left_alone(self):
        current = self.root / "current"
        current.mkdir(parents=True)
        (current / "keep.txt").write_text("keep\n")
        proc = self.install(self.tar("a.tar", COMMIT_A, IMAGE_A))
        self.assertNotEqual(proc.returncode, 0)
        self.assertTrue(current.is_dir() and not current.is_symlink())
        self.assertEqual((current / "keep.txt").read_text(), "keep\n")


FAKE_DOCKER = r"""#!/usr/bin/env bash
printf 'docker %s\n' "$*" >>"$FAKE_LOG"
case ${1:-} in
  build) exit 0 ;;
  image) printf '%s\n' "$FAKE_LOCAL_IMAGE" ;;
  run)
    script=""
    envs=()
    args=("$@")
    for ((i = 0; i < ${#args[@]}; i++)); do
      case ${args[i]} in
        -e) envs+=("${args[i + 1]}") ;;
        bash) [[ ${args[i + 1]:-} == -c ]] && script=${args[i + 2]} ;;
      esac
    done
    for kv in "${envs[@]}"; do export "$kv"; done
    exec bash -c "$script"
    ;;
  *) echo "fake docker: unexpected: $*" >&2; exit 9 ;;
esac
"""

FAKE_SSH = r"""#!/usr/bin/env bash
printf 'ssh %s\n' "$*" >>"$FAKE_LOG"
host=$2
remote=$3
case $remote in
  *"beast-builder wake"*)
    printf 'READY\n'
    cat >/dev/null
    printf 'wake-eof\n' >>"$FAKE_LOG"
    exit 0
    ;;
  *"beast-builder image"*)
    cat >"$FAKE_STATE/builder-robot.tar"
    if [[ ${FAKE_BAD_IMAGE:-0} == 1 ]]; then
      printf 'not-a-digest\n'
    else
      printf '%s\n' "$FAKE_REMOTE_IMAGE"
    fi
    exit 0
    ;;
esac
if [[ $host == "builder.test" ]]; then
  export HOME="$FAKE_STATE/home"
fi
exec bash -c "$remote"
"""

STUB_BUILD = r"""#!/usr/bin/env bash
set -euo pipefail
printf 'stub build\n' >&2
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
mkdir -p "$out/pkg"
printf 'payload\n' >"$out/pkg/payload.txt"
printf '{"commit":"%s","image":"%s","packages":["stub_pkg"]}' \
  "$BEAST_COMMIT" "$BEAST_IMAGE_ID" >"$out/beast-manifest.json"
tar -cf - -C "$out" .
"""


@unittest.skipUnless(shutil.which("bash"), "deploy.sh tests need bash")
@unittest.skipUnless(shutil.which("git"), "deploy.sh tests need git")
class DeployTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="beast-deploy-test-"))
        self.posix_tmp = win_to_posix(self.tmp)
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.repo = self.tmp / "repo"
        robot = self.repo / "robot"
        (robot / "deploy").mkdir(parents=True)
        (robot / "builder").mkdir()
        (robot / "ci").mkdir()
        shutil.copy(ACTIVATE, robot / "deploy" / "activate.py")
        # deploy.sh is executed by bash, so its copy must be LF even when
        # this checkout has CRLF; activate.py is run by python3 either way.
        (robot / "deploy" / "deploy.sh").write_bytes(lf_bytes(DEPLOY.read_bytes()))
        (robot / "deploy" / "wake.sh").write_bytes(lf_bytes(WAKE.read_bytes()))
        (robot / "builder" / "Dockerfile").write_bytes(b"FROM scratch\n")
        write_script(robot / "ci" / "build.sh", STUB_BUILD)
        (robot / "stub.txt").write_bytes(b"one\n")

        self.bin = self.tmp / "bin"
        self.state = self.tmp / "state"
        (self.state / "home" / "beast-builder").mkdir(parents=True)
        (self.state / "home" / "beast-builder" / "env.sh").write_bytes(b"# fake\n")
        self.bin.mkdir()
        for name, body in (("docker", FAKE_DOCKER), ("ssh", FAKE_SSH)):
            write_script(self.bin / name, body)
        # Git Bash prepends its own /ucrt64/bin:/usr/bin to PATH at *every*
        # bash startup, ahead of the inherited PATH -- so the real ssh in
        # /usr/bin would shadow fake ssh here (never on Linux, where the
        # prepended PATH entry simply stays first). BASH_ENV is sourced by
        # every non-interactive bash (deploy.sh, the fake tools, and the
        # nested "remote"/container shells they exec), so it re-fronts the
        # fake bin at each level. See run_deploy, which sets it on Windows.
        self.bash_env = self.state / "bash-env.sh"
        fake_bin = shlex.quote(self.posix_of(self.bin))
        write_script(
            self.bash_env,
            f"case $PATH in\n  {fake_bin}:*) ;;\n"
            f"  *) PATH={fake_bin}:$PATH; export PATH ;;\nesac\n")
        # A python3 shim pinned to this interpreter. On Windows the PATH
        # that reaches Git Bash may offer only a Store stub or the `py`
        # launcher's python, and deploy.sh (and the faked robot's
        # activate.py) call plain `python3` with POSIX paths, which MSYS
        # converts for a real Windows python.exe but not for a stub. On
        # POSIX this likewise pins python3 to the test interpreter.
        if sys.executable:
            write_script(
                self.bin / "python3",
                "#!/usr/bin/env bash\nexec {} \"$@\"\n".format(
                    shlex.quote(win_to_posix(sys.executable))))
        self.log = self.state / "calls.log"
        self.robot_root = self.tmp / "robot-root"

        self.git("init", "-q")
        self.git("add", "robot")
        self.commit_all("initial")

    def posix_of(self, path):
        """`path` under the temp dir as Bash sees it; native elsewhere.

        Identity on POSIX. On Windows this is /tmp/... (via cygpath), which
        satisfies deploy.sh's POSIX release-root check and works for every
        tool Bash runs here: MSYS converts such arguments back to Windows
        paths when exec'ing git/python3. Python-side assertions keep using
        the native self.tmp/self.robot_root paths.
        """
        if not IS_WINDOWS:
            return str(path)
        path = Path(path)
        try:
            rel = path.relative_to(self.tmp)
        except ValueError:
            return win_to_posix(path)
        if str(rel) == ".":
            return self.posix_tmp
        return f"{self.posix_tmp}/{rel.as_posix()}"

    def git(self, *args):
        # clean_env(): a pre-push hook's GIT_DIR etc. must not redirect
        # these commits/init at the outer repo (see clean_env).
        env = clean_env()
        env.update({
            "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
            "GIT_COMMITTER_NAME": "test",
            "GIT_COMMITTER_EMAIL": "test@example.invalid",
        })
        subprocess.run(["git", "-C", str(self.repo), *args], check=True,
                       capture_output=True, text=True, env=env, timeout=60)

    def commit_all(self, message):
        self.git("commit", "-q", "-m", message)

    def head(self):
        return subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True, env=clean_env(),
            timeout=60).stdout.strip()

    def run_deploy(self, *args, extra_env=None):
        env = clean_env()
        env["PATH"] = str(self.bin) + os.pathsep + env.get("PATH", "")
        # An isolated, Bash-readable HOME: the inherited one may be a
        # Windows path (backslashes break $HOME/... in the faked builder,
        # which fake ssh also repoints at FAKE_STATE/home), and a real
        # user HOME would leak git config/signing into the test repo.
        env["HOME"] = self.posix_of(self.state / "home")
        env["FAKE_LOG"] = self.posix_of(self.log)
        env["FAKE_STATE"] = self.posix_of(self.state)
        env["FAKE_LOCAL_IMAGE"] = LOCAL_IMAGE
        env["FAKE_REMOTE_IMAGE"] = REMOTE_IMAGE
        env["BEAST_ROBOT_ROOT"] = self.posix_of(self.robot_root)
        env.pop("BEAST_BUILDER_SSH_HOST", None)
        env.pop("BEAST_BUILDER_READY_TIMEOUT", None)
        env.pop("FAKE_BAD_IMAGE", None)
        # Windows only: re-front the fake bin at every bash startup (see
        # setUp). POSIX needs no such guard, and an inherited BASH_ENV is
        # dropped there for determinism.
        env.pop("BASH_ENV", None)
        if IS_WINDOWS:
            env["BASH_ENV"] = self.posix_of(self.bash_env)
        if extra_env:
            env.update(extra_env)
        bash_args = [self.posix_of(a) if Path(a).is_absolute() else a
                     for a in args]
        return subprocess.run(
            [BASH or "bash",
             self.posix_of(self.repo / "robot" / "deploy" / "deploy.sh"),
             *bash_args],
            cwd=self.repo, capture_output=True, text=True, env=env, timeout=120)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def current_target(self):
        current = self.robot_root / "current"
        return os.readlink(current) if current.is_symlink() else None

    def test_build_only_local_writes_tar_and_never_uses_ssh(self):
        output = self.repo / "ci-results" / "install.tar"
        proc = self.run_deploy("--build-only", "--output", str(output))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        manifest = read_tar_manifest(output)
        self.assertEqual(manifest["commit"], self.head())
        self.assertEqual(manifest["image"], LOCAL_IMAGE)
        self.assertEqual(manifest["packages"], ["stub_pkg"])
        calls = self.calls()
        self.assertIn("docker build", calls)
        self.assertIn("docker run --rm -i --network none", calls)
        self.assertNotIn("ssh ", calls)

    def test_build_only_refuses_a_dirty_robot_tree(self):
        (self.repo / "robot" / "junk.txt").write_text("junk\n")
        output = self.repo / "ci-results" / "install.tar"
        proc = self.run_deploy("--build-only", "--output", str(output))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("uncommitted", proc.stderr)
        self.assertFalse(output.exists())
        self.assertNotIn("docker", self.calls())

    def test_deploy_requires_an_explicit_target_before_building(self):
        proc = self.run_deploy()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--target", proc.stderr)
        self.assertEqual(self.calls(), "")

    def test_build_only_with_a_target_is_refused(self):
        proc = self.run_deploy("--build-only", "--target", "robot.test")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("--build-only", proc.stderr)
        self.assertEqual(self.calls(), "")

    def remote_first_deploy(self, env):
        """First remote deploy, with every original first-stage assertion."""
        proc = self.run_deploy("--target", "robot.test", extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        head1 = self.head()
        rid1 = release_id(head1, REMOTE_IMAGE)
        self.assertEqual(proc.stdout.strip(), rid1)
        self.assertEqual(self.current_target(), f"releases/{rid1}")
        manifest = json.loads(
            (self.robot_root / "releases" / rid1 / "beast-manifest.json")
            .read_text())
        self.assertEqual(manifest["commit"], head1)
        self.assertEqual(manifest["image"], REMOTE_IMAGE)
        calls = self.calls()
        self.assertIn("beast-builder wake", calls)
        self.assertIn("beast-builder image beast-robot", calls)
        self.assertIn("beast-builder/env.sh", calls)
        self.assertIn("--network none", calls)
        self.assertIn("robot.test", calls)
        self.assertIn("wake-eof", calls)
        # The builder received a tar of robot/ contents (ci/build.sh at root).
        with tarfile.open(self.state / "builder-robot.tar") as tf:
            names = {n.lstrip("./") for n in tf.getnames()}
        self.assertIn("ci/build.sh", names)
        self.assertIn("builder/Dockerfile", names)
        return rid1

    def test_remote_build_and_first_deploy(self):
        # Portable client build check: wake, image helper, remote build and
        # a first deploy (creating `current`) never replace a symlink, so
        # this runs on Windows Git Bash too.
        self.remote_first_deploy({"BEAST_BUILDER_SSH_HOST": "builder.test"})

    @requires_posix_symlink_replace
    def test_remote_build_deploy_and_rollback(self):
        env = {"BEAST_BUILDER_SSH_HOST": "builder.test"}
        rid1 = self.remote_first_deploy(env)

        (self.repo / "robot" / "stub.txt").write_text("two\n")
        self.git("add", "robot")
        self.commit_all("second")
        proc = self.run_deploy("--target", "robot.test", extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid2 = release_id(self.head(), REMOTE_IMAGE)
        self.assertEqual(proc.stdout.strip(), rid2)
        self.assertEqual(self.current_target(), f"releases/{rid2}")

        proc = self.run_deploy("--target", "robot.test",
                               "--rollback", rid1, extra_env=env)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.strip(), rid1)
        self.assertEqual(self.current_target(), f"releases/{rid1}")

        proc = self.run_deploy("--target", "robot.test",
                               "--rollback", "e" * 40, extra_env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertEqual(self.current_target(), f"releases/{rid1}")

    def test_remote_bad_image_id_stops_wake_and_publishes_nothing(self):
        output = self.repo / "ci-results" / "install.tar"
        proc = self.run_deploy(
            "--build-only", "--output", str(output),
            extra_env={"BEAST_BUILDER_SSH_HOST": "builder.test",
                       "FAKE_BAD_IMAGE": "1"})
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("image helper", proc.stderr)
        self.assertIn("wake-eof", self.calls())
        self.assertFalse(output.exists())

    def test_empty_rollback_and_install_tar_are_rejected_before_build(self):
        for args in (("--target", "robot.test", "--rollback", ""),
                     ("--target", "robot.test", "--install-tar", ""),
                     ("--target", "robot.test", "--rollback", "abc123",
                      "--install-tar", "whatever.tar")):
            with self.subTest(option=args[2]):
                proc = self.run_deploy(*args)
                self.assertNotEqual(proc.returncode, 0)
                self.assertEqual(self.calls(), "")
                self.assertIsNone(self.current_target())

    def test_install_tar_deploy_and_empty_harness_refused(self):
        good = self.tmp / "prebuilt.tar"
        write_tar(good, manifest_for(COMMIT_A, IMAGE_A, ["x_pkg"]))
        proc = self.run_deploy("--target", "robot.test",
                               "--install-tar", str(good))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        rid = release_id(COMMIT_A, IMAGE_A)
        self.assertEqual(self.current_target(), f"releases/{rid}")
        self.assertNotIn("docker", self.calls())

        empty = self.tmp / "empty.tar"
        write_tar(empty, manifest_for(COMMIT_B, IMAGE_B, []))
        proc = self.run_deploy("--target", "robot.test",
                               "--install-tar", str(empty))
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("empty", proc.stderr)
        self.assertEqual(self.current_target(), f"releases/{rid}")


if __name__ == "__main__":
    unittest.main()

"""Edge cases for robot/ci/checks.py, exercised on synthetic trees."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

CHECKS_PATH = Path(__file__).resolve().parents[1] / "checks.py"
spec = importlib.util.spec_from_file_location("beast_checks", CHECKS_PATH)
checks = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checks)


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch):
    """No inherited GIT_* state may redirect git away from the synthetic tree."""
    for var in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
        "GIT_NAMESPACE",
        "GIT_PREFIX",
    ):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def minimal_root(tmp_path):
    """Smallest tree check_files accepts: the two build inputs, valid."""
    (tmp_path / "robot").mkdir()
    (tmp_path / "robot" / "apt-packages.txt").write_text(
        "ros-lyrical-ros-base # 0.13.0\n", encoding="utf-8"
    )
    (tmp_path / "robot" / "sources.repos").write_text(
        "repositories:\n"
        "  example_pkg:\n"
        "    type: git\n"
        "    url: https://github.com/example/example_pkg.git\n"
        "    version: v1.2.3\n",
        encoding="utf-8",
    )
    return tmp_path


def check_tree(root, *rels):
    return checks.check_files(root, [Path(rel) for rel in rels])


def git(root, *args):
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


# --- discovery and shell-script detection ---------------------------------


@pytest.mark.parametrize(
    ("name", "text", "expected"),
    [
        ("run.sh", "echo hi\n", True),
        ("run.bash", "echo hi\n", True),
        ("builder", "#!/usr/bin/env bash\nset -e\n", True),
        ("builder", "#!/bin/sh\n", True),
        ("builder", "#!/bin/bash -e\n", True),
        ("deploy", "#!/usr/bin/env python3\n", False),
        ("notes.txt", "#!/bin/bash\n", True),
        ("not-first", "echo hi\n#!/bin/bash\n", False),
        ("empty", "", False),
        ("plain", "some config text\n", False),
    ],
)
def test_is_shell_script(name, text, expected):
    assert checks.is_shell_script(Path(name), text) is expected


def test_discover_files_tracked_only(tmp_path):
    (tmp_path / "tracked.py").write_text("x = 1\n")
    (tmp_path / "with space.py").write_text("y = 2\n")
    (tmp_path / "untracked.py").write_text("z = 3\n")
    (tmp_path / "robot" / "build").mkdir(parents=True)
    (tmp_path / "robot" / "build" / "out.py").write_text("w = 4\n")
    git(tmp_path, "init", "--quiet")
    git(tmp_path, "add", "tracked.py", "with space.py")
    assert checks.discover_files(tmp_path) == [
        Path("tracked.py"),
        Path("with space.py"),
    ]


# --- Python / JSON / YAML / XML parsing ------------------------------------


def test_python_syntax():
    assert checks.check_python_syntax(Path("good.py"), "x = 1\n") == []
    errors = checks.check_python_syntax(Path("bad.py"), "def broken(:\n")
    assert any("bad.py" in e for e in errors)


def test_json_and_yaml_parse():
    assert checks.check_json(Path("good.json"), '{"a": 1}\n') == []
    assert any(
        "bad.json" in e
        for e in checks.check_json(Path("bad.json"), "{not json")
    )
    # Multi-document YAML is fine; only malformed YAML fails.
    assert checks.check_yaml(Path("multi.yaml"), "---\na: 1\n---\nb: 2\n") == []
    assert any(
        "bad.yaml" in e
        for e in checks.check_yaml(Path("bad.yaml"), "a: [unclosed\n")
    )


def test_xml_is_parse_only():
    # No URDF/Xacro shape or name rules: any well-formed XML passes.
    assert checks.check_xml(Path("model.urdf"), '<notrobot name="x"/>') == []
    assert (
        checks.check_xml(
            Path("decl.urdf"),
            '<?xml version="1.0" encoding="UTF-8"?><robot/>',
        )
        == []
    )
    assert (
        checks.check_xml(
            Path("model.urdf.xacro"),
            '<robot xmlns:xacro="http://www.ros.org/wiki/xacro" name="beast">'
            '<link name="base_link"/></robot>',
        )
        == []
    )
    errors = checks.check_xml(Path("bad.xml"), "<robot><unclosed>")
    assert any("bad.xml" in e for e in errors)


# --- build inputs: sources.repos and apt-packages.txt ----------------------


def test_minimal_root_passes(minimal_root):
    assert (
        check_tree(
            minimal_root, "robot/apt-packages.txt", "robot/sources.repos"
        )
        == []
    )


def test_missing_build_inputs_fail(tmp_path):
    errors = checks.check_files(tmp_path, [])
    assert sum("missing build input" in e for e in errors) == 2


@pytest.mark.parametrize(
    "entry",
    [
        "    type: git\n    url: https://github.com/e/e.git\n",  # no version
        "    type: git\n    url: https://github.com/e/e.git\n    version: main\n",
        "    type: git\n    version: v1\n",  # no url
    ],
)
def test_repos_unpinned_or_incomplete_fails(minimal_root, entry):
    (minimal_root / "robot" / "sources.repos").write_text(
        f"repositories:\n  bad_pkg:\n{entry}", encoding="utf-8"
    )
    errors = check_tree(minimal_root, "robot/sources.repos")
    assert any("bad_pkg" in e for e in errors)


def test_repos_commit_pin_and_ssh_url_pass(minimal_root):
    (minimal_root / "robot" / "sources.repos").write_text(
        "repositories:\n"
        "  pinned:\n"
        "    type: git\n"
        "    url: git@github.com:e/e.git\n"
        "    version: 326cf8a0b487c34246bb8f3326afbcd69576dc60\n",
        encoding="utf-8",
    )
    assert check_tree(minimal_root, "robot/sources.repos") == []


def test_repos_empty_and_unknown_type_fail(minimal_root):
    (minimal_root / "robot" / "sources.repos").write_text(
        "repositories: {}\n", encoding="utf-8"
    )
    assert any(
        "empty" in e for e in check_tree(minimal_root, "robot/sources.repos")
    )

    (minimal_root / "robot" / "sources.repos").write_text(
        "repositories:\n"
        "  odd_pkg:\n"
        "    type: carrier-pigeon\n"
        "    url: https://github.com/e/e.git\n"
        "    version: v1\n",
        encoding="utf-8",
    )
    errors = check_tree(minimal_root, "robot/sources.repos")
    assert any("odd_pkg" in e for e in errors)


def test_apt_duplicates_and_invalid_names_fail(minimal_root):
    (minimal_root / "robot" / "apt-packages.txt").write_text(
        "# comment only\n\nros-lyrical-ros-base # 0.13.0\nros-lyrical-ros-base\n",
        encoding="utf-8",
    )
    errors = check_tree(minimal_root, "robot/apt-packages.txt")
    assert any("duplicate" in e for e in errors)

    (minimal_root / "robot" / "apt-packages.txt").write_text("Bad_Package\n")
    errors = check_tree(minimal_root, "robot/apt-packages.txt")
    assert any("invalid apt package name" in e for e in errors)


def test_apt_trailing_comments_and_blank_lines_pass(minimal_root):
    (minimal_root / "robot" / "apt-packages.txt").write_text(
        "# header\n\npkg-one # 1.0\npkg-two\n", encoding="utf-8"
    )
    assert check_tree(minimal_root, "robot/apt-packages.txt") == []


def test_binary_asset_ignored_but_bad_text_format_fails(minimal_root):
    (minimal_root / "mesh.stl").write_bytes(b"\x00\xff\xfe binary")
    assert (
        check_tree(
            minimal_root,
            "robot/apt-packages.txt",
            "robot/sources.repos",
            "mesh.stl",
        )
        == []
    )

    (minimal_root / "broken.py").write_bytes(b"\xff\xfe def broken(:\n")
    errors = check_tree(minimal_root, "broken.py")
    assert any("broken.py" in e for e in errors)

# --- non-UTF-8 and NUL-bearing text -----------------------------------------


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("run.sh", b"echo \xff\n"),
        ("run.bash", b"echo \xff\n"),
        ("builder", b"#!/usr/bin/env bash\necho \xff\n"),
        ("builder", b"#!/bin/sh\necho \xff\xfe\n"),
    ],
)
def test_non_utf8_shell_script_fails_not_skipped(minimal_root, name, data):
    # A shell script that cannot be read as UTF-8 must fail in both the
    # content checks and shellcheck discovery, never silently skip.
    (minimal_root / name).write_bytes(data)
    errors = check_tree(minimal_root, name)
    assert any(name in e and "UTF-8" in e for e in errors), errors

    shell_errors = []
    checks.check_shell_scripts(minimal_root, [Path(name)], shell_errors)
    assert any(name in e and "UTF-8" in e for e in shell_errors), shell_errors


def test_non_utf8_non_shell_file_still_ignored(minimal_root):
    # Extensionless Python-shebang tooling with non-UTF-8 bytes and a
    # binary asset are not shell scripts and stay out of these checks.
    (minimal_root / "pytool").write_bytes(b"#!/usr/bin/env python3\n\xff\n")
    (minimal_root / "mesh.stl").write_bytes(b"\x00\xff binary")
    assert check_tree(minimal_root, "pytool", "mesh.stl") == []
    shell_errors = []
    checks.check_shell_scripts(
        minimal_root, [Path("pytool"), Path("mesh.stl")], shell_errors
    )
    assert shell_errors == []


def test_is_shell_script_bytes_detection():
    assert checks.is_shell_script_bytes(Path("run.sh"), b"\xff\xfe")
    assert checks.is_shell_script_bytes(
        Path("builder"), b"#!/usr/bin/env bash\n\xff\n"
    )
    assert not checks.is_shell_script_bytes(
        Path("pytool"), b"#!/usr/bin/env python3\n\xff\n"
    )
    assert not checks.is_shell_script_bytes(Path("notes"), b"plain \xff\n")


def test_nul_in_checked_formats_reports_error_not_crash():
    # NUL is valid UTF-8, so these reach the parsers; each must report a
    # failure instead of raising (compile() raises ValueError on NUL).
    assert checks.check_python_syntax(Path("bad.py"), "x = 1\x00\n")
    assert checks.check_json(Path("bad.json"), '{"a": 1}\x00')
    assert checks.check_yaml(Path("bad.yaml"), "a: 1\x00\n")
    assert checks.check_xml(Path("bad.xml"), "<r/>\x00")
    assert checks.check_repos(Path("sources.repos"), "repositories:\x00 {}\n")


def test_nul_in_checked_files_fails(minimal_root):
    (minimal_root / "bad.py").write_bytes(b"x = 1\x00\n")
    (minimal_root / "bad.json").write_bytes(b"{}\x00")
    (minimal_root / "bad.yaml").write_bytes(b"a: 1\x00\n")
    (minimal_root / "bad.xml").write_bytes(b"<r/>\x00")
    errors = check_tree(
        minimal_root, "bad.py", "bad.json", "bad.yaml", "bad.xml"
    )
    for name in ("bad.py", "bad.json", "bad.yaml", "bad.xml"):
        assert any(name in e and "NUL" in e for e in errors), errors


def test_nul_in_build_inputs_and_shell_script_fail(minimal_root):
    (minimal_root / "robot" / "apt-packages.txt").write_bytes(b"pkg\x00\n")
    errors = check_tree(minimal_root, "robot/apt-packages.txt")
    assert any("apt-packages.txt" in e and "NUL" in e for e in errors), errors

    (minimal_root / "robot" / "apt-packages.txt").write_text(
        "ros-lyrical-ros-base\n", encoding="utf-8"
    )
    (minimal_root / "robot" / "sources.repos").write_bytes(
        b"repositories:\x00 {}\n"
    )
    errors = check_tree(minimal_root, "robot/sources.repos")
    assert any("sources.repos" in e and "NUL" in e for e in errors), errors

    (minimal_root / "run.sh").write_bytes(b"echo \x00\n")
    errors = check_tree(minimal_root, "run.sh")
    assert any("run.sh" in e and "NUL" in e for e in errors), errors
    shell_errors = []
    checks.check_shell_scripts(minimal_root, [Path("run.sh")], shell_errors)
    assert any("run.sh" in e and "NUL" in e for e in shell_errors), shell_errors


def test_nul_plausible_binary_asset_ignored(minimal_root):
    # Valid UTF-8 including a NUL, in an unchecked asset format: ignored.
    (minimal_root / "mesh.stl").write_bytes(b"a\x00b\n")
    assert check_tree(minimal_root, "mesh.stl") == []


# --- manifest.py: vendor roots and trailing-newline ids ---------------------

MANIFEST_PATH = Path(__file__).resolve().parents[1] / "manifest.py"
_manifest_spec = importlib.util.spec_from_file_location(
    "beast_manifest", MANIFEST_PATH
)
manifest = importlib.util.module_from_spec(_manifest_spec)
_manifest_spec.loader.exec_module(manifest)


def _init_commit(root):
    root.mkdir(parents=True, exist_ok=True)
    (root / "f.txt").write_text("content\n", encoding="utf-8")
    git(root, "init", "--quiet")
    git(root, "config", "user.email", "manifest-test@example.invalid")
    git(root, "config", "user.name", "Manifest Test")
    git(root, "config", "commit.gpgsign", "false")
    git(root, "add", "f.txt")
    git(root, "commit", "-q", "-m", "initial")
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root, check=True, capture_output=True, text=True,
    ).stdout.strip()


def test_manifest_vendor_plain_subdir_of_enclosing_repo_fails(tmp_path):
    # src/vendor/plain has no git repo of its own, but sits inside the
    # robot checkout: rev-parse would resolve the enclosing repo's HEAD.
    # That mismatch must fail, not record the enclosing commit.
    robot_root = tmp_path / "robot"
    _init_commit(robot_root)
    vendor = robot_root / "src" / "vendor" / "plain"
    vendor.mkdir(parents=True)
    (vendor / "vendored.txt").write_text("vendored\n", encoding="utf-8")
    with pytest.raises(SystemExit):
        manifest.vendor_sources(robot_root)


def test_manifest_vendor_real_checkout_passes(tmp_path):
    robot_root = tmp_path / "robot"
    robot_root.mkdir()
    tip = _init_commit(robot_root / "src" / "vendor" / "real")
    assert manifest.vendor_sources(robot_root) == [
        {"name": "real", "commit": tip, "patches": []}
    ]


@pytest.mark.parametrize(
    ("commit", "commit_valid", "image", "image_valid"),
    [
        ("a" * 40, True, "sha256:" + "b" * 64, True),
        ("a" * 40 + "\n", False, "sha256:" + "b" * 64, True),
        ("a" * 40, True, "sha256:" + "b" * 64 + "\n", False),
        ("a" * 39, False, "sha256:" + "b" * 64, True),
        ("g" * 40, False, "sha256:" + "b" * 64, True),
        ("a" * 40, True, "sha256:" + "b" * 63, False),
    ],
)
def test_manifest_ids_reject_trailing_newline(
    tmp_path, commit, commit_valid, image, image_valid
):
    assert bool(manifest.COMMIT_RE.match(commit)) is commit_valid
    assert bool(manifest.IMAGE_RE.match(image)) is image_valid
    if commit_valid and image_valid:
        return
    packages = tmp_path / "packages.txt"
    packages.write_text("pkg\n", encoding="utf-8")
    apt = tmp_path / "apt-packages.txt"
    apt.write_text("pkg\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable, str(MANIFEST_PATH),
            "--commit", commit,
            "--image", image,
            "--packages-file", str(packages),
            "--apt-packages", str(apt),
            "--robot-root", str(tmp_path),
            "--output", str(tmp_path / "beast-manifest.json"),
        ],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert result.returncode != 0
    assert not (tmp_path / "beast-manifest.json").exists()

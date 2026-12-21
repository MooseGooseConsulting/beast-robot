"""Edge cases for robot/ci/checks.py, exercised on synthetic trees."""

import importlib.util
import subprocess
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

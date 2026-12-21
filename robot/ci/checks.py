#!/usr/bin/env python3
"""Portable host checks over tracked files: everything that needs no ROS
install, robot, or builder hardware. Run via robot/ci/checks.sh (which
re-runs itself inside ``uv run --locked`` so PyYAML, pytest, shellcheck and
actionlint come from uv.lock). Each check reports every failure it finds,
then the process exits non-zero if anything failed.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

try:
    import yaml
except ImportError:  # pragma: no cover - exercised only outside the uv env
    yaml = None

SHELL_SUFFIXES = {".sh", ".bash"}
PYTHON_SUFFIXES = {".py"}
YAML_SUFFIXES = {".yaml", ".yml"}
JSON_SUFFIXES = {".json"}
XML_SUFFIXES = {".xml", ".urdf", ".xacro"}
BUILD_INPUTS = ("robot/apt-packages.txt", "robot/sources.repos")
TEST_DIRS = ("robot/ci/tests", "robot/deploy/tests")
# vcstool repository types whose version can pin an exact tag or commit.
VCSTOOL_TYPES = {"git", "hg", "svn", "bzr"}
UNPINNED_VERSIONS = {"", "HEAD", "head", "main", "master", "develop", "trunk"}
APT_NAME = re.compile(r"[a-z0-9][a-z0-9.+-]*\Z")
SHELL_SHEBANG = re.compile(r"^#!.*(?:^|[/\s])(?:ba)?sh(?:\s|$)")
SHELL_SHEBANG_BYTES = re.compile(rb"^#!.*(?:^|[/\s])(?:ba)?sh(?:\s|$)")
NUL_ERROR = "contains a NUL byte; not a text file"
UTF8_ERROR = "cannot read as UTF-8"

def discover_files(root):
    """Tracked files under root (``git ls-files``), relative to root, sorted."""
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=root, capture_output=True, text=True
    )
    if result.returncode:
        raise RuntimeError(
            f"git ls-files failed in {root}: {result.stderr.strip()}"
        )
    return [Path(name) for name in sorted(result.stdout.split("\0")) if name]


def is_shell_script(path, text):
    if path.suffix in SHELL_SUFFIXES:
        return True
    lines = text.splitlines()
    return bool(lines and SHELL_SHEBANG.match(lines[0]))

def is_shell_script_bytes(path, data):
    """Shell detection on raw bytes, for files that are not valid UTF-8."""
    if path.suffix in SHELL_SUFFIXES:
        return True
    lines = data.splitlines()
    return bool(lines and SHELL_SHEBANG_BYTES.match(lines[0]))


def read_text(path):
    return path.read_text(encoding="utf-8", errors="strict")


def check_python_syntax(rel, text):
    if "\0" in text:
        return [f"{rel}: Python syntax: {NUL_ERROR}"]
    try:
        compile(text, str(rel), "exec")
    except (SyntaxError, ValueError) as error:
        return [f"{rel}: Python syntax: {error}"]
    return []


def check_json(rel, text):
    if "\0" in text:
        return [f"{rel}: JSON: {NUL_ERROR}"]
    try:
        json.loads(text)
    except json.JSONDecodeError as error:
        return [f"{rel}: JSON: {error}"]
    return []


def load_yaml_documents(rel, text):
    """Return (documents, errors)."""
    if yaml is None:
        return [], [f"{rel}: PyYAML is not available; run through robot/ci/checks.sh"]
    if "\0" in text:
        return [], [f"{rel}: YAML: {NUL_ERROR}"]
    try:
        return list(yaml.safe_load_all(text)), []
    except (yaml.YAMLError, ValueError) as error:
        return [], [f"{rel}: YAML: {error}"]


def check_yaml(rel, text):
    _documents, errors = load_yaml_documents(rel, text)
    return errors


def check_xml(rel, text):
    """Parse only; URDF/Xacro shape is the robot model's own tests' business."""
    if "\0" in text:
        return [f"{rel}: XML: {NUL_ERROR}"]
    try:
        ElementTree.fromstring(text)
    except (ElementTree.ParseError, ValueError) as error:
        return [f"{rel}: XML: {error}"]
    return []


def check_repos(rel, text):
    """robot/sources.repos: vcstool format, every entry has a pinned version."""
    documents, errors = load_yaml_documents(rel, text)
    if errors:
        return errors
    if not documents or not isinstance(documents[0], dict):
        return [f"{rel}: not a mapping with a `repositories:` key"]
    repositories = documents[0].get("repositories")
    if not isinstance(repositories, dict) or not repositories:
        return [f"{rel}: `repositories:` is missing or empty"]
    errors = []
    for name, entry in repositories.items():
        if not isinstance(name, str) or not name or any(c.isspace() for c in name):
            errors.append(f"{rel}: invalid repository name {name!r}")
        if not isinstance(entry, dict):
            errors.append(f"{rel}: {name}: entry is not a mapping")
            continue
        repo_type = entry.get("type")
        if repo_type not in VCSTOOL_TYPES:
            errors.append(
                f"{rel}: {name}: type must be a vcstool type, got {repo_type!r}"
            )
        url = entry.get("url")
        if not isinstance(url, str) or not url:
            errors.append(f"{rel}: {name}: url must be a non-empty string")
        version = entry.get("version")
        if not isinstance(version, str) or version.strip() in UNPINNED_VERSIONS:
            errors.append(
                f"{rel}: {name}: version must pin a tag or commit, got {version!r}"
            )
    return errors


def check_apt_packages(rel, text):
    errors = []
    seen = set()
    for line in text.splitlines():
        name = line.split("#", 1)[0].strip()
        if not name:
            continue
        if not APT_NAME.match(name):
            errors.append(f"{rel}: invalid apt package name {name!r}")
        elif name in seen:
            errors.append(f"{rel}: duplicate apt package {name!r}")
        seen.add(name)
    return errors


def run_step(label, argv, cwd, errors):
    print(f"== {label}")
    if argv[0] != sys.executable and shutil.which(argv[0]) is None:
        errors.append(f"{label}: {argv[0]} not found on PATH")
        print(f"   {argv[0]} not found on PATH", file=sys.stderr)
        return
    result = subprocess.run(argv, cwd=cwd, check=False)
    if result.returncode != 0:
        errors.append(f"{label}: exited {result.returncode}")


def check_shell_scripts(root, files, errors):
    scripts = []
    for rel in files:
        try:
            data = (root / rel).read_bytes()
        except OSError:
            continue
        # Detect shell scripts from raw bytes first: a non-UTF-8 shell
        # script (or an extensionless one with a shell shebang) must fail
        # loudly here, not be silently skipped by the UTF-8 decode below.
        if not is_shell_script_bytes(rel, data):
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            errors.append(f"{rel}: {UTF8_ERROR}")
            continue
        if "\0" in text:
            errors.append(f"{rel}: {NUL_ERROR}")
            continue
        scripts.append(str(rel))
    if not scripts:
        print("== Shell scripts (shellcheck): none found")
        return
    print(f"== Shell scripts (shellcheck, warnings and errors): {len(scripts)} files")
    run_step(
        "shellcheck", ["shellcheck", "-S", "warning", *scripts], root, errors
    )


def check_actionlint(root, files, errors):
    workflows = [
        str(rel)
        for rel in files
        if rel.parts[:2] == (".github", "workflows") and rel.suffix in YAML_SUFFIXES
    ]
    if not workflows:
        print("== Workflows (actionlint): none found")
        return
    run_step("actionlint", ["actionlint", *workflows], root, errors)


def check_pytests(root, errors):
    test_dirs = [rel for rel in TEST_DIRS if (root / rel).is_dir()]
    if not test_dirs:
        message = f"pytest: no test directory found ({', '.join(TEST_DIRS)})"
        errors.append(message)
        print(message, file=sys.stderr)
        return
    run_step(
        "pytest (" + ", ".join(test_dirs) + ")",
        [sys.executable, "-m", "pytest", "-q", *test_dirs],
        root,
        errors,
    )


def check_files(root, files):
    """Content checks for files (relative to root). Returns failure messages."""
    errors = []
    content_checks = (
        (PYTHON_SUFFIXES, check_python_syntax),
        (JSON_SUFFIXES, check_json),
        (YAML_SUFFIXES, check_yaml),
        (XML_SUFFIXES, check_xml),
    )
    checked_suffixes = PYTHON_SUFFIXES | JSON_SUFFIXES | YAML_SUFFIXES | XML_SUFFIXES
    build_input_names = {Path(name).name for name in BUILD_INPUTS}
    for rel in files:
        path = root / rel
        try:
            data = path.read_bytes()
        except OSError as error:
            errors.append(f"{rel}: cannot read: {error}")
            continue
        is_text_checked = (
            rel.suffix in checked_suffixes
            or rel.name in build_input_names
            or is_shell_script_bytes(rel, data)
        )
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            # Binary assets (meshes, images) are not source checks' business;
            # a checked text format (or shell script) that is not UTF-8 is
            # a real failure.
            if is_text_checked:
                errors.append(f"{rel}: {UTF8_ERROR}")
            continue
        if "\0" in text:
            # NUL is valid UTF-8 but never appears in a text source file;
            # the format parsers below would crash or misreport on it.
            if is_text_checked:
                errors.append(f"{rel}: {NUL_ERROR}")
            continue

        for suffixes, check in content_checks:
            if rel.suffix in suffixes:
                errors.extend(check(rel, text))
                break

        if rel.name == "sources.repos":
            errors.extend(check_repos(rel, text))
        if rel.name == "apt-packages.txt":
            errors.extend(check_apt_packages(rel, text))

    for required in BUILD_INPUTS:
        if not (root / required).is_file():
            errors.append(f"{required}: missing build input")
    return errors


def run_checks(root):
    """All checks under root. Returns a list of failure messages."""
    try:
        files = discover_files(root)
    except (OSError, RuntimeError) as error:
        return [str(error)]
    errors = check_files(root, files)
    check_shell_scripts(root, files, errors)
    check_actionlint(root, files, errors)
    check_pytests(root, errors)
    # check_files and check_shell_scripts both report a non-UTF-8 or
    # NUL-bearing shell script; report each distinct failure once.
    return list(dict.fromkeys(errors))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[2],
        help="repository root (default: two levels above this file)",
    )
    args = parser.parse_args(argv)

    errors = run_checks(args.root)
    for error in errors:
        print(error, file=sys.stderr)
    if errors:
        print(f"checks failed: {len(errors)} problem(s)", file=sys.stderr)
        return 1
    print("checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())

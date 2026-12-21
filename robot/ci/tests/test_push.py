"""Pushed-commit behaviour of robot/ci/pre-push.sh.

Each test builds an isolated local repository whose robot/ci/checks.sh is
a stub, then makes a real `git push` to a local bare remote with the real
pre-push.sh installed as the hook. The stub records the HEAD and the
directory it ran in, and fails if a checked file contains BAD, so these
tests prove which commit was checked (not the dirty working tree, not the
current branch) without ever running the real checks -- no recursion into
the pytest run that executes this file.
"""

import os
import stat
import subprocess
from pathlib import Path

REAL_PRE_PUSH = Path(__file__).resolve().parents[1] / "pre-push.sh"

STUB_CHECKS = """#!/usr/bin/env bash
set -euo pipefail
printf '%s %s\\n' "$(git rev-parse HEAD)" "$PWD" >> "$PUSH_TEST_RECORD"
for f in checked.txt gone.txt; do
    if [ -f "$f" ] && grep -q BAD "$f"; then
        echo "stub checks: BAD found in $f" >&2
        exit 1
    fi
done
"""


def _env(record):
    # Even git init inherits the pushing repository unless isolated.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if record is None:
        return env
    env["PUSH_TEST_RECORD"] = str(record)
    return env


def _run(args, cwd, record=None, check=True):
    result = subprocess.run(
        [str(a) for a in args],
        cwd=str(cwd),
        env=_env(record),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise AssertionError(
            f"{args} failed ({result.returncode}):\n{result.stdout}\n{result.stderr}"
        )
    return result


def _git(repo, *args, record=None, check=True):
    return _run(["git", *args], cwd=repo, record=record, check=check)


def _chmod_executable(path):
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def _commit(repo, message):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD").stdout.strip()


def _make_repo(tmp_path, include_checks=True):
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "push-test@example.invalid")
    _git(repo, "config", "user.name", "Push Test")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "config", "core.hooksPath", str(repo / ".git" / "hooks"))

    ci_dir = repo / "robot" / "ci"
    ci_dir.mkdir(parents=True)
    pre_push_bytes = REAL_PRE_PUSH.read_bytes()
    pre_push = ci_dir / "pre-push.sh"
    pre_push.write_bytes(pre_push_bytes)
    _chmod_executable(pre_push)
    if include_checks:
        checks = ci_dir / "checks.sh"
        checks.write_bytes(STUB_CHECKS.encode("utf-8"))
        _chmod_executable(checks)

    (repo / "checked.txt").write_text("BAD\n", encoding="utf-8")
    (repo / "gone.txt").write_text("BAD\n", encoding="utf-8")

    installed = repo / ".git" / "hooks" / "pre-push"
    installed.parent.mkdir(exist_ok=True)
    installed.write_bytes(pre_push_bytes)
    _chmod_executable(installed)

    bare = tmp_path / "remote.git"
    _run(["git", "init", "-q", "--bare", bare], cwd=tmp_path)
    record = tmp_path / "recorded-checks.txt"
    return repo, bare, record


def _push(repo, bare, record, *refspecs):
    return _git(repo, "push", "-q", bare, *refspecs, record=record, check=False)


def _recorded(record):
    lines = [
        line.split(None, 1)
        for line in record.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [(sha, where) for sha, where in lines]


def _assert_cleaned_up(repo, bare, expected_ref_sha=None):
    worktrees = _git(repo, "worktree", "list", "--porcelain").stdout.splitlines()
    assert sum(line.startswith("worktree ") for line in worktrees) == 1
    if expected_ref_sha is not None:
        remote_sha = _git(bare, "rev-parse", "main").stdout.strip()
        assert remote_sha == expected_ref_sha


def test_push_checks_pushed_commit_not_dirty_tree(tmp_path):
    # Commit B fixes checked.txt and deletes gone.txt. The dirty working
    # tree reintroduces BAD in both; the push must still succeed because
    # the pushed commit (B), not the working tree, is checked, and the
    # deleted file is absent from B's tree.
    repo, bare, record = _make_repo(tmp_path)
    _commit(repo, "bad")
    (repo / "checked.txt").write_text("GOOD\n", encoding="utf-8")
    (repo / "gone.txt").unlink()
    good = _commit(repo, "fix and delete")

    (repo / "checked.txt").write_text("BAD\n", encoding="utf-8")
    (repo / "gone.txt").write_text("BAD\n", encoding="utf-8")

    result = _push(repo, bare, record, "main")
    assert result.returncode == 0, result.stderr

    [(sha, checked_dir)] = _recorded(record)
    assert sha == good
    assert not Path(checked_dir).exists()
    _assert_cleaned_up(repo, bare, expected_ref_sha=good)


def test_push_rejects_bad_commit_despite_clean_working_tree(tmp_path):
    # The only commit is BAD, but the working tree is dirtied to GOOD.
    # The push must fail: the committed tree is what gets checked, and
    # the temporary worktree is removed even on this failure path.
    repo, bare, record = _make_repo(tmp_path)
    bad = _commit(repo, "bad")
    (repo / "checked.txt").write_text("GOOD\n", encoding="utf-8")
    (repo / "gone.txt").unlink()

    result = _push(repo, bare, record, "main")
    assert result.returncode != 0

    [(sha, checked_dir)] = _recorded(record)
    assert sha == bad
    assert not Path(checked_dir).exists()
    _assert_cleaned_up(repo, bare)
    assert _git(bare, "rev-parse", "--verify", "-q", "refs/heads/main", check=False) \
        .returncode != 0


def test_push_other_branch_and_branch_deletion(tmp_path):
    # HEAD is main (DIRTY here), but the pushed ref is feature. The
    # feature tip must be checked, not main's HEAD. Deleting the remote
    # branch afterwards pushes a zero local sha and runs no checks.
    repo, bare, record = _make_repo(tmp_path)
    _commit(repo, "bad on main history")
    _git(repo, "checkout", "-q", "-b", "feature")
    (repo / "checked.txt").write_text("GOOD\n", encoding="utf-8")
    (repo / "gone.txt").unlink()
    feature_tip = _commit(repo, "good on feature")
    _git(repo, "checkout", "-q", "main")
    (repo / "checked.txt").write_text("DIRTY\n", encoding="utf-8")
    assert "checked.txt" in _git(repo, "status", "--porcelain").stdout

    result = _push(repo, bare, record, "feature")
    assert result.returncode == 0, result.stderr
    [(sha, checked_dir)] = _recorded(record)
    assert sha == feature_tip
    assert not Path(checked_dir).exists()

    result = _push(repo, bare, record, ":feature")
    assert result.returncode == 0, result.stderr
    assert _recorded(record) == [(feature_tip, checked_dir)]
    _assert_cleaned_up(repo, bare)


def test_push_multiple_refs_not_head(tmp_path):
    # One push carries two refs while HEAD is a third branch (wip) and
    # the tree is dirty. Both distinct pushed tips must be checked —
    # not just the first ref line, and not HEAD.
    repo, bare, record = _make_repo(tmp_path)
    _commit(repo, "bad")
    (repo / "checked.txt").write_text("GOOD\n", encoding="utf-8")
    (repo / "gone.txt").unlink()
    main_tip = _commit(repo, "good on main")

    _git(repo, "checkout", "-q", "-b", "feature")
    (repo / "other.txt").write_text("GOOD\n", encoding="utf-8")
    feature_tip = _commit(repo, "good on feature")

    _git(repo, "checkout", "-q", "-b", "wip", main_tip)
    (repo / "wip.txt").write_text("GOOD\n", encoding="utf-8")
    wip_tip = _commit(repo, "good on wip, not pushed")
    (repo / "checked.txt").write_text("BAD\n", encoding="utf-8")

    result = _push(repo, bare, record, "main", "feature")
    assert result.returncode == 0, result.stderr

    recorded = _recorded(record)
    assert {sha for sha, _where in recorded} == {main_tip, feature_tip}
    assert wip_tip not in {sha for sha, _where in recorded}
    for _sha, checked_dir in recorded:
        assert not Path(checked_dir).exists()
    assert _git(bare, "rev-parse", "main").stdout.strip() == main_tip
    assert _git(bare, "rev-parse", "feature").stdout.strip() == feature_tip
    _assert_cleaned_up(repo, bare, expected_ref_sha=main_tip)

def test_push_pre_tools_commit_from_enabled_checkout_is_noop(tmp_path):
    # The pushed commit predates the build tools (no robot/ci/checks.sh
    # in its tree, and its checked.txt is BAD), but the current checkout
    # is enabled: an untracked robot/ci/checks.sh stub is present in the
    # dirty tree. Only the pushed tree decides, so the push is a no-op --
    # succeeds, runs no checks -- instead of trying (and failing) to run
    # a checks.sh that does not exist in the pushed tree.
    repo, bare, record = _make_repo(tmp_path, include_checks=False)
    pre_tools_tip = _commit(repo, "pre-tools, BAD content")

    enabled = repo / "robot" / "ci" / "checks.sh"
    enabled.write_bytes(STUB_CHECKS.encode("utf-8"))
    _chmod_executable(enabled)
    (repo / "checked.txt").write_text("BAD\n", encoding="utf-8")

    result = _push(repo, bare, record, "main")
    assert result.returncode == 0, result.stderr
    assert not record.exists()
    _assert_cleaned_up(repo, bare, expected_ref_sha=pre_tools_tip)


def test_push_deletion_only_dirty_bad_head_is_noop(tmp_path):
    # Deletion-only push (all-zero local sha) with a BAD, dirty HEAD:
    # the deletion guard must keep this a no-op rather than falling back
    # to checking HEAD, which would fail the push.
    repo, bare, record = _make_repo(tmp_path)
    (repo / "checked.txt").write_text("GOOD\n", encoding="utf-8")
    (repo / "gone.txt").unlink()
    _commit(repo, "good")
    # Seed the remote branch without running the hook.
    seeded = _git(repo, "push", "-q", "--no-verify", bare, "main:feature", check=False)
    assert seeded.returncode == 0, seeded.stderr

    (repo / "checked.txt").write_text("BAD\n", encoding="utf-8")
    result = _push(repo, bare, record, ":feature")
    assert result.returncode == 0, result.stderr
    assert not record.exists()
    assert _git(bare, "rev-parse", "--verify", "-q", "refs/heads/feature", check=False) \
        .returncode != 0
    _assert_cleaned_up(repo, bare)

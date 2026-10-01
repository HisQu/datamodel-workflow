"""Dependency authentication follows the lock, not a second repository inventory."""

import pytest

from scripts.test_dependencies import ROOT, github_repositories


def test_dependency_scope_is_deduplicated_and_excludes_index_packages_and_comments():
    requirements = """
requests==2.32.0
one @ git+https://github.com/HisQu/one.git@1234
one-extra @ git+https://github.com/hisqu/one.git@1234
two @ git+https://github.com/HisQu/two@4567
# old @ git+https://github.com/other/retired.git@8901
"""
    assert github_repositories(requirements, "HisQu") == ["one", "two"]


def test_dependency_scope_rejects_a_different_installation_owner():
    with pytest.raises(ValueError):
        github_repositories("one @ git+https://github.com/other/one.git@1234", "HisQu")
    assert github_repositories(
        "one @ git+https://github.com/HisQu/one.git@1234", "HisQu"
    ) == ["one"]


def test_dependency_scope_fails_closed_instead_of_granting_whole_installation():
    with pytest.raises(ValueError):
        github_repositories("requests==2.32.0", "HisQu")
    assert github_repositories(
        "requests==2.32.0\none @ git+https://github.com/HisQu/one.git@1234", "HisQu"
    ) == ["one"]


def test_current_lock_can_be_scoped_to_project_installation():
    repositories = github_repositories(
        (ROOT / "tests" / "requirements.txt").read_text(encoding="utf-8"), "HisQu"
    )
    assert repositories
    assert all("/" not in name and not name.endswith(".git") for name in repositories)

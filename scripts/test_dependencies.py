"""Select the HTTP/unit test environment from the project's dependency declarations.

Generation integrations keep the full application environment. The offline tier
never invokes OPA or NER, so their model/embedding stacks need not be installed.
Regenerate tests/requirements.txt with the command printed in that file's header.
"""

from __future__ import annotations

import argparse
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GENERATION_ONLY = frozenset({"opa", "ner", "uv"})


def test_requirements(project: dict[str, object]) -> list[str]:
    runtime = project["project"]
    groups = project["dependency-groups"]
    assert isinstance(runtime, dict) and isinstance(groups, dict)
    requirements: list[str] = runtime["dependencies"] + groups["test"]
    return [
        requirement
        for requirement in requirements
        if re.split(r"[\s\[<>=!~;@]", requirement, maxsplit=1)[0].lower()
        not in GENERATION_ONLY
    ]


def github_repositories(requirements: str, owner: str) -> list[str]:
    """Scope CI authentication to the GitHub repositories in the actual lock."""
    repositories = set()
    for line in requirements.splitlines():
        if line.lstrip().startswith("#"):
            continue
        for account, repository in re.findall(
            r"git\+https://github\.com/([\w.-]+)/([\w.-]+)@", line
        ):
            if account.casefold() != owner.casefold():
                raise ValueError("Dependency repository is outside the configured GitHub App owner.")
            repositories.add(repository.removesuffix(".git"))
    if not repositories:
        raise ValueError("No GitHub dependencies found in tests/requirements.txt.")
    return sorted(repositories, key=str.casefold)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--output", type=Path)
    output.add_argument("--github-owner", help="Emit CI repository scope from the test lock.")
    args = parser.parse_args()
    if args.github_owner:
        requirements = (ROOT / "tests" / "requirements.txt").read_text(encoding="utf-8")
        print("repositories=" + ",".join(github_repositories(requirements, args.github_owner)))
        return
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    requirements = "\n".join(test_requirements(project)) + "\n"
    if args.output is None:
        print(requirements, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(requirements, encoding="utf-8")


if __name__ == "__main__":
    main()

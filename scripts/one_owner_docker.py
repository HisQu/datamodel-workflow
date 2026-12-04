"""Docker commands as the one-owner check (`scripts/check_one_owner.py`) reads them: the
`docker-labels` rule's sites.

`docker-labels`: only `scripts/docker_labels.py` decides a Docker resource's labels, the creator's
`dmw.owner` or, inside a gate run, the run's (batch 19, F61). A site is a command that creates a
container, a volume or a network:

- `docker run`, `docker create`, `docker container run|create`, `docker volume create` or `docker
  network create`, in a Python function that never calls `label_arguments`, or in a shell line
  with no label array or `--label`, or in a shell file that never reads DMW_TEST_DOCKER_LABELS;
- `docker compose up|run|create` anywhere: Compose takes its labels from its files, so each is
  listed with the reason its labels are right.

In Python a command is a list or a tuple whose words start with `docker` (the string, a name such
as `docker` or `self._docker`, or `tool("docker")`) or `*compose`, or a call to a function named
`*docker` or `*compose`. A list compared with `==` is a pattern, not a command. Standard library
only.
"""

from __future__ import annotations

import ast
import re
from typing import TYPE_CHECKING, Final, override

from docker_labels import ENVIRONMENT_VARIABLE

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator
    from pathlib import Path

_CREATING: Final = (
    ("run",),
    ("create",),
    ("container", "run"),
    ("container", "create"),
    ("volume", "create"),
    ("network", "create"),
)
_COMPOSE_CREATING: Final = frozenset({"up", "run", "create"})
# Compose's subcommands; the first word after `compose` that is one of them is the command.
_COMPOSE_SUBCOMMANDS: Final = _COMPOSE_CREATING | frozenset(
    {"attach", "build", "config", "cp", "down", "events", "exec", "images", "kill", "logs", "ls",
     "pause", "port", "ps", "pull", "push", "restart", "rm", "scale", "start", "stop", "top",
     "unpause", "version", "wait", "watch"}
)  # fmt: skip
_DOCKER: Final = "docker"
_COMPOSE: Final = "*compose"
_SHELL_CREATING: Final = re.compile(
    r"\bdocker\s+(?:(?:container\s+)?(?:run|create)|(?:volume|network)\s+create)\b"
)
_SHELL_COMPOSE: Final = re.compile(r"\bdocker[\s-]compose\b")
_SHELL_LABELS: Final = re.compile(r"--label\b|\$\{?\w*label")


def docker_label_sites(path: Path) -> Iterator[int]:
    if path.suffix == ".py":
        yield from _python_sites(path)
    elif path.suffix == ".sh":
        yield from _shell_sites(path)


def _python_sites(path: Path) -> Iterator[int]:
    text = path.read_text(encoding="utf-8")
    if _DOCKER not in text and "compose" not in text:
        return
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return  # No command in a file Python can't read; the server's lint owns its syntax.
    commands = _Commands()
    commands.visit(tree)
    yield from sorted(set(commands.sites))


class _Commands(ast.NodeVisitor):
    """The creating commands of a module, each with whether its function labels it."""

    def __init__(self) -> None:
        self.sites: list[int] = []
        self._labelled = [False]
        self._compared: set[int] = set()

    def _scope(self, node: ast.AST) -> None:
        self._labelled.append(any(_labels_call(call) for call in ast.walk(node)))
        self.generic_visit(node)
        self._labelled.pop()

    visit_FunctionDef = visit_AsyncFunctionDef = _scope  # noqa: N815 - ast.NodeVisitor's names

    @override
    def visit_Compare(self, node: ast.Compare) -> None:
        self._compared.update(id(operand) for operand in (node.left, *node.comparators))
        self.generic_visit(node)

    def _display(self, node: ast.List | ast.Tuple) -> None:
        if id(node) not in self._compared:
            self._command(node, [_word(element) for element in node.elts])
        self.generic_visit(node)

    visit_List = visit_Tuple = _display  # noqa: N815 - ast.NodeVisitor's names

    @override
    def visit_Call(self, node: ast.Call) -> None:
        name = _identifier(node.func).lower()
        if name.endswith((_DOCKER, "compose")):
            # `_docker("run", ...)`, or a list argument: `compose(installation, ["up", ...])`.
            lists = [
                argument for argument in node.args if isinstance(argument, ast.List | ast.Tuple)
            ]
            arguments = lists[0].elts if lists else node.args
            head = _DOCKER if name.endswith(_DOCKER) else _COMPOSE
            self._command(node, [head, *(_word(argument) for argument in arguments)])
        self.generic_visit(node)

    def _command(self, node: ast.expr, words: list[str | None]) -> None:
        for index, word in enumerate(words):
            rest = words[index + 1 :]
            if word == _DOCKER and any(tuple(rest[: len(verb)]) == verb for verb in _CREATING):
                if not self._labelled[-1]:
                    self.sites.append(node.lineno)
                return
            if (word == _DOCKER and rest[:1] == ["compose"] and _compose_creates(rest[1:])) or (
                word == _COMPOSE and _compose_creates(rest)
            ):
                self.sites.append(node.lineno)
                return


def _compose_creates(words: Iterable[str | None]) -> bool:
    command = next((word for word in words if word in _COMPOSE_SUBCOMMANDS), None)
    return command in _COMPOSE_CREATING


def _identifier(node: ast.expr) -> str:
    match node:
        case ast.Name(id=name) | ast.Attribute(attr=name):
            return name
    return ""


def _labels_call(node: ast.AST) -> bool:
    return isinstance(node, ast.Call) and _identifier(node.func) == "label_arguments"


def _word(node: ast.expr) -> str | None:
    """A command word: a string's text, `docker` for the Docker CLI, `*compose` for a spliced
    Compose command line; None for anything else."""
    match node:
        case ast.Constant(value=str(text)):
            return text
        case ast.Name() | ast.Attribute() if _identifier(node).lower().endswith(_DOCKER):
            return _DOCKER
        case ast.Call(func=func, args=[ast.Constant(value="docker")]) if _identifier(func) in {
            "tool",
            "which",
        }:
            return _DOCKER
        case ast.Starred(value=value) if _identifier(value).lower().endswith("compose"):
            return _COMPOSE
    return None


def docker_command_sites(path: Path) -> Iterator[int]:
    """`docker-command`: a call that starts a process (subprocess's, the gate's `run` and
    `capture`, a `ProcessTree`), by name whatever it is called on, with a Docker command: a list
    whose first word is Docker's (as above), or a name its function, or the module, binds to
    one."""
    text = path.read_text(encoding="utf-8") if path.suffix == ".py" else ""
    if _DOCKER not in text and "compose" not in text:
        return
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return
    sites: set[int] = set()
    _scan(tree, {}, sites)
    yield from sorted(sites)


_LAUNCHERS: Final = frozenset(
    {"run", "Popen", "call", "check_call", "check_output", "capture", "ProcessTree"}
)


def _scan(scope: ast.AST, outer: dict[str, ast.expr], sites: set[int]) -> None:
    """The scope's Docker launches; a name resolves in its own function first, then outside."""
    nodes = list(_own_nodes(scope))
    bound = outer | {
        target.id: node.value
        for node in nodes
        if isinstance(node, ast.Assign)
        for target in node.targets
        if isinstance(target, ast.Name)
    }
    for node in nodes:
        match node:
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                _scan(node, bound, sites)
            case ast.Call(func=func, args=[command, *_]) if _identifier(
                func
            ) in _LAUNCHERS and _runs_docker(command, bound):
                sites.add(node.lineno)


def _own_nodes(scope: ast.AST) -> Iterator[ast.AST]:
    """The scope's nodes, a nested function itself but not its body."""
    for child in ast.iter_child_nodes(scope):
        yield child
        if not isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef):
            yield from _own_nodes(child)


def _runs_docker(command: ast.expr, bound: dict[str, ast.expr], depth: int = 3) -> bool:
    """The command's first word is Docker's, through a name, a splice (`[*name, ...]`) or a
    call of a `*compose` function; `depth` ends a cycle of names."""
    match command:
        case ast.Name(id=name) if depth and name in bound:
            return _runs_docker(bound[name], bound, depth - 1)
        case ast.List(elts=[first, *_]) | ast.Tuple(elts=[first, *_]):
            return _runs_docker(first, bound, depth)
        case ast.Starred(value=ast.Call(func=func)):
            return _identifier(func).lower().endswith("compose")
        case ast.Starred(value=ast.Name() as name) if _word(command) != _COMPOSE:
            return _runs_docker(name, bound, depth)
    return _word(command) in {_DOCKER, _COMPOSE}


def _shell_sites(path: Path) -> Iterator[int]:
    text = path.read_text(encoding="utf-8")
    reads_labels = ENVIRONMENT_VARIABLE in text
    start, command = 0, ""
    for number, line in enumerate(text.splitlines(), 1):
        if not command:
            start = number
        if line.lstrip().startswith("#"):
            continue
        command += line.rstrip("\\") + " "
        if line.endswith("\\"):
            continue
        compose = _SHELL_COMPOSE.search(command)
        composed = compose is not None and _compose_creates(command[compose.end() :].split())
        labelled = reads_labels and _SHELL_LABELS.search(command) is not None
        if composed or (_SHELL_CREATING.search(command) and not labelled):
            yield start
        command = ""

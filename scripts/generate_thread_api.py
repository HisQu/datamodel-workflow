"""Generate concrete thread HTTP contracts without starting the application."""

from __future__ import annotations

import argparse
import ast
import json
import os
import re
import shutil
import subprocess
import sys

from collections.abc import Mapping
from pathlib import Path, PurePath
from tempfile import TemporaryDirectory
from typing import Never, cast
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "frontend/src/threads/api.generated.ts"
# Match the existing isolated npm compiler execution, without changing CRA peers.
GENERATOR = "openapi-typescript@7.13.0"
COMPILER = "typescript@5.9.3"
METHODS = frozenset(
    {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "WEBSOCKET"}
)


def isolated_environment(environ: Mapping[str, str]) -> dict[str, str]:
    """Keep Windows OS paths during imports, without application credentials."""
    return {
        **{
            key: value
            for key, value in environ.items()
            if key.upper() in {"SYSTEMDRIVE", "SYSTEMROOT", "WINDIR"}
        },
        "PYTHON_DOTENV_DISABLED": "1",
    }


def owner_source(source: PurePath | None, root: PurePath, module: str) -> str:
    """Keep repository paths relative; identify external owners without home paths."""
    if (
        source is not None
        and ".." not in source.parts
        and "site-packages" not in {part.casefold() for part in source.parts}
    ):
        try:
            return source.relative_to(root).as_posix()
        except ValueError:
            pass
    return f"<external:{module}>"


def mounted_endpoints() -> list[dict[str, object]]:
    """Inspect the actual application mounts in an isolated, unstarted process."""
    code = """
import inspect, json, os, sys
from pathlib import Path
from unittest.mock import patch
from scripts.generate_thread_api import isolated_environment, owner_source
sys.path.insert(0, sys.argv[1] + '/src')
def deny_io(event, args):
    if event == 'socket.connect':
        raise AssertionError('Inventory attempted network access')
    if event == 'open' and str(args[0]).lower().endswith(('.env', 'env.shared')):
        raise AssertionError('Inventory attempted private configuration loading')
sys.addaudithook(deny_io)
with patch.dict(os.environ, isolated_environment(os.environ), clear=True):
    from datamodel_workflow.runtime.settings.application import ApplicationSettings
    with patch('datamodel_workflow.runtime.settings.bootstrap.load_application_runtime', return_value=ApplicationSettings()):
        from datamodel_workflow.app import app
    from fastapi.routing import APIRoute, APIWebSocketRoute, iter_route_contexts
    rows = []
    for context in iter_route_contexts(app.routes):
        route = context.original_route
        infrastructure = not isinstance(route, (APIRoute, APIWebSocketRoute))
        owner = context.endpoint or getattr(route, 'endpoint', None)
        if owner is None:
            reference = {'file': '<framework>', 'line': None, 'function': type(route).__name__}
        else:
            source = inspect.getsourcefile(owner)
            reference = {'file': owner_source(Path(source).resolve() if source else None, Path(sys.argv[1]).resolve(), owner.__module__), 'line': inspect.getsourcelines(owner)[1], 'function': owner.__qualname__}
        for method in context.methods or ('WEBSOCKET',):
            rows.append({'method': method, 'path': context.path or getattr(route, 'path', ''), 'owner': reference, 'disposition': 'infrastructure' if infrastructure else 'retained'})
    print(json.dumps(sorted(rows, key=lambda row: (row['path'], row['method']))))
"""
    result = subprocess.run(
        [sys.executable, "-c", code, str(ROOT)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env=isolated_environment(os.environ),
    )
    if result.returncode:
        raise RuntimeError(
            f"Mounted-route inventory child failed (exit {result.returncode}):\n"
            f"{result.stderr.strip()}"
        )
    return cast(list[dict[str, object]], json.loads(result.stdout))


def _path(value: str) -> str:
    return re.sub(r"\{[^{}]*\}", "{}", value.split("?", 1)[0])


def _reference(file: Path, root: Path, line: int, function: str) -> dict[str, object]:
    return {
        "file": file.relative_to(root).as_posix(),
        "line": line,
        "function": function,
    }


def _route_score(endpoint: dict[str, object], ref: dict[str, object]) -> int:
    if ref["method"] not in {endpoint["method"], "UNKNOWN"}:
        return -1
    path = _path(str(endpoint["path"]))
    pattern = re.escape(path).replace(r"\{\}", "[^/]+")
    if re.fullmatch(pattern, str(ref["path"])) is None:
        return -1
    # Concrete paths such as /capabilities belong to their fixed route, rather
    # than the adjacent /{thread_id} route. Dynamic helper paths stay uncertain.
    return len(path.replace("{}", ""))


def _python_url(
    node: ast.AST, symbols: dict[str, ast.AST], depth: int = 0
) -> str | None:
    if depth > 8:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(
            str(part.value)
            if isinstance(part, ast.Constant)
            else (_python_url(part.value, symbols, depth + 1) or "{}")
            if isinstance(part, ast.FormattedValue)
            else "{}"
            for part in node.values
        )
    if isinstance(node, ast.Name) and node.id in symbols:
        return _python_url(symbols[node.id], symbols, depth + 1)
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in symbols
    ):
        return _python_url(symbols[node.func.id], symbols, depth + 1)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _python_url(node.left, symbols, depth + 1)
        right = _python_url(node.right, symbols, depth + 1)
        if right is not None:
            return (left or "") + right
        return left + "{}" if left is not None else None
    return None


def _scope_nodes(scope: ast.AST) -> list[ast.AST]:
    nodes = []
    for child in ast.iter_child_nodes(scope):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        nodes.append(child)
        nodes.extend(_scope_nodes(child))
    return nodes


def _python_request(
    node: ast.Call, symbols: dict[str, ast.AST], sockets: set[str]
) -> tuple[str, str] | None:
    called = (
        node.func.attr
        if isinstance(node.func, ast.Attribute)
        else node.func.id
        if isinstance(node.func, ast.Name)
        else ""
    )
    values = [_python_url(arg, symbols) for arg in node.args]
    values.extend(
        _python_url(arg.value, symbols)
        for arg in node.keywords
        if arg.arg in {"url", "path", "method"}
    )
    url = next(
        (value for value in values if value and value.startswith(("/api/", "/auth/"))),
        None,
    )
    if url is None:
        return None
    method = "WEBSOCKET" if called in sockets else called.upper()
    if method not in METHODS:
        method = (
            next((value for value in values if value in METHODS), "UNKNOWN")
            if called in {"request", "call"}
            else "UNKNOWN"
        )
    return method, _path(url)


def _python_references(file: Path, root: Path, kind: str) -> list[dict[str, object]]:
    tree = ast.parse(file.read_text(encoding="utf-8"))
    functions = [
        node
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    helpers: dict[str, ast.AST] = {}
    for helper_scope in functions:
        returned = [
            node.value
            for node in _scope_nodes(helper_scope)
            if isinstance(node, ast.Return) and node.value is not None
        ]
        if len(returned) == 1:
            helpers[helper_scope.name] = returned[0]
    decorators = {
        id(decorator) for scope in functions for decorator in scope.decorator_list
    }
    sockets = {"connect", "websocket_connect"}
    sockets.update(
        node.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ClassDef)
        and any(
            isinstance(base, ast.Name) and base.id in sockets for base in node.bases
        )
    )
    evidence = []
    for scope in [tree, *functions]:
        # Nested functions get their own scope; module-level constants remain available.
        nodes = _scope_nodes(scope)
        symbols: dict[str, ast.AST] = {**helpers}
        for node in (*tree.body, *getattr(scope, "body", ())):
            if (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                symbols[node.targets[0].id] = node.value
        function = getattr(scope, "name", "<module>")
        for node in nodes:
            if not isinstance(node, ast.Call) or id(node) in decorators:
                continue
            request = _python_request(node, symbols, sockets)
            if request is None:
                continue
            method, url = request
            evidence.append(
                {
                    **_reference(file, root, node.lineno, function),
                    "kind": kind,
                    "method": method,
                    "path": _path(url),
                }
            )
        if kind == "request_test":
            for node in nodes:
                if not isinstance(node, ast.Subscript) or not isinstance(
                    node.slice, ast.Constant
                ):
                    continue
                schema_url = _python_url(node.slice, symbols)
                if schema_url and schema_url.startswith(("/api/", "/auth/")):
                    evidence.append(
                        {
                            **_reference(file, root, node.lineno, function),
                            "kind": "schema_reference",
                            "method": "UNKNOWN",
                            "path": _path(schema_url),
                        }
                    )
    return evidence


def _frontend_references(file: Path, root: Path) -> list[dict[str, object]]:
    source = file.read_text(encoding="utf-8")
    bases = dict(
        re.findall(
            r"\b(?:const|let)\s+(\w+)\s*=\s*['\"](/(?:api|auth)/[^'\"]+)['\"]", source
        )
    )
    evidence = []
    for literal in re.finditer(
        r"//[^\n]*|/\*[\s\S]*?\*/|`(?:\\.|[^`])*`|'(?:\\.|[^'])*'|\"(?:\\.|[^\"])*\"",
        source,
    ):
        if literal.group().startswith(("//", "/*")):
            continue
        url = literal.group()[1:-1]
        if url.startswith("."):
            continue
        for name, value in bases.items():
            url = url.replace("${" + name + "}", value)
        # Deployment-origin prefixes do not form part of the route path.
        start = re.search(r"/(?:api|auth)/", url)
        if start is None:
            continue
        url = url[start.start() :].split("?", 1)[0]
        url = re.sub(r"\$\{[^{}]*\}", "{}", url)
        prefix = source[: literal.start()]
        called = _frontend_call(prefix)
        method = called.upper() if called else "UNKNOWN"
        if called in {"fetch", "fetchJSON"}:
            block = re.match(r"\s*\)*\s*,\s*\{([^}]+)\}", source[literal.end() :])
            options = (
                re.search(r"method:\s*['\"](\w+)['\"]", block.group(1))
                if block
                else None
            )
            method = options.group(1).upper() if options else "GET"
        assigned = re.search(r"\b(?:const|let)\s+(\w+)\s*=\s*$", prefix)
        if assigned and "${" + assigned.group(1) + "}" in source:
            continue
        evidence.append(
            {
                **_reference(
                    file,
                    root,
                    source.count("\n", 0, literal.start()) + 1,
                    _frontend_function(source[: literal.start()]),
                ),
                "kind": "frontend",
                "function_resolution": "nearest named declaration; lexical scope unverified",
                "method": method,
                "path": _path(url),
            }
        )
    return evidence


def _frontend_call(prefix: str) -> str | None:
    """Read the immediate call, balancing TypeScript generic type arguments."""
    value = prefix.rstrip()
    if not value.endswith("("):
        return None
    value = value[:-1].rstrip()
    if value.endswith("apiUrl"):
        value = value[:-6].rstrip()
        if not value.endswith("("):
            return None
        value = value[:-1].rstrip()
    if value.endswith(">"):
        depth = 0
        for index in range(len(value) - 1, -1, -1):
            depth += (value[index] == ">") - (value[index] == "<")
            if depth == 0:
                value = value[:index].rstrip()
                break
    called = re.search(r"\b(get|post|put|patch|delete|fetch|fetchJSON)$", value)
    return called.group(1) if called else None


def _frontend_function(prefix: str) -> str:
    """Locate a nearby named function/member; unresolved scopes stay explicit."""
    declarations = list(
        re.finditer(
            r"\bfunction\s+(\w+)\s*\(|\b(?:const|let)\s+(\w+)\s*=\s*(?:async\s*)?\([^;]*?=>|^\s*(\w+)\s*:\s*\([^\n]*?=>",
            prefix,
            re.MULTILINE,
        )
    )
    return (
        next(group for group in declarations[-1].groups() if group)
        if declarations
        else "<unresolved frontend scope>"
    )


def route_inventory(
    root: Path = ROOT, *, endpoints: list[dict[str, object]] | None = None
) -> dict[str, object]:
    """Report located request references and explicit gaps, never certify coverage."""
    references = []
    for directory, kind in (
        ("scripts", "tool"),
        ("connect/src", "connect"),
        ("tests", "request_test"),
        ("connect/tests", "request_test"),
    ):
        for file in sorted((root / directory).rglob("*.py")):
            references.extend(_python_references(file, root, kind))
    for file in sorted((root / "frontend/src").rglob("*")):
        if (
            file.suffix not in {".ts", ".tsx"}
            or ".generated." in file.name
            or ".test." in file.name
        ):
            continue
        references.extend(_frontend_references(file, root))
    mounted = endpoints if endpoints is not None else mounted_endpoints()
    scores = [
        [_route_score(endpoint, ref) for ref in references] for endpoint in mounted
    ]
    best = [max(column, default=-1) for column in zip(*scores, strict=True)]
    routes = []
    matched = set()
    for endpoint, row in zip(mounted, scores, strict=True):
        method = endpoint["method"]
        selected = [
            ref
            for ref, score, maximum in zip(references, row, best, strict=True)
            if score >= 0 and score == maximum
        ]
        for ref in selected:
            matched.add(
                (ref["file"], ref["line"], ref["kind"], ref["method"], ref["path"])
            )
        consumers = [
            ref
            for ref in selected
            if ref["kind"] in {"frontend", "tool", "connect"}
            and ref["method"] == method
        ]
        tests = [
            ref
            for ref in selected
            if ref["kind"] == "request_test" and ref["method"] == method
        ]
        schema = [ref for ref in selected if ref["kind"] == "schema_reference"]
        gaps = []
        if endpoint["disposition"] != "infrastructure":
            if not consumers:
                gaps.append(
                    "consumer: no concrete matching request located in scanned frontend/tool/Connect sources"
                )
            if not tests:
                gaps.append(
                    "behavior: no concrete matching method/path test request located; schema references do not prove behavior"
                )
        routes.append(
            {
                **endpoint,
                "consumers": consumers,
                "request_tests": tests,
                "schema_references": schema,
                "gaps": gaps,
            }
        )
    unresolved = [
        ref
        for ref in references
        if ref["kind"] != "schema_reference"
        and (
            ref["method"] == "UNKNOWN"
            or (ref["file"], ref["line"], ref["kind"], ref["method"], ref["path"])
            not in matched
        )
    ]
    unique = {json.dumps(ref, sort_keys=True): ref for ref in unresolved}
    return {
        "routes": routes,
        "scan_gaps": list(unique.values()),
        "scope": "Unstarted application mounts with default offline settings. Static request references only; dynamic dispatch, helper calls, frontend lexical scopes and test outcomes require review. Generated frontend declarations are excluded.",
    }


async def unavailable(*args: object, **kwargs: object) -> Never:
    raise AssertionError("Schema generation must not execute application services")


def unavailable_sync(*args: object, **kwargs: object) -> Never:
    raise AssertionError("Schema generation must not execute application services")


class UnavailableGit:
    head = commit = advance = tag = create_tag = staticmethod(unavailable_sync)


def thread_schema() -> dict[str, object]:
    # Vendor imports otherwise discover .env files. Schema defaults and metadata
    # must not depend on local application settings or credentials.
    with patch.dict(os.environ, isolated_environment(os.environ), clear=True):
        sys.path.insert(0, str(ROOT / "src"))
        from fastapi import FastAPI, Response
        from fastapi.routing import APIRoute
        from datamodel_workflow.routes.pipeline import create_pipeline_router
        from datamodel_workflow.routes.recipe_editor import create_recipe_editor_router
        from datamodel_workflow.routes.cq_capture import create_cq_capture_router
        from datamodel_workflow.routes.researchspace import create_researchspace_router
        from datamodel_workflow.routes.result_grants import create_result_grants_router
        from datamodel_workflow.routes.project_settings import (
            create_project_settings_router,
        )
        from datamodel_workflow.http_transport.auth_dependencies import get_current_user
        from datamodel_workflow.projects.config import ProjectConfig
        from datamodel_workflow.routes.thread_batches import create_batch_router
        from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
        from datamodel_workflow.routes.thread_publishing import PublicationTarget
        from datamodel_workflow.routes.threads import create_thread_router

        app = FastAPI(title="Thread API", version="1")
        app.include_router(
            create_thread_router(
                project_id="schema",
                service_factory=unavailable,
                check_branch=unavailable,
                publication=PublicationTarget(
                    repository="schema",
                    git=UnavailableGit(),
                    operations_factory=unavailable_sync,
                ),
                export_service_factory=unavailable,
            )
        )
        app.include_router(
            create_batch_router(
                project_id="schema",
                service_factory=unavailable,
                check_branch=unavailable,
            )
        )
        app.include_router(
            create_pipeline_router(
                service_factory=unavailable,
                scope=thread_scope_dependency(project_id="schema"),
            )
        )
        app.include_router(
            create_recipe_editor_router(
                service_factory=unavailable,
                layout_factory=unavailable,
                scope=thread_scope_dependency(project_id="schema"),
            )
        )
        app.include_router(
            create_cq_capture_router(project_id="schema", service_factory=unavailable)
        )
        app.include_router(
            create_researchspace_router(
                projects={"schema": ProjectConfig(project_id="schema")},
                exports=unavailable,
            )
        )
        app.include_router(
            create_result_grants_router(
                service_factory=unavailable,
                scope=thread_scope_dependency(project_id="schema"),
            )
        )
        app.include_router(
            create_project_settings_router(
                service_factory=unavailable, authenticated=get_current_user
            )
        )
        for route in app.routes:
            if isinstance(route, APIRoute) and route.response_model is None:
                if route.response_class is not Response:
                    raise AssertionError(
                        f"Missing concrete response model: {route.path}"
                    )
                binary = (
                    route.responses.get(200, {})
                    .get("content", {})
                    .get("application/zip", {})
                    .get("schema")
                )
                if binary != {"type": "string", "format": "binary"}:
                    raise AssertionError(
                        f"Missing binary response contract: {route.path}"
                    )
        return app.openapi()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if committed types drift"
    )
    parser.add_argument(
        "--inventory",
        action="store_true",
        help="Print mounted-route consumers, request evidence and explicit scan/coverage gaps",
    )
    args = parser.parse_args()
    if args.inventory:
        print(json.dumps(route_inventory(), indent=2))
        return 0
    npm = shutil.which("npm")
    if npm is None:
        parser.error("Node.js and npm are required")
    with TemporaryDirectory(prefix="dmw-thread-api-") as temporary:
        schema = Path(temporary) / "schema.json"
        generated = Path(temporary) / "api.generated.ts"
        schema.write_text(json.dumps(thread_schema(), sort_keys=True), encoding="utf-8")
        subprocess.run(
            [
                npm,
                "exec",
                "--yes",
                f"--package={GENERATOR}",
                f"--package={COMPILER}",
                "--",
                "openapi-typescript",
                str(schema),
                "--output",
                str(generated),
                "--alphabetize",
                "--default-non-nullable",
                "false",
            ],
            cwd=ROOT / "frontend",
            check=True,
        )
        content = generated.read_text(encoding="utf-8")
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != content:
            print(
                "Thread API types drifted; run python scripts/generate_thread_api.py",
                file=sys.stderr,
            )
            return 1
        print("Thread API types match mounted FastAPI contracts")
    else:
        OUTPUT.write_text(content, encoding="utf-8")
        print(f"Generated {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

# ruff: noqa: E402 -- load the CLI environment before importing API/settings.
from __future__ import annotations

import argparse
import asyncio
import json
from typing import Any

from .env import load_runtime_env

load_runtime_env()

from . import api
from .settings import DEFAULT_ONTOLOGY_MODEL_NAME


def _print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True, default=str))


def _add_ontology_parser(subparsers: argparse._SubParsersAction) -> None:
    ontology = subparsers.add_parser("ontology", help="Ontology workflow commands.")
    ontology_subcommands = ontology.add_subparsers(
        dest="ontology_command",
        required=True,
    )

    preview = ontology_subcommands.add_parser(
        "preview",
        help="Preview and estimate the ontology Stage-1 prompt.",
    )
    preview.add_argument("--regest-id", required=True, help="Regest identifier.")
    preview.add_argument("--branch", default="main", help="Ontology branch slug.")
    preview.add_argument(
        "--ontology-version",
        required=True,
        help="Branch-scoped ontology version, for example 1.2.3.",
    )
    preview.add_argument("--message", required=True, help="Generation instruction.")
    preview.add_argument(
        "--min-example-version",
        default="1.0.0",
        help="Minimum example ontology version.",
    )
    preview.add_argument(
        "--model",
        default=DEFAULT_ONTOLOGY_MODEL_NAME,
        help="Model name from the DMW model catalog.",
    )
    preview.add_argument(
        "--provider",
        choices=("openai", "google", "kisski", "test"),
        help="Provider for the selected raw model ID (required for non-default models).",
    )
    preview.add_argument(
        "--context-mode",
        choices=("rag", "full_ontology"),
        default="rag",
        help="Ontology context strategy.",
    )
    preview.add_argument(
        "--user-id",
        default="cli",
        help="User id used for prompt-preview cache ownership.",
    )
    preview.add_argument(
        "--use-only-existing-ontology-terms",
        action="store_true",
        help="Forbid new ontology terms in generated candidates.",
    )
    preview.add_argument(
        "--allow-text-interpretation",
        action="store_true",
        help="Allow interpretation beyond explicit source text.",
    )
    preview.add_argument(
        "--no-annotations",
        action="store_true",
        help="Exclude annotation context.",
    )

    diagnostics = ontology_subcommands.add_parser(
        "diagnostics",
        help="Show haiu workspace diagnostics for a branch-scoped ontology.",
    )
    diagnostics.add_argument("--branch", required=True, help="Ontology branch slug.")
    diagnostics.add_argument(
        "--ontology-version",
        required=True,
        help="Branch-scoped ontology version, for example 1.2.3.",
    )

    progress = ontology_subcommands.add_parser(
        "progress",
        help="Read an ontology progress session.",
    )
    progress.add_argument("--session-id", required=True, help="Progress session id.")
    progress.add_argument("--user-id", required=True, help="Progress owner user id.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dmw",
        description="Backend-only Datamodel Workflow commands.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    _add_ontology_parser(subparsers)

    models = subparsers.add_parser("models", help="Model catalog commands.")
    models.add_argument(
        "--use-case",
        default="general",
        choices=("general", "ontology", "ner"),
        help="Workflow use case.",
    )
    models.add_argument(
        "--live",
        action="store_true",
        help="Prefer live provider capabilities when available.",
    )
    return parser


async def _run(args: argparse.Namespace) -> int:
    if args.command == "ontology" and args.ontology_command == "preview":
        _print_json(
            await api.preview_ontology(
                regest_id=args.regest_id,
                branch=args.branch,
                ontology_version=args.ontology_version,
                user_input=args.message,
                min_example_version=args.min_example_version,
                model_name=args.model,
                provider=args.provider,
                context_mode=args.context_mode,
                user_id=args.user_id,
                use_only_existing_ontology_terms=(
                    args.use_only_existing_ontology_terms
                ),
                allow_text_interpretation=args.allow_text_interpretation,
                include_annotations=not args.no_annotations,
            )
        )
        return 0

    if args.command == "ontology" and args.ontology_command == "diagnostics":
        _print_json(
            await api.ontology_workspace_diagnostics(
                branch=args.branch,
                ontology_version=args.ontology_version,
            )
        )
        return 0

    if args.command == "ontology" and args.ontology_command == "progress":
        _print_json(
            await api.ontology_progress(
                session_id=args.session_id,
                user_id=args.user_id,
            )
        )
        return 0

    if args.command == "models":
        _print_json(
            await api.model_catalog(
                use_case=args.use_case,
                prefer_live_capabilities=args.live,
            )
        )
        return 0

    raise ValueError(f"Unsupported command: {args.command}")


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    return asyncio.run(_run(args))


if __name__ == "__main__":
    raise SystemExit(main())

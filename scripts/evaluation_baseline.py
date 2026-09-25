"""Check evaluation fixtures offline without application startup or provider calls."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any, TypeGuard

SPLITS = ("development", "held_out")
WORKFLOW_MODES = ("expert_modelling", "batch_extraction")
REFERENCES = ("ontology", "prompt_set", "cq_catalogue")
REVIEW_ROLES = ("johannes", "historian")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def review_fingerprint(manifest: dict[str, Any]) -> str:
    """Bind approvals to all fixture content; status and approvals are bookkeeping."""
    content = {k: v for k, v in manifest.items() if k not in {"status", "approvals"}}
    return digest(
        json.dumps(
            content, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    )


def _text(value: object) -> TypeGuard[str]:
    return isinstance(value, str) and bool(value.strip())


def _hash(value: object) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def local_evidence_file(base: Path, relative: object) -> Path:
    if not isinstance(relative, str) or not relative.strip():
        raise ValueError("source path must be a nonempty relative path")
    path = Path(relative)
    if path.is_absolute() or path.drive or ".." in path.parts:
        raise ValueError("source path must stay within the manifest directory")
    resolved = (base / path).resolve()
    if not resolved.is_relative_to(base.resolve()):
        raise ValueError("source path escapes the manifest directory")
    return resolved


def _source_text(
    source: object, base: Path, errors: list[str], label: str
) -> str | None:
    if not isinstance(source, dict):
        errors.append(f"{label}: source must be an object")
        return None
    for key in ("revision", "origin"):
        if not _text(source.get(key)):
            errors.append(f"{label}: source.{key} is required")
    if not _hash(source.get("sha256")):
        errors.append(f"{label}: source.sha256 must be a lowercase SHA-256")
    try:
        raw = local_evidence_file(base, source.get("path")).read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(f"{label}: source cannot be read as UTF-8 ({exc})")
        return None
    if digest(raw) != source.get("sha256"):
        errors.append(f"{label}: source SHA-256 mismatch")
    if not text.strip():
        errors.append(f"{label}: source is empty")
    return text


def _segments(
    segments: object, text: str | None, errors: list[str], label: str
) -> None:
    if not isinstance(segments, list) or not segments:
        errors.append(f"{label}: at least one segment is required")
        return
    seen: set[str] = set()
    for index, segment in enumerate(segments):
        where = f"{label}.segments[{index}]"
        if not isinstance(segment, dict):
            errors.append(f"{where}: must be an object")
            continue
        segment_id = segment.get("segment_id")
        if not _text(segment_id) or segment_id in seen:
            errors.append(f"{where}: segment_id must be nonempty and unique")
        else:
            seen.add(segment_id)
        start, end = segment.get("start"), segment.get("end")
        if type(start) is not int or type(end) is not int or not 0 <= start < end:
            errors.append(f"{where}: invalid half-open character offsets")
            continue
        if not _hash(segment.get("sha256")):
            errors.append(f"{where}: sha256 must be a lowercase SHA-256")
        if text is not None:
            if end > len(text):
                errors.append(f"{where}: offsets exceed source length")
            elif digest(text[start:end].encode("utf-8")) != segment.get("sha256"):
                errors.append(f"{where}: segment SHA-256 mismatch")


def _expectations(
    document: dict[str, Any], errors: list[str], pending: list[str], label: str
) -> None:
    if document.get("intent") is None:
        pending.append(f"{label}: user intent needs review")
    elif not _text(document["intent"]):
        errors.append(f"{label}: intent must be nonempty text or null")
    terms = document.get("expected_relevant_terms")
    if terms is None:
        pending.append(
            f"{label}: relevant terms need review (null is not an empty set)"
        )
    elif not isinstance(terms, list) or any(not _text(term) for term in terms):
        errors.append(
            f"{label}: expected_relevant_terms must be an array of IRIs or null"
        )
    elif len(set(terms)) != len(terms):
        errors.append(f"{label}: expected_relevant_terms contains duplicates")
    cqs = document.get("expected_cqs")
    if not isinstance(cqs, list):
        errors.append(f"{label}: expected_cqs must be an array")
        return
    if not cqs:
        pending.append(f"{label}: CQ scope and outcomes need review")
    seen: set[str] = set()
    for index, cq in enumerate(cqs):
        where = f"{label}.expected_cqs[{index}]"
        if not isinstance(cq, dict):
            errors.append(f"{where}: must be an object")
            continue
        cq_id = cq.get("cq_id")
        if not _text(cq_id) or cq_id in seen:
            errors.append(f"{where}: cq_id must be nonempty and unique")
        else:
            seen.add(cq_id)
        if not _text(cq.get("scope")):
            errors.append(f"{where}: explicit CQ scope is required")
        outcome = cq.get("outcome")
        if outcome == "pending":
            pending.append(f"{where}: expected outcome needs review")
        elif outcome == "answer":
            if not _text(cq.get("expected_answer")):
                errors.append(f"{where}: answer outcome needs expected_answer text")
        elif outcome in ("no_answer", "out_of_scope"):
            if not _text(cq.get("reason")):
                errors.append(f"{where}: {outcome} outcome needs a reason")
        else:
            errors.append(f"{where}: invalid outcome")


def _references(references: object, errors: list[str], pending: list[str]) -> None:
    if not isinstance(references, dict):
        errors.append("references must be an object")
        return
    for name in REFERENCES:
        reference = references.get(name)
        label = f"references.{name}"
        if reference is None:
            pending.append(f"{label}: immutable reference not supplied")
            continue
        if not isinstance(reference, dict):
            errors.append(f"{label}: must be an object or null")
            continue
        if not _text(reference.get("repository")):
            errors.append(f"{label}: repository is required")
        commit = reference.get("commit")
        if not isinstance(commit, str) or not COMMIT.fullmatch(commit):
            errors.append(f"{label}: commit must be a full immutable Git hash")
        paths = reference.get("paths")
        if not isinstance(paths, list) or not paths or any(not _text(p) for p in paths):
            errors.append(f"{label}: nonempty repository paths are required")


def _approvals(
    approvals: object, fingerprint: str, errors: list[str], pending: list[str]
) -> None:
    if not isinstance(approvals, list):
        errors.append("approvals must be an array")
        return
    roles: set[str] = set()
    for index, approval in enumerate(approvals):
        label = f"approvals[{index}]"
        if not isinstance(approval, dict):
            errors.append(f"{label}: must be an object")
            continue
        role = approval.get("role")
        if role not in REVIEW_ROLES or not _text(approval.get("name")):
            errors.append(f"{label}: named Johannes/historian reviewer required")
            continue
        try:
            date.fromisoformat(approval.get("date", ""))
        except (TypeError, ValueError):
            errors.append(f"{label}: date must be an ISO calendar date")
            continue
        if approval.get("review_sha256") != fingerprint:
            pending.append(
                f"{label}: approval is stale or has no matching review fingerprint"
            )
            continue
        roles.add(role)
    for role in REVIEW_ROLES:
        if role not in roles:
            pending.append(
                f"named {role} approval of this exact fixture content is missing"
            )


def validate_manifest(
    manifest: object, base_dir: Path, *, require_reviewed: bool = False
) -> dict[str, Any]:
    """Check local evidence and readiness; candidate validity is not gold approval."""
    errors: list[str] = []
    pending: list[str] = []
    counts: Counter[str] = Counter()
    result: dict[str, Any] = {"errors": errors, "pending": pending, "counts": counts}
    if not isinstance(manifest, dict):
        errors.append("manifest must be an object")
        result.update(valid=False, reviewed_ready=False)
        return result
    fingerprint = review_fingerprint(manifest)
    result["review_sha256"] = fingerprint
    if (
        type(manifest.get("schema_version")) is not int
        or manifest["schema_version"] != 1
    ):
        errors.append("schema_version must be 1")
    status = manifest.get("status")
    if status not in ("candidate", "reviewed"):
        errors.append("status must be candidate or reviewed")
    proposed = manifest.get("proposed_split")
    if not isinstance(proposed, dict) or set(proposed) != set(SPLITS):
        errors.append("proposed_split must specify development and held_out")
        proposed = {}
    elif any(type(n) is not int or n <= 0 for n in proposed.values()):
        errors.append("proposed split counts must be positive integers")
    rubric = manifest.get("grading_rubric")
    if rubric is None:
        pending.append("grading_rubric: reviewer-agreed grading criteria are missing")
    elif not _text(rubric):
        errors.append("grading_rubric must be nonempty text or null")
    _references(manifest.get("references"), errors, pending)
    documents = manifest.get("documents")
    if not isinstance(documents, list):
        errors.append("documents must be an array")
        documents = []
    seen_ids: set[str] = set()
    seen_sources: dict[str, str] = {}
    modes: set[str] = set()
    for index, document in enumerate(documents):
        label = f"documents[{index}]"
        if not isinstance(document, dict):
            errors.append(f"{label}: must be an object")
            continue
        document_id = document.get("document_id")
        if not _text(document_id) or document_id in seen_ids:
            errors.append(
                f"{label}: document_id must be nonempty and unique across splits"
            )
        else:
            seen_ids.add(document_id)
        split = document.get("split")
        if split not in SPLITS:
            errors.append(f"{label}: split must be development or held_out")
        else:
            counts[split] += 1
        mode = document.get("user_story")
        if mode not in WORKFLOW_MODES:
            errors.append(
                f"{label}: user_story workflow mode must be expert_modelling or batch_extraction"
            )
        else:
            modes.add(mode)
        source_text = _source_text(document.get("source"), base_dir, errors, label)
        if source_text is not None:
            # Newlines and whitespace must not disguise an exact text duplicate.
            source_key = digest(" ".join(source_text.split()).encode("utf-8"))
            if source_key in seen_sources:
                errors.append(
                    f"{label}: duplicate source text also used by {seen_sources[source_key]}"
                )
            seen_sources[source_key] = label
        _segments(document.get("segments"), source_text, errors, label)
        _expectations(document, errors, pending, label)
    for split in SPLITS:
        if counts[split] != proposed.get(split):
            pending.append(
                f"{split}: {counts[split]} documents; proposed {proposed.get(split)}"
            )
    for mode in WORKFLOW_MODES:
        if mode not in modes:
            pending.append(f"workflow mode {mode} has no fixture")
    _approvals(manifest.get("approvals"), fingerprint, errors, pending)
    if require_reviewed and status != "reviewed":
        errors.append("reviewed gate requires status=reviewed")
    if (require_reviewed or status == "reviewed") and pending:
        errors.append("reviewed gate has unresolved inputs or approvals")
    result["valid"] = not errors
    result["reviewed_ready"] = status == "reviewed" and not errors and not pending
    return result


def candidate_document(
    source: Path,
    root: Path,
    *,
    document_id: str,
    revision: str,
    origin: str,
    split: str,
    user_story: str,
) -> dict[str, Any]:
    """Describe a supplied real text file without copying its content or inventing labels."""
    relative = source.resolve().relative_to(root.resolve()).as_posix()
    raw = local_evidence_file(root, relative).read_bytes()
    source_text = raw.decode("utf-8")
    if not source_text.strip():
        raise ValueError("source is empty")
    return {
        "document_id": document_id,
        "source": {
            "path": relative,
            "sha256": digest(raw),
            "revision": revision,
            "origin": origin,
        },
        "split": split,
        "user_story": user_story,
        "segments": [
            {
                "segment_id": "document",
                "start": 0,
                "end": len(source_text),
                "sha256": digest(raw),
            }
        ],
        "intent": None,
        "expected_relevant_terms": None,
        "expected_cqs": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser(
        "validate", help="Check fixtures offline; print JSON findings"
    )
    validate.add_argument("manifest", type=Path)
    validate.add_argument("--require-reviewed", action="store_true")
    candidate = commands.add_parser(
        "candidate", help="Print a candidate record for supplied real text"
    )
    candidate.add_argument("source", type=Path)
    candidate.add_argument(
        "--root", type=Path, required=True, help="Directory containing the manifest"
    )
    candidate.add_argument("--document-id", required=True)
    candidate.add_argument("--revision", required=True)
    candidate.add_argument("--origin", required=True)
    candidate.add_argument("--split", choices=SPLITS, required=True)
    candidate.add_argument(
        "--user-story",
        choices=WORKFLOW_MODES,
        required=True,
        help="Workflow mode, not the reviewing persona",
    )
    args = parser.parse_args(argv)
    try:
        if args.command == "candidate":
            result = candidate_document(
                args.source,
                args.root,
                document_id=args.document_id,
                revision=args.revision,
                origin=args.origin,
                split=args.split,
                user_story=args.user_story,
            )
            exit_code = 0
        else:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            result = validate_manifest(
                manifest, args.manifest.parent, require_reviewed=args.require_reviewed
            )
            exit_code = 0 if result["valid"] else 1
    except (OSError, UnicodeError, ValueError) as exc:
        result = {"valid": False, "errors": [str(exc)]}
        exit_code = 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())

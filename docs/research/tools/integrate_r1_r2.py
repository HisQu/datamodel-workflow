#!/usr/bin/env python3
"""Read-only integration preflight; never import incomplete research manifests.

Run from docs/research: python -B tools/integrate_r1_r2.py
Use --baseline-only before the four researchers finish. Import decisions remain
manual: an exact URL is a candidate, not proof that a cluster or revision matches.
This preparatory tool does not allocate IDs, change records or infer reading.
"""
from __future__ import annotations

import argparse
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import notes

ROOT = Path(__file__).resolve().parent.parent
BATCH = "2026-10-20-r1-r2"


def normalized_url(value):
    """Only remove fragments and a trailing slash; retain versions and queries."""
    if not isinstance(value, str):
        return None
    parts = urlsplit(value)
    if parts.scheme not in {"http", "https"} or not parts.netloc:
        return None
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(),
                       parts.path.rstrip("/"), parts.query, ""))


def urls(record):
    values = []
    for field in ("url", "doi", "oa_url", "source_urls", "verified_urls"):
        value = record.get(field, [])
        values.extend(value if isinstance(value, list) else [value])
    return {u for value in values if (u := normalized_url(value))}


def baseline(root):
    entries = tomllib.loads((root / "papers.toml").read_text(encoding="utf-8"))["paper"]
    errors, aliases, url_keys = [], {}, defaultdict(set)
    keys, statuses, identities = set(), Counter(), Counter()
    by_stem = defaultdict(list)
    for path in (root / "wiki").rglob("*.md"):
        by_stem[path.stem].append(path)
    for entry in entries:
        key = entry["key"]
        if key in keys:
            errors.append(f"duplicate catalog key: {key}")
        keys.add(key)
        path = root / "meta" / f"{key}.json"
        if not path.exists():
            errors.append(f"missing metadata: {key}")
            continue
        meta = json.loads(path.read_text(encoding="utf-8"))
        for field in ("key", "area", "title", "lit_ids"):
            if meta.get(field) != entry.get(field):
                errors.append(f"catalog/metadata mismatch: {key}.{field}")
        identities[str(meta.get("identity_verified"))] += 1
        for field in ("lit_ids", "source_urls", "verified_urls", "authors"):
            if field in entry and not isinstance(entry[field], list):
                errors.append(f"expected array: {key}.{field}")
        for alias in entry.get("lit_ids", []):
            if not re.fullmatch(r"LIT-\d{3,}", alias):
                errors.append(f"invalid alias: {alias}")
            if alias in aliases:
                errors.append(f"duplicate alias: {alias}")
            aliases[alias] = key
        matches = by_stem[key]
        if len(matches) != 1:
            errors.append(f"expected one source note: {key}, got {len(matches)}")
            continue
        text = notes.read_exact(matches[0])
        front = notes.front_matter(text)
        statuses[front.get("status", "unread")] += 1
        for field in ("aliases", "lit_ids"):
            if json.loads(front.get(field, "[]")) != entry.get("lit_ids", []):
                errors.append(f"note {field} mismatch: {key}")
        if text.count("<!-- meta -->") != 1 or text.count("<!-- /meta -->") != 1:
            errors.append(f"metadata markers: {key}")
        # Historical notes use Claims/Numbers/Ours vs theirs. Preserve their
        # authored layout rather than imposing the current generator template.
        for section in ("For DMW", "Open questions"):
            if f"## {section}" not in text:
                errors.append(f"missing note section: {key}: {section}")
        for url in urls(entry) | urls(meta):
            url_keys[url].add(key)
    metadata_keys = {p.stem for p in (root / "meta").glob("*.json")}
    if metadata_keys != keys:
        errors.append(f"metadata key set differs: {sorted(metadata_keys ^ keys)}")
    alias_text = (root / "wiki" / "LIT aliases.md").read_text(encoding="utf-8")
    alias_rows = re.findall(r"^\| (LIT-\d+) \| \[\[([^]|]+)\]\] \|", alias_text, re.M)
    if len(alias_rows) != len(aliases) or dict(alias_rows) != aliases:
        errors.append("full alias-map rows differ from catalog aliases")
    summary = {"canonical_records": len(entries), "lit_aliases": len(aliases),
               "alias_map_rows": len(alias_rows),
               "highest_lit_id": max(int(a[4:]) for a in aliases),
               "reading_status": dict(statuses), "identity_verified": dict(identities),
               "errors": errors}
    return summary, aliases, url_keys


def manifest_preflight(root, aliases, url_keys):
    batch = root / BATCH
    paths = [batch / "r1-sources.json", batch / "r2-sources.json"]
    gemini = sorted(batch.glob("gemini-*-sources.json"))
    paths.extend(gemini)
    errors, summaries = [], []
    if len(gemini) != 2:
        errors.append(f"expected two Gemini manifests, found {len(gemini)}")
    for path in paths:
        result = {"manifest": path.relative_to(root).as_posix()}
        summaries.append(result)
        if not path.exists():
            result["ready"] = False
            errors.append(f"missing manifest: {path.name}")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            errors.append(f"manifest must be an object: {path.name}")
            continue
        # Producers use different schemas. Missing COMPLETE is accepted only when
        # every declared denominator and the completed audit are checked below.
        marker = data.get("status", data.get("completion_status"))
        result["ready"] = marker == "COMPLETE" or completed_manifest(path, data)
        if not result["ready"]:
            errors.append(f"manifest not COMPLETE: {path.name}")
        sources = data.get("sources")
        if not isinstance(sources, list):
            errors.append(f"manifest sources array absent: {path.name}")
            continue
        result["source_rows"] = len(sources)
        # Preserve producer-defined denominator fields without equating them.
        result["declared_accounting"] = {
            k: v for k, v in data.items()
            if re.search(r"count|denominator|coverage|total", k, re.I)
        }
        result["identity_candidates"] = []
        for number, source in enumerate(sources, 1):
            if not isinstance(source, dict):
                errors.append(f"non-object source: {path.name}:{number}")
                continue
            candidate_keys = set()
            for url in urls(source):
                candidate_keys.update(url_keys.get(url, set()))
            given_ids = source.get("lit_ids", [])
            if source.get("lit_id"):
                given_ids = [*given_ids, source["lit_id"]]
            occupied = {a: aliases[a] for a in given_ids if a in aliases}
            if candidate_keys or occupied:
                result["identity_candidates"].append({
                    "row": number, "title": source.get("title"),
                    "existing_url_keys": sorted(candidate_keys),
                    "occupied_aliases": occupied,
                    "decision": "manual exact-identity/cluster/version review required",
                })
    return {"manifests": summaries, "errors": errors,
            "ready_for_manual_integration": not errors}


def completed_manifest(path, data):
    """Structural completion contract for the four completed authored audits."""
    expected = {"r1-sources.json": (46, "r1-agent-instruction-packaging-audit.md"),
                "r2-sources.json": (34, "r2-learning-procedural-knowledge-audit.md"),
                "gemini-r1-instruction-packaging-sources.json":
                    (90, "gemini/r1-instruction-packaging.md"),
                "gemini-r2-procedural-learning-sources.json":
                    (107, "gemini/r2-procedural-learning.md")}
    if path.name not in expected:
        return False
    count, audit = expected[path.name]
    rows = data.get("sources", [])
    if len(rows) != count or any(not s.get("verification") or
            "claim_checks" not in s or not s.get("reading_scope") for s in rows):
        return False
    counts = data.get("counts", data.get("totals", {}))
    denominator = counts.get("citation_ids", counts.get("numbered_sources",
                             counts.get("bibliography_entries")))
    if denominator != count:
        return False
    if path.name.startswith("gemini-"):
        if sorted(c for s in rows for c in s["report_citation_ids"]) != list(range(1, count + 1)):
            return False
        if len(data.get("bibliography", [])) != counts["bibliography_entries"]:
            return False
        if len(data.get("claims", [])) != counts["claim_bundles"]:
            return False
        if len(data.get("supplemental_sources", [])) != counts["supplemental_primary_routes"]:
            return False
        if dict(Counter(s["verification"]["identity"] for s in rows)) != counts["route_identity_outcomes"]:
            return False
        if dict(Counter(b["outcome"] for b in data["bibliography"])) != counts["bibliography_outcomes"]:
            return False
    elif path.name == "r1-sources.json":
        if len(data.get("cross_cutting_claim_checks", [])) != counts["cross_cutting_claim_checks"] or len(data.get("report_passage_ledger", [])) != counts["report_passage_bundles"]:
            return False
        outcomes = Counter(s["verification"]["bibliography_outcome"] for s in rows)
        if outcomes != Counter({"verified": counts["bibliography_verified"], "corrected": counts["bibliography_corrected"]}):
            return False
    elif path.name == "r2-sources.json":
        if len(data.get("claims", [])) != counts["claim_bundles"] or dict(Counter(s["verification"]["bibliography_outcome"] for s in rows)) != counts["bibliography"]:
            return False
    text = (path.parent.parent / "literature" / audit).read_text(encoding="utf-8")
    return bool(text.strip()) and ("46" in text if count == 46 else str(count) in text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline-only", action="store_true")
    args = parser.parse_args()
    summary, aliases, url_keys = baseline(ROOT)
    output = {"baseline": summary}
    if not args.baseline_only:
        output["batch"] = manifest_preflight(ROOT, aliases, url_keys)
    # Windows consoles can default to cp1252. Escape JSON console characters;
    # source manifests and catalogue JSON files remain UTF-8 and unchanged.
    print(json.dumps(output, ensure_ascii=True, indent=2))
    if summary["errors"]:
        return 1
    if not args.baseline_only and output["batch"]["errors"]:
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

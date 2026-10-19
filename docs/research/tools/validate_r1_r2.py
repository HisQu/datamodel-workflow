#!/usr/bin/env python3
"""Offline integration checks, preservation checks and component/index refresh.

--refresh-components records scholarly identity grouping, not new reading.
--cleanup removes only this integration's checked, disposable corpus subtree.
Run validation before cleanup; the retained validation record holds the result.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import tomllib
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

import catalogue_r1_r2 as integration
import integrate_r1_r2 as checks
import notes

ROOT = checks.ROOT
SCRATCH = ROOT / "corpus" / "r1-r2-integration-owned"


def title_token(title):
    return re.sub(r"[^a-z0-9]", "", title.lower())


def identifiers(component):
    found = set(component.get("identifiers", []))
    for url in component.get("urls", []):
        arxiv = re.search(r"arxiv.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})", url)
        if arxiv:
            found.add("arxiv:" + arxiv[1])
        doi = re.search(r"doi.org/(10\.[^\s]+)", url)
        if doi:
            found.add("doi:" + doi[1].rstrip("/").lower())
    return found


def refresh_components():
    mapping = json.loads((integration.BATCH / "catalogue-map.json").read_text(encoding="utf-8"))
    new_keys = {a["key"] for a in mapping["allocations"]}
    entries = {e["key"]: e for e in tomllib.loads((ROOT / "papers.toml").read_text(encoding="utf-8"))["paper"]}
    metas = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "meta").glob("*.json")}
    # The R2 audit explicitly relates TextGrad's changed-title/author Nature
    # publication to its preprint. Group the work, retaining both source records.
    publication_relations = {}
    for meta in metas.values():
        for attribution in meta.get("report_attributions", []):
            source = attribution.get("source_entry", {})
            related = source.get("related_published_version")
            if related:
                publication_relations[meta["key"]] = related
                for publication in metas.values():
                    if publication.get("doi", "").lower() != related["doi"].lower():
                        continue
                    if publication["key"] not in new_keys:
                        raise ValueError("Publication correction requires review of an existing record")
                    publication["authors"] = related["authors"]
                    publication["bibliographic_correction"] = {
                        "basis": attribution["manifest"], "source_citation_ids": attribution["source_citation_ids"],
                        "field": "authors", "finding": "Use the R2 publication-specific eight-author list. The Gemini seven-author attribution remains unchanged in source_entry; publication reading is limited to publisher metadata and abstract.",
                        "reading_scope": related["reading_scope"]}
                    entries[publication["key"]]["authors"] = related["authors"]
    # Corrected canonical citations use curated identity fields. Keep the exact
    # supplied bibliography, attempted routes and all claim verdicts attributed.
    for key in new_keys:
        meta = metas[key]
        meta.pop("support", None)
        meta["fullcitation"] = integration.citation(meta)
        locators = list(meta.get("source_urls", []))
        for attribution in meta["report_attributions"]:
            source = attribution["source_entry"]
            locators.extend(source.get("verified_urls", []))
            for checked in source.get("checked_urls", []):
                locators.extend(checked.get(field) for field in ("url", "final_url") if checked.get(field))
        meta["source_urls"] = list(dict.fromkeys(locators))
        entries[key]["source_urls"] = meta["source_urls"]
    original_catalog = SCRATCH / "before" / "papers.toml"
    if not original_catalog.exists():
        raise ValueError("Component refresh requires the owned pre-import scratch; use validation alone after cleanup")
    new_tables = "\n# R1/R2 completed audit integration; supplied model unspecified.\n" + "".join(
        integration.toml(entry) for key, entry in entries.items() if key in new_keys)
    (ROOT / "papers.toml").write_bytes(original_catalog.read_bytes() + new_tables.encode("utf-8"))
    # Existing component keys and component relationships stay authoritative.
    components, tokens, titles = {}, {}, {}
    for key, meta in metas.items():
        if key in new_keys:
            continue
        for component in meta.get("primary_papers", []):
            component_key = component["key"]
            components[component_key] = component
            titles[title_token(component["title"])] = component_key
            for token in identifiers(component):
                tokens[token] = component_key
    for key in sorted(new_keys, key=lambda k: int(metas[k]["lit_ids"][0][4:])):
        meta = metas[key]
        candidates = []
        for component in meta.get("primary_papers", []):
            if "component_key" in component:
                tokens_here = ["arxiv:" + component["arxiv"]] if "arxiv" in component else ["doi:" + component["doi"]]
                component = {"key": component["component_key"], "title": component["title"],
                             "urls": meta.get("source_urls", []), "identifiers": tokens_here}
            candidates.append(component)
        if not candidates and meta["identity_verified"] and meta["source_type"] == "paper":
            candidates = [{"key": key, "title": meta["title"], "urls": meta.get("source_urls", [])}]
        result = []
        for component in candidates:
            ids = identifiers(component)
            if key in publication_relations:
                ids.add("doi:" + publication_relations[key]["doi"].lower())
            possible = {tokens[t] for t in ids if t in tokens}
            title_key = titles.get(title_token(component["title"]))
            if title_key:
                possible.add(title_key)
            if len(possible) > 1:
                raise ValueError(f"Conflicting scholarly components {key}: {possible}")
            component_key = next(iter(possible), component["key"])
            component["key"] = component_key
            component["scope"] = "Scholarly identity grouping from completed audit metadata only; source revisions, routes and their reading scopes remain separate."
            component["identifiers"] = sorted(ids)
            components.setdefault(component_key, component)
            titles[title_token(component["title"])] = component_key
            for token in ids:
                tokens[token] = component_key
            result.append(component)
        meta["primary_papers"] = result
        integration.dump(ROOT / "meta" / f"{key}.json", meta)
        path = ROOT / "wiki" / "papers" / integration.AREA / f"{key}.md"
        text = notes.read_exact(path)
        # Component inventory does not alter authored reading status or body.
        entry = entries[key]
        notes.write_exact(path, notes.refresh_text(text, f"<!-- meta -->\n{notes.header(meta, entry)}\n<!-- /meta -->"))
    rows = defaultdict(list)
    identities = defaultdict(set)
    for key, meta in metas.items():
        for component in meta.get("primary_papers", []):
            rows[component["key"]].append((key, meta["lit_ids"]))
            identities[component["key"]].update(identifiers(component))
    lines = ["# Primary paper components", "", "[[00 Index]] · [[Corpus schema]]", "",
             f"{len(rows)} distinct identified primary research-paper components. Two existing theses remain separate and excluded. Components group scholarly identities across source manifestations; this is not a primary reading count. All existing component keys are retained.", "",
             "| Component | Scholarly work | Source records / aliases | DOI or arXiv identity evidence |", "|---|---|---|---|"]
    for key, members in sorted(rows.items()):
        title = components[key]["title"].replace("|", "/")
        links = ", ".join(f"[[{k}|{', '.join(ids)}]]" for k, ids in members)
        lines.append(f"| `{key}` | {title} | {links} | {', '.join(sorted(identities[key])) or 'Authored audit identity; no DOI/arXiv recorded.'} |")
    notes.write_exact(ROOT / "wiki" / "Primary paper components.md", "\n".join(lines) + "\n")
    return len(rows)


def slug(text):
    text = re.sub(r"<[^>]+>", "", text).lower()
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def regenerate():
    """Run the original generator twice, checking all authored note portions."""
    destination = SCRATCH / "final-generated"
    destination.mkdir(parents=True, exist_ok=True)
    for name in ("papers.toml", "meta", "wiki"):
        source = ROOT / name
        if source.is_dir():
            shutil.copytree(source, destination / name, dirs_exist_ok=True)
        else:
            shutil.copy2(source, destination / name)
    live_notes = {p.relative_to(ROOT): notes.read_exact(p) for p in (ROOT / "wiki" / "papers").rglob("*.md")}
    notes.AREAS[integration.AREA] = "Agent skills and process learning"
    notes.main(destination)
    refreshed = 0
    for relative, original in live_notes.items():
        generated = notes.read_exact(destination / relative)
        if generated != original:
            refreshed += 1
        def authored(text):
            return re.sub(r"<!-- meta -->.*?<!-- /meta -->", "", text, flags=re.S)
        if authored(original) != authored(generated) or notes.front_matter(original) != notes.front_matter(generated):
            raise ValueError(f"Generator altered authored note content: {relative}")
    first = {p: p.read_bytes() for p in (destination / "wiki").rglob("*.md")}
    notes.main(destination)
    if any(p.read_bytes() != content for p, content in first.items()):
        raise ValueError("Second generation was not byte-idempotent")
    shutil.copy2(destination / "wiki" / "Papers by area.md", ROOT / "wiki" / "Papers by area.md")
    result = {"source_notes_checked": len(live_notes), "scratch_headers_refreshed": refreshed,
              "authored_note_bytes_preserved": True, "second_pass_byte_idempotent": True}
    integration.dump(integration.BATCH / "catalogue-generation-check.json", result)
    print(json.dumps(result))


def validate():
    summary, aliases, _ = checks.baseline(ROOT)
    errors = list(summary["errors"])
    mapping = json.loads((integration.BATCH / "catalogue-map.json").read_text(encoding="utf-8"))
    for report in mapping["reports"]:
        path = integration.BATCH / report["manifest"]
        manifest = json.loads(path.read_text(encoding="utf-8"))
        if integration.digest(path) != report["manifest_sha256"]:
            errors.append(f"changed manifest: {path.name}")
        for row in report["rows"]:
            if aliases.get(row["lit_id"]) != row["key"]:
                errors.append(f"unresolved allocation: {row}")
            meta = json.loads((ROOT / "meta" / f"{row['key']}.json").read_text(encoding="utf-8"))
            attributions = [a for a in meta.get("report_attributions", [])
                            if a.get("manifest") == f"{checks.BATCH}/{report['manifest']}"
                            and a.get("manifest_row") == {"kind": row["kind"], "index": row["index"]}]
            expected = integration.safe_source(manifest[row["kind"]][row["index"]])
            if len(attributions) != 1 or attributions[0].get("source_entry") != expected:
                errors.append(f"source attribution differs from manifest: {report['manifest']}:{row['index']}")
    protected = original_notes = original_metas = 0
    before = SCRATCH / "before"
    if before.exists():
        for path in before.rglob("*"):
            if not path.is_file():
                continue
            rel = path.relative_to(before)
            live = ROOT / rel
            if rel.as_posix() == "papers.toml":
                if not live.read_bytes().startswith(path.read_bytes()):
                    errors.append("original TOML bytes are not an unchanged prefix")
            elif rel.parts[0] == "meta":
                old = json.loads(path.read_text(encoding="utf-8"))
                new = json.loads(live.read_text(encoding="utf-8"))
                for field, value in old.items():
                    if field == "report_attributions":
                        if new.get(field, [])[:len(value)] != value:
                            errors.append(f"changed original attributions: {rel}")
                    elif new.get(field) != value:
                        errors.append(f"changed original field: {rel}.{field}")
                original_metas += 1
            elif rel.parts[0] == "wiki" and rel.name in {"Papers by area.md", "LIT aliases.md", "Primary paper components.md", "00 Index.md", "Corpus schema.md", "Corpus validation.md"}:
                continue
            elif path.read_bytes() != live.read_bytes():
                errors.append(f"changed protected bytes: {rel}")
            else:
                protected += 1
                original_notes += rel.parts[:2] == ("wiki", "papers")
    wiki_paths = list((ROOT / "wiki").rglob("*.md"))
    stems = defaultdict(list)
    for path in wiki_paths:
        stems[path.stem].append(path)
    wiki_links = local_links = 0
    for path in wiki_paths:
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        text = re.sub(r"`[^`\n]+`", "", text)
        for target in re.findall(r"\[\[([^\]\n]+)\]\]", text):
            dest = target.split("|", 1)[0].split("#", 1)[0]
            if not dest:
                continue
            if dest in aliases or Path(dest).stem in stems or (ROOT / dest).exists() or (path.parent / dest).exists():
                wiki_links += 1
            else:
                errors.append(f"wiki target {path.relative_to(ROOT)}: {dest}")
        for target in re.findall(r"(?<!!)\[[^\]\n]*\]\(([^\s)]+)(?:\s+[^)]*)?\)", text):
            target = unquote(target.strip("<>"))
            if re.match(r"[a-zA-Z][\w+.-]*:", target) or target.startswith("//"):
                continue
            dest, _, anchor = target.partition("#")
            file = path.parent / dest if dest else path
            if not file.exists():
                errors.append(f"local target {path.relative_to(ROOT)}: {target}")
            elif anchor and file.suffix == ".md":
                body = file.read_text(encoding="utf-8")
                anchors = set(re.findall(r'(?:id|name)=[\"\']([^\"\']+)', body))
                anchors.update(slug(h) for h in re.findall(r"^#{1,6} (.+)$", body, re.M))
                if anchor not in anchors:
                    errors.append(f"local anchor {path.relative_to(ROOT)}: {target}")
            local_links += 1
    for path in (ROOT / "meta").glob("*.json"):
        meta = json.loads(path.read_text(encoding="utf-8"))
        for field in ("authors", "lit_ids", "source_urls", "verified_urls", "report_attributions", "primary_papers"):
            if field in meta and not isinstance(meta[field], list):
                errors.append(f"non-array {path.stem}.{field}")
        if not isinstance(meta.get("identity_verified"), bool):
            errors.append(f"non-Boolean identity: {path.stem}")
        if "\ufffd" in path.read_text(encoding="utf-8"):
            errors.append(f"replacement character: {path.stem}")
    entries = tomllib.loads((ROOT / "papers.toml").read_text(encoding="utf-8"))["paper"]
    for entry in entries:
        meta = json.loads((ROOT / "meta" / f"{entry['key']}.json").read_text(encoding="utf-8"))
        for field, value in entry.items():
            if meta.get(field) != value:
                errors.append(f"catalogue/metadata curated field differs: {entry['key']}.{field}")
    summary.update({"protected_byte_exact_files": protected, "original_source_notes_byte_exact": original_notes,
                    "original_metadata_fields_preserved": original_metas,
                    "wiki_links": wiki_links, "local_links": local_links,
                    "mapped_source_rows": sum(len(p["rows"]) for p in mapping["reports"]),
                    "errors": errors})
    previous_path = integration.BATCH / "catalogue-validation.json"
    if not before.exists() and previous_path.exists():
        previous = json.loads(previous_path.read_text(encoding="utf-8"))
        for field in ("protected_byte_exact_files", "original_source_notes_byte_exact", "original_metadata_fields_preserved", "cleanup", "post_qa_affected_checks"):
            if field in previous:
                summary[field] = previous[field]
        summary["preservation_check_basis"] = "Retained successful pre-cleanup comparison; disposable original-byte scratch has been removed."
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if errors:
        return 1
    integration.dump(integration.BATCH / "catalogue-validation.json", summary)
    return 0


def cleanup():
    # Resolve and verify the one explicitly owned target before recursive deletion.
    target = SCRATCH.resolve()
    if target.parent != (ROOT / "corpus").resolve() or target.name != "r1-r2-integration-owned":
        raise ValueError("Cleanup target escaped the owned scratch directory")
    result = json.loads((integration.BATCH / "catalogue-validation.json").read_text(encoding="utf-8"))
    if result["errors"]:
        raise ValueError("Validation must pass before cleanup")
    files = [p for p in target.rglob("*") if p.is_file()]
    size = sum(p.stat().st_size for p in files)
    shutil.rmtree(target)
    print(json.dumps({"owned_scratch_files_removed": len(files), "logical_bytes_reclaimed": size}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-components", action="store_true")
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--regenerate", action="store_true")
    args = parser.parse_args()
    if args.refresh_components:
        print(f"Research components: {refresh_components()}")
    if args.regenerate:
        regenerate()
    if args.cleanup:
        cleanup()
    else:
        raise SystemExit(validate())

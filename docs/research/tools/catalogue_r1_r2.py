#!/usr/bin/env python3
"""Deterministic, offline R1/R2 catalogue integration. Plan first, apply second.

Run --plan to publish catalogue-map.json before writing catalogue records.
--apply requires the unchanged plan and preserves all old IDs and authored fields.
No network, staging, commits, source-audit edits or primary-reading claims.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tomllib
from collections import Counter, defaultdict
from pathlib import Path

import integrate_r1_r2 as checks
import notes

ROOT = checks.ROOT
BATCH = ROOT / checks.BATCH
AREA = "agent-skills-process-learning"
REPORTS = [
    ("r1-sources.json", "Original Agent instruction packaging", "industry-practice.md",
     "r1-agent-instruction-packaging-audit.md"),
    ("r2-sources.json", "Original Procedural learning", "research-literature.md",
     "r2-learning-procedural-knowledge-audit.md"),
    ("gemini-r1-instruction-packaging-sources.json", "Gemini Agent instruction packaging",
     "gemini-2tcr1NZ1ALqU.md", "gemini/r1-instruction-packaging.md"),
    ("gemini-r2-procedural-learning-sources.json", "Gemini Procedural learning",
     "gemini-V2x4eeA4wbm3.md", "gemini/r2-procedural-learning.md"),
]


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    notes.write_exact(path, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load():
    result = []
    for name, title, report, audit in REPORTS:
        path = BATCH / name
        data = json.loads(path.read_text(encoding="utf-8"))
        if not checks.completed_manifest(path, data):
            raise ValueError(f"Incomplete manifest: {name}")
        result.append((name, title, report, audit, data))
    return result


def private(source):
    return source.get("verification", {}).get("access") == "not_attempted_privacy"


def version(source):
    url = source.get("url") or ""
    direct = re.search(r"(?:abs|html|pdf)/(\d{4}\.\d{4,5})(v\d+)", url)
    if direct:
        return direct[2]
    scope = source.get("reading_scope", {})
    explicit = source.get("inspected_version") or source.get("checked_version")
    if explicit:
        match = re.search(r"\d{4}\.\d{4,5}(v\d+)", explicit)
        if match:
            return match[1]
    # R1 dates and named fulltext sections explicitly pin the inspected revision.
    if isinstance(scope, dict):
        text = str(scope.get("checked_version", "")) + " " + str(scope.get("sections", ""))
        matches = re.findall(r"\bv\d+\b", text)
        if matches:
            return matches[-1]
    return "unspecified"


def identity(source):
    if private(source):
        return "privacy:" + source["proposed_key"]
    url = source.get("url") or ""
    inspected = re.match(r"arXiv:(\d{4}\.\d{4,5})(v\d+)", source.get("inspected_version", ""))
    if inspected:
        return f"arxiv:{inspected[1]}:{inspected[2]}"
    arxiv = re.search(r"arxiv.org/(?:abs|html|pdf)/(\d{4}\.\d{4,5})", url)
    if arxiv:
        return f"arxiv:{arxiv[1]}:{version(source)}"
    # Published landing pages and their actual PDF are one manifestation.
    pmlr = re.search(r"(?:proceedings.mlr.press|raw.githubusercontent.com/mlresearch)/(v\d+)/.*?([a-z]+\d+[a-z]+)\.(?:html|pdf)$", url)
    if pmlr:
        return f"pmlr:{pmlr[1]}:{pmlr[2]}"
    proceedings = re.search(r"(?:proceedings.iclr.cc|proceedings.neurips.cc|papers.neurips.cc)/paper_files/paper/(\d{4})/(?:hash|file)/([a-f0-9]{32})-", url)
    if proceedings:
        return f"proceedings:{proceedings[1]}:{proceedings[2]}"
    doi = source.get("doi")
    if doi and not doi.lower().startswith("10.48550/") and source.get("verification", {}).get("identity") in {"verified", "corrected"}:
        return "doi:" + doi.lower().removeprefix("https://doi.org/")
    # ACL PDF and its landing page identify one published source manifestation.
    url = checks.normalized_url(url)
    if url and "aclanthology.org/" in url:
        url = re.sub(r"\.pdf$", "", url)
    return "url:" + str(url)


def plan():
    summary, aliases, _ = checks.baseline(ROOT)
    if summary["errors"]:
        raise ValueError(summary["errors"])
    if summary["canonical_records"] != 488 or summary["highest_lit_id"] != 640:
        raise ValueError("Plan requires unimported 488-record / max-ID-640 baseline")
    entries = tomllib.loads((ROOT / "papers.toml").read_text(encoding="utf-8"))["paper"]
    by_identity, by_key = {}, {e["key"]: e for e in entries}
    for entry in entries:
        # Existing source URL sets can be clusters: preserve each existing key.
        for url in checks.urls(entry):
            token = identity({**entry, "url": url})
            by_identity.setdefault(token, []).append(entry["key"])
    output = {"schema_version": 1, "batch": checks.BATCH, "model": "unspecified",
              "baseline": summary, "reports": [], "allocations": [],
              "policy": "Exact source routes/manifestations; arXiv revisions remain distinct. Existing IDs and gaps preserved. Privacy-excluded routes have sanitized placeholders. No primary reading by integration."}
    next_id = 641
    for name, title, report, audit, data in load():
        info = {"manifest": name, "manifest_sha256": digest(BATCH / name),
                "report_note": title, "report": report, "audit": audit,
                "denominators": data.get("counts", data.get("totals")),
                "rows": [], "citations": {}, "bibliography": {}, "supplements": {}}
        for kind in ("sources", "supplemental_sources"):
            for index, source in enumerate(data.get(kind, [])):
                token = identity(source)
                candidates = sorted(set(by_identity.get(token, [])))
                if len(candidates) > 1:
                    raise ValueError(f"Ambiguous exact identity {token}: {candidates}")
                if candidates:
                    key = candidates[0]
                    action = "reuse"
                else:
                    key = source["proposed_key"]
                    if key in by_key:
                        # Same suggested key for a distinct revision/route must split.
                        key += "-" + version(source)
                    if key in by_key:
                        key += f"-{next_id}"
                    entry = {"key": key, "lit_ids": [f"LIT-{next_id}"]}
                    by_key[key] = entry
                    output["allocations"].append({**entry, "identity": token,
                                                   "manifest": name, "kind": kind, "index": index})
                    next_id += 1
                    by_identity[token] = [key]
                    action = "new"
                target = {"key": key, "lit_id": by_key[key]["lit_ids"][0]}
                row = {"kind": kind, "index": index, "proposed_key": source["proposed_key"],
                       "identity": token, **target, "action": action,
                       "source_citation_ids": source.get("source_citation_ids", []),
                       "report_citation_ids": source.get("report_citation_ids", [])}
                info["rows"].append(row)
                for citation in source.get("report_citation_ids", []):
                    info["citations"].setdefault(str(citation), [])
                    if target not in info["citations"][str(citation)]:
                        info["citations"][str(citation)].append(target)
                for citation in source.get("source_citation_ids", []):
                    field = "bibliography" if kind == "sources" else "supplements"
                    info[field].setdefault(str(citation), [])
                    if target not in info[field][str(citation)]:
                        info[field][str(citation)].append(target)
                if kind == "supplemental_sources":
                    info["supplements"][source["proposed_key"]] = [target]
        for bib in data.get("bibliography", []):
            if bib["source_id"] not in info["bibliography"]:
                raise ValueError(f"Unmapped bibliography {name}:{bib['source_id']}")
        output["reports"].append(info)
    output["totals"] = {"new_records": len(output["allocations"]),
                        "reused_rows": sum(r["action"] == "reuse" for p in output["reports"] for r in p["rows"]),
                        "input_rows": sum(len(p["rows"]) for p in output["reports"]),
                        "new_id_range": ["LIT-641", f"LIT-{next_id - 1}"],
                        "canonical_records": 488 + len(output["allocations"]),
                        "lit_aliases": 492 + len(output["allocations"])}
    dump(BATCH / "catalogue-map.json", output)
    print(json.dumps(output["totals"]))


def safe_source(source):
    if not private(source):
        return source
    return {"proposed_key": source["proposed_key"],
            "title": "Privacy-excluded profile route", "authors": [],
            "source_citation_ids": source.get("source_citation_ids", []),
            "report_citation_ids": source.get("report_citation_ids", []),
            "verification": {"identity": "unresolvable", "access": "not_attempted_privacy"},
            "reading_scope": {"status": "unread", "sections": "No personal/profile content accessed."},
            "claim_checks": [], "privacy_limit": "Profile locator, query parameters and personal profile metadata withheld. Original citation position remains accounted; profile is not primary claim evidence."}


def verified_urls(source):
    if "verified_urls" in source:
        return source["verified_urls"]
    return list(dict.fromkeys(c.get("final_url", c.get("url")) for c in source.get("checked_urls", [])
                if c.get("outcome") == "body_retrieved"))


def toml(entry):
    def value(v):
        if isinstance(v, bool):
            return str(v).lower()
        return json.dumps(v, ensure_ascii=False)
    return "\n[[paper]]\n" + "\n".join(f"{k} = {value(v)}" for k, v in entry.items()) + "\n"


def citation(meta):
    """Canonical audited fields; the supplied bibliography stays in attribution."""
    return "; ".join([", ".join(meta.get("authors", [])) or "Authors not recorded",
                      meta["title"], meta.get("venue") or "Venue not recorded",
                      str(meta.get("year", "Year not recorded")),
                      meta.get("doi") or meta.get("url") or "Locator withheld/unknown"])


def apply():
    mapping = json.loads((BATCH / "catalogue-map.json").read_text(encoding="utf-8"))
    manifests = {n: d for n, _, _, _, d in load()}
    if any(digest(BATCH / p["manifest"]) != p["manifest_sha256"] for p in mapping["reports"]):
        raise ValueError("Manifest changed after allocation; inspect before replanning")
    entries = tomllib.loads((ROOT / "papers.toml").read_text(encoding="utf-8"))["paper"]
    if len(entries) != 488:
        raise ValueError("Already imported or baseline changed")
    # Disposable, ignored byte copies support exact input/prefix comparisons.
    scratch = ROOT / "corpus" / "r1-r2-integration-owned"
    if scratch.exists():
        raise ValueError("Owned scratch already exists; inspect it before continuing")
    protected = [ROOT / "papers.toml", *sorted((ROOT / "meta").glob("*.json")),
                 *sorted((ROOT / "wiki").rglob("*.md")), *sorted((ROOT / "literature").rglob("*.md"))]
    protected += [p for p in ROOT.rglob("*.md") if p.parent.name.startswith("2026-")]
    protected += [BATCH / name for name in manifests]
    for path in dict.fromkeys(protected):
        dest = scratch / "before" / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(path.read_bytes())
    by_key = {e["key"]: e for e in entries}
    metas = {k: json.loads((ROOT / "meta" / f"{k}.json").read_text(encoding="utf-8")) for k in by_key}
    allocated = {a["key"]: a for a in mapping["allocations"]}
    added = []
    for report in mapping["reports"]:
        data = manifests[report["manifest"]]
        for row in report["rows"]:
            source = safe_source(data[row["kind"]][row["index"]])
            key = row["key"]
            attribution = {"report": f"{checks.BATCH}/{report['report']}",
                           "audit_file": f"literature/{report['audit']}",
                           "manifest": f"{checks.BATCH}/{report['manifest']}",
                           "manifest_row": {"kind": row["kind"], "index": row["index"]},
                           "lit_id": row["lit_id"], "source_citation_ids": row["source_citation_ids"],
                           "report_citation_ids": row["report_citation_ids"],
                           "checked_date": source.get("checked_date", "2026-10-19"),
                           "source_entry": source,
                           "integration_scope": "Imported audit attribution only; no fresh retrieval, reading or claim verification."}
            if key not in metas:
                url = source.get("url")
                scholarly = bool(source.get("arxiv") or source.get("doi") or
                    re.search(r"arxiv.org/|aclanthology.org/|proceedings.mlr.press/|paper_files/paper/|pmc.ncbi.nlm.nih.gov/articles/", url or ""))
                entry = {"key": key, "area": AREA, "title": source["title"],
                         "source_type": "paper" if scholarly and not private(source) else "document",
                         "lit_ids": [row["lit_id"]]}
                for field in ("authors", "year", "venue", "doi", "url"):
                    if source.get(field) is not None:
                        entry[field] = source[field]
                entry["source_urls"] = list(dict.fromkeys([url] if url else []))
                entry["verified_urls"] = verified_urls(source)
                entry["checked_date"] = source.get("checked_date", "2026-10-19")
                entry["identity_verified"] = source.get("verification", {}).get("identity") in {"verified", "corrected"}
                scope = source.get("reading_scope", {})
                status = scope.get("status", "unread") if isinstance(scope, dict) else source.get("reading_status", "unread")
                meta = {**entry, "schema_version": 1, "status": status,
                        "read": scope, "evidence_scope": "Exact imported audit scope below; no new primary reading by integration.",
                        "fullcitation": citation(entry),
                        "summary": source.get("source_claim_assessment") or "See separate report attributions for audited findings and limits.",
                        "claims": source.get("claim_checks", []), "verification": source.get("verification", {}),
                        "report_attributions": [],
                        "primary_papers": [], "enrichment": {}}
                arxiv = re.search(r"(?:arxiv.org/(?:abs|html|pdf)/|arXiv:|^)(\d{4}\.\d{4,5})", source.get("arxiv") or url or "")
                if arxiv and entry["identity_verified"]:
                    meta["primary_papers"] = [{"key": "arxiv-" + arxiv[1], "title": source["title"], "urls": [url] if url else [], "identifiers": ["arxiv:" + arxiv[1]]}]
                elif source.get("doi") and entry["identity_verified"]:
                    doi = source["doi"].lower().removeprefix("https://doi.org/")
                    if doi.startswith("10.48550/arxiv."):
                        meta["primary_papers"] = [{"key": "arxiv-" + doi.split("arxiv.")[1], "title": source["title"], "urls": [url] if url else [], "identifiers": ["arxiv:" + doi.split("arxiv.")[1]]}]
                    else:
                        meta["primary_papers"] = [{"key": "doi-" + doi, "title": source["title"], "urls": [url] if url else [], "identifiers": ["doi:" + doi]}]
                metas[key] = meta
                by_key[key] = entry
                added.append(entry)
            metas[key].setdefault("report_attributions", []).append(attribution)
    for key, meta in metas.items():
        original = ROOT / "meta" / f"{key}.json"
        if key in allocated or meta != json.loads(original.read_text(encoding="utf-8")):
            dump(original, meta)
    with (ROOT / "papers.toml").open("ab") as handle:
        handle.write(("\n# R1/R2 completed audit integration; supplied model unspecified.\n" + "".join(toml(e) for e in added)).encode("utf-8"))
    # Generate live headers only for new notes. Existing original notes stay byte-exact.
    for entry in added:
        meta = metas[entry["key"]]
        path = ROOT / "wiki" / "papers" / AREA / f"{entry['key']}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        ids = json.dumps(entry["lit_ids"])
        front = f"---\nkey: {entry['key']}\naliases: {ids}\nstatus: {meta['status']}\nread: []\nrelevance: useful\ndmw: []\nlit_ids: {ids}\ntags: [{AREA}]\n---\n"
        block = f"<!-- meta -->\n{notes.header(meta, entry)}\n<!-- /meta -->\n\n"
        body = "## Read record\n\nImported audit scope (not new reading):\n\n```json\n" + json.dumps(meta["read"], ensure_ascii=False, indent=2) + "\n```\n\n"
        body += "\n\n".join(f"## {section}\n" for section in notes.SECTIONS[1:])
        body += "\n\n## Report provenance\n\n" + "\n".join(
            f"- [{a['manifest']} row {a['manifest_row']['index'] + 1}](../../../{a['manifest']}) · [authored audit](../../../{a['audit_file']}); source citations {json.dumps(a['source_citation_ids'])}; report citations {json.dumps(a['report_citation_ids'])}."
            for a in meta["report_attributions"]) + "\n"
        notes.write_exact(path, front + block + body)
    # Exercise the existing generator against a complete scratch copy. It is allowed
    # to update old headers there, while live old note bytes remain untouched.
    import shutil
    generated = scratch / "generated"
    for name in ("papers.toml", "meta", "wiki"):
        source = ROOT / name
        if source.is_dir():
            shutil.copytree(source, generated / name)
        else:
            generated.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, generated / name)
    notes.AREAS[AREA] = "Agent skills and process learning"
    notes.main(generated)
    first = {p.relative_to(generated): p.read_bytes() for p in (generated / "wiki").rglob("*.md")}
    notes.main(generated)
    assert all((generated / p).read_bytes() == b for p, b in first.items()), "Non-idempotent notes"
    shutil.copy2(generated / "wiki" / "Papers by area.md", ROOT / "wiki" / "Papers by area.md")
    alias_lines = ["# LIT aliases", "", "Every allocated ID maps to one canonical source note. ID gaps are preserved.", "", "| LIT ID | Canonical source |", "|---|---|"]
    for alias, key in sorted(((a, e["key"]) for e in by_key.values() for a in e["lit_ids"]), key=lambda x: int(x[0][4:])):
        alias_lines.append(f"| {alias} | [[{key}]] |")
    notes.write_exact(ROOT / "wiki" / "LIT aliases.md", "\n".join(alias_lines) + "\n")
    for report in mapping["reports"]:
        lines = ["# " + report["report_note"], "", "[[00 Index]] · [[Agent skills and process learning]]", "",
                 f"[Unchanged report](../../{checks.BATCH}/{report['report']}) · [Completed audit](../../literature/{report['audit']}) · [Citation map](../../{checks.BATCH}/catalogue-map.json)", "",
                 "Supplied model: unspecified. Checked 2026-10-19 UTC; 2026-10-20 is the source label. Imported audit scope only; no fresh retrieval, primary reading or experiment by integration.", "",
                 "## Source and claim denominators", "", "These are separate, overlapping units. Identity verification does not establish claim support. Bibliography clusters split into their actual source routes; failed routes remain distinct from supplemental primary evidence.", "", "```json", json.dumps(report["denominators"], ensure_ascii=False, indent=2), "```", "",
                 "## Citation traceability", "", "| Citation | Canonical source / LIT ID |", "|---|---|"]
        for label, targets in report["bibliography"].items():
            lines.append("| " + label + " | " + ", ".join(f"[[{t['key']}|{t['lit_id']}]]" for t in targets) + " |")
        if report["manifest"].startswith("gemini-"):
            lines += ["", "## Numbered report citations", "", "| Citation | Canonical source / LIT ID |", "|---|---|"]
            for label, targets in sorted(report["citations"].items(), key=lambda x: int(x[0])):
                lines.append("| " + label + " | " + ", ".join(f"[[{t['key']}|{t['lit_id']}]]" for t in targets) + " |")
        lines += ["", "## Evidence limits", "", "Exact verdicts, passages, versions, access outcomes and reading scopes remain in the completed audit and per-source metadata report_attributions. No verdict is aggregated across reports. Inaccessible routes do not establish fabrication. Privacy-excluded profiles retain citation-position placeholders with no profile metadata or locator. Proposed DMW policies remain proposals.", ""]
        notes.write_exact(ROOT / "wiki" / "research" / f"{report['report_note']}.md", "\n".join(lines))
    notes.write_exact(ROOT / "wiki" / "Agent skills and process learning.md", "# Agent skills and process learning\n\n[[00 Index]] · [[Papers by area]]\n\nCompleted source and claim audits, imported without new primary reading or project decisions:\n\n" + "\n".join(f"- [[{p['report_note']}]]" for p in mapping["reports"]) + "\n\n[Complete citation allocation map](../2026-10-20-r1-r2/catalogue-map.json). Source routes, bibliography entries, claim bundles and scholarly components have separate denominators.\n")
    print(json.dumps(mapping["totals"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--plan", action="store_true")
    group.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    plan() if args.plan else apply()

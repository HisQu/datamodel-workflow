# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a19d9d-f145-73fd-a634-177d459e6a1c"
# name = "consolidate_competency_questions"
# description = "Tell what a change set does to the data model's competency questions: changed, dropped, asked already, a possible duplicate, or new."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "consolidate_competency_questions"
# description = "Zeigt, was ein Änderungssatz mit den Kompetenzfragen des Datenmodells macht: geändert, entfernt, schon gestellt, mögliche Dublette oder neu."
#
# [inputs.coverage]
# accepts = ["text"]
# required = false
# description = "An answer that ends with the question coverage record, one fenced json block."
#
# [inputs.current]
# accepts = ["check_report"]
# required = true
# description = "The checks of the data model version the Run is bound to, before the change."
#
# [inputs.proposed]
# accepts = ["check_report"]
# required = true
# description = "The checks of the proposed change set's head."
#
# [parameters.similarity]
# type = "number"
# minimum = 0.5
# maximum = 1
# default = 0.7
#
# [outputs.matches]
# kind = "item_refs"
# description = "The questions a proposed one repeats or may duplicate, most alike first."
#
# [outputs.report]
# kind = "check_report"
# description = "One result per changed or suggested question: how it relates to the questions the data model has."
#
# [limits]
# timeout_seconds = 60
# memory_megabytes = 256
# output_megabytes = 4
# ///
# /// script
# requires-python = "==3.12.*"
# dependencies = []
# [tool.uv]
# exclude-newer = "2026-10-20T00:00:00Z"
# ///

# Consolidation of competency questions (workflow-design-proposal.md 0.4, WI-8.1), with no
# model call. A check report lists every question of the version it checked, each under its
# item version reference (`<item id>@<version>`) with its text (content/project/
# check_requests.py), so the two reports tell what a change set does:
# - a reference the current report lacks, of an item it has: an update, which keeps its ID;
# - of an item it lacks: a candidate;
# - an item of the current report the proposed one lacks: a dropped question.
# A candidate, and a question the coverage record suggests (no item yet), is compared with
# the current questions and the other candidates: the same normalised text is the same
# question, which should be a change of that one instead; text at least `similarity` alike
# (Dice over character trigrams) is a possible duplicate; any other is new.
# The coverage record (Modelling mode, step 8) is the last fenced json block of the answer
# given as `coverage`: `{"entries": [...], "questions": [{"question": <item ID> | null,
# "text", "origin", "answer", "by", "argument", "evidence", "check"}]}`. Each changed question
# it does not name fails, as does a row naming a question the change set lacks, a row whose
# `check` claims a pass its check did not give, and a record that is missing or not JSON.
# Wording alone never decides that two questions mean the same, so nothing is merged, staged
# or changed here: the report flags, and the reviewer decides.

import json
import re
import unicodedata

from dmw_tool_sdk import read_request, write_result

QUESTION = "competency_question"
RUN = "run"
COVERAGE = "coverage"
SUGGESTED = "suggested_by_agent"
MAXIMUM_LABEL = 500
MAXIMUM_SNIPPET = 2000
FENCED_JSON = re.compile(r"```json[ \t]*\r?\n(.*?)\r?\n```", re.DOTALL)


def normalised(text):
    words = re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold())
    return " ".join(words)


def trigrams(text):
    padded = f" {normalised(text)} "
    return {padded[index:index + 3] for index in range(len(padded) - 2)}


def alike(first, second):
    """Dice's coefficient over character trigrams: 1 for the same words in the same order."""
    a, b = trigrams(first), trigrams(second)
    return 2 * len(a & b) / (len(a) + len(b)) if a and b else 0.0


def item_of(reference):
    return reference.split("@", 1)[0]


def questions(report, name):
    if not isinstance(report, dict) or not isinstance(report.get("results"), list):
        raise ValueError(f"Input '{name}' is no check report with results.")
    found = []
    for result in report["results"]:
        if not isinstance(result, dict):
            raise ValueError(f"Input '{name}' holds a result that is no object.")
        if result.get("kind") != QUESTION:
            continue
        reference, title = result.get("check_id"), result.get("title")
        if not isinstance(reference, str) or "@" not in reference or not isinstance(title, str):
            raise ValueError(f"Input '{name}' names a question without its reference or text.")
        found.append(result)
    return found


def refused(report):
    """The reason a report checked nothing, if the whole run could not run."""
    for result in report.get("results", []):
        if isinstance(result, dict) and result.get("kind") == RUN:
            return str(result.get("summary") or "The checks could not run.")
    return None


def coverage_rows(answer):
    """The rows of the last fenced json block of `answer`, or None if there is no record."""
    blocks = FENCED_JSON.findall(answer)
    if not blocks:
        return None
    try:
        record = json.loads(blocks[-1])
    except json.JSONDecodeError:
        return None
    rows = record.get("questions") if isinstance(record, dict) else None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return None
    return rows


def relation(title, own, existing, candidates, similarity):
    """How a question's text relates to the current questions and the other candidates: its
    kind, findings and links."""
    kind, findings, links = "new", [], []
    for other in existing:
        score = alike(title, other["title"])
        if normalised(title) == normalised(other["title"]):
            kind, rule, score = "same_question", "same_question", 1.0
            message = (
                f"The data model asks this already as {other['check_id']}: change that question "
                "instead of adding a new one."
            )
        elif score >= similarity:
            kind = kind if kind == "same_question" else "possible_duplicate"
            rule, message = "possible_duplicate", f"May ask what {other['check_id']} asks ({score:.2f} alike)."
        else:
            continue
        findings.append(finding(message, other["check_id"], rule))
        links.append(link(other, score, rule, title))
    for other in candidates:
        if other["check_id"] == own:
            continue
        score = alike(title, other["title"])
        if score >= similarity:
            kind = kind if kind == "same_question" else "possible_duplicate"
            message = f"May ask what the proposed {other['check_id']} asks ({score:.2f} alike)."
            findings.append(finding(message, other["check_id"], "possible_duplicate"))
            links.append(link(other, score, "possible_duplicate", title))
    return kind, findings, links


def consolidate(proposed, current, coverage, similarity):
    reason = refused(proposed) or refused(current)
    if reason is not None:
        return {"status": "cannot_run", "summary": reason, "results": []}, []
    existing = questions(current, "current")
    known = {result["check_id"] for result in existing}
    existing_items = {item_of(result["check_id"]): result for result in existing}
    asked = questions(proposed, "proposed")
    asked_items = {item_of(result["check_id"]): result for result in asked}
    changed = [result for result in asked if result["check_id"] not in known]
    candidates = [result for result in changed if item_of(result["check_id"]) not in existing_items]
    rows = coverage_rows(coverage) if coverage is not None else None
    named = {row.get("question") for row in rows or []}
    results, matches = [], []
    for dropped in existing:
        if item_of(dropped["check_id"]) not in asked_items:
            message = "The change set drops this question: keep it open, or say why it goes."
            results.append(result_of(dropped, "dropped", [finding(message, None, "dropped")], message))
    for question in changed:
        updated = existing_items.get(item_of(question["check_id"]))
        if updated is not None:
            kind, findings, links = "update", [], []
            summary = f"Changes {updated['check_id']}; it keeps its ID."
        else:
            kind, findings, links = relation(
                question["title"], question["check_id"], existing, candidates, similarity
            )
            summary = "A new question." if kind == "new" else first_message(findings, kind)
        if rows is not None and item_of(question["check_id"]) not in named:
            findings.append(finding("The coverage record does not name this question.", None, "not_covered"))
        results.append(result_of(question, kind, findings, summary))
        matches.extend(links)
    if coverage is not None:
        results.extend(coverage_results(rows, asked_items, existing, candidates, similarity, matches))
    counts = {}
    for result in results:
        counts[result["consolidation"]] = counts.get(result["consolidation"], 0) + 1
    words = {
        "new": "new",
        "update": "changed",
        "same_question": "asked already",
        "possible_duplicate": "possible duplicates",
        "dropped": "dropped",
        COVERAGE: "coverage record",
    }
    parts = [f"{words[kind]}: {counts[kind]}" for kind in words if kind in counts]
    summary = f"{'; '.join(parts)}. Nothing was merged." if results else "No question changed."
    report = {
        "status": "fail" if any(result["status"] == "fail" for result in results) else "pass",
        "summary": summary,
        "change_set_id": proposed.get("change_set_id"),
        "version": proposed.get("version"),
        "current_version": current.get("version"),
        "results": results,
    }
    matches.sort(key=lambda row: (-row["score"], row["ref"], row["snippet"]))
    return report, matches


def coverage_results(rows, asked_items, existing, candidates, similarity, matches):
    """The coverage record's own result, and one result per question it suggests."""
    if rows is None:
        message = "The answer ends with no coverage record a json block holds."
        return [coverage_result([finding(message, None, "no_record")], message)]
    findings, suggested = [], []
    for index, row in enumerate(rows, start=1):
        item = row.get("question")
        if item is None:
            text = row.get("text")
            if not isinstance(text, str) or not text.strip():
                findings.append(finding(f"Row {index} suggests a question without its text.", None, "no_text"))
                continue
            own = f"suggested-{len(suggested) + 1}"
            kind, found, links = relation(text, own, existing, candidates, similarity)
            summary = "Suggested by the agent; the reviewer adds it if it belongs." if kind == "new" \
                else first_message(found, kind)
            question = {"check_id": own, "title": text, "status": "not_checked"}
            suggested.append(result_of(question, kind, found, summary, origin=SUGGESTED))
            matches.extend(links)
            continue
        checked = asked_items.get(item)
        if checked is None:
            findings.append(finding("The record names a question the change set does not have.", item, "unknown_question"))
        elif row.get("check") == "pass" and checked.get("status") != "pass":
            message = f"The record says pass; the check says {checked.get('status')}."
            findings.append(finding(message, checked["check_id"], "check_claim"))
    summary = f"{len(rows)} rows, {len(suggested)} suggested by the agent."
    return [coverage_result(findings, summary), *suggested]


def coverage_result(findings, summary):
    return {
        "check_id": COVERAGE,
        "kind": COVERAGE,
        "status": "fail" if findings else "pass",
        "title": "Question coverage record",
        "consolidation": COVERAGE,
        "summary": summary,
        "cannot_run_reason": None,
        "finding_count": len(findings),
        "findings": findings,
        "rule_set": None,
    }


def first_message(findings, rule):
    return next(found["message"] for found in findings if found["rule"] == rule)


def result_of(question, kind, findings, summary, origin="change_set"):
    """One question's result: how it relates to the data model's questions, and its check."""
    check_status = str(question.get("status"))
    return {
        "check_id": question["check_id"],
        "kind": QUESTION,
        "status": "fail" if findings else "pass",
        "title": question["title"],
        "consolidation": kind,
        "origin": origin,
        "check_status": check_status,
        "summary": f"{summary} Its check: {check_status}.",
        "cannot_run_reason": None,
        "finding_count": len(findings),
        "findings": findings,
        "rule_set": None,
    }


def finding(message, focus, rule):
    severity = "violation" if rule in {"same_question", "check_claim", "no_record"} else "warning"
    return {"message": message, "severity": severity, "focus": focus, "rule": rule}


def link(other, score, rule, title):
    words = "Asked already by" if rule == "same_question" else "May be duplicated by"
    return {
        "ref": other["check_id"],
        "score": round(score, 4),
        "refers_to": "item",
        "label": other["title"][:MAXIMUM_LABEL],
        "snippet": f"{words}: {title}"[:MAXIMUM_SNIPPET],
    }


def main():
    request = read_request()
    inputs = request["inputs"]
    coverage = inputs.get("coverage")
    if coverage is not None and not isinstance(coverage, str):
        raise ValueError("Input 'coverage' is no text.")
    report, matches = consolidate(
        inputs["proposed"], inputs["current"], coverage, request["parameters"]["similarity"]
    )
    write_result({"report": report, "matches": matches})


if __name__ == "__main__":
    main()

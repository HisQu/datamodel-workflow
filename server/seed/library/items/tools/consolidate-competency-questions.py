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
# description = "A coverage record that names each question it covers by its item ID."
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
# description = "One result per proposed question: how it relates to the questions the data model has."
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
# check_requests.py), so the two reports tell what a change set proposes:
# - a reference the current report lacks, of an item it has: an update, which keeps its ID;
# - of an item it lacks: a candidate. Its normalised text equal to a current question's is
#   the same question, which should be an update of that question instead; text at least
#   `similarity` alike (Dice over character trigrams) to a current question or to another
#   candidate is a possible duplicate; any other is a new question, with the status its check
#   gave it ("not_checked" while it has no query or expected answer);
# - an item of the current report the proposed one lacks: a dropped question.
# Wording alone never decides that two questions mean the same, so nothing is merged or
# changed here: the report flags, and the curator, or the agent asked in Talk with the agent,
# decides. With a coverage record, each proposed question it does not name by item ID fails.

import re
import unicodedata

from dmw_tool_sdk import read_request, write_result

QUESTION = "competency_question"
RUN = "run"
MAXIMUM_LABEL = 500
MAXIMUM_SNIPPET = 2000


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


def consolidate(proposed, current, coverage, similarity):
    reason = refused(proposed) or refused(current)
    if reason is not None:
        report = {"status": "cannot_run", "summary": reason, "results": []}
        return report, []
    existing = questions(current, "current")
    known = {result["check_id"] for result in existing}
    existing_items = {item_of(result["check_id"]): result for result in existing}
    asked = questions(proposed, "proposed")
    changed = [result for result in asked if result["check_id"] not in known]
    kept = {item_of(result["check_id"]) for result in asked}
    results, matches = [], []
    for dropped in existing:
        if item_of(dropped["check_id"]) not in kept:
            message = "The change set drops this question: keep it open, or say why it goes."
            results.append(result_of(dropped, "dropped", [finding(message, None, "dropped")], message))
    for candidate in changed:
        reference, title = candidate["check_id"], candidate["title"]
        findings = []
        updated = existing_items.get(item_of(reference))
        if updated is not None:
            kind, summary = "update", f"Updates {updated['check_id']}; it keeps its ID."
        else:
            kind, summary = "new", "A new question."
            for other in existing:
                score = alike(title, other["title"])
                if normalised(title) == normalised(other["title"]):
                    kind, rule = "same_question", "same_question"
                    message = (
                        f"The data model asks this already as {other['check_id']}: propose a "
                        "change to that question instead of a new one."
                    )
                elif score >= similarity:
                    if kind == "new":
                        kind = "possible_duplicate"
                    rule = "possible_duplicate"
                    message = f"May ask what {other['check_id']} asks ({score:.2f} alike)."
                else:
                    continue
                findings.append(finding(message, other["check_id"], rule))
                matches.append(match(other, 1.0 if rule == "same_question" else score, rule, title))
            for other in changed:
                if other is candidate or item_of(other["check_id"]) in existing_items:
                    continue
                score = alike(title, other["title"])
                if score >= similarity:
                    if kind == "new":
                        kind = "possible_duplicate"
                    message = f"May ask what the proposed {other['check_id']} asks ({score:.2f} alike)."
                    findings.append(finding(message, other["check_id"], "possible_duplicate"))
                    matches.append(match(other, score, "possible_duplicate", title))
        if coverage is not None and item_of(reference) not in coverage:
            findings.append(
                finding("The coverage record does not name this question.", None, "not_covered")
            )
        if kind not in {"new", "update"}:
            summary = next(found["message"] for found in findings if found["rule"] == kind)
        results.append(result_of(candidate, kind, findings, summary))
    counts = {}
    for result in results:
        counts[result["consolidation"]] = counts.get(result["consolidation"], 0) + 1
    words = {
        "new": "new",
        "update": "changed",
        "same_question": "asked already",
        "possible_duplicate": "possible duplicates",
        "dropped": "dropped",
    }
    parts = [f"{counts[kind]} {words[kind]}" for kind in words if kind in counts]
    summary = (
        f"{len(results)} questions changed: {', '.join(parts)}. Nothing was merged."
        if results
        else "The change set changes no question."
    )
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


def result_of(question, kind, findings, summary):
    """One question's result: how it relates to the data model's questions, and its check."""
    check_status = str(question.get("status"))
    return {
        "check_id": question["check_id"],
        "kind": QUESTION,
        "status": "fail" if findings else "pass",
        "title": question["title"],
        "consolidation": kind,
        "check_status": check_status,
        "summary": f"{summary} Its check: {check_status}.",
        "cannot_run_reason": None,
        "finding_count": len(findings),
        "findings": findings,
        "rule_set": None,
    }


def finding(message, focus, rule):
    severity = "violation" if rule == "same_question" else "warning"
    return {"message": message, "severity": severity, "focus": focus, "rule": rule}


def match(other, score, rule, candidate_title):
    words = "Asked already by" if rule == "same_question" else "May be duplicated by"
    return {
        "ref": other["check_id"],
        "score": round(score, 4),
        "refers_to": "item",
        "label": other["title"][:MAXIMUM_LABEL],
        "snippet": f"{words}: {candidate_title}"[:MAXIMUM_SNIPPET],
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

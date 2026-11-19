# /// dmw-tool
# format = "dmw-tool/1"
# item_id = "01a19d9d-f145-73fd-a634-177d459e6a1c"
# name = "consolidate_competency_questions"
# description = "Consolidate a change set's competency questions: a repeat of a question the data model asks goes, possible duplicates are flagged, the rest are new."
# runtime = "python"
# model_use = "none"
#
# [translations."de"]
# name = "consolidate_competency_questions"
# description = "Führt die Kompetenzfragen eines Änderungssatzes zusammen: eine Wiederholung einer Frage des Datenmodells entfällt, mögliche Dubletten werden markiert, die übrigen sind neu."
# input_labels = {"candidates" = "Vorgeschlagene Änderung", "existing" = "Vorhandene Fragen"}
# input_descriptions = {"candidates" = "Die Änderung, deren neue und geänderte Kompetenzfragen geprüft werden.", "existing" = "Die Kompetenzfragen, die das Datenmodell bereits stellt."}
# setting_labels = {"coverage" = "Fragenliste", "similarity" = "Ähnlichkeitsschwelle"}
# setting_descriptions = {"coverage" = "Ob die Liste des Agenten mit den Fragen, die die Änderung abdeckt, geprüft wird: bei required muss die Änderung die Liste enthalten, jede neue oder geänderte Frage, die sie nicht nennt, wird markiert, und eine dort vorgeschlagene Frage wird vorgeschlagen, sofern sie keine wiederholt; bei none wird die Liste nicht gelesen.", "similarity" = "Wie ähnlich sich zwei Fragen sein müssen, von 0 bis 1, um als mögliche Dubletten zu gelten."}
# output_labels = {"consolidated" = "Vorgeschlagene Bearbeitungen", "matches" = "Ähnliche Fragen", "report" = "Bericht"}
# output_descriptions = {"consolidated" = "Die für die Änderung vorgeschlagenen Bearbeitungen: eine Frage, die das Datenmodell schon stellt, wird entfernt, und die vom Agenten vorgeschlagenen Fragen werden ergänzt; nichts wird übernommen.", "matches" = "Die Fragen des Datenmodells und die anderen Fragen derselben Änderung, die eine neue wiederholt oder doppeln könnte, die ähnlichsten zuerst.", "report" = "Für jede neue oder geänderte Frage, wie sie sich zu den Fragen des Datenmodells und zu den anderen Fragen der Änderung verhält."}
#
# [inputs.candidates]
# label = "Proposed change"
# accepts = ["change_set"]
# required = true
# description = "The change whose new and changed competency questions are checked."
#
# [inputs.existing]
# label = "Existing questions"
# accepts = ["text_units"]
# required = true
# description = "The competency questions the data model already asks."
#
# [parameters.coverage]
# label = "Question list"
# type = "enum"
# values = ["none", "required"]
# default = "none"
# description = "Whether the agent's list of the questions the change covers is checked: with required, the change must hold the list, every new or changed question it does not name is flagged, and a question the agent suggests there is proposed unless it repeats one; with none, the list is not read."
#
# [parameters.similarity]
# label = "Similarity threshold"
# type = "number"
# minimum = 0.5
# maximum = 1
# default = 0.7
# description = "How alike two questions must be, from 0 to 1, to count as possible duplicates."
#
# [outputs.consolidated]
# label = "Proposed edits"
# kind = "change_set"
# description = "The edits proposed for the change: a question the data model already asks is removed, and the agent's suggested questions are added; nothing is merged."
#
# [outputs.matches]
# label = "Similar questions"
# kind = "item_refs"
# description = "The questions of the data model, and the other questions in the same change, that a new one repeats or may duplicate, most alike first."
#
# [outputs.report]
# label = "Report"
# kind = "check_report"
# description = "For each new or changed question, how it relates to the data model's questions and to the change's other questions."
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
# model call. It reads the change set it is given, with the items it changes at its head
# (G-C1), and the data model's questions (`competency_questions@1`), and stages a revision of
# that change set, which DMW commits there with its checks run again; it merges nothing.
# - A question the change set adds with the text of a question the data model asks (the same
#   normalised words) is that question: the candidate is removed, so the data model's question
#   stands with its ID ("Gives a candidate that matches an existing question that question's
#   ID", 0.4).
# - Text at least `similarity` alike (Dice over character trigrams) is a possible duplicate:
#   flagged, never merged; wording alone never decides that two questions mean the same.
# - The rest are new questions, "not checked" until they have a query and an expected answer.
# - A changed question keeps its ID; a dropped one is shown with its reason to decide.
# With `coverage` required (Modelling mode, step 9), the change set holds propose's question
# coverage record, an artifact of schema `dmw-question-coverage/1` that DMW checked when it was
# committed. Each changed question it does not name is a finding, as is a row naming a question
# neither the change set nor the data model has, and a missing record. A question the agent
# suggests (a row without an item) is consolidated like a candidate and, unless it repeats one,
# staged as a new question tagged `suggested-by-agent`.

import re
import unicodedata

from dmw_tool_sdk import read_request, write_result

QUESTION = "competency_question"
ARTIFACT = "artifact"
COVERAGE_SCHEMA = "dmw-question-coverage/1"
COVERAGE = "coverage"
SUGGESTED = "suggested_by_agent"
SUGGESTED_TAG = "suggested-by-agent"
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


def existing_questions(units):
    """The data model's questions: each unit's question version and its text."""
    found = []
    for unit in units:
        reference, text = unit.get("unit"), unit.get("text")
        if not isinstance(reference, str) or "@" not in reference or not isinstance(text, str):
            raise ValueError("Input 'existing' holds a unit without its question version or text.")
        found.append({"check_id": reference, "title": text, "content": None})
    return found


def items_of(change_set):
    if not isinstance(change_set, dict) or not isinstance(change_set.get("items"), list):
        raise ValueError("Input 'candidates' is no change set with its items.")
    return [item for item in change_set["items"] if isinstance(item, dict)]


def changed_questions(items):
    found = []
    for item in items:
        content = item.get("content")
        if item.get("kind") != QUESTION or not isinstance(content, dict):
            continue
        found.append(
            {
                "check_id": item.get("ref") or item["item_id"],
                "item_id": item["item_id"],
                "title": str(content.get("question", "")),
                "change": item.get("change"),
                "content": content,
            }
        )
    return found


def coverage_rows(items):
    """The rows of the change set's coverage record, or None if it holds none."""
    for item in items:
        content = item.get("content")
        if (
            item.get("kind") == ARTIFACT
            and item.get("change") != "removed"
            and isinstance(content, dict)
            and content.get("schema") == COVERAGE_SCHEMA
        ):
            record = content.get("content")
            rows = record.get("questions") if isinstance(record, dict) else None
            return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []
    return None


def relation(title, own, existing, candidates, similarity):
    """How a question relates to the data model's questions and the other candidates."""
    kind, findings, links = "new", [], []
    for other in existing:
        score = alike(title, other["title"])
        if normalised(title) == normalised(other["title"]):
            kind, rule, score = "same_question", "same_question", 1.0
            message = f"The data model asks this already as {other['check_id']}."
        elif score >= similarity:
            kind = kind if kind == "same_question" else "possible_duplicate"
            rule = "possible_duplicate"
            message = f"May ask what {other['check_id']} asks ({score:.2f} alike)."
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


def consolidate(change_set, units, coverage, similarity):
    existing = existing_questions(units)
    existing_items = {item_of(question["check_id"]) for question in existing}
    items = items_of(change_set)
    changed = changed_questions(items)
    added = [question for question in changed if question["change"] == "added"]
    rows = coverage_rows(items) if coverage == "required" else None
    named = {row.get("question") for row in rows or []}
    # A suggestion a run before this one staged is named by its words, as the record holds it.
    suggested_words = {normalised(str(row.get("text", ""))) for row in rows or [] if row.get("question") is None}
    edits, results, matches = [], [], []
    for question in changed:
        if question["change"] == "removed":
            message = "The change set drops this question: keep it open, or say why it goes."
            results.append(result_of(question, "dropped", [finding(message, None, "dropped")], message))
            continue
        if question["change"] == "modified" or question["item_id"] in existing_items:
            kind, findings, links, summary = "update", [], [], "A changed question; it keeps its ID."
        else:
            kind, findings, links = relation(question["title"], question["check_id"], existing, added, similarity)
            summary = "A new question."
            if kind == "same_question":
                edits.append({"operation": "remove", "kind": QUESTION, "item_id": question["item_id"]})
                summary = first_message(findings, kind) + " The repeat was taken out of the change set."
            elif kind == "possible_duplicate":
                summary = first_message(findings, kind) + " Both stay; the reviewer decides."
        covered = question["item_id"] in named or normalised(question["title"]) in suggested_words
        if coverage == "required" and kind != "same_question" and not covered:
            findings.append(finding("The coverage record does not name this question.", None, "not_covered"))
        results.append(result_of(question, kind, findings, summary))
        matches.extend(links)
    if coverage == "required":
        results.extend(coverage_results(rows, changed, existing, added, similarity, edits, matches))
    counts = {}
    for result in results:
        counts[result["consolidation"]] = counts.get(result["consolidation"], 0) + 1
    report = {
        "status": "fail" if any(result["status"] == "fail" for result in results) else "pass",
        "summary": (
            "; ".join(f"{kind}: {count}" for kind, count in sorted(counts.items()))
            + f". {len(edits)} edits staged; nothing merged."
        )
        if results
        else "No question changed.",
        "change_set_id": change_set.get("change_set_id"),
        "head": change_set.get("head"),
        "results": results,
    }
    consolidated = {"change_set_id": change_set["change_set_id"], "head": change_set["head"], "edits": edits}
    matches.sort(key=lambda row: (-row["score"], row["ref"], row["snippet"]))
    return consolidated, report, matches


def coverage_results(rows, changed, existing, added, similarity, edits, matches):
    if rows is None:
        message = "The change set holds no question coverage record."
        return [coverage_result([finding(message, None, "no_record")], message)]
    known = {question["item_id"] for question in changed} | {
        item_of(question["check_id"]) for question in existing
    }
    findings, suggested = [], []
    for row in rows:
        item = row.get("question")
        if item is None:
            text = str(row.get("text", ""))
            own = f"suggested-{len(suggested) + 1}"
            question = {"check_id": own, "title": text, "content": suggested_question(text)}
            kind, found, links = relation(text, own, existing, added, similarity)
            staged = next((other for other in added if normalised(other["title"]) == normalised(text)), None)
            if kind != "same_question" and staged is not None:
                # A run before this one staged it (the Talk loop reruns this step): it is that question.
                message = f"Staged already as {staged['check_id']}."
                found = [finding(message, staged["check_id"], "staged_already")]
                suggested.append(result_of(question, "staged_already", found, message + " Not staged again.", origin=SUGGESTED))
                continue
            if kind == "same_question":
                summary = first_message(found, kind) + " Not staged."
            else:
                edits.append({"operation": "create", "content": question["content"]})
                summary = "Suggested by the agent; staged as a new question."
            suggested.append(result_of(question, kind, found, summary, origin=SUGGESTED))
            matches.extend(links)
        elif item not in known:
            message = "The record names a question neither the change set nor the data model has."
            findings.append(finding(message, item, "unknown_question"))
    summary = f"{len(rows)} rows, {len(suggested)} suggested by the agent."
    return [coverage_result(findings, summary), *suggested]


def suggested_question(text):
    return {
        "kind": QUESTION,
        "question": text.strip(),
        "sparql": None,
        "example_answer": None,
        "expected_result": None,
        "tags": [SUGGESTED_TAG],
    }


def first_message(findings, rule):
    return next(found["message"] for found in findings if found["rule"] == rule)


def failing(findings):
    return any(found["severity"] != "info" for found in findings)


def coverage_result(findings, summary):
    return {
        "check_id": COVERAGE,
        "kind": COVERAGE,
        "status": "fail" if failing(findings) else "pass",
        "title": "Question coverage record",
        "consolidation": COVERAGE,
        "summary": summary,
        "cannot_run_reason": None,
        "finding_count": len(findings),
        "findings": findings,
        "rule_set": None,
    }


def check_status(content):
    """A question without a query and an expected result asks and checks nothing (D-2)."""
    checks = isinstance(content, dict) and content.get("sparql") and content.get("expected_result")
    return "to_check" if checks else "not_checked"


def result_of(question, kind, findings, summary, origin="change_set"):
    """One question's result: how it relates to the data model's questions."""
    status = check_status(question.get("content"))
    return {
        "check_id": question["check_id"],
        "kind": QUESTION,
        "status": "fail" if failing(findings) else "pass",
        "title": question["title"],
        "consolidation": kind,
        "origin": origin,
        "check_status": status,
        "summary": summary if status == "to_check" else f"{summary} Not checked: it has no query and expected answer yet.",
        "cannot_run_reason": None,
        "finding_count": len(findings),
        "findings": findings,
        "rule_set": None,
    }


def finding(message, focus, rule):
    severity = {"same_question": "info", "staged_already": "info", "no_record": "violation"}.get(rule, "warning")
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
    inputs, parameters = request["inputs"], request["parameters"]
    consolidated, report, matches = consolidate(
        inputs["candidates"], list(inputs["existing"]), parameters["coverage"], parameters["similarity"]
    )
    write_result({"consolidated": consolidated, "report": report, "matches": matches})


if __name__ == "__main__":
    main()

import { describe, expect, it } from "vitest";
import type { JsonObject } from "../api/http/jsonDecoding";
import { describeUiError, type CODES_WITH_UNWORDED_CASES } from "./errorDescriptions";
import { storedProblemError } from "./storedProblem";

/**
 * Spec: PRV-196: a way out is never hidden. The cases below say what to do only in the server's sentence, as the review
 * of 29 Dec found them, each with the facts its raise site sends. Until the page words a case, its sentence stands in
 * the open; once it does, the sentence folds.
 */
type Code = keyof typeof CODES_WITH_UNWORDED_CASES;
const CASES: Readonly<Record<Code, readonly (readonly [string, JsonObject])[]>> = {
  resource_already_exists: [
    ["invitations.py: an account with this email", { resource_kind: "account" }],
    ["invitations.py: a pending invitation", { resource_kind: "invitation" }],
    ["source_imports.py: another Workflow runs the uploads", { resource_kind: "upload_source", field: "workflow" }],
  ],
  invalid_value: [
    ["values.py: the form of an email address", { field: "email", rule: "format" }],
    ["values.py: control characters in a name", { field: "display_name", rule: "printable" }],
    ["external_connections/service.py: a used or expired attempt", { field: "state", rule: "one_time" }],
    ["external_connections/service.py: a refused authorization", { field: "code", rule: "accepted" }],
    ["external_connections/service.py: a connection that changed", { field: "state", rule: "current" }],
    ["uploads.py: too many files", { field: "upload", rule: "file_count", limit: 20000 }],
    ["uploads.py: too many folders", { field: "upload", rule: "folder_count", limit: 20000 }],
    ["uploads.py: paths nested too deeply", { field: "upload", rule: "path_segments", limit: 200000 }],
    ["resolution.py: questions ask about the term", { field: "resolution", used_by: ["fictional-question"] }],
    ["commands.py: corpora split differently, or two commands that clash", { field: "query" }],
    ["corpus_search_request.py: two kinds of scoring", { field: "scoring" }],
  ],
  content_limit_exceeded: [
    ["memories.py: no room", { setting: "threads.memories.maximum_active_personal_memories", limit: 200 }],
  ],
  capability_mismatch: [
    ["input_features.py: a host that runs no tools", { missing: ["tool_runs"], features: "tool_runs/2" }],
    ["input_features.py: a host that keeps no drafts", { missing: ["run_boxes"], features: "run_boxes/1" }],
    ["sessions.py: skill servers on an API-key route or outside the profile", { missing: ["skill_server:fictional"] }],
  ],
  agent_unavailable: [["input_features.py: a connector older than the input", { features: "step_instructions/1" }]],
  content_version_conflict: [
    ["change_set_inputs.py: a change set that moved on", { change_set_id: "fictional-change", head: "1111" }],
  ],
};

const isOpen = (code: string, details: JsonObject) =>
  describeUiError(storedProblemError({ code, detail: "What to do.", details })).unworded === true;

describe.each(Object.entries(CASES))("%s", (code, cases) => {
  it.each(cases)("keeps the way out visible or words it: %s", (_site, details) => {
    const { messageKey } = describeUiError(storedProblemError({ code, detail: "What to do.", details }));
    expect(isOpen(code, details)).toBe(messageKey === `errors.problem.${code}.message`);
  });

  it("is marked only while one of its cases has no words; then take it out of CODES_WITH_UNWORDED_CASES", () => {
    expect(cases.some(([, details]) => isOpen(code, details))).toBe(true);
  });
});

it("folds the sentence of a marked code's case that the text words", () => {
  expect(isOpen("invalid_value", { reason: "round_person_not_allowed" })).toBe(false);
  expect(isOpen("invalid_value", { field: "display_name", rule: "required" })).toBe(false);
  expect(isOpen("invalid_value", { field: "password", rule: "minimum_length", limit: 12 })).toBe(false);
  expect(isOpen("content_version_conflict", { change_set_id: "fictional-change" })).toBe(false);
});

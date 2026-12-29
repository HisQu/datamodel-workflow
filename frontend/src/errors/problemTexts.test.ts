import { describe, expect, it } from "vitest";
import { PROBLEM_CAUSE_VALUES, PROBLEM_STATUS } from "../api/generated/problemCodes";
import type { JsonObject } from "../api/http/jsonDecoding";
import i18n from "../i18n";
import { describeUiError, REASONS_WITH_OWN_TEXT, RESOURCE_KINDS_WITH_OWN_NOT_FOUND_TEXT } from "./errorDescriptions";
import { storedProblemError } from "./storedProblem";

/**
 * Spec: NFR-5 and architecture §7 (Texts): whatever the server's registry can answer with, a person reads a title and a
 * text in their language, every fact filled in; the server's English sentence is never either of them. The codes
 * and the causes' values come from the generated registry, so a new one is held to this without a line here.
 */
const ENGLISH = "The server's own sentence.";

/** What a problem of each code may carry that its text reads: a typed cause, a listed reason, a kind of record. */
const FACTS: Readonly<Record<string, readonly JsonObject[]>> = {
  agent_failed: [
    ...PROBLEM_CAUSE_VALUES.AgentFailureReason.flatMap((reason) =>
      PROBLEM_CAUSE_VALUES.UsageLimit.map((limit) => ({ reason, limit, agent_message: "Fictional words." })),
    ),
    ...PROBLEM_CAUSE_VALUES.SessionOpenStage.flatMap((stage) =>
      PROBLEM_CAUSE_VALUES.ProgramChoice.map((program_choice) => ({ reason: "error", stage, program_choice })),
    ),
  ],
  import_kind_mismatch: PROBLEM_CAUSE_VALUES.ImportFileKind.flatMap((upload_kind) =>
    PROBLEM_CAUSE_VALUES.ImportFileKind.map((workflow_kind) => ({ upload_kind, workflow_kind })),
  ),
  repository_reference_unreadable: [{ unread: "blob/main/core.ttl" }],
  resource_not_found: RESOURCE_KINDS_WITH_OWN_NOT_FOUND_TEXT.map((resource_kind) => ({ resource_kind })),
  turn_timed_out: [{ timeout_seconds: 600 }, { timeout_seconds: 600, draft_handed_in: false }],
  invalid_value: [{ rule: "required" }, { rule: "maximum_length", limit: 100 }, { rule: "minimum_length", limit: 12 }],
};
const NAMED = { name: "Fictional name", owning_project_id: "fictional-project", connector_id: "fictional-pc" };
/** The two facts a page fills with a component: a link to the project, the PC's name. */
const FILLED_BY_THE_PAGE = { pc: "PC", project: "Project" };

const ownReasonsOf = (code: string): readonly string[] =>
  (REASONS_WITH_OWN_TEXT as Readonly<Record<string, readonly string[]>>)[code] ?? [];

const factsOf = (code: string): readonly JsonObject[] => [
  ...(code === "repository_reference_unreadable" ? [] : [{}]),
  ...(FACTS[code] ?? []),
  ...ownReasonsOf(code).map((reason) => ({
    ...NAMED,
    reason,
  })),
];

describe.each(["en", "de"])("every code the server's registry has, in %s", (language) => {
  const t = i18n.getFixedT(language);

  it.each(Object.keys(PROBLEM_STATUS))("%s", (code) => {
    for (const details of factsOf(code)) {
      const said = describeUiError(storedProblemError({ code, detail: ENGLISH, details }));
      for (const key of [said.titleKey, said.messageKey]) {
        expect(i18n.exists(key, { lng: language, fallbackLng: [], ...said.messageValues }), key).toBe(true);
        const text = t(key, { ...said.messageValues, ...FILLED_BY_THE_PAGE });
        expect(text, key).not.toMatch(/\{\{|undefined|^$/);
        expect(text, key).not.toContain(ENGLISH);
      }
      expect(said.technicalDetail).toContain(ENGLISH);
    }
  });

  it("gives every reason with a text of its own that text, not its code's", () => {
    for (const code of Object.keys(REASONS_WITH_OWN_TEXT))
      for (const reason of ownReasonsOf(code)) {
        const { messageKey } = describeUiError(storedProblemError({ code, detail: "", details: { ...NAMED, reason } }));
        expect(messageKey).toBe(`errors.problem.${code}.reasons.${reason}.message`);
      }
  });
});

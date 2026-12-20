import { describe, expect, it } from "vitest";
import type { JsonObject } from "../../http/jsonDecoding";
import { JsonContractError } from "../../http/jsonDecoding";
import { itemEditAt } from "../../../features/processAuthoring/draft/itemEdits";
import { workflowDraft } from "../../../features/workflows/model/workflowDraft";
import { decodeProcessItemContent, decodeWorkflowContent } from "./processContentDecoders";

/** A fictional Workflow with every optional member the server may send set. */
const FULL_WORKFLOW: JsonObject = {
  kind: "workflow",
  name: "Fictional keep",
  description: "Keeps fictional passages.",
  structure: { kind: "sequence" },
  steps: [
    { key: "keep", role: "main", step: "step-keep@1", start: "automatic", input_bindings: {} },
    { key: "prepare", role: "input", workflow: "workflow-prepare@1" },
  ],
  exports: { kept: { from_step: "keep", part: "result" } },
  derived_from: ["workflow-older@1"],
  lifecycle: { state: "deprecated", replaced_by: "none" },
  kind_of: "workflow-general@1",
  types: ["dmwp:FictionalWorkflow"],
  declared_inputs: [
    {
      name: "passages",
      label: "Passages",
      description: "The passages to keep.",
      destination: "keep.passages",
      required: true,
      accepts: [],
    },
  ],
  purpose: "keep_memory",
  theme: "memories",
  translations: { de: { name: "Fiktiv festhalten", description: "Hält fiktive Textstellen fest." } },
  outcome_conditions: [
    { kind: "check_passes", step: "keep", part: "report" },
    { kind: "change_set_merged", step: "keep", part: "result" },
    { kind: "choice_made", step: "keep", choice: "keep" },
  ],
};

describe("decodeWorkflowContent", () => {
  // The editor saves what it decoded (ADR-0032 D8): a member dropped here is lost on save.
  it("keeps every unedited Workflow member when saving a start-policy edit", async () => {
    const content = workflowDraft(decodeWorkflowContent(FULL_WORKFLOW), {
      type: "setStart",
      key: "keep",
      start: "on_request",
    });
    const edit = await itemEditAt("fictional-project", null, { itemId: "fictional-workflow", base: null }, content);
    expect(edit).toEqual({
      operation: "create",
      intent: "new",
      item_id: "fictional-workflow",
      content: {
        ...FULL_WORKFLOW,
        steps: [
          { key: "keep", role: "main", step: "step-keep@1", start: "on_request", input_bindings: {} },
          { key: "prepare", role: "input", workflow: "workflow-prepare@1" },
        ],
      },
    });
  });
});

const PROCESS = "https://w3id.org/hisqu/dmw/process#";

/**
 * A fictional Workflow in ADR-0043's format: a use of a skeleton that wires one of its declared
 * inputs and binds two abstract steps (one binding with wires of its own, one without), a plain
 * use with neither, an optional abstract step of its own, a nested choice and abstract step texts.
 */
const NESTING_WORKFLOW: JsonObject = {
  kind: "workflow",
  name: "Fictional nesting",
  description: "Nests a fictional skeleton.",
  structure: { kind: "sequence" },
  steps: [
    { key: "intent", role: "main", step: "step-intent@1", start: "automatic", input_bindings: {} },
    {
      key: "develop",
      role: "main",
      workflow: "workflow-skeleton@1",
      input_bindings: { intent: { from_step: "intent", part: "result" } },
      definitions: {
        produce: { definition: "step-produce@1", input_bindings: { notes: { from_step: "intent", part: "notes" } } },
        review: { definition: "step-review@1" },
      },
    },
    { key: "plain", role: "input", workflow: "workflow-plain@1" },
    {
      key: "refine",
      role: "main",
      accepts: [`${PROCESS}StepDefinition`, `${PROCESS}Workflow`],
      required: false,
      start: "on_request",
      input_bindings: { draft: { from_step: "develop", part: "result" } },
      label: "Refine the result",
      description: "Refines what was developed.",
    },
  ],
  exports: { result: { from_step: "develop", part: "result" } },
  derived_from: null,
  translations: {
    de: {
      name: "Fiktiv einbetten",
      description: "Bettet ein fiktives Gerüst ein.",
      abstract_steps: { refine: { label: "Ergebnis verfeinern", description: "Verfeinert das Ergebnis." } },
    },
  },
  outcome_conditions: [{ kind: "choice_made", step: "develop", part: "decision", choice: "accept" }],
};

describe("decodeWorkflowContent with abstract steps (ADR-0043)", () => {
  // Spec: ADR-0032 D8, the editor keeps what it does not edit; ADR-0043's interface ledger, row "web app".
  it("keeps abstract steps, a use's wiring and bindings, a nested choice's part and abstract step texts when saving an edit", async () => {
    const content = workflowDraft(decodeWorkflowContent(NESTING_WORKFLOW), {
      type: "setStart",
      key: "intent",
      start: "on_request",
    });
    const edit = await itemEditAt("fictional-project", null, { itemId: "fictional-nesting", base: null }, content);
    const [intent, ...rest] = NESTING_WORKFLOW["steps"] as readonly JsonObject[];
    expect(edit).toEqual({
      operation: "create",
      intent: "new",
      item_id: "fictional-nesting",
      content: { ...NESTING_WORKFLOW, steps: [{ ...intent, start: "on_request" }, ...rest] },
    });
  });

  // Spec: ADR-0043 D2, an unset `input_bindings` or `definitions` is left out of the file, never written empty.
  it("leaves unset wiring and bindings out", () => {
    const steps = decodeWorkflowContent(NESTING_WORKFLOW).steps;
    expect(Object.keys(steps[2] ?? {}).sort()).toEqual(["key", "role", "workflow"]);
    const develop = steps[1];
    expect(
      develop !== undefined && "definitions" in develop ? Object.keys(develop.definitions?.["review"] ?? {}) : null,
    ).toEqual(["definition"]);
  });

  // Spec: workflowDraft, a removed step takes the bindings that named it; ADR-0043 B-6 (a wire names an earlier step) and D2 (an empty set is left out).
  it("takes a removed step's wires out of a use's wiring and bindings, leaving out what empties", () => {
    const removed = workflowDraft(decodeWorkflowContent(NESTING_WORKFLOW), { type: "remove", key: "intent" });
    expect(removed.steps[0]).toEqual({
      key: "develop",
      role: "main",
      workflow: "workflow-skeleton@1",
      definitions: { produce: { definition: "step-produce@1" }, review: { definition: "step-review@1" } },
    });
    expect(Object.keys(removed.steps[0] ?? {})).not.toContain("input_bindings");
  });

  // Spec: jsonDecoding rejects malformed API members; an abstract step's `required` is a boolean (ADR-0043 D1).
  it("rejects an abstract step without its required flag", () => {
    const [intent, develop, plain, refine] = NESTING_WORKFLOW["steps"] as readonly JsonObject[];
    const { required: _required, ...withoutRequired } = refine ?? {};
    expect(() =>
      decodeWorkflowContent({ ...NESTING_WORKFLOW, steps: [intent, develop, plain, withoutRequired] }),
    ).toThrow(JsonContractError);
  });
});

const STORED_MEMBERS = {
  description: "Describes fictional letters, including ä and preserved spacing. ",
  lifecycle: { state: "deprecated", reason: "Use the successor. ", replaced_by: "none" },
  kind_of: "0192f0e2-aaaa-7000-8000-000000000002@" + "b".repeat(40),
};

const STORED_CONTENTS = [
  {
    kind: "artifact",
    name: "Fictional letters",
    ...STORED_MEMBERS,
    media_type: "text/markdown",
    schema: "dmw-markdown/1",
    derived_from: ["source@1"],
    content: "Original **Markdown**.\n",
  },
  { kind: "prompt", name: "Fictional prompt", ...STORED_MEMBERS, text: "Read {letters}.\n" },
  {
    kind: "skill",
    name: "fictional-skill",
    ...STORED_MEMBERS,
    body: "Read the fictional letters.\n",
    files: [
      { path: "scripts/read", tool: "tool@1" },
      { path: "references/letters.md", artifact: { role: "letters" } },
    ],
  },
  // P-21: a label list's translations, partial ones included, survive an edit that does not touch them.
  {
    kind: "label_list",
    name: "Fictional labels",
    ...STORED_MEMBERS,
    labels: [
      {
        key: "person",
        name: "Person",
        description: "A person.",
        guidelines: "Names only.\n",
        examples: ["Ada"],
        ontology_terms: ["urn:fictional:Person"],
      },
    ],
    translations: {
      de: {
        name: "Fiktive Labels",
        description: "",
        label_names: { person: "Person (de)" },
        label_guidelines: { person: "Nur Namen.\n" },
      },
    },
  },
] as const;

describe("stored process content", () => {
  // Spec: ADR-0032 D8 and B6/TR-b-06: editing one field must keep the remaining stored value.
  it.each(STORED_CONTENTS)("keeps every $kind member when saving a name-only edit", async (stored) => {
    const decoded = decodeProcessItemContent(stored.kind, stored);
    if (decoded === null || decoded.kind === "step" || decoded.kind === "tool") throw new Error("fixture kind");
    const edit = await itemEditAt(
      "fictional-project",
      null,
      { itemId: "0192f0e2-aaaa-7000-8000-000000000001", base: null },
      { ...decoded.definition, name: "Changed name" },
    );
    expect(edit).toEqual({
      operation: "create",
      intent: "new",
      item_id: "0192f0e2-aaaa-7000-8000-000000000001",
      content: { ...stored, name: "Changed name" },
    });
  });

  // Spec: optional members in the API distinguish absent values from explicit nulls (ADR-0032 D8).
  it.each(STORED_CONTENTS)("keeps absent and null metadata distinct for $kind", (stored) => {
    const { lifecycle: _lifecycle, kind_of: _kindOf, ...withoutMetadata } = stored;
    expect(decodeProcessItemContent(stored.kind, withoutMetadata)?.definition).toEqual(withoutMetadata);
    const withNulls = { ...withoutMetadata, lifecycle: null, kind_of: null };
    expect(decodeProcessItemContent(stored.kind, withNulls)?.definition).toEqual(withNulls);
  });

  // Spec: ADR-0044: a maintained artifact records the step that built it; its page names that step.
  it("keeps the built record of a maintained artifact", () => {
    const built = { step: "0192f0e2-aaaa-7000-8000-000000000002@1", digest: `sha256-jcs:${"a".repeat(64)}` };
    expect(decodeProcessItemContent("artifact", { ...STORED_CONTENTS[0], built })?.definition).toEqual({
      ...STORED_CONTENTS[0],
      built,
    });
  });

  // Spec: jsonDecoding rejects malformed API members instead of silently discarding them.
  it.each([
    { description: 42 },
    { lifecycle: [] },
    { lifecycle: { state: "unknown" } },
    { lifecycle: { state: "active", reason: 42 } },
    { kind_of: 42 },
  ])("rejects malformed stored artifact metadata %j", (metadata) => {
    expect(() => decodeProcessItemContent("artifact", { ...STORED_CONTENTS[0], ...metadata })).toThrow(
      JsonContractError,
    );
  });
});

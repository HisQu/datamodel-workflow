// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { literalType, processTerm } from "../../../api/content/processTerms";
import type { PlannedInput } from "../../../api/content/stepPlans";
import type { PromptParts } from "../../../api/threads/promptPartsApi";
import i18n from "../../../i18n";
import PlannedInputsList, { type GivenValues } from "./PlannedInputsList";

/**
 * Spec: the 1a taste round (T2, the product lead, 31 Oct): an input's own editor, by its kind,
 * states its required state; the plan list's generic "enter a value" adds no second one for an
 * input a picker edits, and keeps it for a field. WD-4 L-1b: an input an earlier step filled
 * shows what that step made. Fictional data only.
 */

// The item references the card system is asked to read.
const looked = vi.hoisted(() => ({ references: [] as string[], names: new Map<string, string>() }));
vi.mock("../../search", () => ({ LibraryPicker: () => createElement("button", null, "picker") }));
vi.mock("../../knowledgeData/results/ResultPicker", () => ({ default: () => createElement("div", null, "result picker") }));
vi.mock("../../workflows/inputCards/itemFacts", () => ({
  useItemFacts: (_project: string | undefined, references: readonly string[]) => {
    looked.references.push(...references);
    return new Map(references.flatMap((reference) => {
      const name = looked.names.get(reference);
      return name === undefined ? [] : [[reference, { name, kind: "label_list", reference, version: "1.0.0", origin: null }]];
    }));
  },
}));

const TEXT = { type: literalType("string"), many: false, segmentType: null, holds: [] };
const ITEM_VERSION = { type: processTerm("ItemVersion"), many: false, segmentType: null, holds: [] };
const RESULT = { type: processTerm("RecordedResult"), many: false, segmentType: null, holds: [] };
const LABEL_LIST = { type: processTerm("LabelList"), many: false, segmentType: null, holds: [] };
const DEFAULT_GUIDE = `0192f0c6-8888-7000-8000-000000000001@${"d".repeat(40)}`;
const missing = (name: string, accepts: PlannedInput["accepts"], takesItem: boolean): PlannedInput => ({
  name, label: name, description: "", accepts, required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null,
  takesValue: true, takesItem, lineages: [], itemKinds: [], asksPerson: true, asksEntry: false,
});

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
  looked.references = [];
  looked.names = new Map();
  await i18n.changeLanguage("en");
});

afterEach(() => {
  act(() => { root.unmount(); });
  container.remove();
  vi.unstubAllGlobals();
});

function cardOf(label: string): string {
  const card = [...container.querySelectorAll("li")].find((item) => item.textContent.includes(label));
  return card?.textContent ?? "";
}

it("asks for a value under a field, and leaves the asking to a picker where one edits the input", () => {
  const inputs = [missing("notes", [TEXT], false), missing("guide", [ITEM_VERSION], true), missing("decided", [RESULT], false)];
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs, stepName: (key: string) => key, values: {}, onChange: () => undefined, pickItemsIn: "fictional-project", pickResultsIn: "fictional-project" }));
  });
  const asked = i18n.t("threads.plan.sources.missing");

  expect(cardOf("notes")).toContain(asked);
  expect(cardOf("guide")).toContain("picker");
  expect(cardOf("guide")).not.toContain(asked);
  expect(cardOf("decided")).toContain("result picker");
  expect(cardOf("decided")).not.toContain(asked);
});

// Spec: #209 3.5 (built provisionally): a card the Run fills itself says its label, its need and "From this Run",
// without the type words a person filling it would need.
it("leaves the type words off a card the Run fills itself", () => {
  const subject: PlannedInput = {
    ...missing("subject", [{ type: processTerm("Document"), many: false, segmentType: null, holds: [] }, { type: processTerm("Document"), many: true, segmentType: null, holds: [] }], false),
    label: "Subject", source: "context", takesValue: false, asksPerson: false,
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [subject], stepName: (key: string) => key, values: null, onChange: () => undefined }));
  });
  const card = cardOf("Subject");
  expect(card).toContain(i18n.t("threads.current.inputs.required"));
  expect(card).toContain(i18n.t("threads.plan.sources.context"));
  expect(card).not.toContain(i18n.t("workflows.node.port.many", { type: "" }).trim());
  expect(card).not.toContain("Document");
});

// Spec: WD-4 L-1b (Sol code review c1, C1-01): an input an earlier step's output fills shows what that
// step made, and never the default it would have taken otherwise: not its item, version or Edit target.
it("shows what an earlier step made for an item input, never reading its unused default's item", () => {
  const wired: PlannedInput = {
    ...missing("guide", [ITEM_VERSION], true),
    source: "wired_output",
    default: DEFAULT_GUIDE,
    wiredFrom: { stepKey: "draft", part: "result" },
    made: { name: "result", kind: "item", entry: 7 },
    asksPerson: false,
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [wired], stepName: (key: string) => key, values: null, onChange: () => undefined, pickItemsIn: "fictional-project" }));
  });

  expect(cardOf("guide")).toContain(i18n.t("threads.toolTurn.valueKinds.item"));
  expect(looked.references).toEqual([]);
});

// Spec: F148 (Johannes, 2 Nov, 18:19: "see what things were exactly filledi n with inputs that i coudl expand … Same as
// reviwing them beofre the step goes"). Before a step runs, each part its prompt fills itself is an input card that
// expands to the text the step will send; an input part's text expands under its own input card; the prompt shows as
// it will be sent, not as its template; a part that can't be filled yet says so.
const LABELS = "- person (Person): An invented person.";
const ENTRY = "[head] Ortwin Fabelmann of Sonstwo";
const EXAMPLES = "Example 1: Nirgendwo → place";
const filledParts = (labels: string | null): PromptParts => ({
  prompt: labels === null ? null : `Labels:\n${labels}\n\nThe entry:\n${ENTRY}\n\n${EXAMPLES}`,
  parts: [
    { name: "labels", source: "selector", selectorKind: "label_list", input: null, text: labels, referencesRead: [], problem: null },
    { name: "document", source: "selector", selectorKind: "subject_text", input: null, text: ENTRY, referencesRead: [], problem: null },
    { name: "examples", source: "input", selectorKind: null, input: "examples", text: EXAMPLES, referencesRead: [], problem: null },
  ],
});
const examplesInput: PlannedInput = {
  ...missing("examples", [TEXT], false),
  required: false,
  source: "wired_output",
  wiredFrom: { stepKey: "select", part: "examples" },
  made: { name: "examples", kind: "text", entry: 5 },
  asksPerson: false,
};

function expandedIn(label: string): string {
  const card = [...container.querySelectorAll("li")].find((item) => item.textContent.includes(label));
  return [...(card?.querySelectorAll("details") ?? [])].map((details) => details.textContent).join("\n");
}

it("shows each part the prompt fills itself as a card that expands to the text the step will send", () => {
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [examplesInput], stepName: (key: string) => key, values: null, onChange: () => undefined, prompt: "Labels:\n{labels}\n\nThe entry:\n{document}\n\n{examples}", parts: filledParts(LABELS) }));
  });

  expect(expandedIn(i18n.t("workflows.node.selectors.label_list"))).toContain(LABELS);
  expect(expandedIn(i18n.t("workflows.details.entry"))).toContain(ENTRY);
  expect(expandedIn("examples")).toContain(EXAMPLES);
  const prompt = cardOf(i18n.t("threads.plan.prompt.label"));
  expect(prompt).toContain(`Labels:\n${LABELS}`);
  expect(prompt).not.toContain("{labels}");
});

it("says a part isn't filled yet, and then shows the prompt as its template", () => {
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [], stepName: (key: string) => key, values: null, onChange: () => undefined, prompt: "Labels:\n{labels}", parts: filledParts(null) }));
  });

  expect(cardOf(i18n.t("workflows.node.selectors.label_list"))).toContain(i18n.t("threads.plan.parts.notFilled"));
  expect(cardOf(i18n.t("threads.plan.prompt.label"))).toContain("{labels}");
});

// Spec: Sol r1 S3 (F148): an input given with its own editor still shows what the prompt reads of it, as a picked item's
// text, under its editor; a typed text the prompt reads as it is adds nothing.
it("shows under an editor what the prompt reads of the value given there", () => {
  const picked = `0192f0c6-8888-7000-8000-000000000002@${"e".repeat(40)}`;
  const guideText = "Mark people and places of the invented register.";
  const parts: PromptParts = {
    prompt: null,
    parts: [
      { name: "guide", source: "input", selectorKind: null, input: "guide", text: guideText, referencesRead: [], problem: null },
      { name: "notes", source: "input", selectorKind: null, input: "notes", text: "As typed", referencesRead: [], problem: null },
    ],
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [missing("guide", [ITEM_VERSION], true), missing("notes", [TEXT], false)], stepName: (key: string) => key, values: { guide: picked, notes: "As typed" }, onChange: () => undefined, pickItemsIn: "fictional-project", parts }));
  });

  expect(expandedIn("guide")).toContain(guideText);
  expect(expandedIn("notes")).toBe("");
});

// Spec: Q1 option A (Johannes, 3 Nov, via the orchestrator; IM-THREAD "changeable per Run like any input"): a part the
// step reads from one project item is an input card of its own: it says the project gives it, offers the picker to give
// another for this Run, and opens to the text the prompt holds, named by the item, never on a second card.
it("shows a part read from the project as one input card with its source, its picker and its text", () => {
  const listRef = `0192f0c6-8888-7000-8000-000000000003@${"f".repeat(40)}`;
  looked.names.set(listRef, "Fictional register labels");
  const labels: PlannedInput = {
    ...missing("labels", [LABEL_LIST], true),
    label: "Labels",
    required: false,
    source: "project_item",
    value: null,
    default: { role: "label_list" },
    asksPerson: false,
    itemKinds: ["label_list"],
  };
  const parts: PromptParts = {
    prompt: `Labels:\n${LABELS}`,
    parts: [{ name: "labels", source: "selector", selectorKind: "label_list", input: "labels", text: LABELS, referencesRead: [listRef], problem: null }],
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [labels], stepName: (key: string) => key, values: {}, onChange: () => undefined, pickItemsIn: "fictional-project", prompt: "Labels:\n{labels}", parts }));
  });

  const cards = [...container.querySelectorAll("li")].filter((item) => item.textContent.includes("Labels") && !item.textContent.includes(i18n.t("threads.plan.prompt.label")));
  expect(cards).toHaveLength(1);
  const card = cards[0]?.textContent ?? "";
  expect(card).toContain(i18n.t("threads.plan.sources.projectRole", { role: "label list" }));
  expect(card).toContain("picker");
  expect([...(cards[0]?.querySelectorAll("details") ?? [])].map((details) => details.textContent).join(" ")).toContain(LABELS);
  expect(cards[0]?.querySelector("details > summary")?.textContent).toBe("Fictional register labels");
});

// Spec: the 3 Nov taste finding, the orchestrator's follow-up 1: a closed part card shows only the part's name; its text
// opens below, so the first line isn't said twice.
it("shows a closed part card by its name only", () => {
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [], stepName: (key: string) => key, values: null, onChange: () => undefined, prompt: "{document}", parts: filledParts(LABELS) }));
  });

  const entry = [...container.querySelectorAll("li")].find((item) => item.querySelector("summary")?.textContent === i18n.t("workflows.details.entry"));
  expect(entry).toBeDefined();
  expect(entry?.querySelector("summary")?.textContent).not.toContain(ENTRY);
  expect(entry?.textContent.split(i18n.t("workflows.details.entry")).length).toBe(2);
});

// Spec: Sol r1 S2 (F148 with Q1-A): a part read from the project shows under its input card what keeps it from being
// filled: the problem its run would fail with, or that it isn't filled yet.
it("says under a part's input card why it isn't filled", () => {
  const labels: PlannedInput = { ...missing("labels", [LABEL_LIST], true), label: "Labels", required: false, source: "project_item", value: null, default: { role: "label_list" }, asksPerson: false, itemKinds: ["label_list"] };
  const problem = { code: "resource_not_found", title: "Not found", status: 404, detail: "The project binds no item to the role 'label_list'.", details: { resource_kind: "role" } };
  const part: PromptParts["parts"][number] = { name: "labels", source: "selector", selectorKind: "label_list", input: "labels", text: null, referencesRead: [], problem: null };
  const waiting: PromptParts = { prompt: null, parts: [part] };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [labels], stepName: (key: string) => key, values: null, onChange: () => undefined, parts: waiting }));
  });
  expect(cardOf("Labels")).toContain(i18n.t("threads.plan.parts.notFilled"));

  const refused: PromptParts = { prompt: null, parts: [{ ...part, problem }] };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [labels], stepName: (key: string) => key, values: null, onChange: () => undefined, parts: refused }));
  });
  expect(cardOf("Labels")).not.toContain(i18n.t("threads.plan.parts.notFilled"));
  const card = [...container.querySelectorAll("li")].find((item) => item.textContent.includes("Labels"));
  expect(card?.querySelector("[role='alert']")).not.toBeNull();
});

// Johannes, 19 Nov, and Sol r1: prose gets the row, a short code keeps its compact card, by the
// value the card opens with, so a card does not move while someone writes into it.
it("gives a text with no value yet the full row, and keeps a short code's card compact while a long text is typed into it", () => {
  const research = missing("research", [TEXT], false);
  function Host() {
    const [values, setValues] = useState<GivenValues>({});
    // A start re-plans with what is typed: the plan gives the typed value back as the input's value.
    const typed = values["pool"];
    const pool: PlannedInput = { ...missing("pool", [TEXT], false), required: false, source: "workflow_default", value: typeof typed === "string" ? typed : "abox", default: "abox" };
    return createElement(PlannedInputsList, { inputs: [research, pool], stepName: (key: string) => key, values, onChange: setValues });
  }
  act(() => { root.render(createElement(Host)); });
  const cardOfField = (label: string) => container.querySelector(`textarea[aria-label="${label}"]`)?.closest("li");
  expect(cardOfField("research")?.className).toContain("sm:col-span-2");
  expect(cardOfField("pool")?.className).not.toContain("sm:col-span-2");

  const field = container.querySelector<HTMLTextAreaElement>('textarea[aria-label="pool"]');
  act(() => {
    if (field === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, "Ein langer Text, der weit über einen kurzen Code hinausgeht und mehrere Zeilen füllt.");
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
  expect(field?.value).toContain("Ein langer Text");
  expect(cardOfField("pool")?.className).not.toContain("sm:col-span-2");
});

// Sol, fix check 1: the card keeps the width it opened with across edits and re-plans, in both directions.
function typeOnce(label: string, text: string): void {
  const field = container.querySelector<HTMLTextAreaElement>(`textarea[aria-label="${label}"]`);
  act(() => {
    if (field === null) return;
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field, text);
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
}

function showReplanned(opening: string, declared: string | null): void {
  function Host() {
    const [values, setValues] = useState<GivenValues>({});
    // The plan gives a typed value back as the input's value, as a start's re-plan does.
    const typed = values["note"];
    const note: PlannedInput = { ...missing("note", [TEXT], false), source: "workflow_default", value: typeof typed === "string" ? typed : opening, default: declared };
    return createElement(PlannedInputsList, { inputs: [note], stepName: (key: string) => key, values, onChange: setValues });
  }
  act(() => { root.render(createElement(Host)); });
}

const noteCard = () => container.querySelector('textarea[aria-label="note"]')?.closest("li")?.className ?? "";

it("keeps the full row of a card that opened with a long text, though its declared default is short, when it is typed into", () => {
  showReplanned("Ein langer vorbelegter Text aus dem Start, der weit über einen kurzen Code hinausgeht.", "de");
  expect(noteCard()).toContain("sm:col-span-2");
  typeOnce("note", "Ein langer vorbelegter Text aus dem Start, der weit über einen kurzen Code hinausgeht!");
  expect(noteCard()).toContain("sm:col-span-2");
});

it("keeps the compact card of a short value with no declared default when it is typed into", () => {
  showReplanned("de", null);
  expect(noteCard()).not.toContain("sm:col-span-2");
  typeOnce("note", "den");
  expect(noteCard()).not.toContain("sm:col-span-2");
});

// @vitest-environment happy-dom
import { act, createElement, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { literalType, processTerm } from "../../../api/content/processTerms";
import { OPEN_DOMAIN, type PlannedInput } from "../../../api/content/stepPlans";
import type { ThreadBindings } from "../../../api/threads/liveMessages";
import type { PromptParts } from "../../../api/threads/promptPartsApi";
import i18n from "../../../i18n";
import PlannedInputsList, { type GivenValues } from "./PlannedInputsList";
import { CORE_PRESENTATIONS, served } from "../../../api/content/presentationFixtures";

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
vi.mock("./AnnotationSetPicker", () => ({ default: () => createElement("div", null, "annotation set picker") }));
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
const RESULT = { type: processTerm("ResultReference"), many: false, segmentType: null, holds: [] };
const LABEL_LIST = { type: processTerm("LabelList"), many: false, segmentType: null, holds: [] };
const ANNOTATIONS = { type: processTerm("Annotation"), many: true, segmentType: null, holds: [] };
const DEFAULT_GUIDE = `0192f0c6-8888-7000-8000-000000000001@${"d".repeat(40)}`;
const missing = (name: string, accepts: PlannedInput["accepts"], takesItem: boolean): PlannedInput => ({
  name, label: name, description: "", accepts, required: true, source: "missing", value: null, default: null, wiredFrom: null, made: null,
  takesValue: true, takesItem, takesAnnotationSet: false, presentations: CORE_PRESENTATIONS, itemKinds: [], asksPerson: true, asksEntry: false, domain: OPEN_DOMAIN,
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
  // A declared choice is asked to be picked, not typed (#230; the walk of the review of 25 Nov).
  const focus: PlannedInput = { ...missing("focus", [TEXT], false), domain: { minimum: null, maximum: null, choices: ["people", "places"] } };
  // An annotations input is filled by a picked reviewed set (#230).
  const evidence: PlannedInput = { ...missing("evidence", [ANNOTATIONS], false), takesAnnotationSet: true };
  const inputs = [missing("notes", [TEXT], false), missing("guide", [ITEM_VERSION], true), missing("decided", [RESULT], false), focus, evidence];
  const run = { projectId: "fictional-project", bindings: { content_version: `content@${"c".repeat(40)}`, corpus_version: null, subject: null } as ThreadBindings };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs, stepName: (key: string) => key, values: {}, onChange: () => undefined, pickItemsIn: "fictional-project", pickResultsIn: "fictional-project", pickAnnotationSetsFor: run }));
  });
  const asked = i18n.t("threads.plan.sources.missing");

  expect(cardOf("notes")).toContain(asked);
  expect(cardOf("guide")).toContain("picker");
  expect(cardOf("guide")).not.toContain(asked);
  expect(cardOf("decided")).toContain("result picker");
  expect(cardOf("decided")).not.toContain(asked);
  expect(cardOf("focus")).toContain(i18n.t("threads.plan.sources.missingChoice"));
  expect(cardOf("evidence")).toContain("annotation set picker");
  expect(cardOf("evidence")).not.toContain(asked);
});

it("picks an item of either accepted kind in the library, with no text field beside the picker", () => {
  // Spec: #230 (the orchestrator's brief, 28 Nov): a structured value is picked, never typed, once a picker serves it;
  // only a type the picker doesn't pick, such as text, keeps its field.
  // As module B serves it: a label list is an item version, so the library picks it; text is entered.
  const presentations = [
    served(ITEM_VERSION.type, { pick: "library", inspect: "item" }),
    served(LABEL_LIST.type, { pick: "library", target: ITEM_VERSION.type, via: "base" }),
    served(TEXT.type, { edit: "text" }),
  ];
  const either = { ...missing("either", [ITEM_VERSION, LABEL_LIST], true), presentations };
  const orText = { ...missing("orText", [LABEL_LIST, TEXT], true), presentations };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [either, orText], stepName: (key: string) => key, values: {}, onChange: () => undefined, pickItemsIn: "fictional-project" }));
  });
  const fieldsIn = (label: string) => [...container.querySelectorAll("li")].find((item) => item.textContent.includes(label))?.querySelectorAll("textarea, input").length;
  expect(cardOf("either")).toContain("picker");
  expect(fieldsIn("either")).toBe(0);
  expect(cardOf("orText")).toContain("picker");
  expect(fieldsIn("orText")).toBe(1);
});

// Spec: #209 3.5: a card the Run fills itself says its label, its need and "From this Run",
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
    { name: "labels", source: "selector", selectorKind: "label_list", input: null, text: labels, referencesRead: [], referencesShown: [], problem: null },
    { name: "document", source: "selector", selectorKind: "subject_text", input: null, text: ENTRY, referencesRead: [], referencesShown: [], problem: null },
    { name: "examples", source: "input", selectorKind: null, input: "examples", text: EXAMPLES, referencesRead: [], referencesShown: [], problem: null },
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

// Spec: #231 (the orchestrator's brief of 25 Nov): each document and example collection the step receives shows once.
// A part that shows an input's content (module C names that input) opens under the input's card, never as a second card.
it("shows a part that holds an input's content under that input's card, once", () => {
  const ranked: PromptParts = {
    prompt: null,
    parts: [{ name: "few_shots", source: "selector", selectorKind: "few_shot_examples", input: "examples", text: EXAMPLES, referencesRead: [], referencesShown: [], problem: null }],
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [examplesInput], stepName: (key: string) => key, values: null, onChange: () => undefined, prompt: "{few_shots}", parts: ranked }));
  });

  expect(expandedIn("examples")).toContain(EXAMPLES);
  expect(container.textContent).not.toContain(i18n.t("workflows.node.selectors.few_shot_examples"));
  expect(container.textContent.split(EXAMPLES)).toHaveLength(2);
});

// Spec: the #230/#231 review of 25 Nov, P2-05 and R2-05: the examples card counts the examples the agent receives,
// those the prompt parts' texts hold after their limits and after the prompt shrank, never the ranking's own count nor
// every example read; P3-02: each part's problem shows.
it("counts the examples the agent receives, not the ranking's rows, and shows each part's problem", () => {
  const ranking: PlannedInput = { ...examplesInput, made: { name: "examples", kind: "item_refs", entry: 5, count: 20 } };
  const unavailable = { code: "example_unavailable", title: "An example is no longer available", detail: "Fictional.", details: {}, status: 409 };
  const ranked: PromptParts = {
    prompt: null,
    parts: [
      { name: "one_shot", source: "selector", selectorKind: "few_shot_examples", input: "examples", text: EXAMPLES, referencesRead: ["ex-1@a"], referencesShown: ["ex-1@a"], problem: null },
      { name: "few_shots", source: "selector", selectorKind: "few_shot_examples", input: "examples", text: EXAMPLES, referencesRead: ["ex-1@a", "ex-2@a", "ex-3@a", "ex-4@a", "ex-5@a"], referencesShown: ["ex-1@a", "ex-2@a", "ex-3@a"], problem: null },
      { name: "more_shots", source: "selector", selectorKind: "few_shot_examples", input: "examples", text: null, referencesRead: [], referencesShown: [], problem: unavailable },
    ],
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [ranking], stepName: (key: string) => key, values: null, onChange: () => undefined, parts: ranked }));
  });

  expect(container.textContent).toContain(i18n.t("threads.plan.parts.examples", { count: 3 }));
  expect(container.textContent).not.toContain(i18n.t("threads.plan.parts.examples", { count: 5 }));
  expect(container.textContent).not.toContain(i18n.t("threads.runGraph.count.other", { count: 20 }));
  expect(container.textContent).toContain(unavailable.code);
});

// Sol r1 S5: the entry the Thread works on, given to the prompt as a whole and as selected, is one input with two texts.
it("shows each distinct text an input gives the prompt under its one card", () => {
  const subject: PlannedInput = { ...missing("subject", [TEXT], false), label: "Document or selection", required: true, source: "context", takesValue: false, asksPerson: false };
  const parts: PromptParts = {
    prompt: null,
    parts: [
      { name: "document", source: "selector", selectorKind: "subject_text", input: "subject", text: ENTRY, referencesRead: [], referencesShown: [], problem: null },
      { name: "entries", source: "selector", selectorKind: "subject_text", input: "subject", text: "[1] Ortwin Fabelmann", referencesRead: [], referencesShown: [], problem: null },
      { name: "again", source: "selector", selectorKind: "subject_text", input: "subject", text: ENTRY, referencesRead: [], referencesShown: [], problem: null },
    ],
  };
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [subject], stepName: (key: string) => key, values: null, onChange: () => undefined, prompt: "{document} {entries} {again}", parts }));
  });

  const shown = expandedIn("Document or selection");
  expect(shown).toContain("[1] Ortwin Fabelmann");
  expect(shown.split(ENTRY)).toHaveLength(2);
  expect(container.textContent).not.toContain(i18n.t("workflows.details.entry"));
});

it("leaves the context parts to the list that shows them, so the prompt can come first without them", () => {
  act(() => {
    root.render(createElement(PlannedInputsList, { inputs: [], stepName: (key: string) => key, values: null, onChange: () => undefined, prompt: "Labels: {labels}", parts: filledParts(LABELS), contextParts: false }));
  });

  expect(cardOf(i18n.t("threads.plan.prompt.label"))).toContain(LABELS);
  expect(expandedIn(i18n.t("workflows.node.selectors.label_list"))).toBe("");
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
      { name: "guide", source: "input", selectorKind: null, input: "guide", text: guideText, referencesRead: [], referencesShown: [], problem: null },
      { name: "notes", source: "input", selectorKind: null, input: "notes", text: "As typed", referencesRead: [], referencesShown: [], problem: null },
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
    parts: [{ name: "labels", source: "selector", selectorKind: "label_list", input: "labels", text: LABELS, referencesRead: [listRef], referencesShown: [listRef], problem: null }],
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
  const part: PromptParts["parts"][number] = { name: "labels", source: "selector", selectorKind: "label_list", input: "labels", text: null, referencesRead: [], referencesShown: [], problem: null };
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

// Spec: the #230/#231 review of 25 Nov, P2-01, as its walk showed: a fraction typed over a prefilled whole number stays
// in the field with why it is refused, never replaced by the prefill, while the value given is null.
it("keeps a refused fraction in view over the prefilled whole number", () => {
  const given: GivenValues[] = [];
  function Host() {
    const [values, setValues] = useState<GivenValues>({});
    const count: PlannedInput = { ...missing("count", [{ type: literalType("integer"), many: false, segmentType: null, holds: [] }], false), required: false, source: "workflow_default", default: 5, value: 5, domain: { minimum: 1, maximum: 100, choices: [] } };
    return createElement(PlannedInputsList, { inputs: [count], stepName: (key: string) => key, values, onChange: (next: GivenValues) => { given.push(next); setValues(next); } });
  }
  act(() => { root.render(createElement(Host)); });
  const field = container.querySelector<HTMLInputElement>('input[aria-label="count"]');
  if (field === null) throw new Error("no count field");
  act(() => {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(field, "2.5");
    field.dispatchEvent(new Event("input", { bubbles: true }));
  });
  expect(given.at(-1)).toEqual({ count: null });
  expect(field.value).toBe("2.5");
  expect(container.textContent).toContain(i18n.t("threads.current.inputs.notNumber.integer"));
});

// Johannes, 19 Nov: a field that takes sentences is bigger. The review of 19 Nov and the orchestrator: a short code
// keeps its compact card, by what the input declares alone, so neither typing, a prefill nor a re-plan moves a card.
const SHORT = "de";
const LONG = "Ein langer Text, der weit über einen kurzen Code hinausgeht und mehrere Zeilen füllt.";

/** Whether the card takes the full row as it opens with `prefill`, then after typing short, long and short again. */
function widthsWhileTyping(declared: string | null, prefill: string | null): (boolean | undefined)[] {
  function Host() {
    const [values, setValues] = useState<GivenValues>({});
    // A start re-plans with what is typed: the plan gives the typed value back as the input's value.
    const typed = values["notes"];
    const notes: PlannedInput = { ...missing("notes", [TEXT], false), required: false, source: "workflow_default", default: declared, value: typeof typed === "string" ? typed : prefill };
    return createElement(PlannedInputsList, { inputs: [notes], stepName: (key: string) => key, values, onChange: setValues });
  }
  act(() => { root.render(createElement(Host, { key: String(prefill) })); });
  const field = () => container.querySelector<HTMLTextAreaElement>('textarea[aria-label="notes"]');
  const fullRow = () => field()?.closest("li")?.classList.contains("sm:col-span-2");
  const widths = [fullRow()];
  for (const text of [SHORT, LONG, SHORT]) {
    act(() => {
      Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, "value")?.set?.call(field(), text);
      field()?.dispatchEvent(new Event("input", { bubbles: true }));
    });
    expect(field()?.value).toBe(text);
    widths.push(fullRow());
  }
  return widths;
}

it("keeps the compact card of a text with a short declared default, whatever its prefill and what is typed", () => {
  for (const prefill of [null, SHORT, LONG]) expect(widthsWhileTyping("abox", prefill), String(prefill)).toEqual([false, false, false, false]);
  // gives a text with no declared default the full row, whatever its prefill and what is typed.
  for (const prefill of [null, SHORT, LONG]) expect(widthsWhileTyping(null, prefill), String(prefill)).toEqual([true, true, true, true]);
});

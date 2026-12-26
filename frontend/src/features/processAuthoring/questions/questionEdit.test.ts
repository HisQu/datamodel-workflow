// @vitest-environment happy-dom
// Spec: PRV-187 and content.md D-10: a competency question is corrected by hand in its form, and the save replaces it.
// So what the form does not edit, and what nobody changed, is saved as it was stored (ADR-0032 D8). The read of the
// item, the form and the edit it saves are the real ones; the server's answers and the save panel are doubles.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { readAuthoredItem } from "../../../api/content/authoring/processAuthoringApi";
import i18n from "../../../i18n";
import type { CommitBuilder } from "../../changeSets";
import type { AuthoringOptions } from "../draft/authoringOptions";
import { CHECK_DELAY_MILLISECONDS } from "../draft/useDefinitionCheck";
import ItemEditForm from "../ItemEditForm";

interface Saving {
  blockedBy: string | null;
  commits: (() => readonly CommitBuilder[]) | null;
  problems: readonly object[];
}
const saving = vi.hoisted<Saving>(() => ({ blockedBy: null, commits: null, problems: [] }));
vi.mock("../draft/AddToChangeSet", () => ({
  default: (props: Omit<Saving, "problems">) => {
    Object.assign(saving, props);
    return null;
  },
}));
vi.mock("../draft/DefinitionPanel", () => ({ default: () => null }));
vi.mock("../../../ui/content/source/SourceView", () => ({
  default: ({ label, value, onChange }: { label: string; value: string; onChange: (value: string) => void }) =>
    createElement("textarea", {
      "aria-label": label,
      value,
      onChange: (event: { target: HTMLTextAreaElement }) => {
        onChange(event.target.value);
      },
    }),
}));
vi.mock("../../../api/content/itemsApi", async (original) => ({
  ...(await original()),
  readItemShowing: () => Promise.resolve({ projectIds: ["project"], ownProjectId: "project" }),
}));
vi.mock("../../../api/content/authoring/processAuthoringApi", async (original) => ({
  ...(await original()),
  validateDefinition: () => Promise.resolve({ problems: saving.problems }),
}));

const ITEM = "0192f0e2-aaaa-7000-8000-000000000001";
const REFERENCE = `${ITEM}@${"a".repeat(40)}`;
const EXAMPLE = "0192f0e2-aaaa-7000-8000-0000000000e1";
const PROMPT = "0192f0e2-aaaa-7000-8000-0000000000d1";
const OPTIONS: AuthoringOptions = {
  projectId: "project",
  items: [
    { kind: "few_shot_example", itemId: EXAMPLE, name: "Ortwin", reference: `${EXAMPLE}@b` },
    { kind: "prompt", itemId: PROMPT, name: "A prompt", reference: `${PROMPT}@c` },
  ],
  mainVersion: null,
  catalogue: { status: "failed", error: { kind: "serverUnreachable" } },
  talkSteps: { status: "loaded", value: [] },
};
const origin = (id: string) => ({
  source_system: "CQ Manager",
  export_date: "2026-10-20",
  original_id: id,
  source_fields: { Author: "Fictional Curator" },
});
/** A question with every member set, as the server serves it. Its test example is no longer in the project. */
const STORED = {
  kind: "competency_question",
  question: "Which persons are named?",
  example_answer: "Ortwin Fabelmann.",
  sparql: "SELECT ?name WHERE { ?person <urn:name> ?name }",
  expected_result: { kind: "solutions", variables: ["name"], rows: [['"Ortwin"@de'], [null]] },
  test_data: "0192f0e2-aaaa-7000-8000-0000000000e9",
  inference: "none",
  graph: "process",
  tags: ["names", "people"],
  folded: [{ item_id: "0192f0e2-aaaa-7000-8000-0000000000f1", question: "Who is named?", provenance: origin("2") }],
  provenance: origin("1"),
};
const { graph: _process, ...OF_THE_DATA_MODEL } = STORED;

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.useFakeTimers();
  Object.assign(saving, { blockedBy: null, commits: null, problems: [] });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

/** The form for the question as the server serves it, its draft checked. */
async function open(stored: object): Promise<void> {
  const served = { reference: REFERENCE, kind: "competency_question", name: "A question", competency_question: stored };
  vi.stubGlobal("fetch", () => Promise.resolve(new Response(JSON.stringify(served), { status: 200 })));
  const item = await readAuthoredItem(REFERENCE);
  await act(async () => {
    root.render(createElement(ItemEditForm, { item, projectId: "project", options: OPTIONS }));
    await Promise.resolve();
  });
  await checked();
}
async function checked(): Promise<void> {
  await act(async () => {
    await vi.advanceTimersByTimeAsync(CHECK_DELAY_MILLISECONDS);
  });
}
async function saved(): Promise<unknown> {
  const [edit] = (await saving.commits?.()[0]?.(null)) ?? [];
  return edit?.operation === "replace" ? edit.content : null;
}

type Control = HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement;
function control(name: string): Control {
  const label = [...host.querySelectorAll("label")].find((candidate) => candidate.textContent === name);
  const found = label?.control ?? label?.querySelector("input") ?? host.querySelector(`[aria-label="${name}"]`);
  if (found === null) throw new Error(`no field "${name}"`);
  return found as Control;
}
async function write(name: string, value: string): Promise<void> {
  const field = control(name);
  await act(async () => {
    Object.getOwnPropertyDescriptor(Object.getPrototypeOf(field), "value")?.set?.call(field, value);
    field.dispatchEvent(new Event(field instanceof HTMLSelectElement ? "change" : "input", { bubbles: true }));
    await Promise.resolve();
  });
}
async function press(name: string): Promise<void> {
  const button = [...host.querySelectorAll("button")].find(
    (candidate) => (candidate.getAttribute("aria-label") ?? candidate.textContent) === name,
  );
  await act(async () => {
    (button ?? control(name)).click();
    await Promise.resolve();
  });
}

it("saves an untouched question with every member as it was stored", async () => {
  await open(STORED);
  expect(await saved()).toEqual(STORED);
  expect(saving.blockedBy).toBeNull();
  // What it asks is shown, not offered; its checks always reason, so no choice of that either.
  expect(host.textContent).toContain("Asked of: The project's process schemas and steps");
  expect(host.textContent).not.toContain("Reasoning");
});

it.each<[string, () => Promise<void>, Partial<Record<keyof typeof STORED, unknown>>]>([
  ["its words", () => write("Wording", "Who is named?"), { question: "Who is named?" }],
  ["its example answer", () => write("Example answer", ""), { example_answer: null }],
  ["its query", () => write("Query", "ASK { ?s ?p ?o }"), { sparql: "ASK { ?s ?p ?o }" }],
  ["its expected answer", () => press("No"), { expected_result: { kind: "boolean", value: false } }],
  ["that nothing is expected", () => press("None yet: the question is not checked"), { expected_result: null }],
  ["its test example", () => write("Asked over the test example", EXAMPLE), { test_data: EXAMPLE }],
  ["that it has none", () => write("Asked over the test example", ""), { test_data: null }],
  ["its reasoning", () => press("What follows from the data model counts too"), { inference: "owl_2_rl" }],
  ["a tag less", () => press("Remove Tags 1"), { tags: ["people"] }],
])("changes only %s", async (_what, edit, changed) => {
  await open(OF_THE_DATA_MODEL);
  await edit();
  expect(await saved()).toEqual({ ...OF_THE_DATA_MODEL, ...changed });
});

it("has the exact results again after the query was cleared, another field changed and one written", async () => {
  await open(STORED);
  await write("Query", "");
  expect(control("Yes").closest("fieldset")?.disabled).toBe(true);
  expect(host.textContent).toContain("Write a query first");
  expect(await saved()).toEqual({ ...STORED, sparql: null, expected_result: null });
  await write("Wording", "Who is named?");
  await write("Query", STORED.sparql);
  expect(await saved()).toEqual({ ...STORED, question: "Who is named?" });
  await press("At least one result");
  await write("Example answer", "Ortwin.");
  await press("Exactly these results");
  expect(await saved()).toEqual({ ...STORED, question: "Who is named?", example_answer: "Ortwin." });
});

it("drops a query stored blank with its expected answer once it is cleared, and brings the answer back", async () => {
  const stored = { ...STORED, sparql: " ", expected_result: { kind: "boolean", value: true } };
  await open(stored);
  expect(await saved()).toEqual(stored);
  await write("Query", "");
  expect(control("Yes").closest("fieldset")?.disabled).toBe(true);
  expect(await saved()).toEqual({ ...stored, sparql: null, expected_result: null });
  await write("Query", "ASK { ?s ?p ?o }");
  expect(await saved()).toEqual({ ...stored, sparql: "ASK { ?s ?p ?o }" });
});

// Spec: content.md D-10: an exact result is the variables and, for each row, a term per variable or none.
const exactly = (variables: string[], ...rows: (string | null)[][]) => ({ kind: "solutions", variables, rows });
it.each<[string, () => Promise<void>, object]>([
  ["a cell", () => write("Result 1, name", '"Ada"'), exactly(["name"], ['"Ada"'], [null])],
  ["a cell that has no value now", () => write("Result 1, name", " "), exactly(["name"], [null], [null])],
  ["a cell that had none", () => write("Result 2, name", '"Ada"'), exactly(["name"], ['"Ortwin"@de'], ['"Ada"'])],
  ["a row more", () => press("Add: Result"), exactly(["name"], ['"Ortwin"@de'], [null], [null])],
  ["a row less", () => press("Remove Result 1"), exactly(["name"], [null])],
  ["a variable's name", () => write("Variable 1", "person"), exactly(["person"], ['"Ortwin"@de'], [null])],
  ["a variable more", () => press("Add: Variable"), exactly(["name", ""], ['"Ortwin"@de', null], [null, null])],
])("changes only %s of the exact result", async (_what, edit, expected_result) => {
  await open(STORED);
  await edit();
  expect(await saved()).toEqual({ ...STORED, expected_result });
});

it("takes a variable out with its value in each row, and never the last one", async () => {
  const two = exactly(["person", "name"], ["<urn:a>", '"Ada"'], [null, '"Bo"']);
  await open({ ...STORED, expected_result: two });
  await press("Remove Variable 1");
  expect(await saved()).toEqual({ ...STORED, expected_result: exactly(["name"], ['"Ada"'], ['"Bo"']) });
  expect(host.querySelector('[aria-label="Remove Variable 1"]')).toBeNull();
});

it("leads to a new variable's field, and calls its cells by their place until its name is its own", async () => {
  await open(STORED);
  await press("Add: Variable");
  expect(document.activeElement).toBe(control("Variable 2"));
  expect(control("Result 1, Variable 2")).not.toBeNull();
  await write("Variable 2", "name");
  expect(control("Result 1, Variable 1")).not.toBe(control("Result 1, Variable 2"));
  await write("Variable 2", "person");
  expect(control("Result 1, name")).not.toBe(control("Result 1, person"));
});

it("gives a question that expects nothing yet an exact result, and has it again after another answer", async () => {
  await open({ ...STORED, expected_result: null });
  await press("Exactly these results");
  expect(await saved()).toEqual({ ...STORED, expected_result: exactly([""]) });
  expect(host.textContent).toContain("No result");
  await write("Variable 1", "name");
  await press("Add: Result");
  await write("Result 1, name", '"Ada"');
  await press("Yes");
  await write("Wording", "Who is named?");
  await press("Exactly these results");
  const expected_result = exactly(["name"], ['"Ada"']);
  expect(await saved()).toEqual({ ...STORED, question: "Who is named?", expected_result });
});

it("reads each cell as the question's page does, says which is no term, and saves them as they are", async () => {
  const stored = {
    ...STORED,
    expected_result: exactly(["name"], ["<urn:x#ortwin>"], ["_:b1"], ["Ortwin"], ['"Ortwin" de'], [""]),
  };
  await open(stored);
  const read = [...host.querySelectorAll("td p")].map((shown) => shown.textContent);
  const unread = i18n.t("authoring.question.exact.unread");
  expect(read).toEqual(["ortwin", unread, unread, unread, unread]);
  expect(control("Result 5, name").getAttribute("placeholder")).toBeNull();
  expect(await saved()).toEqual(stored);
});

it("keeps an answer stored empty, and none where none was, after a text came and went", async () => {
  for (const example_answer of ["", null]) {
    await act(async () => {
      root.render(null);
      await Promise.resolve();
    });
    await open({ ...STORED, example_answer });
    await write("Example answer", "Ortwin.");
    await press("Add: Tags");
    await write("Wording", "Who is named?");
    for (const blank of ["", " "]) {
      await write("Example answer", blank);
      expect(await saved()).toEqual({ ...STORED, example_answer, question: "Who is named?" });
    }
  }
});

it.each([STORED.test_data, PROMPT])("says that a test example the project has none of is not there: %s", async (id) => {
  await open({ ...STORED, test_data: id });
  const shown = control("Asked over the test example") as HTMLSelectElement;
  expect(shown.selectedOptions[0]?.textContent).toBe("A test example that is not there");
  expect(await saved()).toEqual({ ...STORED, test_data: id });
});

// The problems are the server's own for a name such as "?name" or none, and for one name twice (`item_contents.py`).
it.each([
  [
    "en",
    [
      { path: "variables.0", check: "string_pattern_mismatch" },
      { path: "variables", check: "too_short" },
    ],
  ],
  ["de", [{ path: "", check: null }]],
])(
  "says in one sentence, in %s, how an exact result's variables are named, and holds the save back",
  async (language, found) => {
    await i18n.changeLanguage(language);
    const at = (path: string) => ["content.expected_result.solutions", path].filter((part) => part !== "").join(".");
    saving.problems = found.map(({ path, check }) => ({
      path: at(path),
      check,
      message: "English",
      limit: 1,
      rule: null,
    }));
    await open(STORED);
    expect([...host.querySelectorAll(".app-error-text")].map((shown) => shown.textContent)).toEqual([
      language === "en"
        ? "Name each variable as in the query, without the “?”, and each only once." +
          " A name has at most 100 characters: the letters a–z and A–Z, digits and _, with no digit first." +
          " Rename any other in the query too."
        : "Jede Variable wie in der Abfrage benennen, ohne „?“ und jede nur einmal." +
          " Ein Name hat höchstens 100 Zeichen: die Buchstaben a–z und A–Z, Ziffern und _, keine Ziffer am Anfang." +
          " Andere Namen auch in der Abfrage ändern.",
    ]);
    expect(saving.blockedBy).not.toBeNull();
  },
);

it("shows a problem at its field and holds the save back", async () => {
  const problem = { path: "content.competency_question.question", message: "too short", check: "string_too_short" };
  saving.problems = [{ ...problem, limit: 1, rule: null }];
  await open(STORED);
  const field = control("Wording");
  expect(document.getElementById(field.getAttribute("aria-describedby") ?? "")?.textContent).toMatch(/./u);
  expect(saving.blockedBy).toBe(i18n.t("authoring.labelList.blocked"));
});

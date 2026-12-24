// @vitest-environment happy-dom
// Spec: curation-ui.md CU-3 (a question's own diff of its fields), IM-THREAD ("what changes in readable terms") and
// IM-DATA-MODEL ("reads as the definition, before and after"): a person reads what a question holds in words, never a
// field's name or a stored value (P-F). Fictional questions only.
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it } from "vitest";
import type { QuestionContent } from "../../../api/content/questionContent";
import { BARE_QUESTION as BARE } from "../../../api/content/questionFixtures";
import i18n from "../../../i18n";
import QuestionContentView from "./QuestionContentView";

const FULL: QuestionContent = {
  ...BARE,
  example_answer: "Ortwin Fabelmann",
  sparql: "SELECT ?person ?name WHERE { ?person <urn:name> ?name }",
  expected_result: {
    kind: "solutions",
    variables: ["person", "name"],
    rows: [
      ["<http://example.invalid/fictional#ortwin>", '"Ortwin"@de'],
      ['"8"^^<urn:number>', null],
    ],
  },
  tags: ["people"],
  folded: [{ item_id: "folded-1", question: "Who asked for a fictional grant?" }],
  provenance: { source_system: "CQ Manager", export_date: "2026-10-20", original_id: "7", source_fields: {} },
};

function shown(before: QuestionContent | null, after: QuestionContent | null): HTMLElement {
  const page = document.createElement("div");
  page.innerHTML = renderToStaticMarkup(
    createElement(QuestionContentView, { before, after, projectId: null, commits: { before: null, after: null } }),
  );
  return page;
}
/** Each thing shown, by its label: what stands under it. */
const parts = (page: HTMLElement): Record<string, string> =>
  Object.fromEntries(
    [...page.querySelectorAll("dl > div")].map((part) => [
      part.querySelector("dt")?.textContent ?? "",
      part.querySelector("dd")?.textContent ?? "",
    ]),
  );
const STORED =
  /example_answer|sparql|expected_result|at_least_one|owl_2_rl|inference|provenance|solutions|\^\^|urn:number/u;

beforeEach(async () => {
  await i18n.changeLanguage("en");
});

describe("a new question", () => {
  it("shows each thing it holds in words", () => {
    const page = shown(null, FULL);
    expect(Object.keys(parts(page))).toEqual([
      "Example answer",
      "Query",
      "Reasoning",
      "Expected answer",
      "Tags",
      "Consolidated into it",
      "Origin",
    ]);
    expect(parts(page)).toMatchObject({
      "Example answer": "Ortwin Fabelmann",
      Tags: "people",
      "Consolidated into it": "Who asked for a fictional grant?",
      Origin: "Imported from the CQ Manager, exported on 20 Oct 2026",
    });
    expect(parts(page)["Query"]).toContain("SELECT ?person ?name");
    expect([...page.querySelectorAll("th")].map((cell) => cell.textContent)).toEqual(["person", "name"]);
    expect([...page.querySelectorAll("td")].map((cell) => cell.textContent)).toEqual([
      "ortwin",
      "Ortwin (de)",
      "8 (number)",
      "—",
    ]);
    expect(page.textContent).not.toMatch(STORED);
  });

  it("shows nothing for what it does not hold, and marks nothing as added", () => {
    expect(parts(shown(null, BARE))).toEqual({ Reasoning: "What follows from the data model counts too" });
    expect(shown(null, FULL).querySelector("[class*=app-change-]")).toBeNull();
  });

  it.each([
    [{ kind: "boolean", value: false }, "No", "Nein"],
    [{ kind: "at_least_one_solution" }, "At least one result", "Mindestens ein Ergebnis"],
    [{ kind: "solutions", variables: ["house"], rows: [] }, "No resulthouse", "Kein Ergebnishouse"],
  ] as const)("says in both languages what must come back for its check to pass: %o", async (expected, en, de) => {
    const question = { ...BARE, expected_result: expected as unknown as QuestionContent["expected_result"] };
    expect(parts(shown(null, question))["Expected answer"]).toBe(en);
    await i18n.changeLanguage("de");
    expect(parts(shown(null, question))["Erwartete Antwort"]).toBe(de);
  });
});

describe("a changed question", () => {
  it("shows what stayed once, what changed as it was and as it is, and what is gone", () => {
    const page = shown(FULL, {
      ...FULL,
      question: "Who asked for a fictional grant, and when?",
      expected_result: { kind: "at_least_one_solution" },
      tags: ["grants", "people"],
      provenance: null,
    });
    const changes = (label: string) =>
      [...page.querySelectorAll("dl > div")]
        .filter((part) => part.querySelector("dt")?.textContent === label)
        .flatMap((part) => [...part.querySelectorAll("li")])
        .map((row) => /app-change-(\w+)/u.exec(row.className)?.[1]);

    expect(parts(page)["Example answer"]).toBe("Ortwin Fabelmann");
    expect(parts(page)["Wording"]).toContain("Who petitioned for a fictional grant?");
    expect(parts(page)["Wording"]).toContain("Who asked for a fictional grant, and when?");
    expect(changes("Expected answer")).toEqual(["removed", "added"]);
    expect(parts(page)["Expected answer"]).toContain("At least one result");
    expect(changes("Tags")).toEqual(["added", "unchanged"]);
    expect(changes("Origin")).toEqual(["removed"]);
  });
});

// Review round 1: each of these changed the question, or what its check compares, and read as if nothing had.
describe("a change that is easy to lose", () => {
  const rows = (before: Partial<QuestionContent>, after: Partial<QuestionContent>) =>
    [...shown({ ...BARE, ...before }, { ...BARE, ...after }).querySelectorAll("li")].map((row) => row.textContent);
  const exactly = (variable: string, ...cells: string[]): Partial<QuestionContent> => ({
    expected_result: { kind: "solutions", variables: [variable], rows: cells.map((cell) => [cell]) },
  });

  it("names what is asked for where an exact answer is empty", () => {
    expect(rows(exactly("abbey"), exactly("priory"))).toEqual([
      "− Removed: No resultabbey",
      "+ Added: No resultpriory",
    ]);
  });

  it("says nothing of a change in what no page shows of its origin", () => {
    const origin = { source_system: "CQ Manager" as const, export_date: "2026-10-20", original_id: "7" };
    expect(rows({ provenance: origin }, { provenance: { ...origin, original_id: "8" } })).toEqual([]);
  });

  it("tells the text 8 from the number 8", () => {
    const [text, number] = rows(
      exactly("value", '"8"'),
      exactly("value", '"8"^^<http://www.w3.org/2001/XMLSchema#integer>'),
    );
    expect(text).toMatch(/value8$/u);
    expect(number).toMatch(/value8 \(integer\)$/u);
  });

  it("shows how a question without a query is to be asked", () => {
    expect(rows({}, { test_data: "example-1" })).toEqual(["+ Added: A test example"]);
    expect(rows({}, { inference: "none" })).toEqual([
      "− Removed: What follows from the data model counts too",
      "+ Added: Only what is written counts",
    ]);
  });

  it("claims no reasoning setting for a question about the process schemas, whose checks always reason", () => {
    const page = parts(shown(null, { ...BARE, graph: "process", inference: "none" }));
    expect(page).toEqual({ "Asked of": "The project's process schemas and steps" });
  });

  it("keeps two folded questions with the same words apart", () => {
    const folded = (...ids: string[]) => ({ folded: ids.map((item_id) => ({ item_id, question: "Same?" })) });
    expect(rows(folded("one"), folded("one", "two"))).toEqual(["  Same?", "+ Added: Same?"]);
  });
});

it("shows what a removed question held", () => {
  expect(parts(shown(FULL, null))).toMatchObject({
    "Example answer": "Ortwin Fabelmann",
    Tags: "people",
    Origin: "Imported from the CQ Manager, exported on 20 Oct 2026",
  });
});

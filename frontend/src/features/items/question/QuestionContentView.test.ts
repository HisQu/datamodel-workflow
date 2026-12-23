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
  folded: ["Who asked for a fictional grant?"],
  provenance: { source_system: "CQ Manager", export_date: "2026-10-20" },
};

function shown(before: QuestionContent | null, after: QuestionContent | null): HTMLElement {
  const page = document.createElement("div");
  page.innerHTML = renderToStaticMarkup(
    createElement(QuestionContentView, { before, after, projectId: null, commit: null }),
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
      "8",
      "—",
    ]);
    expect(page.textContent).not.toMatch(STORED);
  });

  it("shows nothing for what it does not hold, and marks nothing as added", () => {
    expect(parts(shown(null, BARE))).toEqual({});
    expect(shown(null, FULL).querySelector("[class*=app-change-]")).toBeNull();
  });

  it.each([
    [{ kind: "boolean", value: false }, "No", "Nein"],
    [{ kind: "at_least_one_solution" }, "At least one result", "Mindestens ein Ergebnis"],
    [{ kind: "solutions", variables: ["house"], rows: [] }, "No result", "Kein Ergebnis"],
  ] as const)("says in both languages what must come back for its check to pass: %o", async (expected, en, de) => {
    const question = { ...BARE, expected_result: expected as unknown as QuestionContent["expected_result"] };
    expect(parts(shown(null, question))).toEqual({ "Expected answer": en });
    await i18n.changeLanguage("de");
    expect(parts(shown(null, question))).toEqual({ "Erwartete Antwort": de });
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
    expect(changes("Tags")).toEqual(["unchanged", "added"]);
    expect(changes("Origin")).toEqual(["removed"]);
  });
});

it("shows what a removed question held", () => {
  expect(parts(shown(FULL, null))).toEqual(parts(shown(null, FULL)));
});

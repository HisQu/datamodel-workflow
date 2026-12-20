// @vitest-environment happy-dom
// Spec: P-21 on label lists (the owner, 15 Dec: "I18n all stuff you add to ui anyways ... single sources of
// truth"). Every screen names a list's labels through this one hook, with the texts the server gives in the
// person's language; the definition keeps the source words, which a label shows only where the server gives none.
import { act, createElement, useEffect } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { useLabelListNames, type LabelListNames } from "./useLabelListNames";

vi.mock("../../api/content/authoring/processAuthoringApi", () => ({
  readAuthoredItem: () =>
    Promise.resolve({
      name: "Fehlerarten",
      content: {
        kind: "label_list",
        definition: {
          labels: [
            {
              key: "c5",
              name: "C5 value",
              description: "Wrong amount or date.",
              guidelines: "Check the amount.",
              examples: [],
              ontology_terms: [],
            },
            {
              key: "x0",
              name: "X0 other",
              description: "None of the classes fits.",
              guidelines: "",
              examples: [],
              ontology_terms: [],
            },
          ],
        },
      },
      labelTexts: new Map([
        [
          "c5",
          {
            name: "C5 Wert",
            description: "Falscher Betrag oder falsches Datum.",
            guidelines: "20 Gulden, wo der Text 30 sagt.",
          },
        ],
        ["x0", { name: "X0 other", description: "None of the classes fits.", guidelines: "" }],
      ]),
    }),
}));

let host: HTMLDivElement;
let root: Root;
let shown: LabelListNames | null = null;

function Names() {
  const names = useLabelListNames("errors@v1");
  useEffect(() => {
    shown = names;
  });
  return null;
}

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  host.remove();
  shown = null;
});

it("names each label as the server gives it in the person's language, not by the stored source words", async () => {
  await act(async () => {
    root.render(createElement(Names));
    await new Promise((resolve) => {
      setTimeout(resolve, 0);
    });
  });
  expect(shown?.listName).toBe("Fehlerarten");
  expect([...(shown?.labels ?? [])]).toEqual([
    ["c5", "C5 Wert"],
    ["x0", "X0 other"],
  ]);
  expect(shown?.descriptions.get("c5")).toBe("Falscher Betrag oder falsches Datum.");
  expect([...(shown?.guidelines ?? [])]).toEqual([["c5", "20 Gulden, wo der Text 30 sagt."]]);
});

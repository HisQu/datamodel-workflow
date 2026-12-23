// @vitest-environment happy-dom
// Spec: the owner, 15 Dec: "the error types names are non important, they just need to know the
// error and its example". A reader chooses a round's label by its description, with the label's
// guidelines beneath it, where the list gives its worked case (the orchestrator, 15 Dec: a
// reader-facing example is guidance, translated as the rest); a label without guidelines shows its
// description alone.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import i18n from "../../../i18n";
import LabelChoice from "./LabelChoice";

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

it("offers each label by what it means, with its guidelines beneath where the list gives them", async () => {
  const labels = {
    listName: "Error types",
    labels: new Map([
      ["c5", "C5 value"],
      ["x0", "X0 other"],
    ]),
    descriptions: new Map([
      ["c5", "Wrong amount or date."],
      ["x0", "None of the classes fits."],
    ]),
    guidelines: new Map([["c5", "20 florins where the text says 30."]]),
    terms: new Map(),
    options: [],
  };
  const chosen: string[] = [];
  await act(async () => {
    root.render(
      createElement(LabelChoice, {
        legend: "Error type",
        labels,
        keys: ["c5", "x0"],
        chosen: "",
        onChoose: (key: string) => {
          chosen.push(key);
        },
      }),
    );
    await Promise.resolve();
  });
  const options = [...container.querySelectorAll("label")];
  expect(options.map((option) => option.querySelector(".app-choice-title")?.textContent)).toEqual([
    "Wrong amount or date.",
    "None of the classes fits.",
  ]);
  expect(options.map((option) => option.querySelector(".app-choice-description")?.textContent ?? null)).toEqual([
    "20 florins where the text says 30.",
    null,
  ]);
  await act(async () => {
    options[1]?.querySelector("input")?.click();
    await Promise.resolve();
  });
  expect(chosen).toEqual(["x0"]);
});

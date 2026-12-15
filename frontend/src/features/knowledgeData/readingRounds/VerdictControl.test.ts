// @vitest-environment happy-dom
// Spec (the orchestrator, 15 Dec): after a refusal is saved, the error-type choice folds to the
// chosen card alone, with one button that shows the offered cards again.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it } from "vitest";
import type { ReadingRound } from "../../../api/knowledgeData/readingRoundsApi";
import i18n from "../../../i18n";
import VerdictControl from "./VerdictControl";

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
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

it("folds a saved error type to its card and opens the offered ones again on request", async () => {
  const round = { roundId: "round", commentRequiredFor: [] } as Partial<ReadingRound> as ReadingRound;
  const own = { annotator: "rita", number: 2, verdict: "refuse" as const, errorType: "c5", comment: "", part: null };
  await act(async () => {
    root.render(createElement(VerdictControl, { round, item: 1, number: 2, own, errors: null, offered: ["c4", "c5", "x0"], onSaved: () => undefined }));
    await Promise.resolve();
  });
  const cards = () => [...container.querySelectorAll(".app-choice-title")].map((title) => title.textContent);
  expect(cards()).toEqual(["c5"]);
  const change = [...container.querySelectorAll("button")].find((button) => button.textContent === "Change the error type");
  await act(async () => { change?.click(); await Promise.resolve(); });
  expect(cards()).toEqual(["c4", "c5", "x0"]);
});

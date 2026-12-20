// @vitest-environment happy-dom
// Spec (the orchestrator, 15 Dec, B-2): a saved refusal folds to one line that names its error and says it
// was saved, so a tall card's verdict stays in view; Change shows the offered error types again.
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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
});

it("folds a saved refusal to one line and opens the offered error types again on request", async () => {
  const round = { roundId: "round", commentRequiredFor: [] } as Partial<ReadingRound> as ReadingRound;
  const own = { annotator: "rita", number: 2, verdict: "refuse" as const, errorType: "c5", comment: "", part: null };
  await act(async () => {
    root.render(
      createElement(VerdictControl, {
        round,
        item: 1,
        number: 2,
        own,
        errors: null,
        offered: ["c4", "c5", "x0"],
        onSaved: () => undefined,
      }),
    );
    await Promise.resolve();
  });
  const cards = () => [...container.querySelectorAll(".app-choice-title")].map((title) => title.textContent);
  expect(cards()).toEqual([]);
  expect(container.querySelector("[role=status]")?.textContent).toContain("c5");
  expect(container.querySelector("[role=status]")?.textContent).toContain("Saved");
  const change = [...container.querySelectorAll("button")].find((button) => button.textContent === "Change");
  await act(async () => {
    change?.click();
    await Promise.resolve();
  });
  expect(cards()).toEqual(["c4", "c5", "x0"]);
});

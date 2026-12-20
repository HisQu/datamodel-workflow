// @vitest-environment happy-dom
// Spec: WD-1+3 (Johannes, 30 Oct 11:35: "any step that takes an open Input, one that needs to be
// human defined, is a human step"; the product lead, 31 Oct: a card marks only what its kind's
// icon doesn't already say). An agent or tool step whose placement needs a person's input carries
// the person's mark, its words on hover; a person step's kind already says it. Both facts are
// module B's: the placement's from its plan (`needsPerson`), the kind's from its served table.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { holdProcessTerms } from "../../../api/content/processTermWords";
import i18n from "../../../i18n";
import { holdServedKindAxes } from "../model/processFixtures";
import type { StepDefinitionKind } from "./stepKind";
import StepKindMark from "./StepKindMark";

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  holdServedKindAxes();
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  container.remove();
});

async function show(kind: StepDefinitionKind, needsPerson?: boolean): Promise<Element | null> {
  await act(async () => {
    root.render(createElement(StepKindMark, needsPerson === undefined ? { kind } : { kind, needsPerson }));
    await Promise.resolve();
  });
  return container.querySelector('[role="img"]');
}

describe("StepKindMark's person mark (WD-1+3)", () => {
  it.each(["agent", "tool"] as const)(
    "marks a %s step that needs a person's input, named for screen readers and on hover",
    async (kind) => {
      const mark = await show(kind, true);
      expect(mark?.getAttribute("aria-label")).toBe("Person input needed");
      expect(mark?.textContent).toContain("Person input needed");
    },
  );

  it.each([
    { kind: "human", needsPerson: true, case: "a person step: its kind already says a person answers" },
    { kind: "agent", needsPerson: false, case: "an agent step with inputs covered" },
    { kind: "agent", needsPerson: undefined, case: "an agent step with no plan" },
  ] as const)("adds nothing to $case", async ({ kind, needsPerson }) => {
    expect(await show(kind, needsPerson)).toBeNull();
  });

  it("adds nothing before the kinds' table arrives: it never guesses what a kind implies", async () => {
    holdProcessTerms({ core: "dmw-process 1.2.0-dev", terms: [], itemKinds: {}, stepKinds: {}, stepKindAxes: {} });
    expect(await show("agent", true)).toBeNull();
  });
});

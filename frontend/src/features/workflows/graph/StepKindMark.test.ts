// @vitest-environment happy-dom
// Spec: WD-1+3 (Johannes, 30 Oct 11:35: "any step that takes an open Input, one that needs to be
// human defined, is a human step"): an agent or tool step whose placement needs a person's input
// carries the person's mark, its words on hover; a person step's own icon already says it. The
// fact is module B's plan's (`needsPerson`), so without one there is no mark.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import i18n from "../../../i18n";
import type { StepDefinitionKind } from "./stepKind";
import StepKindMark from "./StepKindMark";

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
  await act(async () => { root.unmount(); await Promise.resolve(); });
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
  it.each(["agent", "tool"] as const)("marks a %s step that needs a person's input, named for screen readers and on hover", async (kind) => {
    const mark = await show(kind, true);
    expect(mark?.getAttribute("aria-label")).toBe("Person input needed");
    expect(mark?.textContent).toContain("Person input needed");
  });

  it("adds nothing to a person step: its own icon says a person acts", async () => {
    expect(await show("human", true)).toBeNull();
  });

  it.each([
    { needsPerson: false, case: "inputs covered" },
    { needsPerson: undefined, case: "no plan" },
  ])("adds nothing to an agent step with $case", async ({ needsPerson }) => {
    expect(await show("agent", needsPerson)).toBeNull();
  });
});

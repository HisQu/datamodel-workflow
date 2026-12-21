// @vitest-environment happy-dom
// Spec: #336, reviews.md R-3 and ADR-0044 ("the person's actions sit with the fix that names them"): a block of the
// merge offers what module B serves as its way on (`mergeBlocks.remedies`), each by its existing name and where the
// caller may take it: Send back opens the bar's form, "Check this version" checks the head again, and in a Run whose
// step offers a talk, "Talk with the agent" opens it with the block report. The page adds no remedy B does not serve.
// Real path: the served review as decoded; the talk and the bar's opener are stand-ins (doubles). Fictional data.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Review } from "../../../api/content/reviewDecoders";
import i18n from "../../../i18n";
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { StatementCorrectionContext, type StatementCorrection } from "../../chatReferences";
import { fictionalBlockedReview, servedActions } from "../state/reviewFixtures";
import MergeBlocksNotice from "./MergeBlocksNotice";

let host: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  await i18n.changeLanguage("en");
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

function show(review: Review, opener = vi.fn(), correction: StatementCorrection | null = null) {
  const notice = createElement(MergeBlocksNotice, {
    review,
    technical: false,
    onChanged: () => undefined,
    onOpenDecision: opener,
  });
  act(() => {
    root.render(withWorkspace(createElement(StatementCorrectionContext.Provider, { value: correction }, notice)));
  });
}
const button = (label: string) => [...host.querySelectorAll("button")].find((entry) => entry.textContent === label);

it("offers Send back and Check this version on a block of new violations, and Send back opens the bar's form", () => {
  const opener = vi.fn();
  show(fictionalBlockedReview(), opener);
  expect(button("Check this version")).toBeDefined();
  // Outside a Run there is no talk to open.
  expect(button("Talk with the agent")).toBeUndefined();
  act(() => {
    button("Send back")?.click();
  });
  expect(opener).toHaveBeenCalledWith("request_changes");
});

it("opens the Run's talk with the block report", () => {
  const correct = vi.fn();
  show(fictionalBlockedReview(), vi.fn(), { correct });
  act(() => {
    button("Talk with the agent")?.click();
  });
  expect(correct).toHaveBeenCalledWith(expect.stringContaining("Name a diocese."));
});

it("shows a remedy only where module B serves it and the caller may take it", () => {
  const blocked = fictionalBlockedReview();
  show({ ...blocked, actions: servedActions({ merge: "merge_blocked", request_changes: "curates_none" }) });
  expect(button("Send back")).toBeUndefined();
  expect(button("Check this version")).toBeDefined();
  show({ ...blocked, mergeBlocks: { ...blocked.mergeBlocks, remedies: {} } });
  expect(button("Send back")).toBeUndefined();
  expect(button("Check this version")).toBeUndefined();
});

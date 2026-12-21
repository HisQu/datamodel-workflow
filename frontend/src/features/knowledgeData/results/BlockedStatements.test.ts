// @vitest-environment happy-dom
// Spec: #336 and REV-05: the statements an acceptance's checks block on come with a next step. In a Run whose step
// offers a talk, "Talk with the agent" (its one name, threads.talk.open) opens it with those statements; outside one
// there is no talk to open. Real path: the list as `acceptance_blocked_by_checks` details it; the talk is a stand-in
// (double).
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { UiError } from "../../../errors/uiError";
import { StatementCorrectionContext } from "../../chatReferences";
import BlockedStatements from "./BlockedStatements";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));

const REASONS = ["A fictional monk needs a name.", "The reasoning did not run on this result."];
const refused: UiError = {
  kind: "problem",
  problem: {
    type: "urn:dmw:error:acceptance_blocked_by_checks",
    title: "",
    status: 409,
    detail: "",
    instance: "/",
    requestId: "",
    code: "acceptance_blocked_by_checks",
    details: { status: "fail", problems: REASONS.map((reason) => ({ extraction: null, index: null, reason })) },
  },
};

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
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

const talk = () => [...host.querySelectorAll("button")].find((button) => button.textContent === "threads.talk.open");

it("opens the step's talk with the statements the checks block on", () => {
  const correct = vi.fn();
  act(() => {
    root.render(
      createElement(
        StatementCorrectionContext.Provider,
        { value: { correct } },
        createElement(BlockedStatements, { error: refused, results: [] }),
      ),
    );
  });
  act(() => {
    talk()?.click();
  });
  expect(correct).toHaveBeenCalledWith(REASONS.map((reason) => `- ${reason}`).join("\n"));
});

it("offers no talk where the step offers none", () => {
  act(() => {
    root.render(createElement(BlockedStatements, { error: refused, results: [] }));
  });
  expect(host.textContent).toContain(REASONS[0]);
  expect(talk()).toBeUndefined();
});

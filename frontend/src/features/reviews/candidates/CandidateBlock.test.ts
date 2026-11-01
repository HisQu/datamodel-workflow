// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import CandidateBlock from "./CandidateBlock";

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key }) }));
vi.mock("../../../shell/workspace", () => ({ useWorkspace: () => ({ isActive: true }) }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  vi.unstubAllGlobals();
});

// Spec: SOT-02 slice 1b: proposing a possible duplicate needs COMMENT, which a reader of the project has; editing
// needs PROPOSE_CHANGE. Fictional terms only.
it("offers a reader who may not edit to propose a possible duplicate", () => {
  const props = { views: [], modules: [], head: "h1", changeSetId: "cs", projectId: "p", termIri: "urn:fictional:Monachus", termName: "Monachus", labels: {} };
  act(() => {
    root.render(createElement(CandidateBlock, { ...props, canEdit: false, canPropose: true, onChanged: () => undefined }));
  });
  expect(host.textContent).toContain("reviews.curation.candidates.propose");
});

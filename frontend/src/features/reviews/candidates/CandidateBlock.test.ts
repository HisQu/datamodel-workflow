// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { CandidateView } from "../../../api/content/curationApi";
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

const view = (target: string, summaryLabel: string | null): CandidateView => ({
  candidate: {
    candidateId: target,
    term: "urn:fictional:Monachus",
    target,
    scores: { total: 0.8, lexical: null, semantic: null, structural: null },
    evidence: [],
    sources: [],
    state: "open",
    resolution: null,
    history: [],
  },
  termSummary: null,
  targetSummary: summaryLabel === null ? null : { iri: target, kind: "class", label: summaryLabel, module: "core", moduleName: "Fictional core" },
  fields: [],
  needsResolution: true,
  suggestsMerge: false,
}) as unknown as CandidateView;

function showTargets(views: readonly CandidateView[], labels: Readonly<Record<string, string>>) {
  const props = { views, modules: [], head: "h1", changeSetId: "cs", projectId: "p", termIri: "urn:fictional:Monachus", termName: "Monachus", labels };
  act(() => {
    root.render(createElement(CandidateBlock, { ...props, canEdit: false, canPropose: false, onChanged: () => undefined }));
  });
}

// Spec: P-E and P-F, as the review's other parts since usability round 4 (the orchestrator, 4 Nov, follow-up 4): a
// possible duplicate's target is named by the review's names (reader's language) before the server summary's English
// label, and never by its IRI.
it("names a candidate's target by the review's names, not the summary's English label", () => {
  showTargets([view("urn:fictional:Frater", "Friar")], { "urn:fictional:Frater": "Bettelmönch" });
  expect(host.textContent).toContain("Bettelmönch");
  expect(host.textContent).not.toContain("Friar");
});

it("says a target has no label rather than showing its IRI", () => {
  showTargets([view("urn:fictional:Frater", null)], {});
  expect(host.textContent).toContain("reviews.unnamedTerm");
  expect(host.innerHTML).not.toContain("urn:fictional:Frater");
});

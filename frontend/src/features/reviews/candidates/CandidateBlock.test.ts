// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { CandidateView } from "../../../api/content/curationApi";
import { pressInEditor } from "../../../ui/content/source/monaco/editorInput.test.fixture";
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
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

// Spec: SOT-02 slice 1b: proposing a possible duplicate needs COMMENT, which a reader of the project has; editing
// needs PROPOSE_CHANGE. Fictional terms only.
it("offers a reader who may not edit to propose a possible duplicate", () => {
  const props = {
    views: [],
    modules: [],
    head: "h1",
    changeSetId: "cs",
    projectId: "p",
    termIri: "urn:fictional:Monachus",
    termName: "Monachus",
    labels: {},
  };
  act(() => {
    root.render(
      createElement(CandidateBlock, { ...props, canEdit: false, canPropose: true, onChanged: () => undefined }),
    );
  });
  expect(host.textContent).toContain("reviews.curation.candidates.propose");
});

// Spec: P-E and P-F, as the review's other parts since usability round 4 (the orchestrator, 4 Nov, follow-up 4): a
// possible duplicate's target is named by the review's names (reader's language) before the server summary's English
// label, and never by its IRI.
it("names a candidate's target by the review's names, not the summary's English label", () => {
  showTargets([view("urn:fictional:Frater", "Friar")], { "urn:fictional:Frater": "Bettelmönch" });
  expect(host.textContent).toContain("Bettelmönch");
  expect(host.textContent).not.toContain("Friar");
});

// Spec: curation-ui.md CU-8: `1`, `2`, `3` choose on a candidate, but never while the person types (#356).
it("takes the number keys, but not one typed into the source editor", () => {
  showTargets([view("urn:fictional:Frater", "Friar")], {}, true);
  const chosen = () =>
    [...host.querySelectorAll('[role="radio"]')].findIndex((choice) => choice.getAttribute("aria-checked") === "true");
  act(() => {
    pressInEditor("3");
  });
  expect(chosen()).toBe(0);
  act(() => {
    document.body.dispatchEvent(new KeyboardEvent("keydown", { key: "3", bubbles: true }));
  });
  expect(chosen()).toBe(2);
});

const view = (target: string, summaryLabel: string | null): CandidateView =>
  ({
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
    targetSummary:
      summaryLabel === null
        ? null
        : { iri: target, kind: "class", label: summaryLabel, module: "core", moduleName: "Fictional core" },
    fields: [],
    needsResolution: true,
    suggestsMerge: false,
  }) as unknown as CandidateView;

function showTargets(views: readonly CandidateView[], labels: Readonly<Record<string, string>>, canEdit = false) {
  const props = {
    views,
    modules: [],
    head: "h1",
    changeSetId: "cs",
    projectId: "p",
    termIri: "urn:fictional:Monachus",
    termName: "Monachus",
    labels,
  };
  act(() => {
    root.render(createElement(CandidateBlock, { ...props, canEdit, canPropose: false, onChanged: () => undefined }));
  });
}

it("says a target has no label rather than showing its IRI", () => {
  showTargets([view("urn:fictional:Frater", null)], {});
  expect(host.textContent).toContain("reviews.unnamedTerm");
  expect(host.innerHTML).not.toContain("urn:fictional:Frater");
});

// Spec: the orchestrator's b89 item (4 Nov, 21:02), from Johannes's 19:22 words ("daniel found it said the field above
// was big and he didn't get guided clearly", docs/sources/johannes-intent-2026-10-27-frontend.md): the decision (keep,
// merge, drop) and Apply sit above the comparison table, so they are in view without scrolling; a merge's per-field
// choices stay in the table, next to the values they choose between.
it("puts the decision and Apply above the comparison table, and a merge's field choices in it", () => {
  const merging = {
    ...view("urn:fictional:Frater", "Friar"),
    fields: [
      {
        predicate: "urn:fictional:note",
        termValues: [{ text: "Bettelorden", language: "de", isIri: false }],
        targetValues: [],
        differs: true,
        defaultAction: "add",
      },
    ],
    suggestsMerge: true,
  } as unknown as CandidateView;
  const props = {
    views: [merging],
    modules: [],
    head: "h1",
    changeSetId: "cs",
    projectId: "p",
    termIri: "urn:fictional:Monachus",
    termName: "Monachus",
    labels: {},
  };
  act(() => {
    root.render(
      createElement(CandidateBlock, { ...props, canEdit: true, canPropose: false, onChanged: () => undefined }),
    );
  });
  const table = host.querySelector("table");
  const decision = host.querySelector('[role="radiogroup"][aria-label="reviews.curation.candidates.resolution"]');
  const apply = [...host.querySelectorAll("button")].find(
    (button) => button.textContent === "reviews.curation.candidates.apply",
  );
  expect(table).not.toBeNull();
  expect(decision).not.toBeNull();
  expect(apply).toBeDefined();
  const before = (node: Node) => (node.compareDocumentPosition(table as Node) & Node.DOCUMENT_POSITION_FOLLOWING) !== 0;
  expect(before(decision as Node)).toBe(true);
  expect(before(apply as Node)).toBe(true);
  expect(table?.querySelectorAll('input[type="radio"][name="field-urn:fictional:note"]').length).toBeGreaterThan(0);
});

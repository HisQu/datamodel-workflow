// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { CandidateResolution, CandidateView } from "../../../api/content/curationApi";
import type { Review } from "../../../api/content/reviewDecoders";
import CandidateDecisions from "./CandidateDecisions";

const EX = "urn:fictional:";
vi.mock("react-i18next", () => ({
  useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "de" } }),
}));
const viewer = vi.hoisted(() => ({ id: null as string | null }));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ nameOf: (id: string) => id, currentUserId: viewer.id }),
}));
// At the head, the kept term and both targets have names; the dropped term is gone there.
vi.mock("../conflicts/conflictTermNames", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useReviewTermNames: () => ({ [`${EX}Abbas`]: "Abt", [`${EX}Abt`]: "Abt (Kern)", [`${EX}Frater`]: "Bettelmönch" }),
}));
// The version each proposal was decided at still holds the dropped term, by the name the reviewer saw.
vi.mock("../../ontology", async (importOriginal) => ({
  ...(await importOriginal<object>()),
  useTermCardsByCommit: () =>
    new Map([
      [
        "decided-1",
        new Map([[`${EX}Monachus`, { iri: `${EX}Monachus`, labels: [{ text: "Mönch", language: "de" }] }]]),
      ],
      ["found-1", new Map([[`${EX}Cella`, { iri: `${EX}Cella`, labels: [{ text: "Zelle", language: "de" }] }]])],
    ]),
}));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  host = document.createElement("div");
  root = createRoot(host);
});
afterEach(() => {
  viewer.id = null;
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
});

const resolution = (kind: CandidateResolution["kind"], target: string): CandidateResolution => ({
  kind,
  narrower: false,
  module: null,
  reason: "",
  target,
  resolvedHead: "decided-1",
  resultHead: "h2",
  items: [],
  droppedTriples: [],
  droppedTripleCount: 0,
  fieldOutcomes: [],
  actor: "u-ada",
  at: "2026-12-01T10:00:00Z",
});
const decided = (term: string, target: string, kind: CandidateResolution["kind"]): CandidateView => ({
  candidate: {
    candidateId: term,
    term,
    target,
    scores: { total: 0.9, lexical: null, semantic: null, structural: null },
    evidence: [],
    sources: [],
    state: "resolved",
    foundAtHead: "found-1",
    resolution: resolution(kind, target),
    history: [],
  },
  termSummary: null,
  targetSummary: null,
  fields: [],
  needsResolution: false,
  suggestsMerge: false,
});
const review = { changeSet: { projectId: "p", changeSetId: "cs" }, head: "h2" } as unknown as Review;

// Spec: #242 (the orchestrator's brief, 1 Dec): a decided review shows, read-only, each duplicate decision with the term
// it is about: one kept, one dropped. A dropped term is gone at the head, so it is named as it was where it was decided.
it("lists each decided duplicate with its term, the dropped one named where it was decided", () => {
  act(() => {
    root.render(
      createElement(CandidateDecisions, {
        review,
        views: [decided(`${EX}Abbas`, `${EX}Abt`, "keep_new"), decided(`${EX}Monachus`, `${EX}Frater`, "drop_new")],
      }),
    );
  });
  const rows = [...host.querySelectorAll("summary")].map((summary) => summary.textContent);
  expect(rows).toEqual(["Abt: reviews.curation.resolved.keep_new", "Mönch: reviews.curation.resolved.drop_new"]);
  expect(host.querySelector("button, input, select, textarea")).toBeNull();
});

// Spec: the orchestrator, 1 Dec (#242 walk): the viewer's own resolution reads "by you" / "von Ihnen", as the change
// set's decisions do, never "by You" / "von Sie" from the name of the current member.
it("says the viewer's own resolution was theirs, in the by-you words", () => {
  viewer.id = "u-ada";
  act(() => {
    root.render(
      createElement(CandidateDecisions, { review, views: [decided(`${EX}Monachus`, `${EX}Frater`, "drop_new")] }),
    );
  });
  expect(host.querySelector("summary")?.textContent).toBe("Mönch: reviews.curation.resolved.byYou.drop_new");
});

// Spec: #242 (Sol review of the merge e2971f7c1): a dismissal records no head of its own. When a later merge drops its
// term, the dismissal still names the term, as it was where the proposal was found, never as one without a name.
it("names a dismissed proposal's dropped term where the proposal was found", () => {
  const dismissed = decided(`${EX}Cella`, `${EX}Frater`, "drop_new");
  const view: CandidateView = {
    ...dismissed,
    candidate: { ...dismissed.candidate, state: "dismissed", resolution: null, history: [{ state: "dismissed", actor: "u-ada", at: "2026-12-01T10:00:00Z", reason: "" }] },
  };
  act(() => {
    root.render(createElement(CandidateDecisions, { review, views: [view] }));
  });
  expect(host.textContent).toContain("Zelle");
  expect(host.textContent).not.toContain("reviews.unnamedTerm");
});

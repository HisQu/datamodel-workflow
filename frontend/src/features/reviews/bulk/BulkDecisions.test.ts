// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { CandidateListing, CandidateView } from "../../../api/content/curationApi";
import { EX, fictionalReview } from "../state/reviewFixtures";
import BulkDecisions from "./BulkDecisions";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: { term?: string; target?: string }) =>
      values?.term === undefined ? key : `${values.term} → ${values.target ?? ""}`,
  }),
}));
// The review's names in the reader's language (German here), as useReviewTermNames gives them.
vi.mock("../conflicts/conflictTermNames", () => ({
  useReviewTermNames: () => ({ [`${EX}Monk`]: "Mönch", [`${EX}Friar`]: "Bettelmönch" }),
}));

const VIEW = {
  candidate: { candidateId: "c1", term: `${EX}Monk`, target: `${EX}Friar`, state: "open", scores: { total: 0.2 } },
  termSummary: { label: "Monk" },
  targetSummary: { label: "Friar" },
} as unknown as CandidateView;
const LISTING = { candidates: [VIEW], bulkKeepThreshold: 0.5 } as unknown as CandidateListing;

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

// Spec: P-E (one name for one thing everywhere) and Sol round 2 (S1) on usability round 4: the server's candidate
// summaries take English labels; a German reader sees the term in the bulk list as the outline names it.
it("names a candidate's term and target by the review's names, not the summaries' English labels", () => {
  act(() => {
    root.render(
      createElement(BulkDecisions, {
        review: fictionalReview(),
        candidates: LISTING,
        canEdit: true,
        onChanged: () => undefined,
      }),
    );
  });
  act(() => {
    host.querySelector("button")?.click();
  });
  expect(host.textContent).toContain("Mönch → Bettelmönch");
  expect(host.textContent).not.toContain("Monk → Friar");
});

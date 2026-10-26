import { expect, it } from "vitest";
import type { Publication, ReleaseSummary } from "../../../api/knowledgeData/releaseDecoders";
import type { UiError } from "../../../errors/uiError";
import { IllegalStateTransitionError } from "../../../shared/state/stateMachine";
import { INITIAL_RELEASE_DIALOG, firstIncompleteStep, releaseDialogTransition, type ReleaseDraft } from "./releaseDialogMachine";

const RELEASE: ReleaseSummary = {
  datasetId: "dataset",
  title: "Fictional register persons",
  version: { number: 1, iri: "urn:fictional", createdAt: "2026-10-26T12:00:00Z", createdBy: "curator", members: 1, packageDigest: "sha256:0", packageQuads: 4, checksStatus: "pass", checkedAgainst: "content@1" },
  researchSpace: null,
  liveInResearchSpace: false,
};
const PUBLICATION: Publication = { publicationId: "p", datasetId: "dataset", version: 1, state: "published", requestedAt: "2026-10-26T12:00:00Z", finishedAt: null, problem: null };
const REFUSED: UiError = { kind: "serverUnreachable" };
const DRAFT: ReleaseDraft = { modelVersion: "c1", overrides: new Map(), title: "Fictional", licence: "CC-BY-4.0", description: "", toResearchSpace: true };

it("walks what, metadata and where, then releases and publishes", () => {
  // Spec: knowledge-data.md K-12: one dialog in three steps; K-13: then ResearchSpace.
  let state = releaseDialogTransition(INITIAL_RELEASE_DIALOG, { type: "go", step: "metadata" });
  state = releaseDialogTransition(state, { type: "go", step: "where" });
  state = releaseDialogTransition(state, { type: "submit" });
  expect(state).toEqual({ status: "releasing" });
  state = releaseDialogTransition(state, { type: "released", release: RELEASE, publish: true });
  expect(state).toEqual({ status: "publishing", release: RELEASE });
  state = releaseDialogTransition(state, { type: "published", publication: PUBLICATION });
  expect(state).toEqual({ status: "done", release: RELEASE, publication: PUBLICATION, publishError: null });
});

it("returns a refused release to its first step with the report, and refuses an early submit", () => {
  // Spec: K-12: a release that fails its checks is not made; what was picked caused it.
  const where = releaseDialogTransition(INITIAL_RELEASE_DIALOG, { type: "go", step: "where" });
  const refused = releaseDialogTransition(releaseDialogTransition(where, { type: "submit" }), { type: "refused", error: REFUSED });
  expect(refused).toEqual({ status: "editing", step: "what", error: REFUSED });
  expect(() => releaseDialogTransition(INITIAL_RELEASE_DIALOG, { type: "submit" })).toThrow(IllegalStateTransitionError);
});

it("keeps the release when publishing fails, and skips ResearchSpace when not chosen", () => {
  const releasing = { status: "releasing" } as const;
  const publishing = releaseDialogTransition(releasing, { type: "released", release: RELEASE, publish: true });
  expect(releaseDialogTransition(publishing, { type: "publishFailed", error: REFUSED })).toEqual({ status: "done", release: RELEASE, publication: null, publishError: REFUSED });
  expect(releaseDialogTransition(releasing, { type: "released", release: RELEASE, publish: false })).toEqual({ status: "done", release: RELEASE, publication: null, publishError: null });
});

it("names the first step that is not complete", () => {
  expect(firstIncompleteStep(DRAFT, ["a#1"])).toBeNull();
  expect(firstIncompleteStep(DRAFT, [])).toBe("what");
  expect(firstIncompleteStep({ ...DRAFT, modelVersion: null }, ["a#1"])).toBe("what");
  expect(firstIncompleteStep({ ...DRAFT, licence: " " }, ["a#1"])).toBe("metadata");
});

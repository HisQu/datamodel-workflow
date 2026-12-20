import { describe, expect, it } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { ReviewRequest } from "../../../api/content/reviewCollaborationApi";
import { orderedRequests, requestsForUnit, reviewableItemIds } from "./requestScope";

const ABBEY: ReviewUnit = {
  key: "term:https://example.org/fictional#Abbey",
  kind: "term",
  digest: "d",
  items: [
    { kind: "ontology_module", itemId: "core" },
    { kind: "shapes", itemId: "shapes" },
  ],
  change: "added",
  term: "https://example.org/fictional#Abbey",
  termKind: "class",
  addedTriples: [],
  removedTriples: [],
  addedCount: 1,
  bulkRefusal: null,
  removedCount: 0,
};

function request(
  id: string,
  unitKeys: readonly string[],
  state: ReviewRequest["state"] = "open",
  at = "2026-10-21T09:00:00Z",
): ReviewRequest {
  return {
    requestId: id,
    changeSetId: "cs",
    askedBy: "ada",
    asked: "cy",
    unitKeys,
    note: "Look",
    state,
    at,
    history: [],
  };
}

describe("review requests", () => {
  it("shows a unit the requests for it and for the whole change set", () => {
    const requests = [request("whole", []), request("abbey", [ABBEY.key]), request("priory", ["term:x#Priory"])];

    expect(requestsForUnit(requests, ABBEY).map((entry) => entry.requestId)).toEqual(["whole", "abbey"]);
    expect(requestsForUnit(requests, { ...ABBEY, key: "conversation", kind: "conversation" })).toHaveLength(3);
  });

  // Spec: who may review an item is the server's answer per item (accounts.md GS-6); the page
  // only names, for each person, the unit's items that answer includes them for.
  it("names the unit's items a person may review, as the server answered for each item", () => {
    const reviewers = new Map([
      ["core", ["cy"]],
      ["shapes", ["bo", "cy"]],
    ]);

    expect(reviewableItemIds(reviewers, "cy", ABBEY.items)).toEqual(["core", "shapes"]);
    expect(reviewableItemIds(reviewers, "bo", ABBEY.items)).toEqual(["shapes"]);
    expect(reviewableItemIds(reviewers, "ada", ABBEY.items)).toEqual([]);
    expect(reviewableItemIds(new Map(), "cy", ABBEY.items)).toEqual([]);
  });

  it("puts open requests first, newest first", () => {
    const ordered = orderedRequests([
      request("old", [], "open", "2026-10-20T09:00:00Z"),
      request("done", [], "done", "2026-10-21T10:00:00Z"),
      request("new", [], "open", "2026-10-21T08:00:00Z"),
    ]);

    expect(ordered.map((entry) => entry.requestId)).toEqual(["new", "old", "done"]);
  });
});

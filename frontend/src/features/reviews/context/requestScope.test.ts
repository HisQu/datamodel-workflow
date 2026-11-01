import { describe, expect, it } from "vitest";
import type { ReviewUnit } from "../../../api/content/curationApi";
import type { ReviewRequest } from "../../../api/content/reviewCollaborationApi";
import { curatedItemIds, orderedRequests, requestsForUnit } from "./requestScope";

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
  addedTriples: [],
  removedTriples: [],
  addedCount: 1,
  bulkRefusal: null,
  removedCount: 0,
};

function request(id: string, unitKeys: readonly string[], state: ReviewRequest["state"] = "open", at = "2026-10-21T09:00:00Z"): ReviewRequest {
  return { requestId: id, changeSetId: "cs", askedBy: "ada", asked: "cy", unitKeys, note: "Look", state, at, history: [] };
}

describe("review requests", () => {
  it("shows a unit the requests for it and for the whole change set", () => {
    const requests = [request("whole", []), request("abbey", [ABBEY.key]), request("priory", ["term:x#Priory"])];

    expect(requestsForUnit(requests, ABBEY).map((entry) => entry.requestId)).toEqual(["whole", "abbey"]);
    expect(requestsForUnit(requests, { ...ABBEY, key: "conversation", kind: "conversation" })).toHaveLength(3);
  });

  it("names the unit's items a person curates, by kind or by item", () => {
    const assignments = [
      { assignmentId: "a1", userId: "cy", itemKind: "ontology_module", itemId: null },
      { assignmentId: "a2", userId: "cy", itemKind: "shapes", itemId: "other-shapes" },
      { assignmentId: "a3", userId: "bo", itemKind: "shapes", itemId: "shapes" },
    ];

    expect(curatedItemIds(assignments, "cy", ABBEY.items)).toEqual(["core"]);
    expect(curatedItemIds(assignments, "bo", ABBEY.items)).toEqual(["shapes"]);
    expect(curatedItemIds(assignments, "ada", ABBEY.items)).toEqual([]);
  });

  it("puts open requests first, newest first", () => {
    const ordered = orderedRequests([request("old", [], "open", "2026-10-20T09:00:00Z"), request("done", [], "done", "2026-10-21T10:00:00Z"), request("new", [], "open", "2026-10-21T08:00:00Z")]);

    expect(ordered.map((entry) => entry.requestId)).toEqual(["new", "old", "done"]);
  });
});

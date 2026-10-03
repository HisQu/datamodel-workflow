import { moveThread, openPane, opposite, parseWorkspaceSearch, restoredPane, storedPane } from "./navigation";

test("links preserve the working side and open a closed opposite side", () => {
  const left = { view: "document" as const, target: { view: "document" as const, document_id: "archive/12" } };
  const selected = openPane({ left, branch: "coreApplied" }, opposite("left"), { view: "ontology" });
  expect(selected.left).toEqual(left);
  expect(selected.right?.view).toBe("ontology");
  expect(selected.branch).toBe("coreApplied");
});

test("URL restoration keeps opaque IDs and rejects mismatched view pins", () => {
  const selected = parseWorkspaceSearch({
    left: { view: "document", target: { view: "document", document_id: "Ä/archive/12", source_revision: "exact" }, pinned: true },
    right: { view: "ontology", target: { view: "thread", thread_id: "private" } },
  });
  expect(restoredPane(storedPane(selected.left))).toEqual(selected.left);
  expect(selected.right?.target).toBeUndefined();
  expect(parseWorkspaceSearch({ left: "broken" }).left).toBeUndefined();
});

test("manual ordering moves identities without duplicating or dropping neighbours", () => {
  expect(moveThread(["a", "b", "c"], "c", "a")).toEqual(["c", "a", "b"]);
  expect(moveThread(["a", "b"], "a", "a")).toEqual(["a", "b"]);
});

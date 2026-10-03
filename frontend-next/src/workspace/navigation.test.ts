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

test("a document link restores its corpus and exact revision without requiring a display label", () => {
  const exact = { corpus_id: "private-archive", document_id: "letter/7", revision: "rev-1", text_sha256: "a".repeat(64) };
  const selected = parseWorkspaceSearch({ left: { view: "document", document: exact } });
  expect(selected.left?.document).toMatchObject(exact);
  const pin = { view: "document" as const, corpus_id: exact.corpus_id, document_id: exact.document_id, source_revision: exact.revision };
  expect(restoredPane(storedPane({ view: "document", target: pin, pinned: true }))?.target).toEqual(pin);
});

test("run links and pins retain the historical attempt rather than following the latest run", () => {
  const pin = { view: "pipeline" as const, recipe_id: "review", thread_id: "thread-7", run_id: "old-attempt" };
  const selected = parseWorkspaceSearch({ right: { view: "pipeline", target: pin, pinned: true } });
  expect(restoredPane(storedPane(selected.right))?.target).toEqual(pin);
});

test("an originless release result can be restored without inventing a producing thread", () => {
  const reference = { kind: "extraction_release", producer_id: "release-1", sha256: "b".repeat(64) };
  const pin = { view: "thread" as const, result_reference: reference };
  const selected = parseWorkspaceSearch({ right: { view: "thread", target: pin, pinned: true } });
  expect(selected.right?.artifact).toEqual(reference);
  expect(restoredPane(storedPane(selected.right))?.artifact).toEqual(reference);
  expect(selected.right?.target).not.toHaveProperty("thread_id", "release-1");
});

test("an ontology term link retains the release closure while the other pane stays unchanged", () => {
  const left = { view: "document" as const, target: { view: "document" as const, document_id: "letter-7" }, pinned: true };
  const target = { view: "ontology" as const, release_sha256: "c".repeat(64), term_iri: "https://example.org/Person" };
  const selected = openPane({ left }, "right", { view: "ontology", target, pinned: true });
  expect(selected.left).toEqual(left);
  expect(restoredPane(storedPane(selected.right))?.target).toEqual(target);
});

test("candidate ontology links retain the original result on URL and preference restoration", () => {
  const reference = { kind: "model", producer_id: "model", sha256: "a".repeat(64),
    origin: { thread_id: "original-thread", attempt_id: "old-run", item_id: "item", stage_id: "model", sha256: "a".repeat(64) } };
  const target = { view: "ontology" as const, release_sha256: "b".repeat(64), term_iri: "urn:Person", result_reference: reference };
  const selected = parseWorkspaceSearch({ right: { view: "ontology", target, pinned: true } });
  expect(selected.right?.target).toEqual(target);
  expect(restoredPane(storedPane(selected.right))?.target).toEqual(target);
});

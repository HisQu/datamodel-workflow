import { APP_VIEWS, appViewUpdates, annotationBatchViewUpdates, legacyGenerationViewUpdates, linkedDocumentViewUpdates, parseAppView, sourceThreadViewUpdates, threadViewUpdates } from "./appViews";

test("recognizes every view and falls back to the Regest viewer for unknown links", () => {
  expect(APP_VIEWS.map(option => option.view)).toEqual(["regest", "split", "ontology", "threads", "sources", "pipelines"]);
  for (const option of APP_VIEWS) expect(parseAppView(option.view)).toBe(option.view);
  expect(parseAppView("missing")).toBe("regest");
  expect(parseAppView(null)).toBe("regest");
});

test("switching views clears incompatible review dialogs without touching record context", () => {
  const current = new URLSearchParams("rid=RG-1&ontology_source=core&dialog=ner-review&ner_version=v2");
  for (const [key, value] of Object.entries(appViewUpdates("threads"))) {
    if (value === null) current.delete(key);
    else current.set(key, value);
  }
  expect(current.get("view")).toBe("threads");
  expect(current.get("rid")).toBe("RG-1");
  expect(current.get("ontology_source")).toBe("core");
  expect(current.has("dialog")).toBe(false);
  expect(current.has("ner_version")).toBe(false);
  expect(appViewUpdates("regest").view).toBeNull();
});

test("record entry scopes the inbox and explicit thread selection is addressable", () => {
  expect(threadViewUpdates("RG-1", null, true)).toMatchObject({
    view: "threads", thread_document: "RG-1", thread: null, new_thread: "1", new_thread_task: null,
  });
  expect(threadViewUpdates("RG-1", null, true, "datamodel")).toMatchObject({
    view: "threads", thread_document: "RG-1", thread: null, new_thread: "1", new_thread_task: "datamodel",
  });
  expect(threadViewUpdates(null, "thread-2")).toMatchObject({
    view: "threads", thread_document: null, thread: "thread-2", new_thread: null, new_thread_task: null,
  });
  expect(appViewUpdates("threads")).not.toHaveProperty("thread_document");
});

test("an old NER Generate bookmark opens the same record annotation composer", () => {
  expect(legacyGenerationViewUpdates("ner-generate", "RG-1")).toMatchObject({
    view: "threads", thread_document: "RG-1", thread: null, new_thread: "1",
    new_thread_task: "annotation", dialog: null, ner_version: null,
  });
  expect(legacyGenerationViewUpdates("ner-review", "RG-1")).toBeNull();
  expect(legacyGenerationViewUpdates("ner-generate", null)).toBeNull();
});

test("an old ontology Generate bookmark opens a datamodel composer for the exact record", () => {
  expect(legacyGenerationViewUpdates("ontology-generate", "RG-1")).toMatchObject({
    view: "threads", thread_document: "RG-1", thread: null, new_thread: "1",
    new_thread_task: "datamodel", dialog: null, ontology_version: null,
  });
  expect(legacyGenerationViewUpdates("ontology-review", "RG-1")).toBeNull();
  expect(legacyGenerationViewUpdates("ontology-generate", null)).toBeNull();
});

test("annotation batch entry opens only the batch controls in the threads view", () => {
  expect(annotationBatchViewUpdates()).toMatchObject({
    view: "threads", batch: "1", thread: null, thread_document: null, new_thread: null,
  });
  expect(appViewUpdates("threads").batch).toBeNull();
  expect(threadViewUpdates(null, "thread-2").batch).toBeNull();
});

test("source threads preserve opaque IDs and return to Sources explicitly", () => {
  const id = "collection/alpha_1:7";
  expect(sourceThreadViewUpdates(id, null, true)).toMatchObject({
    view: "threads", thread_document: id, source_document: id, new_thread: "1",
  });
  expect(linkedDocumentViewUpdates(id)).toMatchObject({ view: "sources", source_document: id });
  expect(linkedDocumentViewUpdates("RG-1")).toMatchObject({ view: "sources", source_document: "RG-1" });
  expect(linkedDocumentViewUpdates("other/corpus-record")).toMatchObject({ view: "sources", source_document: "other/corpus-record" });
});

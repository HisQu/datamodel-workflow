import { describe, expect, it, vi } from "vitest";
import type { SourceDocument } from "../../../api/content/sourcesApi";
import type { DocumentVersionRef } from "../../../shared/references/contentReferences";
import { SourceDocumentCache } from "./sourceDocumentCache";

// Fictional documents; sharing, bounds and aborts are covered by SharedReads's tests.
const documentOf = (reference: DocumentVersionRef): SourceDocument => ({
  ref: reference,
  corpusId: "letters",
  key: `key-${reference.documentId}`,
  metadata: {},
  fullText: "",
  unitContexts: new Map(),
  tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
  segments: [],
});
const ref = (documentId: string): DocumentVersionRef => ({ documentId, version: "v1" });
const signal = () => new AbortController().signal;
const loader = () => vi.fn((reference: DocumentVersionRef) => Promise.resolve(documentOf(reference)));

describe("the session's document cache", () => {
  it("reads a version once for every view of it", async () => {
    const load = loader();
    const cache = new SourceDocumentCache(load);
    const [first, second] = await Promise.all([cache.read(ref("a"), signal()), cache.read(ref("a"), signal())]);
    expect(second).toBe(first);
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("shares one download between a name and a text, together or one after the other", async () => {
    const load = loader();
    const cache = new SourceDocumentCache(load);
    await Promise.all([cache.name(ref("a"), signal()), cache.read(ref("a"), signal())]);
    await cache.name(ref("b"), signal());
    await cache.read(ref("b"), signal());
    expect(load).toHaveBeenCalledTimes(2);
  });

  it("keeps names apart from texts, so a name is read once even after its text is gone", async () => {
    const load = loader();
    const cache = new SourceDocumentCache(load);
    await expect(cache.name(ref("a"), signal())).resolves.toBe("key-a");
    // Twenty other texts push the text of "a" out; its name stays.
    for (let index = 0; index < 20; index += 1) {
      await cache.read(ref(`other-${String(index)}`), signal());
    }
    await expect(cache.name(ref("a"), signal())).resolves.toBe("key-a");
    expect(load).toHaveBeenCalledTimes(21);
  });

  it("tells watchers when a version or its name is read", async () => {
    const cache = new SourceDocumentCache(loader());
    const listener = vi.fn();
    const stop = cache.watch(ref("a"), listener);
    await cache.read(ref("a"), signal());
    await cache.name(ref("b"), signal());
    await Promise.resolve();
    expect(listener).toHaveBeenCalledTimes(1);
    stop();
  });
});

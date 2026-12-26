// @vitest-environment happy-dom
import { beforeEach, expect, it } from "vitest";
import { preparationPath, readPreparationAddress } from "./intentAddress";
import type { ThreadIntent } from "./threadIntent";

const searchOf = (path: string) => new URLSearchParams(path.slice(path.indexOf("?")));

// Each case is its own tab: no draft kept by another case.
beforeEach(() => {
  window.sessionStorage.clear();
});

const INTENTS: readonly ThreadIntent[] = [
  {
    kind: "run",
    projectId: "fictional-project",
    returnTo: "/documents/letter-1@v2#part.1",
    workflow: "workflow-1@abc",
    entries: [
      {
        document: { documentId: "letter-1", version: "v2" },
        label: "Letter 1",
        segmentPath: "part.1",
        context: "head",
      },
    ],
    corpusVersion: "letters@c1",
  },
  {
    kind: "author",
    projectId: "fictional-project",
    returnTo: null,
    itemKind: "prompt",
    draft: { text: "Fictional prompt" },
    name: "",
  },
  {
    kind: "edit",
    projectId: "fictional-project",
    returnTo: "/items/step-1@def",
    itemKind: "step",
    item: "step-1@def",
    name: "Annotate",
  },
  {
    kind: "edit",
    projectId: "fictional-project",
    returnTo: null,
    itemKind: "workflow",
    item: "wf-1@a",
    name: "Model",
    way: "with_the_agent",
  },
  { kind: "fork", projectId: "fictional-project", returnTo: "/threads/thread-1", threadId: "thread-1", atEntry: 12 },
  {
    kind: "memory",
    projectId: "fictional-project",
    returnTo: null,
    threadId: "thread-1",
    passages: [{ entry: "thread-1#3", quote: "a fictional quote", occurrence: 0 }],
    skipped: 1,
  },
  { kind: "release", projectId: "fictional-project", returnTo: "/data-model" },
  {
    kind: "run",
    projectId: "fictional-project",
    returnTo: "/documents/fictional-document@1",
    workflow: "wf@1",
    entries: [],
    corpusVersion: null,
    contentVersion: "project@older",
  },
  {
    kind: "edit",
    projectId: "fictional-project",
    returnTo: "/threads/thread-1",
    itemKind: "workflow",
    item: "wf-1@a",
    name: "Annotate",
    within: "root-1@b",
    into: "change-set-1",
  },
  {
    kind: "run",
    projectId: "fictional-project",
    returnTo: "/data-model",
    workflow: null,
    entries: [],
    corpusVersion: null,
    inputValues: { version: "https://example.invalid/harbour/ontology main" },
  },
];

it.each(INTENTS)("reads back the $kind intent and its request key from the address", (intent) => {
  const path = preparationPath({ intent, requestKey: "request-1" });
  expect(path.startsWith("/threads/new?")).toBe(true);
  expect(readPreparationAddress(searchOf(path))).toEqual({ intent, requestKey: "request-1" });
});

it("refuses an address without a valid intent or request key", () => {
  expect(readPreparationAddress(new URLSearchParams("intent=%7B%7D&request=r"))).toBeNull();
  expect(readPreparationAddress(new URLSearchParams("intent=not-json&request=r"))).toBeNull();
  const path = preparationPath({ intent: INTENTS[3] as ThreadIntent, requestKey: "r" });
  const withoutKey = searchOf(path);
  withoutKey.delete("request");
  expect(readPreparationAddress(withoutKey)).toBeNull();
});

it("reads a memory preparation saved before passages carried their exact entry, as that version cited it (BA16-01, Sol M1)", () => {
  const saved = {
    kind: "memory",
    projectId: "fictional-project",
    returnTo: null,
    threadId: "thread-1",
    passages: [{ entryNumber: 4, quote: "a fictional quote", occurrence: 2 }],
    skipped: 0,
  };
  const address = readPreparationAddress(new URLSearchParams({ intent: JSON.stringify(saved), request: "request-1" }));
  expect(address).toEqual({
    intent: { ...saved, passages: [{ entry: "thread-1#4", quote: "a fictional quote", occurrence: 2 }] },
    requestKey: "request-1",
  });
});

it("goes back only to a path of this app", () => {
  for (const returnTo of ["//elsewhere.example/x", "https://elsewhere.example/x", "javascript:alert(1)"]) {
    const intent: ThreadIntent = { kind: "import", projectId: "fictional-project", returnTo, corpusId: null };
    expect(readPreparationAddress(searchOf(preparationPath({ intent, requestKey: "r" })))?.intent.returnTo).toBeNull();
  }
});

it("reads an edit address written before ways had names as the edit by hand (F116)", () => {
  const saved = {
    kind: "edit",
    projectId: "fictional-project",
    returnTo: null,
    itemKind: "step",
    item: "step-1@a",
    name: "Annotate",
    byHand: true,
  };
  expect(readPreparationAddress(new URLSearchParams({ intent: JSON.stringify(saved), request: "r" }))?.intent).toEqual({
    kind: "edit",
    projectId: "fictional-project",
    returnTo: null,
    itemKind: "step",
    item: "step-1@a",
    name: "Annotate",
    way: "by_hand",
  });
});

// Spec: a form's unsaved draft never travels in the preparation's address (26 Nov, the orchestrator on Sol R3's
// finding): a long draft still loads, and an address copied to another tab carries no draft.
it("keeps a form's draft out of the address: this tab reads it back, another tab gets none", () => {
  const draft = { kind: "artifact", name: "Fictional places", content: "x".repeat(20_000) };
  const intent: ThreadIntent = {
    kind: "edit",
    projectId: "fictional-project",
    returnTo: null,
    itemKind: "artifact",
    item: "artifact-1@a",
    name: "Fictional places",
    way: "with_the_agent",
    draft,
    saveAs: "copy",
  };
  const path = preparationPath({ intent, requestKey: "request-draft" });
  expect(path).not.toContain("Fictional%20places%22%2C%22content");
  expect(path.length).toBeLessThan(500);
  expect(readPreparationAddress(searchOf(path))?.intent).toEqual(intent);
  window.sessionStorage.clear();
  const { draft: _carried, ...withoutDraft } = intent;
  expect(readPreparationAddress(searchOf(path))?.intent).toEqual(withoutDraft);
});

// Spec: #104 with #258: before an entry held its context, a start from Documents wrote a regest's head as an entry of
// its own; such an address reads back as that regest with its head, not as two entries (Sol r3).
it("reads an older start from Documents, a regest and its head, as the regest with its head", () => {
  const document = { documentId: "vita-1", version: "v1" };
  const older = {
    kind: "run",
    projectId: "fictional-project",
    returnTo: null,
    workflow: null,
    corpusVersion: "vitae@c1",
    entries: [
      { document, label: "1/1", segmentPath: "subentry.2" },
      { document, label: "1/1", segmentPath: "head" },
    ],
  };
  const read = readPreparationAddress(
    searchOf(`/threads/new?intent=${encodeURIComponent(JSON.stringify(older))}&request=request-1`),
  );
  expect(read?.intent).toMatchObject({
    entries: [{ document, label: "1/1", segmentPath: "subentry.2", context: "head" }],
  });
});

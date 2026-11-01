// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import DocumentVersionLabel from "./DocumentVersionLabel";

const data = vi.hoisted(() => ({
  latest: "e".repeat(40),
  labelled: { collectionId: "letters", commit: "a".repeat(40) },
  unlabelled: { collectionId: "letters", commit: "b".repeat(40) },
}));
vi.mock("../../../api/content/sourcesApi", () => ({
  findLatestDocumentVersion: (documentId: string) => Promise.resolve({ documentId, version: data.latest }),
}));
vi.mock("../../../api/content/versionsApi", () => ({
  getVersionLabels: (_project: string, query: { collectionVersions: readonly string[] }) =>
    Promise.resolve(query.collectionVersions.map((reference) => ({
      reference,
      label: reference.endsWith(data.labelled.commit)
        ? { itemId: null, reference, version: "1.1.0", changeLine: "Fictional letters", bump: "minor", reasons: [], confirmed: true, labelledAt: "2026-10-20T12:00:00Z" }
        : null,
    }))),
}));

// Spec: F77 (Johannes, 28 Oct: a version by its release number, or its date before it has one,
// never a technical ID), IM-RULES "Readable versions" and ADR-0033 (a corpus labels itself): the
// document page names its version by the corpus's release, never by its blob hash.
it.each([
  ["the latest, labelled", data.latest, data.labelled, "Latest version 1.1.0"],
  ["the latest, before its corpus has a label", data.latest, data.unlabelled, "Latest version"],
  ["an older one", "d".repeat(40), data.labelled, "Older version"],
])("names %s by its corpus's release", async (_case, version, corpusVersion, expected) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      root.render(createElement(DocumentVersionLabel, { reference: { documentId: "letter-1", version }, corpusVersion, projectId: "project" }));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); });
    expect(host.textContent).toBe(expected);
    expect(host.innerHTML).not.toContain(version.slice(0, 7));
  } finally {
    act(() => { root.unmount(); });
    vi.unstubAllGlobals();
  }
});

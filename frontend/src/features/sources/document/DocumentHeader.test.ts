// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { expect, it, vi } from "vitest";
import { ALLOWED } from "../../../api/access/decisionFixtures";
import i18n from "../../../i18n";
import DocumentHeader from "./DocumentHeader";

const corpus = vi.hoisted(() => ({ latest: "e".repeat(40), asked: 0 }));
vi.mock("../../../shell/workspace", () => ({ useTabTitle: () => undefined }));
vi.mock("../../../api/content/sourcesApi", () => ({
  findLatestDocumentVersion: (documentId: string) => {
    corpus.asked += 1;
    return Promise.resolve({ documentId, version: corpus.latest });
  },
}));

const LETTER = { documentId: "letter-1", version: "e".repeat(40) };
// `null`: the corpora list is loading, so the corpus's latest version is unknown for a moment.
const header = (corpusCommit: string | null) =>
  createElement(DocumentHeader, {
    reference: LETTER,
    documentKey: "Letter 1",
    corpusVersion: corpusCommit === null ? null : { collectionId: "letters", commit: corpusCommit },
    segmentFocused: false,
    onStartThread: null,
    starting: ALLOWED,
  });

/** What a reader sees: the copy control's exact reference is meant for citing (F102 CP-02), as the visible-ids check reads it. */
function readable(host: HTMLElement): string {
  const copy = host.cloneNode(true) as HTMLElement;
  for (const exact of copy.querySelectorAll("[data-copy-value]")) exact.remove();
  return copy.textContent;
}

async function shown(render: (root: ReturnType<typeof createRoot>) => void, root: ReturnType<typeof createRoot>) {
  await act(async () => {
    render(root);
    await Promise.resolve();
  });
  await act(async () => {
    await Promise.resolve();
  });
}

// Spec: F77 (Johannes, 28 Oct: a version by its release number, or its date before it has one,
// never a technical ID) and IM-RULES "Readable versions": the Documents header says whether the
// open version is the document's latest, never its hash; the corpus's release is the sidebar's.
// Sol r1 on 15f7caf68: when the corpus gets a new version (an import elsewhere), it is asked again,
// so the open version can turn older; Sol r2 on 95bc10634: not while the corpora list reloads.
it("says the open version is the latest, then older once the corpus has a newer one, never its hash", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  corpus.latest = LETTER.version;
  corpus.asked = 0;
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await shown((r) => {
      r.render(header("a".repeat(40)));
    }, root);
    expect(readable(host)).toContain("Latest version");
    // The corpora list reloading (its version unknown, then the same again) asks nothing again.
    await shown((r) => {
      r.render(header(null));
    }, root);
    expect(readable(host)).toContain("Latest version");
    await shown((r) => {
      r.render(header("a".repeat(40)));
    }, root);
    expect(corpus.asked).toBe(1);

    corpus.latest = "f".repeat(40);
    await shown((r) => {
      r.render(header("b".repeat(40)));
    }, root);
    expect(readable(host)).toContain("Older version");
    expect(readable(host)).not.toContain("Latest version");
    expect(corpus.asked).toBe(2);
    for (const hash of ["e".repeat(7), "f".repeat(7)]) expect(readable(host)).not.toContain(hash);
  } finally {
    act(() => {
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
});

// Spec: P-F (internal names and IDs never reach the screen) and the orchestrator's UI wording brief, item 6:
// while the document loads, its header showed the document's ID as its title.
it("shows no document ID as its title while the document loads", async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const host = document.createElement("div");
  const root = createRoot(host);
  try {
    await shown((r) => {
      r.render(
        createElement(DocumentHeader, {
          reference: LETTER,
          documentKey: null,
          corpusVersion: null,
          segmentFocused: false,
          onStartThread: null,
          starting: ALLOWED,
        }),
      );
    }, root);
    expect(readable(host)).not.toContain(LETTER.documentId);
  } finally {
    act(() => {
      root.unmount();
    });
    vi.unstubAllGlobals();
  }
});

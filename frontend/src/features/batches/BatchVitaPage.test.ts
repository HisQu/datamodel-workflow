// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getExtraction } from "../../api/knowledgeData/knowledgeDataApi";
import type { Extraction } from "../../api/knowledgeData/knowledgeDataDecoders";
import { readBatch, type Batch } from "../../api/threads/batchesApi";
import i18n from "../../i18n";
import AssembledDocumentPage from "./BatchVitaPage";

/**
 * Spec: IM-RULES P-F: no internal name reaches the screen. The page of a document assembled from its parts' results
 * names the document, counts the parts without a result and numbers the others, the same in the list and at a
 * statement. Fictional data only.
 */

vi.mock("../../api/knowledgeData/knowledgeDataApi", () => ({ getExtraction: vi.fn() }));
vi.mock("../../api/threads/batchesApi", () => ({ readBatch: vi.fn() }));
vi.mock("../sources", () => ({ usePartName: () => ({ name: "Fictional register 7" }) }));
vi.mock("../../shell/workspace", () => ({
  useTabTitle: vi.fn(),
  WorkspaceLink: ({ route, children }: { route: string; children: string }) =>
    createElement("a", { href: route }, children),
}));
vi.mock("../knowledgeData", () => ({
  ABoxView: ({ statementParts }: { statementParts: (number: number) => React.ReactNode }) =>
    createElement("section", null, statementParts(1)),
}));

const DOCUMENT = "fictional-document@1111";
const PARTS = ["run-a#9", "run-b#12"];

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  vi.mocked(readBatch).mockResolvedValue({
    projectId: "fictional-project",
    assemblies: [
      {
        vita: DOCUMENT,
        complete: false,
        missingUnits: ["unit-3", "unit-4"],
        partOutputs: PARTS,
        membership: [["run-b#12"]],
        digest: "",
      },
    ],
  } as unknown as Batch);
  vi.mocked(getExtraction).mockImplementation((source) => {
    const [threadId = "", entry = ""] = source.split("#");
    return Promise.resolve({ source, threadId, outputEntry: Number(entry), state: "proposed" } as Extraction);
  });
  container = document.createElement("div");
  root = createRoot(container);
});
afterEach(() => {
  act(() => {
    root.unmount();
  });
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

async function open(document: string) {
  const router = createMemoryRouter([{ path: "/:batchId/:vita", element: createElement(AssembledDocumentPage) }], {
    initialEntries: [`/fictional-batch/${encodeURIComponent(document)}`],
  });
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

it("shows the document's name, how many parts are missing and numbered part results, never their keys", async () => {
  await open(DOCUMENT);

  expect(container.querySelector("h2")?.textContent).toBe("Fictional register 7");
  expect(container.textContent).toContain("Partial: 2 parts have no current result.");
  expect([...container.querySelectorAll("a")].map((link) => link.textContent)).toEqual([
    "Part result 1",
    "Part result 2",
    "Part result 2",
  ]);
  for (const key of ["unit-3", ...PARTS, DOCUMENT]) expect(container.textContent).not.toContain(key);
});

// Spec: #373 row 3: a document the batch assembled nothing for is an answer, not a crash of the app: the page
// says so in the reader's language, with no "Something went wrong" and nothing to report.
it("says that a document the batch does not hold is not available", async () => {
  await i18n.changeLanguage("de");
  await open("fictional-document@2222");
  expect(container.textContent).toContain("Dieses zusammengeführte Dokument ist nicht verfügbar.");
  expect(container.querySelector('[role="alert"]')).toBeNull();
});

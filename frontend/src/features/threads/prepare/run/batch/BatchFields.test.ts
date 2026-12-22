// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import i18n from "../../../../../i18n";
import BatchFields from "./BatchFields";
import { NEW_BATCH, type BatchForm } from "./batchForm";

/**
 * What a batch says it runs when the entries chosen above include picked parts (FR-WF-5: "a batch is the same Workflow
 * over many documents"; IM-RULES P-B): its whole documents, or every unit of them, never silently the picked parts
 * alone. Fictional data only.
 */

const COMMIT = "c".repeat(40);
const DOCUMENTS = {
  corpusId: "documents",
  name: "Fictional documents",
  latestVersion: { collectionId: "documents", commit: COMMIT },
  segmentation: {},
  segmentTypes: [],
  unitTypes: ["part"],
  writesShortKeys: false,
  segmentLabels: {},
};
let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});

afterEach(async () => {
  await act(async () => {
    root.unmount();
    await i18n.changeLanguage("en");
  });
  container.remove();
  vi.unstubAllGlobals();
});

async function render(form: BatchForm, chosenKeys: readonly string[], pickedParts: boolean): Promise<void> {
  await act(async () => {
    root.render(
      createElement(BatchFields, {
        projectId: "fictional-project",
        form,
        onChange: () => undefined,
        chosenKeys,
        pickedParts,
        corpus: DOCUMENTS,
        corpusVersion: `documents@${COMMIT}`,
        vetted: null,
        disabled: false,
      }),
    );
    await Promise.resolve();
  });
}

// Spec: FR-WF-5 with P-B ("something unavailable says why"), the orchestrator's R4 of 21 Dec: picks that include parts
// still start a batch; the batch says, with the real count, that it runs the whole documents the picks lie in, or every
// unit of them; whole documents picked need no such word.
it("says a batch over picked parts runs their whole documents, or every unit of them, in both languages", async () => {
  await render(NEW_BATCH, ["document-a@v", "document-b@v"], true);
  expect(container.textContent).toContain(
    "This runs the 2 whole documents your picks lie in, not only the picked parts.",
  );
  await render(NEW_BATCH, ["document-a@v"], true);
  expect(container.textContent).toContain("This runs the 1 whole document your picks lie in");
  await render({ ...NEW_BATCH, unitType: "part" }, ["document-a@v", "document-b@v"], true);
  expect(container.textContent).toMatch(
    /This runs every .+ of the 2 documents your picks lie in, not only the picked ones\./,
  );
  await act(async () => {
    await i18n.changeLanguage("de");
  });
  await render(NEW_BATCH, ["document-a@v", "document-b@v"], true);
  expect(container.textContent).toContain("Das läuft über die 2 ganzen Dokumente, in denen Ihre Auswahl liegt");
  await render(NEW_BATCH, ["document-a@v", "document-b@v"], false);
  expect(container.textContent).not.toContain("Ihre Auswahl");
  await render({ ...NEW_BATCH, documents: "corpus" }, ["document-a@v"], true);
  expect(container.textContent).not.toContain("Ihre Auswahl");
});

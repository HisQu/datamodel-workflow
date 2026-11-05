import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { createMemoryRouter, MemoryRouter } from "react-router";
import { expect, it, vi } from "vitest";
import "../../../i18n";
import { appPaths } from "../../../shared/routing/appPaths";
import { WorkspaceController } from "../../../shell/workspace/workspaceController";
import { WorkspaceContext } from "../../../shell/workspace/workspaceContext";
import DocumentVersionName from "./DocumentVersionName";

vi.mock("./useSourceDocument", () => ({ useDocumentName: () => "10700441" }));

const VERSION = "0de5a51a".repeat(5);
const render = (reference: string) => {
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: ["/documents"] });
  const controller = new WorkspaceController({ router, isWorkspacePath: () => true }, "fictional-document-name");
  try {
    return renderToStaticMarkup(createElement(WorkspaceContext.Provider, { value: controller.workspaceOf(controller.getSnapshot().activeTab, true) },
      createElement(MemoryRouter, null, createElement(DocumentVersionName, { reference }))));
  } finally { router.dispose(); }
};
const visibleText = (markup: string) => markup.replace(/<[^>]*>/g, "");

// F163 (Daniel, 4 Nov): "belegt in" names the document and the part, linked to it; the raw address shows nowhere.
it("names a part of a document by the document's name and the part's, linking to that part", () => {
  const markup = render(`01a18638-doc@${VERSION}#head`);
  expect(visibleText(markup)).toBe("10700441, Head");
  // Not even on hover (Sol review P2): raw IDs only under technical details (F77, F78, F94).
  expect(markup).not.toContain("title=");
  expect(markup).toContain(`href="${appPaths.sourceDocument({ documentId: "01a18638-doc", version: VERSION }, "head")}"`);
});

it("names a whole document by its name alone", () => {
  expect(visibleText(render(`01a18638-doc@${VERSION}`))).toBe("10700441");
});

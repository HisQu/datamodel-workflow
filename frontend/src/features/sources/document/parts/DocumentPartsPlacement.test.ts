// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { listDisplaySegments } from "../../../../api/content/documentSegments";
import { createMemoryRouter, createPath, RouterProvider } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import i18n from "../../../../i18n";
import { appPaths } from "../../../../shared/routing/appPaths";
import { WorkspaceController } from "../../../../shell/workspace/workspaceController";
import { WorkspaceContext } from "../../../../shell/workspace/workspaceContext";
import DocumentView from "../DocumentView";
import DocumentParts from "./DocumentParts";

vi.mock("../../../../api/threads/threadsApi", () => ({ readThread: vi.fn() }));
afterEach(() => {
  localStorage.clear();
});
const text = "A fictional passage.";
const document = {
  ref: { documentId: "fictional-letter", version: "v1" },
  corpusId: "fictional",
  key: "Letter 1",
  metadata: {},
  fullText: text,
  unitContexts: new Map(),
  tree: { segmentType: "entry", path: "", start: 0, end: 0, context: null, children: [] },
  segments: [{ segmentPath: "head", segmentType: "head", text, start: 0, end: text.length }],
};

// Spec: approved BND06 contract: each source's summaries/asides appear on its first piece only.
it("shows a split parent's summary and aside exactly once, using its original name", () => {
  const segments = listDisplaySegments("P😀 ab Z", {
    context: null,
    path: "",
    segmentType: "entry",
    start: 0,
    end: 7,
    children: [{ context: null, path: "line.1", segmentType: "line", start: 3, end: 5, children: [] }],
  });
  const html = renderToStaticMarkup(
    createElement(DocumentParts, {
      document: { ...document, fullText: "P😀 ab Z", segments },
      annotations: null,
      evidence: null,
      askInProject: undefined,
      projected: true,
      names: new Map([["", "Original parent"]]),
      heads: new Map([["", "Parent summary"]]),
      asides: new Map([["", "Parent aside"]]),
    }),
  );
  expect(html.match(/Parent summary/g)).toHaveLength(1);
  expect(html.match(/Parent aside/g)).toHaveLength(1);
  expect(html).toContain("Original parent");
  const rendered = window.document.createElement("div");
  rendered.innerHTML = html;
  expect([...rendered.querySelectorAll("[data-annotation-source]")].map((span) => span.textContent).join("")).toBe(
    "P😀 ab Z",
  );
});

// Spec: the orchestrator's image check of walk 12, N23: a section whose paragraphs hold all its text but the blank lines
// between them draws no empty box of its own; its anchor stays, so a jump to the section still lands.
it("draws no empty box for a container's blank lines between its children", () => {
  const fullText = "§ 1\n\nBody";
  const segments = listDisplaySegments(fullText, {
    context: null,
    path: "",
    segmentType: "document",
    start: 0,
    end: 9,
    children: [
      {
        context: null,
        path: "section.1",
        segmentType: "section",
        start: 0,
        end: 9,
        children: [
          { context: null, path: "section.1/paragraph.1", segmentType: "paragraph", start: 0, end: 3, children: [] },
          { context: null, path: "section.1/paragraph.2", segmentType: "paragraph", start: 5, end: 9, children: [] },
        ],
      },
    ],
  });
  const names = new Map([
    ["section.1", "Section 1"],
    ["section.1/paragraph.1", "Paragraph 1"],
    ["section.1/paragraph.2", "Paragraph 2"],
  ]);
  const html = renderToStaticMarkup(
    createElement(DocumentParts, {
      document: { ...document, fullText, segments },
      annotations: null,
      evidence: null,
      askInProject: undefined,
      projected: true,
      names,
    }),
  );
  const rendered = window.document.createElement("div");
  rendered.innerHTML = html;
  expect(
    [...rendered.querySelectorAll("section[data-chat-item]")].map((part) => part.getAttribute("aria-label")),
  ).toEqual(["Paragraph 1", "Paragraph 2"]);
  expect(rendered.querySelector("#segment-section\\.1")).not.toBeNull();
});

// Spec: Johannes, 5 Nov 17:51; S1 extraction witness: cross-page segment references follow
// Content opens, while DocumentView explicitly keeps its own segment navigation local.
it.each([
  { local: false, inNewTab: false },
  { local: false, inNewTab: true },
  { local: true, inNewTab: false },
  { local: true, inNewTab: true },
])("segment link (local: $local, new tab: $inNewTab)", async ({ local, inNewTab }) => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  await i18n.changeLanguage("en");
  const from = local ? appPaths.sourceDocument(document.ref) : appPaths.extraction("fictional-run", 1);
  const to = appPaths.sourceDocument(document.ref, "head");
  const router = createMemoryRouter([{ path: "*" }], { initialEntries: [from] });
  const controller = new WorkspaceController(
    { router, isWorkspacePath: () => true },
    "fictional-segment-link",
    inNewTab,
  );
  const detach = controller.attach();
  const caller = controller.getSnapshot().activeTab;
  const element = local
    ? createElement(DocumentView, { document, projectId: null })
    : createElement(DocumentParts, { document, annotations: null, evidence: null, askInProject: undefined });
  const pageRouter = createMemoryRouter([{ path: "*", element }], { initialEntries: [from] });
  const unmountTab = controller.mountTab(caller, pageRouter);
  const host = window.document.createElement("div");
  const root = createRoot(host);
  try {
    await act(async () => {
      await Promise.resolve();
      root.render(
        createElement(
          WorkspaceContext.Provider,
          { value: controller.workspaceOf(caller, true) },
          createElement(RouterProvider, { router: pageRouter }),
        ),
      );
    });
    const link = [...host.querySelectorAll<HTMLAnchorElement>("a")].find((each) => each.getAttribute("href") === to);
    expect(link).toBeDefined();
    await act(async () => {
      link?.click();
      await Promise.resolve();
    });
    const anotherTab = !local && inNewTab;
    expect(createPath(pageRouter.state.location)).toBe(anotherTab ? from : to);
    expect(controller.getSnapshot().openRoutes).toEqual(anotherTab ? [from, to] : [to]);
    expect(createPath(router.state.location)).toBe(to);
  } finally {
    await act(async () => {
      await Promise.resolve();
      root.unmount();
    });
    unmountTab();
    detach();
    pageRouter.dispose();
    router.dispose();
  }
});

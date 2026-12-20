// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import i18n from "../../../i18n";
import type * as ProjectContext from "../../../projects/projectContext";
import ReleasePage from "./ReleasePage";

vi.mock("../../../api/knowledgeData/knowledgeDataApi", () => ({
  getDataset: (datasetId: string) =>
    Promise.resolve({
      datasetId,
      projectId: "fictional-project",
      iri: `https://example.invalid/datasets/${datasetId}`,
      metadata: { title: `Series ${datasetId}`, description: "", licence: "CC-BY-4.0" },
      versions: [
        {
          number: 1,
          packageDigest: "sha256:fictional",
          members: 3,
          createdBy: "fictional-user",
          createdAt: "2026-10-28T20:00:00Z",
          iri: "https://example.invalid/v1",
        },
      ],
    }),
}));
vi.mock("../../../api/knowledgeData/releasesApi", () => ({
  getResearchSpaceProject: () => Promise.resolve({}),
  listReleases: () => Promise.resolve([]),
}));
vi.mock("../../../projects/members/useMemberNames", () => ({
  useMemberNames: () => ({ nameOf: () => "Ada Fictional" }),
}));
// No project chosen: the decisions this page shows aren't known here, and nothing is offered.
vi.mock("../../../projects/projectContext", async (importOriginal) => ({
  ...(await importOriginal<typeof ProjectContext>()),
  useProjects: () => ({ selectedProjectId: null, selectedProject: null }),
}));
vi.mock("../ResearchSpaceLink", () => ({ default: () => null }));
vi.mock("./ReleaseDownloads", () => ({ default: () => null }));
vi.mock("./PublishToResearchSpace", () => ({ default: () => null }));
vi.mock("../datasets/VersionChecks", () => ({ default: () => null }));
vi.mock("../../../shell/workspace", () => ({ useTabTitle: () => undefined }));

let host: HTMLDivElement;
let root: Root;
let scrolled: string[] = [];

/** Two release series open in one document, as two work tabs show them; `hashB` is the second's address. */
async function showTwo(hashB: string) {
  const page = (dataset: string, hash: string) =>
    createElement(
      "div",
      { key: dataset, "data-series": dataset },
      createElement(
        MemoryRouter,
        { initialEntries: [`/data-model/releases/${dataset}${hash}`] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: "/data-model/releases/:datasetId", element: createElement(ReleasePage) }),
        ),
      ),
    );
  await act(async () => {
    root.render([page("series-a", ""), page("series-b", hashB)]);
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
}

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  scrolled = [];
  Element.prototype.scrollIntoView = function scrollIntoView(this: Element) {
    scrolled.push(this.closest("[data-series]")?.getAttribute("data-series") ?? "");
  };
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(async () => {
  await act(async () => {
    root.unmount();
    await Promise.resolve();
  });
  host.remove();
});

describe("a release page opened at a version (K-12, ADR-0039)", () => {
  it("brings that version into view in its own series, with another series beside it showing the same number", async () => {
    await showTwo("#version-1");
    expect(scrolled).toEqual(["series-b"]);
  });
});

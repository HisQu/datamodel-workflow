// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ALLOWED, refused } from "../../../api/access/decisionFixtures";
import { listReleases } from "../../../api/knowledgeData/releasesApi";
import { UiErrorException } from "../../../errors/uiError";
import ExportSection from "./ExportSection";

/**
 * A section a reader can't fill is hidden while it's empty (P-B, W-09c); a reader still
 * downloads the whole project (F6). Fictional data only.
 */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../api/knowledgeData/releasesApi", () => ({ listReleases: vi.fn() }));
vi.mock("../../../features/knowledgeData/releases/ReleaseButton", () => ({ default: () => null }));
vi.mock("../../../features/knowledgeData/releases/ReleaseDownloads", () => ({ default: () => null }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(listReleases).mockResolvedValue([]);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
});

async function show(canRelease: boolean, canDownload = true) {
  await act(async () => {
    const section = createElement(ExportSection, {
      projectId: "project",
      releasing: canRelease ? ALLOWED : refused(),
      downloading: canDownload ? ALLOWED : refused(),
    });
    root.render(createElement(MemoryRouter, null, section));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}

it("shows someone who can neither release nor download no empty Export section", async () => {
  await show(false, false);
  expect(host.textContent).toBe("");
});

it("lets a reader download the whole project as a Git bundle, without an empty release", async () => {
  // Spec: Johannes, 2 Nov, "Download only": "Anyone who reads a project downloads its whole
  // Git as one bundle file" (F6, ADR-0042).
  await show(false);
  expect(host.textContent).toContain("projects.settings.export.wholeProject");
  expect(host.textContent).not.toContain("data.release.none");
  const link = host.querySelector("a[download]");
  expect(link?.getAttribute("href")).toBe("/api/projects/project/checkpoint");
  expect(link?.textContent).toBe("projects.settings.export.gitBundle");
});

it("shows someone who may release that there is no release yet", async () => {
  await show(true);
  expect(host.textContent).toContain("projects.settings.export.title");
  expect(host.textContent).toContain("data.release.none");
});

it("still shows a reader why the releases could not be read", async () => {
  vi.mocked(listReleases).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await show(false);
  expect(host.textContent).toContain("projects.settings.export.title");
});

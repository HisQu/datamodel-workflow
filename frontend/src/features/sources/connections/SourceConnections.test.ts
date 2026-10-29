// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { UiErrorException } from "../../../errors/uiError";
import SourceConnections from "./SourceConnections";
import { listSourceConnections } from "./sourceConnectionsApi";

/** A section a reader can't fill is hidden while it's empty (P-B, W-09). Fictional data only. */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("./sourceConnectionsApi", () => ({ listSourceConnections: vi.fn(), requestSourceUpdate: vi.fn() }));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(listSourceConnections).mockResolvedValue([]);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
});

async function show(mayUpdate: boolean) {
  await act(async () => {
    root.render(createElement(MemoryRouter, null, createElement(SourceConnections, { projectId: "project", mayUpdate, corpusNames: new Map() })));
    await Promise.resolve();
  });
}

it("shows a reader no empty Source connections section", async () => {
  await show(false);
  expect(host.textContent).toBe("");
});

it("shows someone who may connect a source that there are none yet", async () => {
  await show(true);
  expect(host.textContent).toContain("sources.connections.title");
  expect(host.textContent).toContain("sources.connections.empty");
});

it("still shows a reader why the connections could not be read (Sol W-09 S1)", async () => {
  vi.mocked(listSourceConnections).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await show(false);
  expect(host.textContent).toContain("sources.connections.title");
  expect(host.querySelector("button")).not.toBeNull();
});

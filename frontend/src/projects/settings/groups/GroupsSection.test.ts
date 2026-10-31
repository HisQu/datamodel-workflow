// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listProjectGroups } from "../../../api/groupsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import { UiErrorException } from "../../../errors/uiError";
import GroupsSection from "./GroupsSection";

/** A section a reader can't fill is hidden while it's empty (P-B, W-09b). Fictional data only. */

vi.mock("react-i18next", () => ({ useTranslation: () => ({ t: (key: string) => key, i18n: { resolvedLanguage: "en" } }) }));
vi.mock("../../../api/groupsApi", () => ({
  listProjectGroups: vi.fn(),
  listGrantableGroups: vi.fn().mockResolvedValue([]),
  createProjectGroup: vi.fn(),
  giveGroupRole: vi.fn(),
  setGroupCuration: vi.fn(),
}));

let host: HTMLDivElement;
let root: Root;
beforeEach(() => {
  vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
  vi.mocked(listProjectGroups).mockResolvedValue([]);
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
});
afterEach(() => {
  act(() => { root.unmount(); });
  host.remove();
  vi.unstubAllGlobals();
});

async function show(permitted: readonly PermittedAction[]) {
  await act(async () => {
    root.render(createElement(GroupsSection, { projectId: "project", curatableKinds: [], permitted: new Set(permitted), onChanged: vi.fn() }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
}

it("shows a reader no empty Groups section", async () => {
  await show(["read_project"]);
  expect(host.textContent).toBe("");
});

it("shows someone who may add a group that there are none yet", async () => {
  await show(["read_project", "manage_members"]);
  expect(host.textContent).toContain("projects.settings.groups.title");
  expect(host.textContent).toContain("projects.settings.groups.none");
});

it("still shows a reader why the groups could not be read", async () => {
  vi.mocked(listProjectGroups).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await show(["read_project"]);
  expect(host.textContent).toContain("projects.settings.groups.title");
});

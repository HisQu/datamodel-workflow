// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type * as CuratorsApi from "../../../api/curatorsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import type * as ProjectsApi from "../../../api/projectsApi";
import i18n from "../../../i18n";
import MembersSection from "./MembersSection";

vi.mock("../../../api/projectsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof ProjectsApi>()),
  listProjectMembers: vi.fn(() => Promise.resolve([
    { userId: "ada", displayName: "Ada Admin", email: "ada@example.org", role: "project_administrator", lastProjectAdministrator: true },
    { userId: "lea", displayName: "Lea Reader", email: "lea@example.org", role: "reader", lastProjectAdministrator: false },
  ])),
}));
vi.mock("../../../api/curatorsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof CuratorsApi>()),
  listCuratorAssignments: vi.fn(() => Promise.resolve([])),
}));

let container: HTMLDivElement;
let root: Root;

beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
});

describe("MembersSection", () => {
  it("greys out the last project administrator's Remove and other roles, and says why", async () => {
    const permitted = new Set<PermittedAction>(["manage_members"]);
    await act(async () => {
      root.render(createElement(MembersSection, { projectId: "project", projectName: "Fictional", newMemberRole: "contributor", curatableKinds: [], permitted }));
      await Promise.resolve();
    });
    await act(async () => { await Promise.resolve(); });

    const [ada, lea] = [...container.querySelectorAll("tbody tr")];
    const removable = (row: Element | undefined) => !row?.querySelector<HTMLButtonElement>("td:last-child button")?.disabled;
    const enabledRoles = (row: Element | undefined) => [...(row?.querySelectorAll("option") ?? [])].filter((option) => !option.disabled).map((option) => option.value);
    const hint = i18n.t("projects.settings.members.lastAdministrator");

    expect([removable(ada), removable(lea)]).toEqual([false, true]);
    expect(enabledRoles(ada)).toEqual(["project_administrator"]);
    expect(enabledRoles(lea)).toEqual(["reader", "contributor", "project_administrator"]);
    expect(ada?.textContent).toContain(hint);
    expect(lea?.textContent).not.toContain(hint);
  });
});

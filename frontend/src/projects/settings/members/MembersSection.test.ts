// @vitest-environment happy-dom
// Spec: F12 (the last project administrator can neither leave nor step down, and the page
// says why) and F133 (everyone with access in one table: a group's role with where it comes
// from, what the project's rules give them, and to someone who can't manage people, their own
// role and whom to ask), all as the server answers it.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type * as CuratorsApi from "../../../api/curatorsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import type * as ProjectsApi from "../../../api/projectsApi";
import type { PersonAccess } from "../../../api/projectsApi";
import i18n from "../../../i18n";
import MembersSection from "./MembersSection";

const person = (overrides: Partial<PersonAccess> & Pick<PersonAccess, "userId" | "displayName">): PersonAccess => ({
  email: `${overrides.userId}@example.org`, role: "reader", ownRole: "reader", sources: [], curatedKinds: [], singleItemCurations: 0,
  lastProjectAdministrator: false, actions: new Set<PermittedAction>(["read_project"]), ...overrides,
});

const PEOPLE: readonly PersonAccess[] = [
  person({ userId: "ada", displayName: "Ada Admin", role: "project_administrator", ownRole: "project_administrator", lastProjectAdministrator: true,
    actions: new Set<PermittedAction>(["read_project", "manage_members", "make_release"]) }),
  person({ userId: "emil", displayName: "Emil Group", role: "contributor", ownRole: null,
    sources: [{ groupId: "historians", name: "Historians", role: "contributor", curatedKinds: ["tool"] }], curatedKinds: ["tool"] }),
  person({ userId: "lea", displayName: "Lea Reader" }),
];

vi.mock("../../../api/projectsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof ProjectsApi>()),
  listPeopleWithAccess: vi.fn(() => Promise.resolve(PEOPLE)),
}));
vi.mock("../../../api/curatorsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof CuratorsApi>()),
  listCuratorAssignments: vi.fn(() => Promise.resolve([])),
}));
vi.mock("../../../session/sessionContext", () => ({
  useSession: () => ({ session: { status: "signedIn", session: { account: { userId: "lea" } } } }),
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

async function renderWith(permitted: ReadonlySet<PermittedAction>) {
  await act(async () => {
    root.render(createElement(MembersSection, { projectId: "project", newMemberRole: "contributor", curatableKinds: ["tool", "step"], permitted }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  return [...container.querySelectorAll("tbody tr")];
}

describe("MembersSection", () => {
  it("greys out the last project administrator's Remove and other roles, and says why", async () => {
    const [ada, , lea] = await renderWith(new Set<PermittedAction>(["manage_members"]));
    const removable = (row: Element | undefined) => !row?.querySelector<HTMLButtonElement>("td:last-child button")?.disabled;
    const enabledRoles = (row: Element | undefined) => [...(row?.querySelectorAll("option") ?? [])].filter((option) => !option.disabled).map((option) => option.value);
    const hint = i18n.t("projects.settings.members.lastAdministrator");

    expect([removable(ada), removable(lea)]).toEqual([false, true]);
    expect(enabledRoles(ada)).toEqual(["project_administrator"]);
    expect(enabledRoles(lea)).toEqual(["reader", "contributor", "project_administrator"]);
    expect(ada?.textContent).toContain(hint);
    expect(lea?.textContent).not.toContain(hint);
  });

  it("shows a role a group gives with its group, and offers no own-role controls for it", async () => {
    const [, emil] = await renderWith(new Set<PermittedAction>(["manage_members", "manage_curators"]));
    expect(emil?.textContent).toContain("contributor through Historians");
    expect(emil?.querySelector("select")).toBeNull();
    expect(emil?.querySelector("button")).toBeNull();
  });

  it("shows what the project's rules give someone, as the server says", async () => {
    const [ada, , lea] = await renderWith(new Set<PermittedAction>());
    expect(ada?.textContent).toContain("make releases");
    expect(lea?.textContent).not.toContain("make releases");
  });

  it("tells someone who can't manage people their role and who can change it", async () => {
    await renderWith(new Set<PermittedAction>());
    expect(container.textContent).toContain("Your role here: reader. Who can change it: Ada Admin.");
    expect(container.querySelector("tbody select")).toBeNull();
  });
});

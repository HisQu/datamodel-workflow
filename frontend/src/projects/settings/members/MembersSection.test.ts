// @vitest-environment happy-dom
// Spec: F12 (the last project administrator can neither leave nor step down, and the page
// says why) and F133 (everyone with access in one table: a group's role with where it comes
// from, what the project's rules give them, an account that can't act said as such, and to
// someone who can't manage people, their own role and whom to ask), all as the server answers
// it. A person's own curation stays editable beside what a group gives (Sol r1-4).
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type * as CuratorsApi from "../../../api/curatorsApi";
import type { PermittedAction } from "../../../api/permittedActions";
import type { PersonAccess } from "../../../api/projectsApi";
import i18n from "../../../i18n";
import MembersSection from "./MembersSection";

const person = (overrides: Partial<PersonAccess> & Pick<PersonAccess, "userId" | "displayName">): PersonAccess => ({
  email: `${overrides.userId}@example.org`, role: "reader", ownRole: "reader", sources: [], curatedKinds: [], singleItemCurations: 0,
  lastProjectAdministrator: false, accountState: "active", waitsFor: null, actions: new Set<PermittedAction>(["read_project"]), ...overrides,
});

const PEOPLE: readonly PersonAccess[] = [
  person({ userId: "ada", displayName: "Ada Admin", role: "project_administrator", ownRole: "project_administrator", lastProjectAdministrator: true,
    actions: new Set<PermittedAction>(["read_project", "manage_members", "make_release"]) }),
  person({ userId: "bea", displayName: "Bea Away", role: "project_administrator", ownRole: "project_administrator", accountState: "disabled", actions: new Set() }),
  person({ userId: "emil", displayName: "Emil Group", role: "contributor", ownRole: null,
    sources: [{ groupId: "historians", name: "Historians", role: "contributor", curatedKinds: ["tool"] }], curatedKinds: ["tool"] }),
  person({ userId: "lea", displayName: "Lea Reader", role: "contributor", curatedKinds: ["tool"],
    sources: [{ groupId: "historians", name: "Historians", role: "contributor", curatedKinds: ["tool"] }] }),
  person({ userId: "pia", displayName: "Pia Pending", ownRole: "contributor", role: "contributor", accountState: "pending_verification", waitsFor: "approval",
    actions: new Set(), curatedKinds: ["step"], sources: [{ groupId: "reviewers", name: "Reviewers", role: null, curatedKinds: ["step"] }] }),
];

vi.mock("../../../api/curatorsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof CuratorsApi>()),
  listCuratorAssignments: vi.fn(() => Promise.resolve([{ assignmentId: "lea-tool", userId: "lea", itemKind: "tool", itemId: null }])),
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
  const people = { state: { status: "loaded" as const, value: PEOPLE }, reload: vi.fn(), refresh: vi.fn() };
  const invitationGroups = { state: { status: "loaded" as const, value: [] }, reload: vi.fn(), refresh: vi.fn() };
  await act(async () => {
    root.render(createElement(MembersSection, { projectId: "project", people, invitationGroups, newMemberRole: "contributor", curatableKinds: ["tool", "step"], permitted, onChanged: vi.fn() }));
    await Promise.resolve();
  });
  await act(async () => { await Promise.resolve(); });
  return [...container.querySelectorAll("tbody tr")];
}

describe("MembersSection", () => {
  it("greys out the last project administrator's Remove and other roles, and says why", async () => {
    const [ada, , , lea] = await renderWith(new Set<PermittedAction>(["manage_members"]));
    const removable = (row: Element | undefined) => ![...(row?.querySelectorAll("button") ?? [])].find((button) => button.textContent === i18n.t("projects.settings.members.remove"))?.disabled;
    const enabledRoles = (row: Element | undefined) => [...(row?.querySelectorAll("option") ?? [])].filter((option) => !option.disabled).map((option) => option.value);
    const hint = i18n.t("projects.settings.members.lastAdministrator");

    expect([removable(ada), removable(lea)]).toEqual([false, true]);
    expect(enabledRoles(ada)).toEqual(["project_administrator"]);
    expect(enabledRoles(lea)).toEqual(["reader", "contributor", "project_administrator"]);
    expect(ada?.textContent).toContain(hint);
    expect(lea?.textContent).not.toContain(hint);
  });

  it("shows a role a group gives once, with its group, and offers no own-role controls for it", async () => {
    const [, , emil] = await renderWith(new Set<PermittedAction>(["manage_members", "manage_curators"]));
    const roleCell = emil?.querySelector("td:nth-child(2)")?.textContent;
    expect(roleCell).toBe("contributorthrough Historians");
    expect(emil?.querySelector("select")).toBeNull();
    expect(emil?.querySelector("button")).toBeNull();
  });

  it.each([
    { viewer: "someone who manages people", permitted: new Set<PermittedAction>(["manage_members"]) },
    { viewer: "a reader", permitted: new Set<PermittedAction>() },
  ])("lists where each role comes from, the strongest first, for $viewer", async ({ permitted }) => {
    const [, , , lea] = await renderWith(permitted);
    const sources = [...(lea?.querySelector("td:nth-child(2)")?.children ?? [])].map((source) => source.querySelector("select")?.value ?? source.textContent);
    expect(sources).toEqual(["contributorthrough Historians", "reader"]);
  });

  it("says what a pending account waits for, as the server says, and names the group a curation comes through", async () => {
    const pia = (await renderWith(new Set<PermittedAction>()))[4];
    expect(pia?.textContent).toContain(i18n.t("administration.accounts.states.pending_approval"));
    expect(pia?.textContent).not.toContain(i18n.t("administration.accounts.states.pending_verification"));
    expect(pia?.querySelector("td:nth-child(3)")?.textContent).toContain("through Reviewers");
  });

  it("shows what the project's rules give someone, as the server says", async () => {
    const [ada, , , lea] = await renderWith(new Set<PermittedAction>());
    expect(ada?.textContent).toContain("make releases");
    expect(lea?.textContent).not.toContain("make releases");
  });

  it("says an account can't act, and names only people who can as those who can change things", async () => {
    const [, bea] = await renderWith(new Set<PermittedAction>());
    expect(bea?.textContent).toContain("Disabled");
    expect(container.textContent).toContain("Your role here: contributor. Who can change it: Ada Admin.");
    expect(container.textContent).not.toContain("Bea Away.");
    expect(container.querySelector("tbody select")).toBeNull();
  });

  it("keeps a person's own curation removable where a group gives the same kind, and saves only a change", async () => {
    const [, , , lea] = await renderWith(new Set<PermittedAction>(["manage_curators"]));
    const edit = [...(lea?.querySelectorAll("button") ?? [])].find((button) => button.textContent === i18n.t("projects.settings.curation.edit"));
    await act(async () => { edit?.click(); await Promise.resolve(); });
    const throughGroup = [...container.querySelectorAll("label")].filter((label) => label.textContent.includes("through Historians"));
    expect(throughGroup).toHaveLength(1);
    const box = throughGroup[0]?.querySelector<HTMLInputElement>("input[type=checkbox]");
    expect(box?.checked).toBe(true);
    expect(box?.disabled).toBe(false);
    const save = () => [...container.querySelectorAll("button")].find((button) => button.textContent === i18n.t("projects.settings.curation.save"));
    expect(save()?.disabled).toBe(true);
    await act(async () => { box?.click(); await Promise.resolve(); });
    expect(save()?.disabled).toBe(false);
  });
});

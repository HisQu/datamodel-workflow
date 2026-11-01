// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { invite } from "../../../api/invitationsApi";
import type * as InvitationsApi from "../../../api/invitationsApi";
import { suggestGroupMembers } from "../../../api/access/accessApi";
import type { ProjectRole } from "../../../api/projectsApi";
import type { Group } from "../../../api/groupsApi";
import i18n from "../../../i18n";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import type { LoadHandle, LoadState } from "../../../shared/loading/useLoad";
import AddMemberField from "./AddMemberField";

vi.mock("../../../api/invitationsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof InvitationsApi>()),
  invite: vi.fn(() => Promise.resolve({ invitationId: "invitation", email: "bo@example.org", expiresAt: "2026-11-02T09:00:00Z", acceptanceToken: "fictional-token" })),
}));
vi.mock("../../../api/access/accessApi", () => ({ suggestGroupMembers: vi.fn() }));
const LEA = { userId: "fictional-lea", displayName: "Lea Reader", emailHint: "l…@example.org" };
// The groups the viewer may put people into here, first on top.
const GROUPS = [
  { groupId: "fictional-contributors", name: "Contributors" },
  { groupId: "fictional-reviewers", name: "Reviewers" },
];
// The groups the server lets this invitation name: the project's own (F133).
const REVIEWERS: Group = { groupId: "fictional-reviewers", name: "Reviewers", projectId: "project", parentId: null };
const offerOf = (state: LoadState<readonly Group[]>): LoadHandle<readonly Group[]> => ({ state, reload: vi.fn(), refresh: vi.fn() });
const OFFERED = offerOf({ status: "loaded", value: [REVIEWERS] });
let container: HTMLDivElement;
let root: Root;
const onAddToGroup = vi.fn();
const render = (role: ProjectRole, offeredGroups = OFFERED) =>
  act(async () => {
    await Promise.resolve();
    root.render(createElement(AddMemberField, { projectId: "project", groups: GROUPS, defaultGroupId: "fictional-contributors", onAddToGroup, initialRole: role, offeredGroups }));
  });
const field = () => container.querySelector<HTMLInputElement>('input[role="combobox"]');
const typeAndPause = (text: string) =>
  act(async () => {
    const input = field();
    if (input === null) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, text);
    input.dispatchEvent(new Event("input", { bubbles: true }));
    await vi.advanceTimersByTimeAsync(TYPING_PAUSE_MILLISECONDS);
  });
const submit = () => act(async () => { container.querySelector("form")?.requestSubmit(); await vi.runAllTimersAsync(); });
const choose = (select: HTMLSelectElement | null | undefined, value: string) =>
  act(async () => {
    if (select == null) return;
    select.value = value;
    select.dispatchEvent(new Event("change", { bubbles: true }));
    await Promise.resolve();
  });

beforeEach(async () => {
  vi.useFakeTimers();
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  await i18n.changeLanguage("en");
  container = document.createElement("div");
  document.body.append(container);
  root = createRoot(container);
});
afterEach(async () => {
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
  vi.useRealTimers();
});

// Spec: F15 (one field with suggestions) and redesign R3-3 (putting a person in a group);
// inviting keeps its role until invitations name groups (GS-7).
describe("AddMemberField", () => {
  it("suggests accounts not in the chosen group once typing pauses, and puts the chosen one into it", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([LEA]);
    await render("contributor");

    await typeAndPause("lea");
    expect(suggestGroupMembers).toHaveBeenLastCalledWith("fictional-contributors", "lea", expect.any(AbortSignal));
    const options = container.querySelectorAll('[role="option"]');
    expect([...options].map((option) => option.textContent)).toEqual(["Lea Readerl…@example.org"]);
    await act(async () => { field()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true })); await Promise.resolve(); });
    expect(field()?.value).toBe("Lea Reader");
    expect(container.querySelector('[role="listbox"]')).toBeNull();
    await choose(container.querySelector("select"), "fictional-reviewers");
    await submit();

    expect(onAddToGroup).toHaveBeenCalledExactlyOnceWith("fictional-reviewers", LEA);
    expect(invite).not.toHaveBeenCalled();
  });

  it("never invites an address that matches an account; it offers that account instead", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([LEA]);
    await render("contributor");

    await typeAndPause("lea.reader@example.org");
    const button = container.querySelector<HTMLButtonElement>('button[type="submit"]');
    expect(button?.textContent).toBe(i18n.t("projects.members.add.submit"));
    expect(button?.disabled).toBe(true);
    await submit();

    expect(invite).not.toHaveBeenCalled();
    expect(onAddToGroup).not.toHaveBeenCalled();
  });

  it("invites the typed email when no account matches, and keeps the link when the default role changes", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([]);
    await render("contributor");

    await typeAndPause("bo@example.org");
    expect(container.querySelector('[role="listbox"]')).toBeNull();
    await submit();

    expect(invite).toHaveBeenCalledWith({ email: "bo@example.org", accountRole: "member", membership: { projectId: "project", role: "contributor" }, groups: [] });
    expect(onAddToGroup).not.toHaveBeenCalled();
    const link = () => container.querySelector<HTMLInputElement>(`input[aria-label="${i18n.t("projects.invitation.link")}"]`)?.value;
    expect(link()).toContain("fictional-token");

    await render("reader");
    await typeAndPause("pia@example.org");

    expect(link()).toContain("fictional-token");
    expect(container.querySelectorAll("select")[1]?.value).toBe("reader");
  });

  it("offers the groups the server allows only while it would invite, and the invitation carries those chosen", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([]);
    await render("contributor");
    expect([...container.querySelectorAll("label")].some((label) => label.textContent.includes("Reviewers"))).toBe(false);

    await typeAndPause("pia@example.org");
    const reviewers = [...container.querySelectorAll("label")].find((label) => label.textContent.includes("Reviewers"));
    await act(async () => { reviewers?.querySelector("input")?.click(); await Promise.resolve(); });
    await submit();

    expect(invite).toHaveBeenCalledWith({ email: "pia@example.org", accountRole: "member", membership: { projectId: "project", role: "contributor" }, groups: ["fictional-reviewers"] });
  });

  it("keeps the groups chosen while the offer is read again, and sends nothing until it is in", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([]);
    await render("contributor");
    await typeAndPause("pia@example.org");
    const reviewers = [...container.querySelectorAll("label")].find((label) => label.textContent.includes("Reviewers"));
    await act(async () => { reviewers?.querySelector("input")?.click(); await Promise.resolve(); });

    await render("contributor", offerOf({ status: "loading" }));
    expect(container.querySelector<HTMLButtonElement>('button[type="submit"]')?.disabled).toBe(true);
    await submit();
    expect(invite).not.toHaveBeenCalled();

    await render("contributor");
    await submit();
    expect(invite).toHaveBeenCalledWith({ email: "pia@example.org", accountRole: "member", membership: { projectId: "project", role: "contributor" }, groups: ["fictional-reviewers"] });
  });
});

// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { invite } from "../../../api/invitationsApi";
import type * as InvitationsApi from "../../../api/invitationsApi";
import { suggestGroupMembers } from "../../../api/access/accessApi";
import i18n from "../../../i18n";
import { TYPING_PAUSE_MILLISECONDS } from "../../../shared/loading/afterTypingPause";
import AddMemberField from "./AddMemberField";

vi.mock("../../../api/invitationsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof InvitationsApi>()),
  invite: vi.fn(() =>
    Promise.resolve({
      invitationId: "invitation",
      email: "bo@example.org",
      expiresAt: "2026-11-02T09:00:00Z",
      acceptanceToken: "fictional-token",
    }),
  ),
}));
vi.mock("../../../api/access/accessApi", () => ({ suggestGroupMembers: vi.fn() }));
const LEA = { userId: "fictional-lea", displayName: "Lea Reader", emailHint: "l…@example.org" };
// The groups the viewer may put people into here, first on top.
const GROUPS = [
  { groupId: "fictional-contributors", name: "Contributors", installation: false },
  { groupId: "fictional-reviewers", name: "Reviewers", installation: false },
];
let container: HTMLDivElement;
let root: Root;
const onAddToGroup = vi.fn();
const onInvited = vi.fn();
const render = () =>
  act(async () => {
    await Promise.resolve();
    root.render(
      createElement(AddMemberField, {
        groups: GROUPS,
        defaultGroupId: "fictional-contributors",
        onAddToGroup,
        onInvited,
      }),
    );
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
const submit = () =>
  act(async () => {
    container.querySelector("form")?.requestSubmit();
    await vi.runAllTimersAsync();
  });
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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
  vi.useRealTimers();
});

// Spec: F15 (one field with suggestions), redesign R3-3 (putting a person in a group) and
// R3-4 / GS-7 (an invitation carries a group, with no role and no approval).
describe("AddMemberField", () => {
  it("suggests accounts not in the chosen group once typing pauses, and puts the chosen one into it", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([LEA]);
    await render();

    await typeAndPause("lea");
    expect(suggestGroupMembers).toHaveBeenLastCalledWith("fictional-contributors", "lea", expect.any(AbortSignal));
    const options = container.querySelectorAll('[role="option"]');
    expect([...options].map((option) => option.textContent)).toEqual(["Lea Readerl…@example.org"]);
    await act(async () => {
      field()?.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
      await Promise.resolve();
    });
    expect(field()?.value).toBe("Lea Reader");
    expect(container.querySelector('[role="listbox"]')).toBeNull();
    await choose(container.querySelector("select"), "fictional-reviewers");
    await submit();

    expect(onAddToGroup).toHaveBeenCalledExactlyOnceWith("fictional-reviewers", LEA);
    expect(invite).not.toHaveBeenCalled();
  });

  it("never invites an address that matches an account; it offers that account instead", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([LEA]);
    await render();

    await typeAndPause("lea.reader@example.org");
    const button = container.querySelector<HTMLButtonElement>('button[type="submit"]');
    expect(button?.textContent).toBe(i18n.t("projects.members.add.submit"));
    expect(button?.disabled).toBe(true);
    await submit();

    expect(invite).not.toHaveBeenCalled();
    expect(onAddToGroup).not.toHaveBeenCalled();
  });

  it("invites the typed email into the chosen group when no account matches, with no role to choose, and shows its link", async () => {
    vi.mocked(suggestGroupMembers).mockResolvedValue([]);
    await render();

    await choose(container.querySelector("select"), "fictional-reviewers");
    await typeAndPause("bo@example.org");
    expect(container.querySelector('[role="listbox"]')).toBeNull();
    expect(container.querySelectorAll("select")).toHaveLength(1);
    await submit();

    expect(invite).toHaveBeenCalledExactlyOnceWith({
      email: "bo@example.org",
      accountRole: "member",
      groups: ["fictional-reviewers"],
    });
    expect(onInvited).toHaveBeenCalledOnce();
    expect(onAddToGroup).not.toHaveBeenCalled();
    expect(
      container.querySelector<HTMLInputElement>(`input[aria-label="${i18n.t("projects.invitation.link")}"]`)?.value,
    ).toContain("fictional-token");
  });

  // Spec: IM-PROJECTS Permissions (F133), a default group for new users: the field never falls
  // back to the top group. Sol review of 70ecf8112: the chosen group removed while the field was
  // open made the next addition go into the first group offered, Administrators.
  it("falls back to the default group, not the top one, when the chosen group is gone", async () => {
    const withAdministrators = [
      { groupId: "fictional-administrators", name: "Administrators", installation: false },
      ...GROUPS,
    ];
    const show = (groups: typeof withAdministrators) =>
      act(async () => {
        root.render(createElement(AddMemberField, { groups, defaultGroupId: "fictional-contributors", onAddToGroup }));
        await Promise.resolve();
      });
    await show(withAdministrators);
    await choose(container.querySelector("select"), "fictional-reviewers");
    await show(withAdministrators.filter((group) => group.groupId !== "fictional-reviewers"));

    expect(container.querySelector("select")?.value).toBe("fictional-contributors");
  });
});

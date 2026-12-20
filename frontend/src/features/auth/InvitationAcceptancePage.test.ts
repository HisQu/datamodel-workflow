// @vitest-environment happy-dom
// Spec: F133: an invitation's link shows who invited the person and what they get, and accepting
// accepts that invitation. A second link opened in the same tab is the second one's, offer and
// acceptance alike (taste round 1 found the page kept the first).
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { acceptInvitation } from "../../api/accountsApi";
import type * as AccountsApi from "../../api/accountsApi";
import { previewInvitation, type InvitationLink, type InvitationPreview } from "../../api/invitationsApi";
import type * as InvitationsApi from "../../api/invitationsApi";
import i18n from "../../i18n";
import InvitationAcceptancePage from "./InvitationAcceptancePage";

vi.mock("../../api/invitationsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof InvitationsApi>()),
  previewInvitation: vi.fn(),
}));
vi.mock("../../api/accountsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof AccountsApi>()),
  acceptInvitation: vi.fn(() => Promise.resolve(null)),
}));

const offer = (email: string, overrides: Partial<InvitationPreview> = {}): InvitationLink => ({
  state: "pending",
  preview: {
    invitationId: `fictional-${email}`,
    email,
    accountRole: "member",
    state: "pending",
    expiresAt: "2026-11-07T10:00:00Z",
    invitedBy: "Ada Fiktiva",
    projectName: null,
    groupNames: [],
    holding: null,
    joins: [],
    kindWords: { core: "dmw-process 1.0.0", terms: [], itemKinds: {}, stepKinds: {}, stepKindAxes: {} },
    ...overrides,
  },
});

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
  await act(async () => {
    await Promise.resolve();
    root.unmount();
  });
  container.remove();
  vi.clearAllMocks();
});

const type = (id: string, value: string) => {
  const input = container.querySelector<HTMLInputElement>(`#${id}`);
  if (input === null) throw new Error(`No field ${id}`);
  Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")?.set?.call(input, value);
  input.dispatchEvent(new Event("input", { bubbles: true }));
};

const renderAt = async (path: string) => {
  const router = createMemoryRouter([{ path: "/invitation", element: createElement(InvitationAcceptancePage) }], {
    initialEntries: [path],
  });
  await act(async () => {
    root.render(createElement(RouterProvider, { router }));
    await Promise.resolve();
  });
  return router;
};

// Spec: the acceptance page says which groups the person joins, then what they may do there and
// curate, each on its own line (design `invitation`: "You join Contributors"; Sol critique C14),
// by the permissions' full names, as a join link's page does (round 4 of 16 Nov, item 1): a full
// name may hold a comma ("View, comment and clone"), so a comma-joined line read as more of them.
it("says which groups an invitation puts the person into, then what they may do there", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(
    offer("gus@example.org", {
      projectName: "Fictional register",
      joins: ["Contributors", "Historians"],
      holding: { permissions: ["view", "propose"], curatedKinds: ["tool"], groups: ["Contributors", "Historians"] },
    }),
  );
  await renderAt("/invitation#token=first");
  const lines = [...container.querySelectorAll("p")].map((line) => line.textContent);
  expect(lines).toContain("Ada Fiktiva invited you to Fictional register.");
  const join = lines.indexOf("You join Contributors, Historians");
  expect(join).toBeGreaterThan(-1);
  expect(lines[join + 1]).toBe(i18n.t("invitation.may"));
  expect([...container.querySelectorAll("li")].map((line) => line.textContent)).toEqual([
    "View, comment and clone",
    "Propose changes",
    expect.stringMatching(/^Curate: merge, send back or scrap \(/) as string,
  ]);
});

// Spec: an administrator's invitation is named by its group too: they join the installation's
// Administrators, not "administrator rights" (permissions revision 3, slice 3: GS-7).
it("says an administrator's invitation puts the person into Administrators", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(
    offer("olga@example.org", { accountRole: "administrator", joins: ["Historians"] }),
  );
  await renderAt("/invitation#token=first");
  const lines = [...container.querySelectorAll("p")].map((line) => line.textContent);
  expect(lines).toContain("You join Administrators, Historians");
  expect(container.textContent).not.toContain("administrator rights");
});

it("says a withdrawn invitation is withdrawn, and offers no way to accept it", async () => {
  vi.mocked(previewInvitation).mockResolvedValue({ state: "revoked", preview: null });
  await renderAt("/invitation#token=first");
  expect(container.textContent).toContain(i18n.t("invitation.notPending.revoked"));
  expect(container.querySelector("form")).toBeNull();
});

it("shows and accepts the invitation of the link opened last in the tab", async () => {
  vi.mocked(previewInvitation).mockImplementation((token) =>
    Promise.resolve(offer(token === "first" ? "gus@example.org" : "ida@example.org")),
  );
  const router = await renderAt("/invitation#token=first");
  expect(container.textContent).toContain("gus@example.org");

  await act(async () => {
    await router.navigate("/invitation#token=second");
    await Promise.resolve();
  });
  expect(container.textContent).toContain("ida@example.org");
  expect(container.textContent).not.toContain("gus@example.org");

  await act(async () => {
    type("invitation-name", "Ida Invited");
    type("invitation-password", "fictional-password-1234");
    type("invitation-confirmation", "fictional-password-1234");
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await Promise.resolve();
  });
  expect(acceptInvitation).toHaveBeenCalledWith({
    acceptanceToken: "second",
    displayName: "Ida Invited",
    password: "fictional-password-1234",
  });
});

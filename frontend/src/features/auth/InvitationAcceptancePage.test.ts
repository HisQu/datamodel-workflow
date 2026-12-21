// @vitest-environment happy-dom
// Spec: F133: an invitation's link shows who invited the person and what they get, and accepting
// accepts that invitation. A second link opened in the same tab is the second one's, offer and
// acceptance alike (taste round 1 found the page kept the first). #335: an accepted invitation
// whose account waits for nothing signs the person in; a token that matches no invitation is
// named as the invitation's. Review B1: a tab that holds a session keeps it; B2: a person who left
// the form is not signed in or sent on by its late answer.
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { allowing } from "../../api/access/decisionFixtures";
import { acceptInvitation, requestEmailVerification, startSession } from "../../api/accountsApi";
import type * as AccountsApi from "../../api/accountsApi";
import { previewInvitation, type InvitationLink, type InvitationPreview } from "../../api/invitationsApi";
import type * as InvitationsApi from "../../api/invitationsApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { SessionContext, type SessionContextValue } from "../../session/sessionContext";
import InvitationAcceptancePage from "./InvitationAcceptancePage";

vi.mock("../../api/invitationsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof InvitationsApi>()),
  previewInvitation: vi.fn(),
}));
vi.mock("../../api/accountsApi", async (importOriginal) => ({
  ...(await importOriginal<typeof AccountsApi>()),
  acceptInvitation: vi.fn(() => Promise.resolve({ email: "ida@example.org", waitsFor: null })),
  readRegistrationStatus: vi.fn(() => Promise.resolve({ selfRegistration: "with_approval", emailDelivery: true })),
  requestEmailVerification: vi.fn(() => Promise.resolve()),
  startSession: vi.fn(),
}));

const signIn = vi.fn<SessionContextValue["signIn"]>(() => Promise.resolve());
const session: SessionContextValue = {
  session: { status: "signedOut" },
  signIn,
  signOut: () => Promise.resolve(),
  retrySessionCheck: () => undefined,
};
const notFound = new UiErrorException({
  kind: "problem",
  problem: {
    type: "urn:dmw:error:resource_not_found",
    title: "",
    status: 404,
    detail: "",
    instance: "",
    code: "resource_not_found",
    requestId: "fictional-reference",
    details: {},
  },
});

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

/** The tab already holds another fictional account's session. */
const signedIn: SessionContextValue = {
  ...session,
  session: {
    status: "signedIn",
    session: {
      account: {
        userId: "fictional-user",
        email: "erika@example.org",
        displayName: "Erika Beispiel",
        accountRole: "member",
      },
      csrfToken: "fictional-csrf-token",
      sessionTag: "fictional-session-tag",
      expiresAt: "2026-12-31T10:00:00Z",
      decisions: allowing([]),
      listsEveryProject: false,
    },
  },
};

/** A promise the test settles when it chooses. */
function deferred<T>() {
  let settle: (value: T) => void = () => undefined;
  const promise = new Promise<T>((resolve) => {
    settle = resolve;
  });
  return { promise, settle };
}

const renderAt = async (path: string, value: SessionContextValue = session) => {
  const router = createMemoryRouter(
    [
      { path: "/invitation", element: createElement(InvitationAcceptancePage) },
      { path: "/login", element: null },
    ],
    { initialEntries: [path] },
  );
  await act(async () => {
    root.render(createElement(SessionContext.Provider, { value }, createElement(RouterProvider, { router })));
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

const accept = async (token?: string) => {
  await act(async () => {
    if (token !== undefined) type("invitation-token", token);
    type("invitation-name", "Ida Invited");
    type("invitation-password", "fictional-password-1234");
    type("invitation-confirmation", "fictional-password-1234");
    await Promise.resolve();
  });
  await act(async () => {
    container.querySelector("form")?.requestSubmit();
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
};

it("signs the person in with the accepted address and the typed password, then hands on to sign-in", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(offer("ida@example.org"));
  const router = await renderAt("/invitation#token=first");
  await accept();
  expect(signIn).toHaveBeenCalledWith({ email: "ida@example.org", password: "fictional-password-1234" });
  expect(router.state.location.pathname).toBe("/login");
  expect(router.state.location.state).toBeNull();
});

it("says the account is ready, with why signing in failed, where signing in after accepting fails", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(offer("ida@example.org"));
  signIn.mockRejectedValueOnce(new UiErrorException({ kind: "serverUnreachable" }));
  const router = await renderAt("/invitation#token=first");
  await accept();
  expect(router.state.location.pathname).toBe("/invitation");
  expect(container.textContent).toContain(i18n.t("invitation.ready"));
  expect(container.textContent).toContain(i18n.t("errors.serverUnreachable.title"));
});

it("sends a new confirmation link to the accepted account's address where it waits for one", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(offer("ida@example.org"));
  vi.mocked(acceptInvitation).mockResolvedValueOnce({ email: "ida@example.org", waitsFor: "confirm_email" });
  await renderAt("/invitation#token=first");
  await accept();
  expect(signIn).not.toHaveBeenCalled();
  const resend = [...container.querySelectorAll("button")].find((b) => b.textContent === i18n.t("emailLink.resend"));
  if (resend === undefined) throw new Error("No way to a new link");
  await act(async () => {
    resend.click();
    await Promise.resolve();
  });
  expect(requestEmailVerification).toHaveBeenCalledWith("ida@example.org");
});

it("names a link that matches no invitation as the invitation's, and offers no form", async () => {
  vi.mocked(previewInvitation).mockRejectedValue(notFound);
  await renderAt("/invitation#token=mistyped");
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(container.textContent).toContain(i18n.t("invitation.linkNotFound"));
  expect(container.querySelector("form")).toBeNull();
});

it("names a typed token that matches no invitation as such, without a reference to report", async () => {
  vi.mocked(acceptInvitation).mockRejectedValueOnce(notFound);
  await renderAt("/invitation");
  await accept("dmwi_mistyped");
  expect(container.textContent).toContain(i18n.t("invitation.tokenNotFound"));
  expect(container.textContent).not.toContain("fictional-reference");
});

it("keeps a session the tab already holds: no sign-in, the account is ready to sign in to", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(offer("ida@example.org"));
  const router = await renderAt("/invitation#token=first", signedIn);
  await accept();
  expect(signIn).not.toHaveBeenCalled();
  expect(startSession).not.toHaveBeenCalled();
  expect(router.state.location.pathname).toBe("/invitation");
  expect(container.textContent).toContain(i18n.t("invitation.ready"));
});

it("does not sign in a person who left before the acceptance answered", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(offer("ida@example.org"));
  const answer = deferred<{ email: string; waitsFor: null }>();
  vi.mocked(acceptInvitation).mockReturnValueOnce(answer.promise);
  const router = await renderAt("/invitation#token=first");
  await accept();
  await act(async () => {
    await router.navigate("/invitation#token=second");
  });
  await act(async () => {
    answer.settle({ email: "ida@example.org", waitsFor: null });
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(signIn).not.toHaveBeenCalled();
});

it("does not send on a person who left while signing in", async () => {
  vi.mocked(previewInvitation).mockResolvedValue(offer("ida@example.org"));
  const started = deferred<undefined>();
  signIn.mockReturnValueOnce(started.promise);
  const router = await renderAt("/invitation#token=first");
  await accept();
  expect(signIn).toHaveBeenCalledTimes(1);
  await act(async () => {
    await router.navigate("/invitation#token=second");
  });
  await act(async () => {
    started.settle(undefined);
    await new Promise((resolve) => setTimeout(resolve, 0));
  });
  expect(router.state.location.pathname).toBe("/invitation");
  expect(router.state.location.hash).toBe("#token=second");
});

// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { joinThroughLink, previewJoinLink, type JoinLinkOffer } from "../../api/joinLinksApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import { HOME_PATH } from "../../shared/routing/appPaths";
import { writeStoredString } from "../../shared/storage/storedString";
import JoinLinkPage from "./JoinLinkPage";

const fixture = vi.hoisted(() => ({ signedIn: false }));
vi.mock("../../api/joinLinksApi", () => ({
  previewJoinLink: vi.fn(),
  joinThroughLink: vi.fn(),
  secretFromFragment: (hash: string) => new URLSearchParams(hash.slice(1)).get("secret") ?? "",
}));
vi.mock("../../api/accountsApi", () => ({
  readRegistrationStatus: () => Promise.resolve({ selfRegistration: "off" }),
}));
vi.mock("../../session/sessionContext", () => ({
  useSession: () => ({ session: fixture.signedIn ? { status: "signedIn", session: {} } : { status: "signedOut" } }),
}));

const REQUEST_ID = "01a1e5e4-0000-7000-8000-fictional00";
/** An active link into a fictional project's Readers, which let them view, comment and clone. */
const READERS_OFFER: JoinLinkOffer = {
  projectId: "fictional-project",
  projectName: "Fictional register",
  groupName: "Readers",
  groupSystem: "readers",
  madeBy: "Bruno Beispiel",
  expiresAt: "2026-11-23T19:45:00Z",
  holding: { permissions: ["view"], curatedKinds: [], groups: ["Readers"] },
  kindWords: { core: "dmw-process 1.0.0", terms: [], itemKinds: {}, stepKinds: {}, stepKindAxes: {} },
};
function refused(code: string, status: number, details: Record<string, unknown> = {}): UiErrorException {
  return new UiErrorException({
    kind: "problem",
    problem: {
      type: `urn:dmw:error:${code}`,
      title: "",
      status,
      detail: "",
      instance: "",
      code,
      requestId: REQUEST_ID,
      details,
    },
  });
}

let container: HTMLDivElement;
let root: Root;
beforeEach(async () => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  fixture.signedIn = false;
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

async function open(address: string) {
  await act(async () => {
    root.render(
      createElement(
        MemoryRouter,
        { initialEntries: [address] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: "/join", element: createElement(JoinLinkPage) }),
          createElement(Route, { path: "*", element: createElement(Elsewhere) }),
        ),
      ),
    );
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
}
function Elsewhere() {
  return createElement("p", null, `elsewhere ${useLocation().pathname}`);
}
const onward = () => [...container.querySelectorAll("a")].map((link) => [link.textContent, link.getAttribute("href")]);
const readers = () => i18n.t("access.systemGroups.readers");
/** Open the joined project with the page's own button, an action rather than a link (Sol review of e8eddaa72). */
const openProject = () =>
  act(async () => {
    const open = [...container.querySelectorAll("button")].find(
      (button) => button.textContent === i18n.t("joinLink.open", { project: "Fictional register" }),
    );
    expect(open).toBeDefined();
    open?.click();
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
const pressJoin = () =>
  act(async () => {
    [...container.querySelectorAll("button")]
      .find((button) => button.textContent === i18n.t("joinLink.join", { group: readers() }))
      ?.click();
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });

// Spec: round 4 of 16 Nov, item 1: a link says what joining gives by the permissions' full names
// (access.permissions), one a line, never the short names a group's chips use.
it("says what joining gives by the permissions' full names", async () => {
  vi.mocked(previewJoinLink).mockResolvedValue({
    state: "active",
    offer: {
      ...READERS_OFFER,
      groupName: "Contributors",
      groupSystem: "contributors",
      holding: { permissions: ["view", "propose", "release"], curatedKinds: [], groups: ["Contributors"] },
    },
  });
  await open("/join#secret=dmwj_fictional-contributors");

  expect([...container.querySelectorAll("li")].map((line) => line.textContent)).toEqual(
    ["view", "propose", "release"].map((permission) => i18n.t(`access.permissions.${permission}`)),
  );
});

// Spec: round 4 of 16 Nov, item 3: after joining, the person landed on the Projects list with no
// word. The page says once what happened, naming the group and the project, with the project to
// open; a person in the group already reads the same words' kind, with the same way on.
it("says which group of which project the person joined, and opens that project", async () => {
  fixture.signedIn = true;
  // The project last worked in is another: the address names the joined one all the same (Q-37).
  writeStoredString("dmw.selectedProject", "fictional-other-project");
  vi.mocked(previewJoinLink).mockResolvedValue({ state: "active", offer: READERS_OFFER });
  vi.mocked(joinThroughLink).mockResolvedValue({ projectId: "fictional-project" });
  await open("/join#secret=dmwj_fictional-joining");
  await pressJoin();

  expect(container.textContent).toContain(
    i18n.t("joinLink.joined", { group: readers(), project: "Fictional register" }),
  );
  await openProject();
  expect(container.textContent).toBe(`elsewhere /p/fictional-project${HOME_PATH}`);
  // Joining doesn't write the project last worked in: the address names the project.
  expect(localStorage.getItem("dmw.selectedProject")).toBe("fictional-other-project");
});

it("tells a person in the group already where they are, with the same way into the project", async () => {
  fixture.signedIn = true;
  vi.mocked(previewJoinLink).mockResolvedValue({ state: "active", offer: READERS_OFFER });
  vi.mocked(joinThroughLink).mockRejectedValue(refused("resource_already_exists", 409, { reason: "already_member" }));
  await open("/join#secret=dmwj_fictional-member");
  await pressJoin();

  expect(container.textContent).toContain(
    i18n.t("joinLink.alreadyIn", { group: readers(), project: "Fictional register" }),
  );
  expect(i18n.t("joinLink.alreadyIn", { group: "G", project: "P" })).toContain("P");
  await openProject();
  expect(container.textContent).toBe(`elsewhere /p/fictional-project${HOME_PATH}`);
});

// Spec: walk dmw-sandbox-join-links-bad88625-7b7d: a wrong secret showed the general "Not found …
// Check the link or the reference." with a raw request ID, and no way onward. The join page says
// in its own words that the link does not work, shows no request ID, and offers a way onward.
it("says plainly that a wrong link does not work, with no request ID, and offers signing in", async () => {
  vi.mocked(previewJoinLink).mockRejectedValue(refused("resource_not_found", 404));
  await open("/join#secret=dmwj_fictional-wrong");

  expect(container.textContent).toContain(i18n.t("joinLink.doesNotWork"));
  expect(container.textContent).not.toContain(REQUEST_ID);
  expect(onward()).toEqual([[i18n.t("joinLink.signIn"), "/login"]]);
});

// Spec: Sol review of 70ecf8112: a project deleted between opening and joining left a general
// error, the Join button and no way onward.
it("says a link that stopped working before joining does not work, and offers the way into the app", async () => {
  fixture.signedIn = true;
  vi.mocked(previewJoinLink).mockResolvedValue({ state: "active", offer: READERS_OFFER });
  vi.mocked(joinThroughLink).mockRejectedValue(refused("resource_not_found", 404));
  await open("/join#secret=dmwj_fictional-gone");
  expect([...container.querySelectorAll("button")].map((button) => button.textContent)).toContain(
    i18n.t("joinLink.join", { group: readers() }),
  );
  await pressJoin();

  expect(vi.mocked(joinThroughLink)).toHaveBeenCalledOnce();
  expect(JSON.stringify(vi.mocked(joinThroughLink).mock.calls[0])).toContain("dmwj_fictional-gone");
  expect(container.textContent).toContain(i18n.t("joinLink.doesNotWork"));
  expect(container.textContent).not.toContain(REQUEST_ID);
  expect([...container.querySelectorAll("button")].map((button) => button.textContent)).not.toContain(
    i18n.t("joinLink.join", { group: readers() }),
  );
  expect(onward()).toEqual([[i18n.t("joinLink.toProjects"), "/projects"]]);
});

it("offers the way into the app to someone signed in, for a link that admits nobody and for an address without one", async () => {
  fixture.signedIn = true;
  vi.mocked(previewJoinLink).mockResolvedValue({ state: "revoked", offer: null });
  await open("/join#secret=dmwj_fictional-revoked");
  expect(container.textContent).toContain(i18n.t("joinLink.notActive.revoked"));
  expect(onward()).toEqual([[i18n.t("joinLink.toProjects"), "/projects"]]);

  root.unmount();
  root = createRoot(container);
  await open("/join");
  expect(container.textContent).toContain(i18n.t("joinLink.noSecret"));
  expect(onward()).toEqual([[i18n.t("joinLink.toProjects"), "/projects"]]);
});

// Spec: walk dmw-sandbox-join-links-bad88625-7b7d: locked after wrong openings, the page said "Many
// people are joining at once. Trying again …", retried by itself (spending a try once the lock ran
// out), then showed "Too many requests" with a raw request ID. It says what is true, and when to
// try again, once, with no request ID.
it("says the address is locked for too many links that do not work, and when to try again, without retrying", async () => {
  vi.mocked(previewJoinLink).mockRejectedValue(refused("rate_limited", 429, { retry_after_seconds: 90 }));
  await open("/join#secret=dmwj_fictional-mistyped");

  expect(container.textContent).toContain(i18n.t("joinLink.tooManyTries", { count: 2 }));
  expect(container.textContent).not.toContain(i18n.t("joinLink.busy"));
  expect(container.textContent).not.toContain(REQUEST_ID);
  expect(previewJoinLink).toHaveBeenCalledTimes(1);
  expect(onward()).toEqual([[i18n.t("joinLink.signIn"), "/login"]]);
});

// Spec: a page never spends its holder's tries by itself. Sol review of 70ecf8112: every language
// change (from this tab or another) read the link again from the server.
it("asks the server about a link once per opening, a language change too", async () => {
  vi.mocked(previewJoinLink).mockRejectedValue(refused("resource_not_found", 404));
  await open("/join#secret=dmwj_fictional-wrong");
  await act(async () => {
    await i18n.changeLanguage("de");
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });

  expect(container.textContent).toContain(i18n.t("joinLink.doesNotWork"));
  expect(previewJoinLink).toHaveBeenCalledTimes(1);
});

// Spec: Sol re-review of ab4898b3f: a lookup that got no answer may still have counted on the
// server, so only the person's own Retry asks again, never a language change.
it("asks again after a lookup that got no answer only when the person presses Try again", async () => {
  vi.mocked(previewJoinLink).mockRejectedValue(new UiErrorException({ kind: "serverUnreachable" }));
  await open("/join#secret=dmwj_fictional-unanswered");
  await act(async () => {
    await i18n.changeLanguage("de");
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
  expect(previewJoinLink).toHaveBeenCalledTimes(1);

  await act(async () => {
    [...container.querySelectorAll("button")].find((button) => button.textContent === i18n.t("errors.retry"))?.click();
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
  expect(previewJoinLink).toHaveBeenCalledTimes(2);
});

// Spec: Sol re-review of ab4898b3f: a page left while it waits to try a busy lookup again sends
// nothing more, so a wrong secret spends no try of its holder's after they left.
it("sends nothing more once the page is left while it waits to try again", async () => {
  vi.useFakeTimers();
  try {
    vi.mocked(previewJoinLink).mockRejectedValue(
      new UiErrorException({ kind: "unexpectedResponse", status: 429, reason: "notProblemDetails" }),
    );
    await open("/join#secret=dmwj_fictional-busy");
    expect(container.textContent).toContain(i18n.t("joinLink.busy"));
    await act(async () => {
      root.unmount();
      await Promise.resolve();
    });
    root = createRoot(container);
    await vi.advanceTimersByTimeAsync(20_000);

    expect(previewJoinLink).toHaveBeenCalledTimes(1);
  } finally {
    vi.useRealTimers();
  }
});

// Spec: Sol re-review of ab4898b3f: a refused join kept the words of the language it was refused in.
it("says why a join was refused in the language the page shows now", async () => {
  fixture.signedIn = true;
  vi.mocked(previewJoinLink).mockResolvedValue({ state: "active", offer: READERS_OFFER });
  vi.mocked(joinThroughLink).mockRejectedValue(refused("illegal_state_transition", 409, { state: "expired" }));
  await open("/join#secret=dmwj_fictional-expiring");
  await pressJoin();
  expect(container.textContent).toContain(i18n.t("joinLink.notActive.expired"));

  await act(async () => {
    await i18n.changeLanguage("de");
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
  expect(container.textContent).toContain(i18n.t("joinLink.notActive.expired"));
  expect(i18n.t("joinLink.notActive.expired")).toContain("abgelaufen");
});

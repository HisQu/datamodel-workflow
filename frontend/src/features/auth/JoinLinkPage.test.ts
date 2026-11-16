// @vitest-environment happy-dom
import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { joinThroughLink, previewJoinLink } from "../../api/joinLinksApi";
import { UiErrorException } from "../../errors/uiError";
import i18n from "../../i18n";
import JoinLinkPage from "./JoinLinkPage";

const fixture = vi.hoisted(() => ({ signedIn: false }));
vi.mock("../../api/joinLinksApi", () => ({
  previewJoinLink: vi.fn(),
  joinThroughLink: vi.fn(),
  secretFromFragment: (hash: string) => new URLSearchParams(hash.slice(1)).get("secret") ?? "",
}));
vi.mock("../../api/accountsApi", () => ({ readRegistrationStatus: () => Promise.resolve({ selfRegistration: "off" }) }));
vi.mock("../../session/sessionContext", () => ({
  useSession: () => ({ session: fixture.signedIn ? { status: "signedIn", session: {} } : { status: "signedOut" } }),
}));

const REQUEST_ID = "01a1e5e4-0000-7000-8000-fictional00";
function refused(code: string, status: number, details: Record<string, unknown> = {}): UiErrorException {
  return new UiErrorException({
    kind: "problem",
    problem: { type: `urn:dmw:error:${code}`, title: "", status, detail: "", instance: "", code, requestId: REQUEST_ID, details },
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
  await act(async () => { await Promise.resolve(); root.unmount(); });
  container.remove();
  vi.clearAllMocks();
});

async function open(address: string) {
  await act(async () => {
    root.render(createElement(MemoryRouter, { initialEntries: [address] },
      createElement(Routes, null,
        createElement(Route, { path: "/join", element: createElement(JoinLinkPage) }),
        createElement(Route, { path: "*", element: createElement("p", null, "elsewhere") }))));
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });
}
const onward = () => [...container.querySelectorAll("a")].map((link) => [link.textContent, link.getAttribute("href")]);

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

// Spec: Sol review of 70ecf8112: a project deleted between opening and joining left a general
// error, the Join button and no way onward.
it("says a link that stopped working before joining does not work, and offers the way into the app", async () => {
  fixture.signedIn = true;
  vi.mocked(previewJoinLink).mockResolvedValue({
    state: "active",
    offer: { projectId: "fictional-project", projectName: "Fictional register", groupName: "Readers", groupSystem: "readers", madeBy: "Bruno Beispiel", expiresAt: "2026-11-23T19:45:00Z" },
  });
  vi.mocked(joinThroughLink).mockRejectedValue(refused("resource_not_found", 404));
  await open("/join#secret=dmwj_fictional-gone");
  await act(async () => {
    [...container.querySelectorAll("button")].find((button) => button.textContent === i18n.t("joinLink.join", { group: i18n.t("access.systemGroups.readers") }))?.click();
    for (let tick = 0; tick < 5; tick += 1) await Promise.resolve();
  });

  expect(container.textContent).toContain(i18n.t("joinLink.doesNotWork"));
  expect(container.textContent).not.toContain(REQUEST_ID);
  expect([...container.querySelectorAll("button")].map((button) => button.textContent)).not.toContain(i18n.t("joinLink.join", { group: i18n.t("access.systemGroups.readers") }));
  expect(onward()).toEqual([[i18n.t("joinLink.toProjects"), "/projects"]]);
});

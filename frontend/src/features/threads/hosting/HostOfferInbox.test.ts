// @vitest-environment happy-dom
import { withWorkspace } from "../../../shell/workspace/workspaceTestFixture";
import { act, createElement } from "react";
import { createRoot } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { createMemoryRouter, RouterProvider } from "react-router";
import { describe, expect, it, vi } from "vitest";
import { declineHostOffer } from "../../../api/threads/threadHostingApi";
import type { IncomingHostOffer } from "../../../api/threads/threadDecoders";
import HostOfferInbox from "./HostOfferInbox";

const THREAD = "0192f0c6-0000-7000-8000-00000000000a";
const LATER = "2099-01-01T00:00:00Z";

function item(offerId: string, state: IncomingHostOffer["state"]): IncomingHostOffer {
  return {
    offerId,
    threadId: THREAD,
    fromUser: "0192f0c6-0000-7000-8000-0000000000a1",
    toUser: "0192f0c6-0000-7000-8000-0000000000b2",
    state,
    expiresAt: LATER,
    projectId: "0192f0c6-0000-7000-8000-0000000000c1",
    threadTitle: "Annotate the fictional entry",
    fromDisplayName: "Ada Fictional",
    takerRefusal: null,
    toDisplayName: "Bo Fictional",
  };
}

const inbox = vi.hoisted(() => ({ offers: [] as IncomingHostOffer[], decided: vi.fn() }));
vi.mock("../../../api/threads/threadHostingApi", () => ({ declineHostOffer: vi.fn() }));
vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, string>) => `${key} ${JSON.stringify(values ?? {})}`,
    i18n: { resolvedLanguage: "en" },
  }),
}));
vi.mock("./incomingHostOffers", () => ({
  useHostOfferInbox: () => inbox,
  openHostOffers: (value: typeof inbox) => value.offers,
  hostOfferDecided: inbox.decided,
}));

function page() {
  const router = createMemoryRouter([{ path: "*", element: createElement(HostOfferInbox) }]);
  return { router, element: withWorkspace(createElement(RouterProvider, { router }), router) };
}
const rendered = () => renderToString(page().element);

describe("HostOfferInbox", () => {
  // F55: a request for your role waits here too; it opens the Thread, whose hosting line hands it over.
  it("names who asks for your role and opens the Thread, and keeps an offer opening the offer", () => {
    inbox.offers = [item("offer-1", "pending"), item("request-1", "requested")];
    const html = rendered();
    expect(html).toContain(`threads.inbox.hostOffer {&quot;from&quot;:&quot;Ada Fictional&quot;`);
    expect(html).toContain(`href="/threads/${THREAD}/host-offers/offer-1"`);
    expect(html).toContain(`threads.inbox.hostRequest {&quot;from&quot;:&quot;Bo Fictional&quot;`);
    expect(html).toContain(`href="/threads/${THREAD}"`);
    expect(html).not.toContain("threads.hostOffer.decline");
  });

  // Spec: threads.md, "Host offers (Q-60)": an offer without a title stays the person's to decline.
  it.each([
    ["pending", "threads.inbox.hostOfferUnopened", "Ada Fictional"],
    ["requested", "threads.inbox.hostRequestUnopened", "Bo Fictional"],
  ] as const)("declines a %s one without a title in its row, leading nowhere", async (state, words, from) => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    inbox.offers = [{ ...item("offer-1", state), threadTitle: null }];
    const host = document.createElement("div");
    const root = createRoot(host);
    const { router, element } = page();
    const press = () =>
      act(async () => {
        host.querySelector("button")?.click();
        await new Promise((resolve) => setTimeout(resolve, 0));
      });
    await act(async () => {
      root.render(element);
      await Promise.resolve();
    });
    const row = host.querySelector("li")?.textContent;
    expect(row).toContain(`${words} {"from":"${from}"}`);
    expect(row).toContain("threads.inbox.expires");
    expect(host.querySelector("a")).toBeNull();

    vi.mocked(declineHostOffer).mockRejectedValueOnce(new Error("offline"));
    await press();
    expect(host.querySelector("[role=alert]")).not.toBeNull();
    expect(inbox.decided).not.toHaveBeenCalled();
    await press();
    expect(vi.mocked(declineHostOffer)).toHaveBeenLastCalledWith("offer-1");
    expect(inbox.decided.mock.calls).toEqual([["offer-1"]]);
    expect(router.state.location.pathname).toBe("/");
    act(() => {
      root.unmount();
    });
    vi.clearAllMocks();
    vi.unstubAllGlobals();
  });
});
